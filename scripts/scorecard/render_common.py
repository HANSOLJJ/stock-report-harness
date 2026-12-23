# 초안(render_md)과 HTML(render_html)이 함께 쓰는 표시 규칙 — 한쪽만 고쳐져 두 산출물이 갈리는 것을 구조적으로 막는다
"""2026-09-15 FIX-54 1단계 S3. FIX-53 에서 초안 렌더러만 고쳐 HTML 이 통째로 뒤처졌다(3차 리뷰 D).

여기 함수는 **마크업을 모른다.** 문장은 초안과 같은 인라인 마크다운(`**굵게**`·`~~취소선~~`·백틱)으로 돌려주고
HTML 렌더러는 `inline_html` 로 바꿔 쓴다. 표시 규칙을 고칠 때는 이 파일만 고친다.
"""
from __future__ import annotations

import html as html_lib
import re
from pathlib import Path
from typing import Any

FACTOR_LABELS = {
    "F1": "① 네트워크", "F2": "② 게임체인저", "F3": "③ Last Mover", "F4": "④ 호황 이후", "F5": "⑤ 아군",
    "F6": "⑥ 가격", "F7": "⑦ 순환금융", "F8": "⑧ 비대칭 의존", "F9": "⑨ 적자 깊이",
}
# 2026-10-08 규칙 v2.0: ① 이름이 "락인과 가격결정력"으로 바뀌었다. 옛 실행의 화면은 글자 하나 바뀌면 안 되므로
# 규칙의 `label` 이 아래 옛 라벨과 같으면 위의 짧은 이름을 그대로 쓰고, 다르면 규칙의 `short` 로 짧은 이름을 만든다.
LEGACY_RULE_LABELS = {
    "F1": "① 네트워크 효과", "F2": "② 신기술 게임체인저", "F3": "③ Last Mover", "F4": "④ 호황 이후 비전",
    "F5": "⑤ 아군 확보", "F6": "⑥ 가격", "F7": "⑦ 순환금융", "F8": "⑧ 비대칭 의존", "F9": "⑨ 적자 깊이",
}


def factor_label(rules: Any, fid: str) -> str:
    """화면에 쓰는 항목의 짧은 이름. 규칙을 모르면(`None` 이거나 `factor()` 가 없는 시험용 컨텍스트) 옛 이름을 돌려준다."""
    if not callable(getattr(rules, "factor", None)):
        return FACTOR_LABELS[fid]
    spec = rules.factor(fid)
    if spec.get("label") == LEGACY_RULE_LABELS[fid]:
        return FACTOR_LABELS[fid]
    return f"{FACTOR_MARKS_BY_ID[fid]} {spec['short']}"
METHOD_LABELS = {
    "consensus_4q_sum": "미발표 4개 분기 컨센서스 합",
    # 이 키 이름은 기준선 이관 코드의 문자열이다. NTM 적격성이 검증됐다는 뜻이 아니므로 라벨로 그렇게 읽히면 안 된다.
    "vendor_forward_pe_verified_ntm": "공급사 forward PE(이관 코드 명칭 · 기간 미확인 · NTM 적격성 미검증)",
    "annual_weighted_proxy": "연간 EPS 가중 근사(정밀도 열위)",
    # 2026-09-17 FIX-67: 실제 데이터 키는 이쪽인데 표에 없어 영어 그대로 나왔다.
    "annual_eps_weighted_proxy": "연간 EPS 가중 근사(정밀도 열위)",
}
SHARE_LABELS = {"large": "큼", "small": "작음", "unknown": "미확인"}
YESNO_LABELS = {"yes": "있음", "no": "없음", "unknown": "미확인"}
GATE_LABELS = {
    "pass": "통과", "fail": "실패", "positive_stable": "FCF 흑자·추세 안정", "positive_deteriorating": "FCF 흑자·추세 악화",
    "negative": "FCF 마이너스", "not_disclosed": "미공시", "zero": "0", "pending": "대기", "skipped": "생략",
    "computed": "산출", "undetermined": "판정 불가", "incompatible": "비교 불가", "no_obligations": "약정 없음",
    # 2026-12-23 규칙 v3.2: 게이트 2 는 추세 대신 FCF ÷ 매출 곡선으로 매긴다. 비율은 f9_gate_text 가 붙인다.
    "margin_positive": "FCF 흑자", "margin_negative": "FCF 마이너스",
}
# 2026-09-17 FIX-67: 사용자 지시로 본문에서 `P1`·`G3` 같은 번호를 쓰지 않고 이름을 그대로 쓴다.
# 번호는 `results.json`·규칙·감사 기록에만 남는다 — 아래 표가 데이터의 번호를 화면 이름으로 옮긴다.
# 이름 출처: 규칙 `policies.f6.parameters[].label`·`policies.f6.p4.label` 과 ⑨ 게이트 순서.
F6_PARAM_LABELS = {"P1": "PER", "P2": "EV/매출", "P3": "매출 성장"}
F6_P4_LABEL = "입력 신뢰도"
F9_GATE_LABELS = {"G1": "본업", "G2": "현금", "G3": "런웨이", "G4": "약정 커버리지"}
# 2026-09-17 FIX-71 N1: `G1-after` 라는 내부 코드가 카드에 그대로 나왔다. 관문이 아니라 **첫째 관문 실패 뒤
# 진단값을 점수로 확정하는 자리**다. `G3/G4` 는 둘을 한꺼번에 건너뛸 때 쓰는 합성 키다.
F9_STAGE_LABELS = {"G1-after": "본업 실패 뒤 정리", "G3/G4": "런웨이·약정 커버리지"}
VENDOR_MARK = "†"


def fmt_usd(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 1e12:
        return f"{sign}${v / 1e12:.{max(digits, 2)}f}T"
    if v >= 1e9:
        return f"{sign}${v / 1e9:.{digits}f}B"
    if v >= 1e6:
        return f"{sign}${v / 1e6:.0f}M"
    return f"{sign}${v:,.2f}"


def fmt_num(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


# 2026-09-17 FIX-67: `results.json` 의 경고와 판단 근거 문장에 번호가 **데이터로** 들어 있다
# (`market_cap 이 legacy_unverified 인데 P1, P2 가 …`). 데이터를 고치면 results_hash 가 바뀌므로
# **표시할 때 이름으로 옮겨 그린다.** 번호 뒤에 이름의 끝 낱말이 이미 붙어 있으면(`G4 커버리지`)
# 둘을 합쳐 한 번만 쓴다.
CODE_NAMES = {**F6_PARAM_LABELS, "P4": F6_P4_LABEL, **F9_GATE_LABELS}
# 2026-09-17 FIX-68 S3: 상태는 한국어로 옮겨 놓고 근거(basis)만 영어로 나갔다. 같은 이름을 초안·HTML 이 쓴다.
# 뜻풀이는 색인(render_html.BASIS_DOC)에 있고 여기 있는 것은 **화면에 찍는 짧은 이름**이다.
BASIS_LABELS = {
    # 2026-10-06 사용자 지시: 화면 꼬리표가 이전 판을 가리키지 않는다(`앞서 매긴` 삭제).
    "computed": "산식 계산", "manual": "사람 판단", "carried": "점수만 기록",
    "grade": "등급 산식", "matrix": "조합표", "criteria": "기준 사다리", "paths": "조건 통과 수",
    # 2026-10-08 규칙 v2.0: ① 은 네 질문 판정을 사다리로 환산한다.
    "lockin": "네 질문 사다리",
    # 2026-10-12 규칙 v2.1: ④ 는 보유표와 AI 무관 매출 몫, ⑧ 은 네 축 가운데 가장 낮은 칸.
    "survival": "보유표 두 축", "axes": "네 축 중 최저",
    # 2026-10-14 규칙 v3.0: ①②③ 은 층·사업 단위로 매겨 층 매출 몫으로 합치고, ④⑤ 는 세 부분을 더한다.
    "business": "사업 단위 합산", "layer_paths": "층별 세 경로", "layer_cp": "층별 카운터 포지셔닝",
    "holdings": "보유표 세 부분", "alliance": "동맹 세 부분·적대 띠",
}
MODE_LABELS = {
    "manual": "사람 판단", "paths": "조건 통과 수", "ladder": "기준 사다리", "formula": "산식",
    "parameters": "수치 합산", "matrix": "조합표", "gates": "관문 통과",
    "lockin": "네 질문 사다리",
    "survival": "보유표 두 축", "axes": "네 축 중 최저",
    "business": "사업 단위 합산", "layer_paths": "층별 세 경로", "layer_cp": "층별 카운터 포지셔닝",
    "holdings": "보유표 세 부분", "alliance": "동맹 세 부분·적대 띠",
}
# 관측 지표·상태·조건의 내부 이름도 화면에서는 한국어로 옮긴다. **긴 이름부터** 바꾼다
# (`not_disclosed_confirmed` 가 `not_disclosed` 를 품는다). 결정 선택지와 코드·규칙 경로는 감사 기록·
# 색인과 대조해야 하므로 **그대로 남긴다.**
TERM_NAMES = {
    "market_cap": "시가총액", "net_cash": "순현금", "lease_liabilities": "리스부채",
    "revenue_ttm_prior": "전년 매출", "revenue_ttm_full": "12개월 매출", "revenue_ttm": "최근 1년 매출",
    "net_income_ttm": "최근 1년 순이익", "pretax_income_ttm": "세전이익",
    "operating_income_ttm": "영업이익", "operating_margin_ttm": "영업손익률",
    "fcf_ttm": "잉여현금흐름", "undrawn_credit": "미인출 여신", "ntm_per": "예상 PER",
    "contracted_revenue": "계약 수입", "offbalance_B": "부외 B종 약정", "debt_ebitda": "차입÷EBITDA",
    "nonop_share": "영업외 비중", "period_basis_not_ttm": "기간 단위 불일치",
    "short_history": "이력 부족", "stale_asof": "기준 시점 경과",
    "annual_eps_weighted_proxy": "연간 EPS 가중 근사",
    "legacy_unverified": "사용자 원본 값·다시 확인 안 함", "not_disclosed_confirmed": "확인된 미공시",
    "not_disclosed": "미공시", "incompatible_basis": "기준 비교 불가", "not_applicable": "해당 없음",
    "working_definition": "작업 정의", "collection_failed": "수집 실패", "parse_failed": "파싱 실패",
    # `verified` 는 낱말 하나라 아래 정규식(밑줄이 있는 이름)에 걸리지 않는다. 상태 요약에서만 쓴다.
    "verified": "검증 완료",
}
# 2026-09-17 FIX-73: 결정 선택지 이름이 경고 문구에 영어로 실렸다(`results.json` 의 warnings 안이라
# 데이터를 고칠 수 없다). **뜻은 규칙 `decisions` 의 해당 항목에서 가져왔고 여기서 새로 짓지 않았다.**
# 식별자는 감사 기록과 결정 사전에 그대로 남아 대조할 수 있다.
CHOICE_NAMES = {
    # C-03 — 경로 수 매핑을 쓰되 세대 격차면 최고점(recommendation·note)
    "paths_with_generation_gap_5": "경로 수 매핑 + 세대 격차 최고점",
    "activate_candidate_mapping": "후보 매핑 적용",
    # C-05 — G1 실패 뒤 추가 감점인가 진단만인가(summary)
    "apply": "뒤 관문 값을 점수에 반영", "diagnose_only": "진단만 하고 점수는 유지",
    # C-06 — 제안된 손실률 구간을 쓴다(recommendation: g1_bands_proposed)
    "proposed_v15_boundaries": "제안된 손실률 구간 적용",
    # C-11 — 영업외 비중을 ⑦ 로 이월하지 않는다(confirmed_model.rule)
    "block_carryover": "⑦ 로 이월 금지", "allow_carryover": "⑦ 로 이월 허용",
    # C-12 — 비상장은 배수 구간표에 한 칸 상한 보정(choices)
    "p2_with_capped_promotion": "배수 구간표 + 한 칸 상한 보정",
    "manual_with_rationale": "근거를 적은 정성 판단",
    # C-13 — 연간 EPS 가중 근사를 NTM 으로 받지 않는다(summary)
    "reject_proxy": "근사값 불인정", "accept_proxy_with_flag": "근사값을 표시와 함께 인정",
    # C-16 — 판정 불가를 하향할 것인가 유지할 것인가(summary)
    "downgrade": "판정 불가면 한 칸 하향", "hold": "판정 불가면 유지",
    # C-20 — 비상장 미공시는 G2 비상장 조항으로(choices·rule)
    "defer_to_private_g2": "비상장 경로로 보냄", "permanent_pending": "영구 보류",
    "assume_loss": "적자로 단정",
    # C-24 — 입력이 있으면 P2 를 계산한다(recommendation)
    "compute_p2_when_inputs_exist": "입력이 있으면 계산", "p3_only_v17": "매출 성장만 계산",
    # C-28 — 상장 트랙에 선택 파라미터를 둔다(recommendation)
    "optional_parameters_for_all_listed_tracks": "상장 트랙에 선택 파라미터",
    "keep_pending_data": "자료 대기로 유지", "explicit_loss_track": "순손실 트랙 신설",
    # C-29 — 비상장 경로가 BEP 후퇴보다 앞선다(recommendation)
    "c20_private_route_first": "비상장 경로 우선", "bep_retreat_first": "흑자 전환 후퇴 우선",
}
TERM_NAMES.update(CHOICE_NAMES)

_TERM_RE = re.compile(r"(?<![A-Za-z0-9_./-])(" + "|".join(
    sorted((re.escape(k) for k in TERM_NAMES), key=len, reverse=True))
    + r")(?![A-Za-z0-9_])(\s*)([가-힣]+)?")
_CODE_RE = re.compile(r"(?<![A-Za-z0-9_./-])([PG][1-4])(?![A-Za-z0-9_.-])(\s*)([가-힣A-Za-z/]+)?")
# 2026-09-17 FIX-73 S2: `G3/G4` 는 `_CODE_RE` 가 `G3` 만 잡고 `/G4` 는 lookbehind 에 걸려 남겼다.
# 복합 단계 이름은 낱개 번호보다 **먼저** 통째로 옮겨 그린다.
_STAGE_RE = re.compile("|".join(
    re.escape(k) for k in sorted(F9_STAGE_LABELS, key=len, reverse=True)))


# 2026-09-17 FIX-68 S4: `P2 가` 를 `EV/매출 가` 로 바꾸니 조사가 맞지 않았다. 이름의 **끝 글자 받침**으로
# 조사를 고른다. `EV/매출`(ㄹ 받침)·`PER`(R 은 소리로 `얼` 이라 받침 있음)·`런웨이`(받침 없음)가 갈린다.
JOSA_PAIRS = {"이": "가", "은": "는", "을": "를", "과": "와", "으로": "로", "이나": "나", "이라": "라",
              "이란": "란", "이며": "며", "이면": "면", "이다": "다"}
# 서술격 활용형(`인데`·`이고`·`이지만`)은 받침으로 갈리지 않는다 — 빈칸만 붙여 쓴다.
JOSA_GLUE = ("인데", "이고", "이지만", "이라서", "이었다", "인지", "이라는")
JOSA_ALT = {**JOSA_PAIRS, **{v: k for k, v in JOSA_PAIRS.items()}}
# 영문·숫자로 끝나는 이름의 받침. 소리대로 읽어 정한다(PER → 퍼, EV/매출 → 출).
_ALPHA_BATCHIM = {"l": True, "m": True, "n": True, "r": True, "g": True, "b": True, "k": True,
                  "p": True, "t": True, "c": True, "d": True, "s": True, "x": True, "z": True,
                  "a": False, "e": False, "i": False, "o": False, "u": False, "h": False,
                  "j": False, "q": False, "v": False, "w": False, "y": False, "f": True}
_NUM_BATCHIM = {"0": True, "1": True, "3": True, "6": True, "7": True, "8": True,
                "2": False, "4": False, "5": False, "9": False}


def has_batchim(word: str) -> bool | None:
    """낱말 끝소리에 받침이 있는가. 판단할 수 없으면 None."""
    for ch in reversed(word):
        if "가" <= ch <= "힣":
            return (ord(ch) - 0xAC00) % 28 != 0
        if ch.isdigit():
            return _NUM_BATCHIM.get(ch)
        if ch.isalpha():
            return _ALPHA_BATCHIM.get(ch.lower())
    return None


def fix_josa(name: str, gap: str, josa: str) -> str:
    """이름 뒤 조사를 받침에 맞게 고르고 사이 빈칸도 정리한다."""
    if josa in JOSA_GLUE:
        return name + josa            # 받침과 무관하다. 빈칸만 없앤다
    bat = has_batchim(name)
    if bat is None or josa not in JOSA_ALT:
        return name + gap + josa
    with_bat, without = (josa, JOSA_ALT[josa]) if josa in JOSA_PAIRS else (JOSA_ALT[josa], josa)
    return name + (with_bat if bat else without)


def rename_codes(text: str) -> str:
    def one(m: re.Match[str]) -> str:
        name = CODE_NAMES[m.group(1)]
        gap, nxt = m.group(2) or "", m.group(3) or ""
        if nxt and nxt == (name.split() or [""])[-1]:
            return name          # 뒤 공백은 매치 밖에 남아 있다 — 여기서 더하면 두 칸이 된다
        if nxt in JOSA_ALT or nxt in JOSA_GLUE:
            return fix_josa(name, gap, nxt)
        return name + gap + nxt

    def term(m: re.Match[str]) -> str:
        name = TERM_NAMES[m.group(1)]
        gap, nxt = m.group(2) or "", m.group(3) or ""
        if nxt in JOSA_ALT or nxt in JOSA_GLUE:
            return fix_josa(name, gap, nxt)
        return name + gap + nxt

    text = _STAGE_RE.sub(lambda m: F9_STAGE_LABELS[m.group(0)], text)
    return _TERM_RE.sub(term, _CODE_RE.sub(one, text))


# 2026-09-18 FIX-79 S2: 본문이 결정 번호(`C-03`)를 칩·링크로 걸어 두었는데, 사용자가 사전을 열어 보고
# 뜻이 읽히지 않는다고 했다. 결정 기록은 감사 기록으로 옮기고 **본문 문장은 번호 없이 읽히게** 한다.
# 번호를 그냥 지우면 문장이 끊긴다 — 번호가 문장 안에서 맡은 뜻을 말로 옮긴 뒤 남은 것만 뗀다.
# `TEN-RC-03` 의 꼬리를 번호로 잡지 않도록 앞에 영문자·붙임표가 없는 것만 본다.
_C = r"(?<![A-Za-z-])"
DECISION_PHRASES = [
    (_C + r"C-03 확정 전 (5점 )?잣대", r"② 기준이 확정되기 전 \1잣대"),
    (_C + r"C-03 확정 기준", "확정된 ② 기준"),
    (_C + r"C-03 확정\(", "확정된 ② 기준("),
    (r"\(" + _C + r"C-03 이 재검토 대기로 걸어 둔 항목이다\)", "(② 5점 기준을 정한 결정이 재검토 대기로 걸어 둔 항목이다)"),
    (_C + r"C-03\(경로 판정\)", "경로 판정"),
    (_C + r"C-09\(매트릭스 입력\)가", "매트릭스 입력이"),
    (_C + r"C-09\(매트릭스 입력\)", "매트릭스 입력"),
    (r"\((F\d)·C-\d+\)", r"(\1)"),
    # `C-13` 은 이 자리들에서 결정이 아니라 **독립 검토 세션의 이름**이다.
    (_C + r"C-13\s+(이|에서)(?=\s)", r"독립 검토 세션\1"),
    (_C + r"C-13(?![/\w-])", "독립 검토 세션"),
    (_C + r"C-16 실행 결정으로", "확인된 미공시 처리 결정으로"),
    (_C + r"C-16 이 ", "확인된 미공시 처리 결정이 "),
    (_C + r"C-06 `?(?:제안된 손실률 구간 적용|proposed_v15_boundaries)`? 로", "제안된 손실률 구간을 적용해"),
    (_C + r"C-06 재척도 전", "손실률 구간 재척도 전"),
    (r"사용자가 " + _C + r"C-29 로 ", "사용자가 "),
    (r"\(" + _C + r"C-20 비상장 경로\)", "(비상장 경로)"),
    (_C + r"C-20 비상장", "비상장"),
    (r"\(" + _C + r"C-17 은 셋을 따로 기록하라는 권고이고, ", "(셋을 따로 기록하라는 권고가 있지만 "),
    (r"이라 " + _C + r"C-07 로 이번 실행 미적용", "이라 수주잔고 기준과 달라 이번 실행에는 쓰지 않았다"),
    # 2026-10-06 출력 리뷰: 번호만 떼면 `미결 사항 으로` 처럼 문장이 끊겼다.
    (r"미결 사항 " + _C + r"C-\d+\s*으로", "미결 사항으로"),
    (_C + r"C-\d+ — ", ""),
    (r"\s*\(" + _C + r"C-\d+\)", ""),
    (_C + r"C-\d+\s*[:：]\s*", ""),
]
_DECISION_RES = [(re.compile(a), b) for a, b in DECISION_PHRASES]
# 뒤에 `/` 가 붙으면 경로 앞머리(`C-13/validation/…`)라 번호가 아니다.
_LEFTOVER_C = re.compile(_C + r"C-\d+(?![/\w-])\s*")


# 2026-09-18 FIX-79: 관측 ID(`amazon.offbalance_B.obsreg25`)가 근거 문장에 그대로 찍혔다. 무엇인지는 문장이
# 이미 말하므로(`실측 $267.3B`) 본문에서는 뗀다. ID 는 감사 기록의 작업 이력으로 간다.
# 셋째 조각에 숫자가 있는 것만 잡는다 — `data.sec.gov` 같은 도메인과 구별된다. 가운데가 `F5` 인 것은
# 판단 기록 식별자(`openai.F5.impl48`)라 추적용으로 남긴다(FIX-77).
# 2026-10-19 pilot10 출력 리뷰 F-1: 꼬리가 날짜(2026-06-30)인 ID 를 2026 까지만 잡아 '-06-30' 이 본문에 남았다.
OBS_ID_RE = re.compile(r"(?<![\w./-])[a-z][a-z0-9-]*\.(?!F\d\.)[A-Za-z][A-Za-z_]*\.[a-z]*\d[a-z0-9-]*(?:\.[a-z0-9]+)*(?![\w-])(?!\.\w)")


def strip_obs_ids(text: str) -> str:
    """관측 ID 를 떼고 남은 괄호·구분자를 정리한다."""
    if "." not in text or not OBS_ID_RE.search(text):
        return text
    out = re.sub(r"\s*—\s*" + OBS_ID_RE.pattern + r"\s+basis\.\w+", "", text)
    out = OBS_ID_RE.sub("\x00", out)
    out = re.sub(r"\x00(\s*[·,]\s*\x00)*", "\x00", out)          # 연달아 붙은 ID 는 하나로
    out = re.sub(r"\s*,\s*\x00\s*—\s*", " — ", out)              # (기간, ID — 설명)
    out = re.sub(r"\(\x00\)", "", out)                             # (ID)
    out = re.sub(r"\(\x00\s*[,·—]\s*", "(", out)                   # (ID, 검증 완료 …) · (ID — …)
    out = re.sub(r"\s*[,·]\s*\x00(?=\))", "", out)                 # (…, ID)
    out = out.replace("\x00", "")
    out = re.sub(r"\(\s*\)", "", out)
    return re.sub(r"[ \t]{2,}", " ", out)


def strip_decision_codes(text: str) -> str:
    """본문 문장에서 결정 번호를 걷는다. 뜻을 말로 옮긴 뒤 남은 번호만 뗀다."""
    if "C-" not in text:
        return text
    for rx, rep in _DECISION_RES:
        text = rx.sub(rep, text)
    return _LEFTOVER_C.sub("", text)


# 2026-09-18 FIX-80 S3: 긴장 번호(`TEN-RC-02`)·리뷰 기록(`2차 리뷰 C RC-04`·`체크리스트 Q03`·`AGENTS.md`)·
# 행 번호(`채점규칙 22행`)·판단 ID(`anthropic.F2`)가 본문에 남았다. 읽는 사람에게 필요한 것은 **무엇을 언제
# 다시 보는지**와 **어느 문서에 있는지**다. 번호는 감사 기록으로 보내고 본문에서는 말로 옮기거나 뗀다.
# 회사 이름은 렌더러가 실행 자료에서 채운다(`set_company_names`).
COMPANY_NAMES: dict[str, str] = {}
FACTOR_MARKS_BY_ID = {f"F{i}": "①②③④⑤⑥⑦⑧⑨"[i - 1] for i in range(1, 10)}
JUDGMENT_ID_RE = re.compile(r"(?<![\w./-])([a-z][a-z0-9-]*)\.(F[1-9])(?:\.[a-z0-9]+)?(?![\w.])")
INTERNAL_REF_PHRASES = [
    # 번호만 굵게 쓴 자리(`재검토는 **TEN-RA5-01**(2026-11 · …`). 번호를 떼면 빈 강조가 남아 짝이 깨진다.
    (r"재검토는 \*\*TEN-[A-Z0-9-]+\*\*\s*\((\d{4}-\d{2}) · ", r"\1 에 다시 본다("),
    (r"\*\*TEN-[A-Z0-9-]+\*\*\s*", ""),
    (r"재검토는 TEN-[A-Z0-9-]+ \((\d{4}-\d{2})\)", r"\1 에 다시 본다"),
    (r"재검토는 TEN-[A-Z0-9-]+ \((\d{4}-\d{2}) · ", r"\1 에 다시 본다("),
    (r"TEN-[A-Z0-9-]+ 로 (\d{4}-\d{2}) 재검토한다", r"\1 에 다시 본다"),
    (r"\(체크리스트 Q\d+ · \d+차 리뷰 [A-Z] RC-\d+\)", ""),
    (r"\(\d+차 리뷰 [A-Z] RC-\d+ · AGENTS\.md 리뷰 범위 — ", "("),
    # 리뷰 기록 꼬리는 그 모양대로만 잡는다 — 다음 마침표까지 넘기면 강조의 여는 기호를 먹는다.
    (r"\s*obsreg \d+차 리뷰 [A-Z](?: 분담)?\([^)]*\)(?:\s+(?:medium|low|high))?(?:\s*·\s*\d+차 재판정 Q\d+)?\.?", ""),
    (r"\[\s*정정\s*·?\s*\]\s*", ""),
    (r"\s*·?\s*\d+차 재판정 Q\d+\.?", ""),
    (r"\d+차 리뷰 [A-Z] RC-\d+\s*[·,]?\s*", ""),
    (r"체크리스트 Q\d+\s*[·,]?\s*", ""),
    (r"AGENTS\.md 리뷰 범위\s*—?\s*", ""),
    (r"TEN-[A-Z0-9-]+\s*", ""),
    # 행 번호 — 문서 이름은 남기고 몇째 줄인지만 뗀다.
    (r"(?<=[^\s(\d·~,])\s*\d+(?:[·~,]\d+)*행", ""),
    (r"\(\s*\d+(?:[·~,]\d+)*행\s*\)", ""),
    (r"(?<=· )\d+(?:[·~,]\d+)*행\s*", ""),
    (r"\(IMPL-\d+ 승계\)", ""),
    (r"근거는 승계", "근거는 앞서 매긴 것"),
    (r"승계 근거란", "앞서 매긴 근거란"),
    (r"은 승계 그대로다", "은 앞서 매긴 그대로다"),
    (r"을 승계했고", "을 그대로 이어받았고"),
    # 2026-09-18 FIX-81: 정정 꼬리는 태그만 떼고 **정정된 현재 내용**을 남긴다. 원문은 감사 기록의 `정정 이력` 에 있다.
    (r"\[정정 \d{4}-\d{2}-\d{2} FIX-\d+\]\s*", ""),
    (r"\[FIX-\d+(?: \d단계)? (?=[^\]]{6,}\])", "["),
    # 커밋 해시(글자가 하나는 섞인 7자리)와 보존 경로. 근거가 어디 보존됐는지는 감사 기록의 이력으로 간다.
    (r"`((?=[0-9a-f]*[a-f])[0-9a-f]{7}:[\w./-]+)`", r"\1"),   # 코드 표기로 감싼 보존 경로는 먼저 벗긴다
    (r"보존 원문 독립 검토 세션 (?=[0-9a-f]*[a-f])[0-9a-f]{7}:[\w./-]+ 에서", "보존 원문에서"),
    (r"\(\s*(?=[0-9a-f]*[a-f])[0-9a-f]{7}:[\w./-]+\s*\)", ""),
    (r"(?<=\()\s*(?=[0-9a-f]*[a-f])[0-9a-f]{7}:[\w./-]+\s*,\s*", ""),
    (r"\s*,\s*(?=[0-9a-f]*[a-f])[0-9a-f]{7}(?=\))", ""),
    (r"\(\s*(?=[0-9a-f]*[a-f])[0-9a-f]{7}\s*\)", ""),
    # 앞서 매긴 것을 이어받았다는 말은 FIX-77·78 의 표기와 맞춘다.
    (r"는 승계 그대로", "는 앞서 매긴 그대로"),
]
_INTERNAL_RES = [(re.compile(a), b) for a, b in INTERNAL_REF_PHRASES]
# 감사 기록 이력에 모을 조각 — 본문에서 떼거나 말로 옮긴 것들이다.
INTERNAL_REF_RE = re.compile(
    r"TEN-[A-Z0-9-]+|\d+차 리뷰 [A-Z](?: RC-\d+)?|체크리스트 Q\d+|AGENTS\.md 리뷰 범위"
    r"|(?:채점규칙|채점표(?:_v1\.5\.md)?|별표 [A-Z]|HANDOVER)\s*\d+(?:[·~,]\d+)*행"
    r"|(?<![\w./-])[a-z][a-z0-9-]*\.F[1-9](?:\.[a-z0-9]+)?(?![\w.])"
    r"|\b(?=[0-9a-f]*[a-f])[0-9a-f]{7}(?::[\w./-]+)?\b")


def set_company_names(companies: dict[str, dict[str, Any]]) -> None:
    COMPANY_NAMES.clear()
    COMPANY_NAMES.update({cid: str(c.get("display_name") or cid).split(" / ")[0] for cid, c in companies.items()})


def judgment_label(jid_match: re.Match[str]) -> str:
    """`anthropic.F2` → `Anthropic ②`. 회사 이름표가 비어 있으면 그대로 둔다."""
    cid, fid = jid_match.group(1), jid_match.group(2)
    if cid not in COMPANY_NAMES:
        return jid_match.group(0)
    return f"{COMPANY_NAMES[cid]} {FACTOR_MARKS_BY_ID[fid]}"


def strip_internal_refs(text: str) -> str:
    """긴장·리뷰·행 번호·판단 ID 를 본문 문장에서 걷거나 말로 옮긴다."""
    if not any(k in text for k in ("TEN-", "리뷰", "체크리스트", "행", "AGENTS", ".F", "승계", "HANDOVER", "FIX-", "(", ":")):
        return text
    text = source_names(text)
    for rx, rp in _INTERNAL_RES:
        text = rx.sub(rp, text)
    text = JUDGMENT_ID_RE.sub(judgment_label, text)
    text = re.sub(r"\(\s*—\s*", "(", text)            # 괄호 첫머리의 리뷰 기록을 떼면 줄표만 남는다
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\(\s*([^()]*?)\s+\)", r"(\1)", text)
    return re.sub(r"[ \t]{2,}", " ", text)


def inline_html(text: str) -> str:
    """이스케이프한 뒤 백틱·`~~`·`**` 만 태그로 바꾼다. 나머지 마크다운 기호는 글자 그대로 둔다."""
    text = strip_internal_refs(strip_obs_ids(strip_decision_codes(str(text))))
    out = html_lib.escape(rename_codes(str(text)), quote=True)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"~~(.+?)~~", r"<del>\1</del>", out)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)


# ------------------------------------------------------------------ 대체된 수치

LEGACY_ID_RE = re.compile(r"[a-z-]+\.[A-Za-z_]+\.v15\b")


def _legacy_texts(legacy: dict[str, Any]) -> list[str]:
    """legacy 값이 원문 서술에 적혔을 법한 표기들. 비율은 소수 첫째 자리 %, 달러는 $NB·$N.NB·$NT 형태."""
    v = float(legacy["value"])
    if legacy.get("unit") == "ratio":
        return [f"{v * 100:.1f}%"]
    if legacy.get("unit") == "USD" and abs(v) >= 1e9:
        b = abs(v) / 1e9
        sign = "-" if v < 0 else ""
        forms = {f"{sign}${b:.1f}B", f"{sign}${b:.2f}B"}
        if float(b).is_integer():
            forms.add(f"{sign}${b:.0f}B")
        if abs(v) >= 1e12:
            forms.add(f"{sign}${abs(v) / 1e12:.2f}T")
        return sorted(forms, key=len, reverse=True)
    return []


def replacements(ctx: Any) -> list[dict[str, Any]]:
    """이번 실행의 verified 관측이 대체한 legacy 관측(basis.replaces 또는 note 에 id 로 적힘, 같은 지표)을 모은다.

    2026-09-15 FIX-53 3단계: 트리거에만 붙이던 대체 표시를 기준선 서술·승계 근거에도 붙이려고 떼어 냈다. note 만 보는
    관측(amazon.offbalance_B.obsreg25 ← .v15 $106B)이 있어 basis.replaces 만으로는 모자랐다.
    """
    by_id = {o["observation_id"]: o for o in ctx.observations}
    out = []
    for o in ctx.observations:
        if o["status"] != "verified" or o.get("value") is None:
            continue
        text = " ".join(str(x) for x in ((o.get("basis") or {}).get("replaces"), o.get("note")) if x)
        for lid in sorted(set(LEGACY_ID_RE.findall(text))):
            legacy = by_id.get(lid)
            if legacy is None or legacy["metric"] != o["metric"] or legacy.get("value") is None:
                continue
            olds = [t for t in _legacy_texts(legacy) if t]
            if olds:
                out.append({"company_id": o["company_id"], "old_texts": olds, "obs": o, "legacy_id": lid})
    return out


def _new_value_text(o: dict[str, Any]) -> str:
    if o.get("unit") == "ratio":
        return f"{o['value'] * 100:.3f}%"
    return fmt_usd(o["value"])


def annotate_replaced(text: str, company_id: str, reps: list[dict[str, Any]] | None) -> str:
    """서술 한 줄에 대체된 legacy 수치가 그대로 있으면 끝에 ⚠️ 와 실측값을 붙인다. 원문 문장은 고치지 않는다."""
    notes = []
    if text.startswith("📐"):
        return text                                     # 이번 실행이 붙인 설명 줄은 이미 대체 사실을 적는다
    for r in reps or []:
        if r["company_id"] != company_id:
            continue
        hit = next((t for t in r["old_texts"] if t in text), None)
        if hit:
            o = r["obs"]
            period = o.get("period") or {}
            when = f"{period['start']}~{period['end']}" if period else o["as_of"]
            new = _new_value_text(o)
            if new == hit and o.get("unit") == "USD":
                new = fmt_usd(o["value"], 3)            # 반올림 표기가 원문과 같으면 자릿수를 늘려 차이를 보인다
            notes.append(f"⚠️ 원문 {hit} 는 이번 실행 실측 {new}({o['observation_id']}, verified, {when})로 대체됐다")
    return text + ("".join(f" {n}." for n in notes))


def apply_text_corrections(ctx: Any, text: str, target: str) -> str:
    """rules.source_text_corrections 중 target 에 해당하는 것을 줄 끝에 붙인다. 이미 marker 가 있으면 건너뛴다."""
    for c in ctx.rules.payload.get("source_text_corrections") or []:
        if target in c["applies_to"] and c["match"] in text and c["marker"] not in text:
            text = f"{text} {c['correction']}"
    return text


def trigger_why(ctx: Any, trigger: dict[str, Any], reps: list[dict[str, Any]]) -> str:
    """트리거 `왜 중요한가` 칸. 원문 뒤에 대체된 수치 ⚠️(트리거에 이름이 나온 회사만)와 규칙 원문 정정을 붙인다."""
    why = trigger["why"]
    text = trigger["title"] + " " + why
    extra = ""
    for cid, company in ctx.companies.items():
        names = [company.get("display_name", "")] + list(company.get("aliases") or [])
        if any(n and len(n) > 2 and n in text for n in names):
            extra += annotate_replaced(why, cid, reps)[len(why):]
    return apply_text_corrections(ctx, why + extra, "triggers")


def trigger_notes(ctx: Any) -> list[str]:
    return ["트리거의 예상 점수는 저장값이 아니라 원문 문장이다(C-14). 사건 확인 후 현재 규칙으로 재계산한다.",
            f"`왜 중요한가` 의 날짜·금액·수치는 기준선 {ctx.run['baseline_id']} 원문(2026-09-02 기준)이다. 이번 실행이 실측으로 "
            "대체한 수치는 그 칸 끝에 ⚠️ 로 적었다. 사건 사실 자체의 뉴스 출처는 sources.json 에 등재돼 있지 않다."]


# ------------------------------------------------------------------ 근거 블록

# 2026-10-06 출력 리뷰: `원문 커버리지 계산은` 이 다른 문서를 가리켜 문장만으로 읽히지 않았다.
G4_INCOMPATIBLE_NOTE = "(공시된 커버리지는 ARR·연환산 약정 기반이라 수주잔고 기준과 달라 이번 실행에는 쓰지 않았다)"


def card_evidence_note(baseline_id: str, html: bool = False, three_way: bool = False, has_summaries: bool = True) -> str:
    # 2026-09-18 FIX-80 S2: HTML 카드는 관측에서 계산한 항목의 옛 참고 서술을 싣지 않는다(감사 기록으로 보냈다).
    # 초안은 리뷰어가 대조하는 문서라 그대로 싣는다 — 안내문도 둘을 갈라 말한다.
    # 2026-10-06 사용자 지시: 옛 판·대체 표시를 설명하는 안내를 없앴다. 근거는 현재 판단 문장뿐이다.
    # 2026-10-09 출력·가독성 리뷰: 기업 요약이 없는 실행에서 "한 줄 요약은 … 기업 요약이다" 가 실려 없는 것을 있다고 적었다.
    note = ("근거는 각 판단에 적힌 현재 근거 문장이다. 관측에서 계산한 항목은 산식과 사유가 점수 근거다."
            + (" 카드의 한 줄 요약은 이 실행에서 확정한 기업 요약이다." if has_summaries else ""))
    if three_way:
        # 2026-10-07 사용자 지시: 근거 세 칸의 뜻. 함정 항목은 점수가 음수라 '올릴 근거'가 함정이 얕다는 사실이다.
        note += (" 판단 근거는 세 칸이다. 판정은 점수와 그 이유, 올릴 근거는 그 사실만 보면 점수가 오르는 것, "
                 "내릴 근거는 점수가 내리는 것이다. 함정 항목에서 올릴 근거는 함정이 얕다는 사실이다.")
    return note


def has_three_way(ctx: Any) -> bool:
    """이 실행의 판단이 근거 세 칸을 쓰는가(2026-10-07)."""
    return any(all(k in j for k in ("evidence_up", "evidence_down")) for j in (getattr(ctx, "judgments", None) or []))


def g4_incompatible(observations: list[dict[str, Any]], cid: str) -> bool:
    return any(o["company_id"] == cid and o["metric"] in ("contracted_revenue", "offbalance_B") and o["status"] == "incompatible_basis"
               for o in observations)


# ------------------------------------------------------------------ 작업 메모 분리
# 2026-09-17 FIX-77: 기업 카드의 근거 문장에 **작업 메모**가 그대로 실렸다(사용자 지적).
# `[FIX-52 재척도 2026-09-15]` 처럼 언제 어느 과제로 표기가 바뀌었는지는 근거가 아니라 이력이다.
# 사용자가 고른 것은 `메모만 걷어내기` — 근거의 내용과 출처는 남기고 작업 표기만 내린다.
# 내린 것은 지우지 않고 감사 기록으로 보낸다.
# 2026-10-07 사실·출처 리뷰: 벤치마크 이름 `AA-LCR` 의 가운데 `A-LCR` 를 작업 번호로 잘라 `SciCode·A` 로 실었다.
# 작업 번호는 앞에 영문자·숫자·붙임표가 없을 때만 잡는다.
_WORK_TOKEN = (r"(?<![A-Za-z0-9-])(?:FIX-\d+|OBS-[A-Z0-9-]+|G\d-[A-Z0-9-]+|F\d-[A-Z0-9-]+|P\d-[A-Z0-9-]+"
               r"|A-[A-Z0-9-]+|AV-[A-Z0-9-]+|TRIG-\d+|HANDOVER)")
_WORK_BRACKET = re.compile(r"\[[^\]]*?(?:" + _WORK_TOKEN + r")[^\]]*\]")
# 대괄호 **안**에서 뗄 것 — 과제 번호, 단계 표시, 붙어 있는 날짜다. 그 밖의 내용은 근거이므로 남긴다.
# `[FIX-53 3단계 라벨 정정: 10-Q Note 1 문면은 …]` 에서 정정 내용까지 떼면 근거가 사라진다.
_WORK_INNER = re.compile(r"(?:" + _WORK_TOKEN + r")|\d단계|\d{4}-\d{2}-\d{2}|재척도 표시|재척도")
# 대괄호를 떼고 남은 것이 이만큼도 안 되면 그 대괄호는 통째로 이력이다.
_KEEP_MIN_CHARS = 6
# 원본이 쓰던 그림 표시. 뜻이 있는 것은 글자로 밝히고 나머지는 뺀다.
_MARK_LABELS = {"⚠️": "주의 — ", "⚠": "주의 — ", "📐": "", "🆕": "", "🔧": ""}
# `⚠️` 는 코드포인트 둘(U+26A0 U+FE0F)이라 문자 클래스로는 앞 글자만 잡힌다. 긴 것부터 대안으로 쓴다.
_MARKS_RE = re.compile("|".join(re.escape(k) for k in sorted(_MARK_LABELS, key=len, reverse=True)))
# 영어 표기도 본문에서는 이름으로 옮겨 그린다(FIX-73 과 같은 처리).
_SUPERSEDED_RE = re.compile(r"\bsuperseded\s*다")
_SUPERSEDED_ANY = re.compile(r"\bsuperseded\b")


# 2026-09-17 FIX-78 S2: 엔진이 찍은 경고가 코드 쓰는 사람의 말로 남아 있었다
# (`승계 점수를 사용` · `legacy 역산` · `policies.f6.net_cash`). 데이터(`results.json` 의
# `warnings`)는 고치지 않고 **표시할 때** 옮겨 그린다. 긴 구절이라 낱말 이름표와 따로 둔다.
WARNING_PHRASES = {
    # 2026-10-06 출력 리뷰: `앞서 매긴` 은 이전 판을 가리킨다. 누가 매긴 점수인지로 적는다.
    "승계 점수를 기준선 표시로 사용": "사람이 매긴 점수를 참고 표시로만 쓴다",
    "승계 점수를 사용": "사람이 매긴 점수를 그대로 쓴다",
    "legacy 역산으로 세운 정의": "기준선에서 거꾸로 세운 정의",
    "legacy_unverified": "사용자 원본 값·다시 확인 안 함",
    "제안값(proposed)": "제안값",
    "이번 실행 재검토 아님": "이번 실행에서 다시 매기지 않았다",
    "수동 판단을 무시함": "사람이 적어 둔 점수를 쓰지 않는다",
}
# 규칙 파일 안의 경로 표기. 어디를 보라는 뜻이라 **읽을 수 있는 이름**으로 바꾼다.
# 2026-09-17 FIX-78 S3: `HANDOVER 120행` 은 파일 이름과 행 번호라 읽는 사람에게 뜻이 서지 않는다.
# 문서 이름으로 옮기고 행 번호는 감사 기록으로 보낸다(`split_worknote` 가 그 일을 한다).
SOURCE_NAMES = {
    "HANDOVER": "인수인계 문서",
    "채점표": "사용자 원본 채점표",
    "채점규칙": "채점규칙 원문",
    "구현계획": "자동화 구현계획",
}
RULE_PATHS = {
    "policies.f6.p4 nonop_share": "⑥ 입력 신뢰도 규칙의 영업외 비중 항목",
    "policies.f6.net_cash": "⑥ 순현금 정의 규칙",
    "policies.f6.p4": "⑥ 입력 신뢰도 규칙",
    "policies.f6": "⑥ 가격 규칙",
    "policies.f9": "⑨ 적자 깊이 규칙",
}
_WARN_RE = re.compile("|".join(
    re.escape(k) for k in sorted(list(WARNING_PHRASES) + list(RULE_PATHS), key=len, reverse=True)))


# 2026-10-06 규칙 문서 재편: 별표 A~J 체계를 없애고 `docs/scorecard/rules.md` 의 절로 나눴다. 저장된 문구
# (판단·결과·출처·개념 설명)의 `별표 X` 는 승인 해시 때문에 고치지 않고, 화면에 낼 때 새 규칙의 이름으로 옮긴다.
STAR_NAMES = {
    "A": "① 채널 규칙", "B": "③ 두 동작 규칙", "C": "⑤ 적대 성격 규칙", "D": "계획 0점 원칙",
    "E": "비AI 사업 귀속 원칙", "F": "② 세 경로 규칙", "G": "⑤ 동맹·적대 등급 규칙",
    "H": "⑤ 조달·동맹 네 질문", "I": "⑦ 판정표", "J": "신용 지표 교차검증 원칙",
}
# 한글이 바로 붙어도 잡도록 `\b` 대신 영숫자가 이어지지 않는지만 본다(`별표 A의` 는 잡고 `별표 AB` 는 안 잡는다).
_STAR_RE = re.compile(r"별표\s*([A-J])(?![A-Za-z0-9])")


def rule_names(text: str) -> str:
    """`별표 X` 를 지금 규칙 문서의 이름으로 옮긴다."""
    return _STAR_RE.sub(lambda m: STAR_NAMES[m.group(1)], text) if "별표" in text else text


def source_names(text: str) -> str:
    """출처 표기를 읽을 수 있는 문서 이름으로 옮긴다. 행 번호는 `split_worknote` 가 이력으로 보낸다."""
    text = rule_names(text)
    out = re.sub(r"\b(HANDOVER|채점표|채점규칙|구현계획)\s*\d+행",
                 lambda m: SOURCE_NAMES[m.group(1)], text)
    return re.sub(r"\b(HANDOVER)\b", lambda m: SOURCE_NAMES[m.group(1)], out)


def readable_warning(text: str) -> str:
    """경고문을 읽는 사람의 말로 옮긴다. 뜻은 바꾸지 않고 표현만 바꾼다."""
    both = {**WARNING_PHRASES, **RULE_PATHS}
    return _WARN_RE.sub(lambda m: both[m.group(0)], text)


# ------------------------------------------------------------------ 카드의 사유·참고 문구
# 2026-09-18 FIX-79 S1: 카드가 계산 기록의 라벨을 그대로 찍었다(`입력 신뢰도 보정 한 칸 — 조건 영업외 비중`).
# **무엇이 기준을 넘었는지(값과 기준)와 그래서 왜 문제인지**가 둘 다 빠졌다(사용자 지적).
# 문장은 `results.json` 의 `calc` 에서 값을 읽어 만든다. 경고 원문은 데이터라 고치지 않는다.
NOTE_KINDS = {"cut": "감점 사유", "cap": "점수 상한", "note": "참고"}
# 관측 ID 대신 화면에 쓰는 이름. 관측 ID 는 감사 기록으로 간다.
OBS_METRIC_NAMES = {
    "post_money_valuation": "투자 후 기업가치", "arr": "연간 반복 매출(ARR)",
    "arr_prior": "1년 전 연간 반복 매출", "cumulative_raised": "누적 조달액",
    "ps_ratio": "매출 대비 기업가치 배수", "offbalance_B": "장부 밖 지출 약정(B종)",
    "market_cap": "시가총액", "net_cash": "순현금", "lease_liabilities": "리스부채",
}
# 입력 신뢰도 조건마다 **읽는 사람이 알아들을 이유**.
_P4_REASONS = {
    "period_basis_not_ttm": {
        "annual": "최근 1년(TTM) 값이 없어 회계연도 값을 썼다 — 기간이 어긋나 다른 회사와 견주기가 덜 정확하다",
        "quarterly_yoy": "최근 1년치가 없어 한 분기를 전년 같은 분기와 견준 값을 썼다 — 기간이 짧아 비교가 덜 정확하다",
    },
    "short_history": "상장한 지 얼마 안 돼 비교할 전년 1년치 실적이 없다",
}
_OBS_ID_RE = re.compile(r"^([a-z0-9-]+)\.([A-Za-z_]+)\.([a-z0-9]+)\s*:")


def _obs_name(metric: str) -> str:
    return OBS_METRIC_NAMES.get(metric, TERM_NAMES.get(metric, metric))


def _pct(x: float) -> str:
    return f"{x:.0%}"


def _p4_note(ctx: Any, fr: dict[str, Any]) -> dict[str, Any] | None:
    """⑥ 입력 신뢰도로 한 칸 깎은 사유. 값과 기준을 `calc.p4` 와 규칙에서 읽는다."""
    calc = fr.get("calc") or {}
    p4 = calc.get("p4") or {}
    hit = p4.get("conditions_hit") or []
    steps = int(p4.get("demotion_steps") or 0)
    if not hit or not steps:
        return None
    conds = {c["id"]: c for c in ctx.rules.payload["policies"]["f6"]["p4"]["conditions"]}
    reasons = []
    for cid in hit:
        if cid == "nonop_share" and p4.get("nonop_share") is not None:
            thr = float(conds["nonop_share"]["threshold"])
            reasons.append(f"최근 1년 세전이익의 **{_pct(p4['nonop_share'])}** 가 본업 밖에서 나왔다(기준 {_pct(thr)}) — "
                           "이익 가운데 본업이 아닌 몫이 커서 PER 이 실제보다 싸 보일 수 있다")
        elif cid == "period_basis_not_ttm":
            reasons.append(_P4_REASONS[cid].get(p4.get("period_basis"), "최근 1년(TTM)이 아닌 기간의 값을 썼다"))
        elif cid in _P4_REASONS:
            reasons.append(str(_P4_REASONS[cid]))
        elif cid == "stale_asof":
            st = p4.get("stale_asof") or {}
            reasons.append(f"자료 기준일이 {st.get('months_elapsed')}개월 지나 오래됐다(기준 {st.get('limit_months')}개월)")
        else:
            reasons.append(TERM_NAMES.get(cid, cid))
    # FIX-55 가 지킨 사실(조건 하나가 강등을 혼자 정했다)은 이제 이 문장이 말한다.
    if len(hit) == 1 and p4.get("demotion_sole_cause"):
        reasons[-1] += " — 걸린 조건은 이 하나다"
    if (p4.get("nonop_share_boundary") or {}).get("flag"):
        reasons.append("영업외 비중이 기준에 아주 가깝다(경계)")
    sub, score = calc.get("subtotal_before_p4"), fr.get("score")
    tail = (f" 그래서 소계 {sub} 에서 {_count(steps)} 칸 낮춰 점수는 **{score}**." if sub is not None else "")
    if len(hit) > 1:
        tail += " 조건이 여럿 걸려도 한 칸까지만 깎는다."
    return {"kind": "cut", "text": f"입력 신뢰도 −{steps} — " + " · ".join(reasons) + "." + tail}


# 2026-12-23 규칙 v3.2: 계산기가 남기는 두 경고. '비'·'곡선 값' 은 카드만 읽는 사람이 알 수 없어 뜻으로 옮긴다.
_ADOPTION_UNKNOWN_RE = re.compile(r"^(.+): 채택 지표의 1년 배수 미확인 — ([\d.]+)~([\d.]+) 가운데 ([\d.]+)$")
_FAST_GROWTH_RE = re.compile(r"^(.+): 1년 전 대비 ([\d.]+)배로 자라 가속도는 최저 ([\d.]+)\(비 ([\d.]+) 의 곡선 값 ([\d.]+)\)$")


def _v32_note(w: str) -> str | None:
    m = _ADOPTION_UNKNOWN_RE.match(w)
    if m:
        layer, lo, hi, used = m.groups()
        return (f"{layer}: 채택 지표는 있으나 1년 사이 몇 배가 됐는지 확인하지 못했다. 패러다임 적응을 {lo}~{hi} 사이에서 "
                f"낮은 쪽에 가까운 {used} 로 계산했다.")
    m = _FAST_GROWTH_RE.match(w)
    if m:
        layer, multiple, floor, ratio, curve = m.groups()
        return (f"{layer}: 이번 분기의 지표가 1년 전 같은 분기의 {_score_text(round(float(multiple), 1))}배라 가속도를 {floor} 아래로 내리지 않았다. "
                f"1년 성장 배수는 지난 기간의 {float(ratio):.2f}배로, 이 하한이 없으면 가속도는 {_score_text(curve)} 이다.")
    return None


def factor_notes(ctx: Any, fid: str, fr: dict[str, Any]) -> list[dict[str, Any]]:
    """카드 한 칸의 사유·참고 문구. `{kind, text, ids}` 이고 `ids` 는 감사 기록으로 보낼 관측 ID 다.

    엔진 경고는 계산 기록의 라벨이다. 알려진 종류는 `calc` 의 값으로 다시 쓰고, 방법 절이 이미 모두에게
    한 번 말하는 공통 문구는 카드에서 뺀다. 모르는 종류는 읽을 수 있게 옮겨 참고로 남긴다 — 버리지 않는다.
    """
    calc = fr.get("calc") or {}
    out: list[dict[str, Any]] = []
    unverified: list[str] = []
    unverified_ids: list[str] = []
    blocked: list[str] = []
    used_p4 = False
    for raw in fr.get("warnings") or []:
        w = str(raw)
        if w.startswith("승계된 판단 — 원검토일"):
            continue                                   # 상태 칸과 근거 머리줄이 이미 말한다
        if w.startswith("C-03 확정") or w.startswith("net_cash 작업 정의"):
            continue                                   # 전체 기업·상장사 공통이라 방법 절에 한 번 적는다
        if w.startswith("P4 보정"):
            note = _p4_note(ctx, fr)
            if note and not used_p4:
                out.append(note)
                used_p4 = True
            continue
        if w.startswith("미검증 입력"):
            m = re.search(r"(market_cap|net_cash)\s*이 legacy_unverified 인데 ([P\d, ]+?) 가", w)
            if m:
                params = [F6_PARAM_LABELS.get(x.strip(), x.strip()) for x in m.group(2).split(",")]
                unverified.append(f"{_obs_name(m.group(1))}({'·'.join(params)} 계산에 들어감)")
            b = re.search(r"실측이 막힌 이유: (\w+)", w)
            if b:
                blocked.append(_obs_name(b.group(1)))
            continue
        mo = _OBS_ID_RE.match(w)
        if mo and "legacy_unverified" in w:
            unverified.append(_obs_name(mo.group(2)))
            unverified_ids.append(f"{mo.group(1)}.{mo.group(2)}.{mo.group(3)}")
            continue
        if w.startswith("nonop_share 재계산"):
            p4 = calc.get("p4") or {}
            if p4.get("nonop_share") is not None and p4.get("nonop_share_stored") is not None:
                out.append({"kind": "note", "text":
                            f"영업외 비중을 공시 숫자로 다시 계산하면 {_pct(p4['nonop_share'])} 다. 사용자 원본 표에는 "
                            f"{_pct(p4['nonop_share_stored'])} 로 적혀 있었고, 점수에는 다시 계산한 값을 썼다."})
                continue
        if w.startswith("nonop_share 산출 안 함"):
            pretax = ((calc.get("p4") or {}).get("nonop_share_inputs") or {}).get("pretax_income_ttm")
            shown = f"({fmt_usd(pretax)})" if pretax is not None else ""
            out.append({"kind": "note", "text":
                        f"세전이익이 적자{shown}라 영업외 비중을 계산할 수 없다 — 이익이 없으면 그중 본업 밖 몫을 "
                        "나눌 수 없어서다. 그래서 이 조건은 보지 않았다."})
            continue
        if "G3 런웨이" in w and "±" in w:
            g3 = next((q for q in calc.get("path") or [] if q.get("runway_years") is not None), None)
            bd = (g3 or {}).get("boundary") or {}
            if g3 and bd.get("nearest_boundary"):
                y, b, d = g3["runway_years"], bd["nearest_boundary"], bd["distance_ratio"]
                side = ("넘었으므로 이 관문에서 더 깎지 않았다" if d >= 0 else "조금 못 미쳐 이 관문 기준으로는 한 칸이 깎인다")
                out.append({"kind": "note", "text":
                            f"런웨이 {y:.2f}년 — 기준 {b:g}년과 {abs(d):.1%} 차이라 경계에 아주 가깝다. 기준을 {side}."})
                continue
        # 2026-10-08: 부품 채널 상한은 규칙 F1 에 `component_only_cap` 이 있을 때만 말한다(규칙 v2.0 에는 없다).
        if w.startswith("F1 부품 상한") and ctx.rules.factor("F1").get("component_only_cap") is not None:
            cap = ctx.rules.factor("F1").get("component_only_cap")
            out.append({"kind": "cap", "text": f"소비자·업무 채널이 없는 부품 공급형이라 이 항목은 최고 {cap}점까지다."})
            continue
        if w.startswith("C-04"):
            out.append({"kind": "note", "text": "런웨이를 잴 때 완충에는 현금과 조건이 확인된 확정 미인출 여신만 넣었다 — "
                                               "신용등급이 좋아 더 빌릴 수 있다는 추정은 넣지 않는다."})
            continue
        if w.startswith("C-06"):
            # 2026-10-14 규칙 v3.0: 손실률은 곡선이라 구간표 문장이 맞지 않는다. 곡선은 방법 절에 있다.
            if is_layered(ctx.rules):
                continue
            bands = ctx.rules.payload["policies"]["f9"].get("g1_bands_proposed") or []
            txt = " · ".join(f"손실률 {abs(b['min_margin']):.0%} 까지 {b['score']}" for b in bands if b.get("min_margin") is not None)
            out.append({"kind": "note", "text": "본업 손실률 구간은 제안된 새 구간을 이번 실행에서 적용했다"
                                               + (f"({txt}, 그보다 깊으면 {min(b['score'] for b in bands)})" if txt else "") + "."})
            continue
        if w.startswith("C-20"):
            out.append({"kind": "note", "text": "영업손익을 공시하지 않는 비상장사라 본업 관문을 판정하지 않고 비상장사용 경로로 "
                                               "보냈다 — 본업 관문을 **통과했다는 뜻이 아니다**."})
            continue
        if w.startswith("C-29"):
            when = re.search(r"사용자 결정 (\d{4}-\d{2}-\d{2})", w)
            out.append({"kind": "note", "text": "흑자 전환 시점을 뒤로 미뤘다는 기록이 있지만, 영업손익이 공시되지 않은 비상장사라 "
                                               "비상장사용 경로가 먼저다" + (f"(사용자 결정 {when.group(1)})" if when else "")
                                               + ". 전망이나 목표만으로 손실을 단정하지 않는다."})
            continue
        if w.startswith("C-09"):
            out.append({"kind": "note", "text": f"조합표의 두 축 판정이 남아 있지 않아 사람이 매긴 점수({fr.get('score')})를 "
                                               "그대로 쓴다. 조합표를 다시 태우지 못한다."})
            continue
        if _v32_note(w):
            out.append({"kind": "note", "text": _v32_note(w)})
            continue
        if "수동 판단을 무시함" in w:
            out.append({"kind": "note", "text": "판단 기록에 사람이 적어 둔 ⑥ 점수가 있지만, 이번 규칙은 그 점수를 쓰지 않고 "
                                               "관측에서 다시 계산했다."})
            continue
        # 모르는 종류 — 버리지 않고 읽을 수 있게 옮겨 참고로 둔다.
        body, _n = split_worknote(readable_warning(w))
        if body:
            out.append({"kind": "note", "text": rename_codes(body)})
    if unverified:
        seen = list(dict.fromkeys(unverified))
        text = ("**사용자 원본 값이고 이번에 다시 확인하지 않았다** — " + " · ".join(seen) + ". "
                + (f"{'·'.join(dict.fromkeys(blocked))}를 아직 새로 재지 못해 다시 계산할 수 없었다. " if blocked else "")
                + "자료를 새로 재지 못한 것이지 회사의 성질이 아니라서 점수는 깎지 않았다.")
        out.append({"kind": "note", "text": fix_josa_in(text), "ids": unverified_ids})
    # 점수를 움직인 사유가 먼저 오고 참고는 뒤에 온다 — 둘이 같은 딱지로 섞여 있었다.
    order = {"cut": 0, "cap": 1, "note": 2}
    return sorted(out, key=lambda n: order[n["kind"]])


def fix_josa_in(text: str) -> str:
    """`리스부채를`·`시가총액를` 처럼 이름 뒤에 붙인 조사를 받침에 맞춘다."""
    return re.sub(r"([가-힣A-Za-z)]+)(를|을)(?= )", lambda m: fix_josa(m.group(1), "", m.group(2)), text)


def split_worknote(text: str) -> tuple[str, str]:
    """근거 문장을 `(본문, 이력)` 으로 가른다. 이력이 없으면 둘째 값이 빈 문자열이다.

    본문에서 내리는 것은 **작업 표기**뿐이다 — 과제 번호, 지시서 번호, 단계 표시가 그것이다.
    `채점규칙 22행` 같은 출처와 검토 결과 문장은 근거의 일부라 남긴다.
    """
    notes: list[str] = []

    def one_bracket(m: re.Match[str]) -> str:
        """대괄호 안에서 작업 표기만 뗀다. 내용이 남으면 그 내용은 근거이므로 되돌린다."""
        inner = _WORK_INNER.sub(" ", m.group(0)[1:-1])
        inner = re.sub(r"[ \t]{2,}", " ", inner).strip(" ·,—:·")
        notes.append(m.group(0))
        return f"[{inner}]" if len(inner) >= _KEEP_MIN_CHARS else " "

    body = _WORK_BRACKET.sub(one_bracket, text)
    # 대괄호 밖에 남은 작업 표기(`OBS-REG-25 지시서 · G1-TTM-26`)도 이력으로 보낸다.
    loose = re.compile(r"[(（·,]?\s*(?:" + _WORK_TOKEN + r")(?:[^\s,)）·]*)(?:\s*지시서)?")
    extra = [m.group(0).strip(" (（·,") for m in loose.finditer(body)]
    if extra:
        notes += extra
        body = loose.sub("", body)
    body = _MARKS_RE.sub(lambda m: _MARK_LABELS[m.group(0)], body)
    body = re.sub(r"주의 —\s*—\s*", "주의 — ", body)
    body = _SUPERSEDED_RE.sub("대체된 것이다", body)   # `superseded 다` → `대체된 것이다`
    body = _SUPERSEDED_ANY.sub("대체됨", body)
    body = re.sub(r"\(\s*[·,]?\s*\)", "", body)
    body = re.sub(r"\s*—\s*(?=[)）])", "", body)
    # 대괄호를 떼면서 **여는** 강조 기호 뒤가 비었다(`** A+2 …**`). 그 자리만 붙인다 —
    # 쌍으로 잡으면 `**A** · **B**` 의 가운데 ` · ` 까지 강조 안쪽으로 보고 먹는다.
    body = re.sub(r"(?<![*\S])\*\*\s+(?=\S)", "**", body)
    body = re.sub(r"[ \t]{2,}", " ", body).strip(" ·,—")
    if body.count("**") % 2:
        body = body[::-1].replace("**", "", 1)[::-1]
    return body, " ".join(notes)


def reviewer_label(judgment: dict[str, Any], with_owner: bool = True, run_created: str | None = None) -> str:
    """판단을 **누가 언제** 매겼는지. 검토자 칸의 작업 표기는 떼고 이름과 날짜만 남긴다.

    2026-09-17 FIX-77: `승계된 판단 — 원검토일 …, 이번 실행 재검토 아님` 은 읽는 사람에게
    기계 상태처럼 들렸다. **승계는 사용자가 앞서 매긴 판단**이고, 이번 실행에서 다시 매긴 것은
    따로 보여야 한다 — 뭉뚱그리면 거짓이 된다.
    """
    # 검토자 칸은 이름만 쓴다. 괄호 안 부연(`(리뷰 C codex 발견 · 사용자 결정)`)과 커밋 해시는 이력이다.
    who = re.split(r"\s*[(（—]", str(judgment.get("reviewer") or ""), maxsplit=1)[0].strip(" ·—")
    if who.startswith("worker"):
        who = "작업자"
    when = judgment.get("reviewed_at") or ""
    if judgment.get("status") == "carried":
        # 2026-09-17 FIX-78 S1: 상태 칸이 `사용자의 판단` 을 말하는 자리에서는 같은 말을 되풀이하지
        # 않는다. 근거 머리줄은 **언제 매겼는지**만 더한다.
        return f"사용자의 판단 · {when}" if with_owner else f"판단일 {when}"
    # 2026-10-06 사용자 지시: 리포트는 최종 결과만 싣는다. 어느 실행에서 매겼는지(`이전 실행에서`·`다시 매김`)는
    # 이력이라 화면 꼬리표에 쓰지 않고, 누가 언제 매겼는지만 남긴다. `run_created` 는 호출부 호환으로 받기만 한다.
    return f"판단 · {who or '검토자 미기재'} · {when}"


def _split_block(block: dict[str, Any]) -> dict[str, Any]:
    """근거 줄에서 작업 메모를 떼어 `notes` 로 옮긴다. 본문만 남은 줄이 `lines` 다.

    2026-09-17 FIX-77: 메모만 걷어내고 근거는 남긴다(사용자 선택). 뗀 것은 버리지 않고
    감사 기록으로 보내 기업·항목별로 찾을 수 있게 한다.
    """
    notes: list[str] = []

    def strip(rows: list[tuple[int, str]]) -> list[tuple[int, str]]:
        kept = []
        for depth, text in rows:
            body, note = split_worknote(str(text))
            if note:
                notes.append(note)
            if body:
                kept.append((depth, body))
        return kept

    block["lines"] = strip(block["lines"])
    # 2026-10-07: 세 칸 판단은 올릴·내릴 근거에서도 작업 메모를 뗀다.
    for key in ("up", "down"):
        if key in block:
            block[key] = strip(block[key])
    block["notes"] = notes
    return block


def evidence_block(fr: dict[str, Any], judgments_by_id: dict[str, dict[str, Any]], base_evidence: list[str],
                   baseline_id: str, company_id: str, reps: list[dict[str, Any]] | None,
                   run_created: str | None = None) -> dict[str, Any] | None:
    """factor 하나의 근거 블록 `{kind, header, lines: [(depth, text)]}`. 보일 것이 없으면 None.

    2026-09-15 FIX-54 1단계 S4: (회사, factor) 쌍으로 판단을 찾아 자동 산출 F6(anthropic·openai, judgment_id 없음)에
    옛 승계 판단 문구가 찍혔다. **factor 결과의 judgment_id 로만** 찾는다. 판단이 연결되지 않은 factor 는 기준선 참고 라벨이다.

    - 승계 판단(carried): 근거란 자체가 기준선 문면이다. 이번 실행이 붙인 superseded 표시·추가 문장까지 보이도록 판단 파일의 evidence 를 찍는다.
    - 이번 실행 판단(new): 새 근거를 먼저 찍고, 대체된 옛 판단(superseded)이나 기준선 서술을 과거 기록으로 따로 찍는다.
    """
    # 2026-10-06 사용자 지시: 리포트에는 최종 결과만 싣는다. 대체된 옛 판단(취소선)·기준선 과거 기록·자동 산출 항목의
    # 기준선 참고 서술·'원문 X 는 실측 Y 로 대체' 주석을 붙이지 않고, 판단 파일의 현재 근거 문장만 싣는다.
    # 옛 문면은 판단 파일(revision_history·superseded)과 git 이력에 있다. 인자(base_evidence·baseline_id·reps)는
    # 호출부 호환을 위해 남긴다.
    judgment = judgments_by_id.get(fr.get("judgment_id") or "")
    if judgment is None:
        return None
    jid = judgment["judgment_id"]
    lines = [(1, str(e)) for e in (judgment.get("evidence") or [])]
    kind = "carried" if judgment["status"] == "carried" else "new"
    block = {"kind": kind, "header": f"근거 · {reviewer_label(judgment, with_owner=False, run_created=run_created)} · 판단 기록 `{jid}`",
             "lines": lines}
    # 2026-10-07 사용자 지시: 세 칸 판단이면 `lines` 는 판정 칸이고 올릴·내릴 근거를 따로 싣는다(빈 칸은 화면에서 '없음').
    # 옛 판단(방향 칸 없음)은 지금 모양 그대로라 승인된 옛 실행의 재빌드가 바뀌지 않는다.
    if all(k in judgment for k in ("evidence_up", "evidence_down")):
        block.update(three_way=True, up=[(1, str(e)) for e in judgment["evidence_up"]],
                     down=[(1, str(e)) for e in judgment["evidence_down"]])
    return _split_block(block)


EVIDENCE_DIRECTION_LABELS = (("up", "올릴 근거"), ("down", "내릴 근거"))


# ------------------------------------------------------------------ 산식 텍스트

def f9_gate_text(p: dict[str, Any]) -> str:
    label = (GATE_LABELS.get(p.get("result"), p.get("result") or "") or p.get("adjust")
             # 2026-10-19 pilot9 출력 리뷰(N7): 연속값 점수가 15자리 실수로 찍혔다. 소수 둘째 자리까지만 보인다.
             or (f"적용 → {round(p['score'], 2):g}" if p.get("applied") and p.get("score") is not None else ""))
    gate = p["gate"]
    name = F9_STAGE_LABELS.get(gate) or F9_GATE_LABELS.get(gate, gate)
    # 2026-09-17 FIX-71 N1: 경로의 `mode` 를 읽지 않아 진단으로 계산한 칸이 본경로처럼 보였다.
    if p.get("mode") == "diagnostic":
        name += " 진단"
    text = f"{name} {label}".rstrip()
    if p.get("fcf_margin") is not None:   # 2026-12-23 규칙 v3.2: 게이트 2 의 점수를 정하는 값
        text += f"(매출의 {p['fcf_margin']:.1%})"
    # 2026-09-15 FIX-53 2단계: G3 런웨이와 가장 가까운 임계까지의 거리를 보인다. 경계 표시(⚠️)는 F6 와 같은 허용폭 안일 때만.
    if p.get("runway_years") is not None:
        # 관문 이름이 이미 `런웨이` 라 그대로 붙이면 말이 겹친다.
        text += f" {p['runway_years']:.2f}년" if name.startswith("런웨이") else f" 런웨이 {p['runway_years']:.2f}년"
        boundary = p.get("boundary") or {}
        if boundary.get("nearest_boundary"):
            text += (f"(임계 {boundary['nearest_boundary']:g}년 대비 {boundary['distance_ratio']:+.1%}"
                     f"{' ⚠️ 경계' if boundary.get('flag') else ''})")
    if p.get("coverage") is not None:
        text += f" {p['coverage']:.2f}배" if "커버리지" in name else f" 커버리지 {p['coverage']:.2f}"
    return text


def f6_boundary_flag(calc: dict[str, Any]) -> bool:
    """경계 열. v1.7 parameters 는 세 파라미터 각자와 입력 신뢰도의 영업외 비중 임계를 본다. v1.5 bands 는 calc.boundary 하나다."""
    if calc.get("mode") == "parameters":
        flags = [((p or {}).get("boundary") or {}).get("flag") for p in (calc.get("parameters") or {}).values()]
        flags.append(((calc.get("p4") or {}).get("nonop_share_boundary") or {}).get("flag"))
        return any(bool(x) for x in flags)
    return bool((calc.get("boundary") or {}).get("flag"))


def _f6_parameters_text(calc: dict[str, Any]) -> str:
    parts = []
    labels = dict(F6_PARAM_LABELS, P2="밸류/매출") if calc.get("track") == "private" else F6_PARAM_LABELS
    for pid, p in (calc.get("parameters") or {}).items():
        value = p.get("value")
        # 2026-10-12 규칙 v2.1 첫 실행 출력 리뷰: 성장 조정 P1 을 'PER' 로 적고, 값 없이 −3 인 사유(이익 0 이하·성장 문턱 미만)를 숨겼다.
        growth_adjusted = pid == "P1" and "revenue_growth" in p
        label = "성장 조정 PER" if growth_adjusted else labels.get(pid, pid)
        if value is None:
            parts.append(f"{label} {p.get('band')} → {p.get('score')}" if growth_adjusted and p.get("score") is not None else f"{label} —")
            continue
        if growth_adjusted:
            parts.append(f"{label} {fmt_num(value, 2)}(PER {fmt_num(p.get('per_used'))} ÷ 성장 {p['revenue_growth'] * 100:.1f}) → {_score_text(p.get('score'))}"
                         + (" ⚠️ 경계" if (p.get("boundary") or {}).get("flag") else ""))
            continue
        shown = f"{value * 100:.1f}%" if pid == "P3" else (f"{fmt_num(value)}x" if pid == "P2" else fmt_num(value))
        parts.append(f"{labels.get(pid, pid)} {shown} → {_score_text(p.get('score'))}"
                     + (" ⚠️ 경계" if (p.get("boundary") or {}).get("flag") else ""))
    text = " + ".join(parts)
    if "subtotal_before_p4" in calc:
        # 2026-09-18 FIX-80 S1: 산식 줄 꼬리(`· 입력 신뢰도 -1(영업외 비중) — 영업외 비중 하나가 강등을 정한다`)가
        # 바로 아래 감점 사유와 같은 말을 사용자가 뜻을 모르겠다던 형태로 한 번 더 했다. 소계까지만 적고
        # 입력 신뢰도는 감점 사유 한 곳에서 값·기준·이유와 함께 말한다(`_p4_note`).
        text += f" = 소계 {_score_text(calc['subtotal_before_p4'])}"
    if "subtotal_before_correction" in calc:
        text += f" = 소계 {_score_text(calc['subtotal_before_correction'])} · 비상장 보정 +{(calc.get('correction') or {}).get('promotion_steps', 0)}"
    # 2026-09-18 FIX-79: `승계 입력 시가총액(PER·EV/매출)` 은 카드의 참고 문구가 무엇이 왜 그런지 말한다.
    return text


# 2026-10-08 규칙 v2.0: ① 네 질문, ② 세대 격차·독립 측정, ③ 가속도 지표 단계를 산식 줄에 싣는다. ③ 기준 사다리가
# 통과점을 싣는 것과 같은 자리다. 라벨은 규칙에서 읽고, 값은 판단 입력을 먼저 보고 없으면 결과 `calc` 에서 찾는다
# (`calc` 의 키 이름은 계산 코드가 정하므로 방어적으로 읽는다). 새 키가 없는 옛 실행에는 아무것도 덧붙지 않는다.
VERDICT_LABELS = {"pass": "통과", "partial": "부분", "fail": "실패", "unknown": "미확인"}
AI_MONETIZED_LABELS = {"yes": "예", "partial": "부분", "no": "아니오", "unknown": "미확인"}
MONETIZED_MEASURE_LABELS = {"customers": "고객", "seats": "좌석", "revenue": "매출"}
DURABILITY_LABELS = {"yes": "해당", "no": "없음", "unknown": "미확인"}
INDEPENDENT_LABELS = {"yes": "예", "no": "아니오", "unknown": "미확인"}


def judgment_values(fr: dict[str, Any], inputs: dict[str, Any] | None) -> dict[str, Any]:
    """결과 `calc`(경로·기준·입력 묶음 포함)와 판단 입력을 합친다. 판단 입력이 이긴다."""
    calc = fr.get("calc") or {}
    vals: dict[str, Any] = {}
    for part in (calc, calc.get("paths"), calc.get("criteria"), calc.get("inputs"), inputs):
        if isinstance(part, dict):
            vals.update(part)
    return vals


def ai_monetized(rules: Any, vals: dict[str, Any]) -> tuple[str, str] | None:
    """`(라벨, 값 라벨)`. 규칙에 AI 수익화 표시 필드가 없거나 값이 없으면 None."""
    spec = ((rules.factor("F1").get("display_only_inputs") or {}).get("ai_monetized_in_channel")) if rules is not None else None
    if not spec or vals.get("ai_monetized_in_channel") is None:
        return None
    v = vals["ai_monetized_in_channel"]
    return str(spec.get("label") or "AI 수익화"), AI_MONETIZED_LABELS.get(v, str(v))


LOCKIN_STEP_LABELS = (("pricing", "가격 실측"), ("substitutes", "대체 공급"), ("durability_discount", "지속성 할인"))


def _lockin_trace(calc: dict[str, Any]) -> str:
    """① 사다리 계산을 한 줄로. 엔진이 결과 `calc` 에 남긴 기본 점수·보정(`steps`)·합(`raw`)·점수를 그대로 옮긴다."""
    steps = calc.get("steps")
    if not isinstance(steps, dict) or calc.get("score") is None:
        return ""
    base = int(steps.get("base") or 0)
    head = f"실질 채널 없음 {base}" if calc.get("no_channel") else f"강도 {base}"
    moves = [(label, int(steps[key])) for key, label in LOCKIN_STEP_LABELS if steps.get(key)]
    score = int(calc["score"])
    raw = int(calc.get("raw", base + sum(d for _n, d in moves)))
    lo, hi = calc.get("range") or (None, None)
    # 2026-10-12 규칙 v2.1: AI 수익화가 '예' 가 아니면 5점 대신 상한을 댄다. 범위 자르기와 다른 사유라 따로 적는다.
    gate = calc.get("ai_monetization_gate") or {}
    clipped = max(lo, min(hi, raw)) if lo is not None and hi is not None else raw
    if not moves and raw == score:
        return f"사다리 {head}"            # 더하고 뺄 것이 없으면 기본 점수가 곧 점수다
    text = "사다리 " + ", ".join([head, *(f"{name} {d:+d}" for name, d in moves)])
    if gate.get("applied"):
        text += f" = {clipped}" + (f"({lo}~{hi} 로 자름)" if raw != clipped else "")
        return text + f", AI 수익화 '예' 아님 → 상한 {gate['cap']} = {score}"
    return text + f" = {score}" + (f"({lo}~{hi} 로 자름)" if raw != score else "")


LAYER_VALUE_LABELS = {"sold": "판매", "self": "자체 사용", "none": "없음", "preparing": "준비 중", "unknown": "미확인"}
F8_STATUS_LABELS = {"confirmed": "확인됨", "absent_disclosed": "부재 확인", "not_applicable": "해당 없음",
                    "not_disclosed": "비공개", "not_found": "탐색 미완"}


def survival_calc_text(rules: Any, calc: dict[str, Any]) -> str:
    """④ 산식 줄(규칙 v2.1): 수직계열화 축(보유표) + 다각화 축(AI 무관 매출 몫) = 점수."""
    spec = rules.factor("F4") if rules is not None else {}
    names = ((spec.get("layers") or {}).get("labels") or {})
    layers = calc.get("layers") or {}
    cell_ev = calc.get("layer_evidence") or {}
    held = [f"{names.get(k, k)} {LAYER_VALUE_LABELS.get(v, v)}" + (f" [{', '.join(cell_ev[k])}]" if cell_ev.get(k) else "")
            for k, v in layers.items() if v in ("sold", "self", "preparing")]
    share = calc.get("non_ai_revenue_share")
    share_text = f"{share * 100:.0f}%" if isinstance(share, (int, float)) else str(share)
    vertical = calc.get("vertical")
    head = f"수직 {vertical:g}" + (f"(합 {calc['vertical_raw']:g}에서 상한)" if calc.get("vertical_raw", 0) > vertical else "")
    return (f"{head}: {' · '.join(held) if held else '보유 층 없음'} + 다각화 {calc.get('diversification'):g}: AI 무관 매출 {share_text}"
            f" = {calc['score']:g}")


def layer_labels(rules: Any) -> dict[str, str]:
    """규칙 v2.1 ④ 보유표의 층 이름(칩·서버·네트워크·…)."""
    return dict(((rules.factor("F4").get("layers") or {}).get("labels") or {})) if rules is not None else {}


def survival_rows(results: dict[str, Any]) -> list[dict[str, Any]]:
    """규칙 v2.1 ④ 보유표가 있는 회사의 행. 순위 순(완료 먼저), 같은 순위는 이름 순이다."""
    rows = []
    ordered = sorted(results["companies"], key=lambda c: (c.get("rank") is None, c.get("rank") or 0, c["display_name"]))
    for c in ordered:
        f4 = c["factors"]["F4"]
        calc = f4.get("calc") or {}
        if f4.get("basis") != "survival" or not calc.get("layers"):
            continue
        rows.append({"company_id": c["company_id"], "display_name": c["display_name"], "layers": calc["layers"],
                     "primary_layer": calc.get("primary_layer"), "non_ai_revenue_share": calc.get("non_ai_revenue_share"),
                     "score": f4.get("score"), "total": c.get("total"), "rank": c.get("rank"), "complete": c.get("complete")})
    return rows


def comparison_groups(results: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """비교 그룹(④ 의 주 레이어)별 완료 회사. 그룹 안은 조정총점 순이다. 잣대는 모든 회사에 같고 비교만 그룹 안에서 한다."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in survival_rows(results):
        if row["complete"] and row["primary_layer"]:
            groups.setdefault(row["primary_layer"], []).append(row)
    for rows in groups.values():
        rows.sort(key=lambda r: (-(r["total"] or 0), r["display_name"]))
    return groups


REGIME_DIRECTION_LABELS = {"accelerating": "가속", "decelerating": "감속", "steady": "등속"}
REGIME_DEFINITION_LABELS = {"cash_plus_finance_lease": "현금 + 금융리스", "cash_only": "현금만"}
REGIME_TRIGGER_LABELS = {"met": "충족", "not_met": "미충족", "insufficient": "자료 부족"}
TOKEN_SEGMENT_LABELS = {"broad": "전체", "frontier": "프런티어 모델", "open": "오픈 모델"}
REGIME_CAPEX_HEAD = ["회사", "정의", "최근 분기", "분기 설비투자", "전년 대비", "직전 분기의 전년 대비", "변화", "방향", "2개 분기 연속 감속"]
REGIME_SUPPLIER_HEAD = ["회사", "보증", "고객 출자", "용량 되사기", "합계", "매출(최근 1년)", "비중", "직전 비중", "기준일"]
REGIME_TRIGGER_HEAD = ["조건", "지금", "충족하면 다시 볼 것"]


def _pct_signed(value: float | None, unit: str = "%") -> str:
    if value is None:
        return "—"
    shown = round(value * 100, 1)
    return f"{shown:+.1f}{unit}" if shown else f"0.0{unit}"     # 반올림해 0 이 되면 부호를 붙이지 않는다(-0.0 방지)


def _regime_capex_row(name: str, definition: str, ind: dict[str, Any], end: str | None) -> list[str]:
    if ind["status"] != "ok":
        gap = " · 전년 같은 분기 값 없음" if ind.get("gap") else ""
        return [name, definition, f"자료 부족(분기 {ind['quarters']}개, {ind['need']}개 필요{gap})", *["—"] * 6]
    from .regime import key_label

    two = ind["two_quarter_deceleration"]
    when = key_label(ind["latest"]) + (f"({end})" if end else "")
    return [name, definition, when, fmt_usd(ind["value"]), _pct_signed(ind["growth"]), _pct_signed(ind["growth_prev"]),
            _pct_signed(ind["change"], "%p"), REGIME_DIRECTION_LABELS[ind["direction"]],
            "자료 부족(증가율 셋 필요)" if two is None else ("예" if two else "아니오")]


def regime_view(ctx: Any, results: dict[str, Any]) -> dict[str, Any] | None:
    """2026-10-12 규칙 v2.1 2-C-1: 국면 지표(점수 없음). 초안과 HTML 이 같은 글자를 쓴다. 규칙에 선언이 없으면 None."""
    from .regime import regime_board, regime_spec

    spec = regime_spec(ctx.rules)
    if spec is None:
        return None
    names = {c["company_id"]: c["display_name"] for c in results["companies"]}
    board = regime_board(ctx.observations, list(ctx.run["companies"]), spec)
    cap = board["capex"]
    capex_rows = []
    for r in cap["rows"]:
        definition = REGIME_DEFINITION_LABELS[r["definition"]] + ("(금융리스 분기 값 모자람)" if r["finance_lease_partial"] else "")
        latest = r["indicator"].get("latest")
        capex_rows.append(_regime_capex_row(names.get(r["company_id"], r["company_id"]), definition, r["indicator"],
                                            r["ends"].get(latest) if latest else None))
    capex_rows.append(_regime_capex_row(f"바스켓 합({len(cap['basket']['members'])}개사)", "회사별 정의의 합", cap["basket"]["indicator"], None))
    supplier_rows = []
    for s in board["supplier"]:
        p = s["latest"]
        if p is None:
            supplier_rows.append([names.get(s["company_id"], s["company_id"]), *["미확인"] * 7, "—"])
            continue
        comp = [fmt_usd(p["components"][m]) if m in p["components"] else "미확인"
                for m in ("supplier_guarantees", "supplier_customer_investments", "supplier_capacity_buyback")]
        supplier_rows.append([names.get(s["company_id"], s["company_id"]), *comp,
                              fmt_usd(p["total"]) if p["total"] is not None else "미확인",
                              fmt_usd(p["revenue"]) if p["revenue"] is not None else "미확인",
                              f"{p['ratio'] * 100:.1f}%" if p["ratio"] is not None else "미확인",
                              f"{s['previous_ratio'] * 100:.1f}%" if s["previous_ratio"] is not None else "—", p["as_of"]])
    label = spec["token_index"]["label"]
    token_lines = [f"{label} {TOKEN_SEGMENT_LABELS.get(t['segment'], t['segment'])}: ${t['value']:.2f}({t['as_of']}, {t['source_id']})"
                   + (f" · 직전 관측 ${t['previous']['value']:.2f}({t['previous']['as_of']}) 대비 {_pct_signed(t['change'])}" if t["previous"] else " · 직전 관측 없음")
                   for t in board["token"]] or [f"{label}: 등록된 관측 없음. 실행마다 공개 페이지의 최신 값과 날짜를 수동 관측으로 적는다."]
    token_lines.append(spec["token_index"]["caveat"])
    off_lines = [f"장부 밖 설비 잔존가치 보증: {names.get(o['company_id'], o['company_id'])} {fmt_usd(o['value'])}({o['as_of']}). 설비투자에 더하지 않았다."
                 for o in board["offbalance"]] or ["장부 밖 설비 잔존가치 보증: 등록된 관측 없음."]
    notes = [spec["capex"]["note"], spec["capex"]["calendar_alignment"],
             f"방향은 전년 대비 증가율의 변화가 ±{spec['capex']['flat_band'] * 100:g}%p 안이면 등속이다. 증가율 둘을 견주려면 분기 6개, "
             "2개 분기 연속 감속을 판정하려면 분기 7개가 필요하다."]
    if cap["missing_from_run"]:
        notes.append("바스켓 가운데 이번 실행에 없는 회사: " + ", ".join(cap["missing_from_run"]) + ". 바스켓 합에서 빠졌다.")
    triggers = [[t["condition"], REGIME_TRIGGER_LABELS[t["status"]], t["recheck"]] for t in board["triggers"]]
    from .regime import key_label

    mb = board["margins"]
    margin_head = ["수열", *(key_label(k) for k in mb["keys"])]
    margin_rows = [[f"{names.get(r['company_id'], r['company_id'])} 총마진" if r["kind"] == "gross_margin"
                    else f"{r['segment']} 영업이익률({names.get(r['company_id'], r['company_id'])})",
                    *(f"{r['values'][k] * 100:.1f}%" if k in r["values"] else "미확인" for k in mb["keys"])]
                   for r in mb["rows"]]
    supplier_notes = [spec["supplier_support"]["note"]]
    for cid in spec["supplier_support"]["companies"]:
        guarantees = sorted((o for o in ctx.observations if o["company_id"] == cid and o["metric"] == "supplier_guarantees"),
                            key=lambda o: o["as_of"])
        for o in guarantees:
            ev = (o.get("basis") or {}).get("subsequent_event")
            if not ev:
                continue
            # 2026-12-16: 뒤 분기 관측이 생기면 "다음 분기 관측에 들어간다" 는 낡은 문장이 된다. 들어간 값을 가리키고 비중 차이에 섞였음을 적는다.
            later = [g for g in guarantees if g["as_of"] > o["as_of"]]
            if later:
                supplier_notes.append(f"{names.get(cid, cid)} 의 {o['as_of']} 보증 {fmt_usd(o['value'])} 는 그 분기 말 유효분이고, 분기 뒤 "
                                      f"{ev.get('signed')} 서명한 {ev.get('name')} {fmt_usd(ev.get('value'))} 는 {later[0]['as_of']} 보증 "
                                      f"{fmt_usd(later[0]['value'])} 에 들어 있다. 두 시점 비중의 차이에는 이 보증이 들어온 몫이 섞여 있다.")
            else:
                supplier_notes.append(f"{names.get(cid, cid)} 보증 {fmt_usd(o['value'])} 는 {o['as_of']} 분기 말 유효분이다. 분기 뒤 {ev.get('signed')} 서명한 "
                                      f"{ev.get('name')} {fmt_usd(ev.get('value'))} 는 다음 분기 관측에 들어간다.")
    return {"note": spec["note"], "capex_head": REGIME_CAPEX_HEAD, "capex_rows": capex_rows, "capex_notes": off_lines + notes,
            "margin_head": margin_head, "margin_rows": margin_rows, "margin_note": spec["margins"]["note"],
            "supplier_head": REGIME_SUPPLIER_HEAD, "supplier_rows": supplier_rows, "supplier_notes": supplier_notes,
            "token_lines": token_lines, "trigger_head": REGIME_TRIGGER_HEAD, "trigger_rows": triggers,
            # 2026-10-13 사용자 지시: HTML 은 토큰 단가 지수를 큰 숫자 카드로 보인다. 초안은 token_lines 를 그대로 쓴다.
            "token_items": board["token"], "token_label": label, "token_caveat": spec["token_index"]["caveat"]}


CASH_CHAIN_HEAD = ["기업", "매출", "영업이익", "영업현금흐름", "설비투자", "FCF(⑨)", "주식보상", "희석 주식", "주당 FCF",
                   "주식보상 뺀 주당 FCF", "OCF − 설비투자 대조", "기준 시점"]


def _shares_text(value: float | None) -> str:
    if value is None:
        return "미확인"
    return f"{value / 1e9:.2f}B주" if value >= 1e9 else f"{value / 1e6:.0f}M주"


def _per_share_text(value: float | None) -> str:
    return "미확인" if value is None else f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def _check_text(check: dict[str, Any]) -> str:
    if check["status"] == "match":
        return "일치"
    if check["status"] == "mismatch":
        return f"차이 {fmt_usd(check['diff'])}(OCF − 설비투자 {fmt_usd(check['derived'])})"
    if check["status"] == "period_mismatch":
        names = {"ocf_ttm": "OCF", "capex_ttm": "설비투자", "fcf_ttm": "FCF"}
        return "기간 다름(" + " · ".join(f"{names[m]} {e}" for m, e in check["ends"].items()) + ")"
    names = {"ocf_ttm": "영업현금흐름", "capex_ttm": "설비투자", "fcf_ttm": "FCF"}
    if check["status"] == "period_unknown":
        return "대조 불가(" + "·".join(names[m] for m in check["missing"]) + " 관측에 회계기간 없음)"
    return "대조 불가(" + "·".join(names[m] for m in check["missing"]) + " 없음)"


def cash_chain_table(ctx: Any, results: dict[str, Any]) -> dict[str, Any] | None:
    """2026-10-12 규칙 v2.1 2-E: 현금 연결표(점수 없음). 초안과 HTML 이 같은 글자를 쓴다. 규칙에 진단 선언이 없으면 None."""
    from .cash_chain import cash_chain_rows, cash_chain_spec

    spec = cash_chain_spec(ctx.rules)
    if spec is None:
        return None
    rows = []
    for r in cash_chain_rows(ctx.observations, results["companies"], spec):
        v = r["values"]
        def blank(m: str) -> str:
            return "미공시" if r["missing_status"].get(m) == "not_disclosed" else "미확인"
        money = [fmt_usd(v[m]) if v[m] is not None else blank(m)
                 for m in ("revenue_ttm", "operating_income_ttm", "ocf_ttm", "capex_ttm", "fcf_ttm", "sbc_ttm")]
        ends = sorted({e for e in r["ends"].values() if e})
        when = ends[0] if len(ends) == 1 else ("—" if not ends else "섞임 " + "·".join(ends))
        if None in r["ends"].values():
            when += " · 기간 없는 관측 포함"
        rows.append([r["display_name"], *money, _shares_text(v["shares_diluted"]), _per_share_text(r["fcf_per_share"]),
                     _per_share_text(r["fcf_less_sbc_per_share"]), _check_text(r["check"]), when])
    notes = [spec["note"], spec["ai_contribution"], "'미공시' 는 회사가 그 값을 공개하지 않은 칸이고, '미확인' 은 관측이 없는 칸이다.",
             f"대조는 OCF − 설비투자와 ⑨ 가 쓰는 FCF 관측의 차이가 FCF 의 {spec['fcf_check_tolerance'] * 100:g}% 안이면 일치로 본다. "
             "회사 정의 FCF(설비 처분·인센티브를 뺀 값)를 쓰는 회사와 기준 시점이 다른 관측은 차이로 나온다."]
    if is_layered(ctx.rules):
        # 2026-10-19 pilot8 재무 리뷰: SpaceX 희석 주식 5.86B 는 상장·xAI 주식 교환이 분기 중에 반영된 2분기 가중평균이라
        # 기말 발행 주식(13.18B)과 2.2배 다르고, 최근 1년 FCF 를 그 수로 나눈 주당 값도 그만큼 달라진다. 기준을 표 아래에 밝힌다.
        notes.append("희석 주식은 최근 분기의 가중평균이다. 분기 안에서 주식 수가 크게 바뀐 회사(상장·주식 교환 등)는 기말 발행 주식과 "
                     "다르고, 최근 1년 FCF 를 그 수로 나눈 주당 값도 그만큼 달라진다.")
    return {"head": CASH_CHAIN_HEAD, "rows": rows, "notes": notes}


def axes_calc_text(rules: Any, calc: dict[str, Any]) -> str:
    """⑧ 산식 줄(규칙 v2.1): 네 축의 칸과 근거 종류, 가장 낮은 칸."""
    spec = rules.factor("F8") if rules is not None else {}
    labels = spec.get("axis_labels") or {}
    parts = []
    for axis, a in calc["axes"].items():
        tail = ""
        if a.get("policy_default"):
            tail = f"({F8_STATUS_LABELS.get(a['basis'], a['basis'])}, 정책 기본값)"
        elif a.get("basis") in ("absent_disclosed", "not_applicable"):
            tail = f"({F8_STATUS_LABELS.get(a['basis'], a['basis'])})"
        parts.append(f"{labels.get(axis, axis)} {a['score']}{tail}")
    if calc.get("score") is None:
        return " · ".join(parts)
    deciding = "·".join(labels.get(k, k) for k in calc.get("deciding_axes") or [])
    return " · ".join(parts) + f" → 가장 낮은 축 {deciding} = {calc['score']}"


def lockin_calc_text(rules: Any, fr: dict[str, Any], vals: dict[str, Any]) -> str:
    """① 락인 산식 줄 — 채널, 네 질문 판정, 가격 실측 분기 수, 지속성 할인, 사다리, AI 수익화(점수 밖)."""
    spec = rules.factor("F1")
    channels = spec.get("channels") or {}
    keys = channels.get("keys") or []
    names = channels.get("labels") or {}
    parts: list[str] = []
    if any(k in vals for k in keys):
        on = [str(names.get(k, k)) for k in keys if vals.get(k) == "yes"]
        parts.append("채널 " + ("·".join(on) if on else "없음"))
    for key, q in (spec.get("questions") or {}).items():
        if vals.get(key) is None:
            continue
        item = f"{q.get('label', key)} {VERDICT_LABELS.get(vals[key], vals[key])}"
        if key == "pricing":
            # 통과로 적었어도 지속 분기가 모자라면 엔진이 부분으로 계산한다(`pricing_used`). 그 사실을 같은 자리에 적는다.
            used = (fr.get("calc") or {}).get("pricing_used")
            notes = [f"{vals['pricing_sustained_quarters']}분기 지속"] if vals.get("pricing_sustained_quarters") is not None else []
            if used and used != vals[key]:
                notes.append(f"{fix_josa(VERDICT_LABELS.get(used, used), '', '으로')} 계산")
            item += f"({', '.join(notes)})" if notes else ""
        parts.append(item)
    if vals.get("durability_discount") is not None:
        parts.append(f"지속성 할인 {DURABILITY_LABELS.get(vals['durability_discount'], vals['durability_discount'])}")
    text = " · ".join(parts)
    trace = _lockin_trace(fr.get("calc") or {})
    if trace:
        text = f"{text} → {trace}" if text else trace
    ai = ai_monetized(rules, vals)
    if ai:
        # 2026-10-12 규칙 v2.1: 사다리에 5점 조건이 있으면 AI 수익화는 점수에 닿는다. 그 몫과 측정 단위를 함께 적는다.
        if (spec.get("ladder") or {}).get("top_score_requires_ai_monetized"):
            share = vals.get("ai_monetized_share")
            detail = (f", {MONETIZED_MEASURE_LABELS.get(vals.get('ai_monetized_measure'), vals.get('ai_monetized_measure'))} "
                      f"{share * 100:.0f}%" if isinstance(share, (int, float)) else "")
            text += (" · " if text else "") + f"{ai[0]} {ai[1]}{detail}(5점 조건)"
        else:
            text += (" · " if text else "") + f"{ai[0]} {ai[1]}(점수 밖 표시)"
    return text


def f2_gap_text(rules: Any, vals: dict[str, Any], company_type: str | None) -> str:
    """② 세대 격차 개월 수(임계)와 독립 측정 여부. 임계는 결과가 주면 그것을, 없으면 규칙과 회사 유형에서 읽는다."""
    out = []
    if vals.get("generation_gap_months") is not None:
        thr = vals.get("generation_gap_months_threshold")
        g = rules.factor("F2").get("generation_gap_months") or {}
        if thr is None and g:
            thr = (g.get("by_company_type") or {}).get(company_type or "", g.get("default"))
        out.append(f"세대 격차 {vals['generation_gap_months']}개월" + (f"(임계 {thr}개월)" if thr is not None else ""))
    if vals.get("leap_independent") is not None:
        out.append(f"독립 측정 {INDEPENDENT_LABELS.get(vals['leap_independent'], vals['leap_independent'])}"
                   # 엔진이 성능 도약을 부분으로 내렸으면(`performance_leap_used`) 그 사실을 붙인다.
                   + ("(성능 도약은 부분 통과로 계산)" if vals.get("performance_leap_used") == "partial" else ""))
    return " · ".join(out)


def f3_tier_text(rules: Any, vals: dict[str, Any], calc: dict[str, Any] | None = None) -> str:
    """③ 가속도 지표 단계와 성장률 두 개. 성장률은 다른 비율 관측처럼 소수(0.12 = 12%)로 읽는다.

    단계 상한 때문에 엔진이 가속도를 낮췄으면(`acceleration_input` 이 입력값, `criteria.acceleration` 이 계산값) 그것도 적는다.
    """
    tier = vals.get("acceleration_tier")
    if tier is None:
        return ""
    tiers = ((rules.factor("F3").get("acceleration_tiers") or {}).get("tiers") or {})
    label = (tiers.get(tier) or {}).get("label")
    text = f"지표 단계 {tier}" + (f" — {label}" if label else "")
    rates = vals.get("acceleration_growth_rates")
    if isinstance(rates, list) and rates:
        text += " · 성장률 " + " → ".join(f"{float(r) * 100:.1f}%" for r in rates)
    given, used = (calc or {}).get("acceleration_input"), ((calc or {}).get("criteria") or {}).get("acceleration")
    if given and used and given != used:
        text += (f" · 가속도는 입력 {fix_josa(VERDICT_LABELS.get(given, given), '', '을')} 단계 상한에 맞춰 "
                 f"{fix_josa(VERDICT_LABELS.get(used, used), '', '으로')} 계산")
    return text


def factor_calc_text(f: str, fr: dict[str, Any], rules: Any = None, inputs: dict[str, Any] | None = None,
                     company_type: str | None = None) -> str:
    """산식 줄. `rules` 를 주면 규칙 v2.0 의 판단 입력(① 네 질문·② 세대 격차·③ 지표 단계)도 싣는다."""
    calc = fr.get("calc") or {}
    text = ""
    cov = calc.get("coverage") if f == "F6" else None
    if cov:
        # 부분 확보를 숨기지 않는다. 몇 개를 확보했고 어느 분기가 있는지 그대로 보여준다.
        text = f"분기 컨센서스 {cov['secured']}/{cov['required']} 확보"
        if cov.get("quarters"):
            text += f" ({', '.join(cov['quarters'])})"
        if cov.get("sources"):
            text += f" · 원천 {', '.join(cov['sources'])}"
        if calc.get("ntm_per") is not None:
            text += f" → NTM PER {fmt_num(calc['ntm_per'])}"
            if calc.get("band"):
                text += f" · 구간 {calc['band']}"
            if (calc.get("boundary") or {}).get("flag"):
                text += " ⚠️ 구간 경계 ±3% 이내"
        if calc.get("requires_reapproval"):
            text += " · 재승인 필요"
        pending = fr.get("pending") or {}
        if pending:
            text += " · " + pending.get("message", "")
        return text
    if f == "F6" and calc.get("mode") == "parameters" and calc.get("parameters"):
        text = _f6_parameters_text(calc)
    elif f == "F6" and calc.get("ntm_per") is not None:
        text = f"NTM PER {fmt_num(calc['ntm_per'])} ({METHOD_LABELS.get(calc.get('method'), calc.get('method', ''))})"
        if calc.get("band"):
            text += f" → 구간 {calc['band']}"
        if (calc.get("boundary") or {}).get("flag"):
            text += " ⚠️ 구간 경계 ±3% 이내"
    elif f == "F6" and "valuation_over_arr" in calc:
        text = f"밸류÷ARR {fmt_num(calc['valuation_over_arr'])}x · ARR÷조달 {fmt_num(calc.get('arr_over_cumulative_raised'), 2)}"
    elif rules is not None and fr.get("basis") in V3_BASES:
        text = layered_calc_text(fr, rules)
    elif f == "F1" and rules is not None and fr.get("basis") == "lockin":
        text = lockin_calc_text(rules, fr, judgment_values(fr, inputs))
    elif f == "F4" and fr.get("basis") == "survival" and calc.get("score") is not None:
        text = survival_calc_text(rules, calc)
    elif f == "F8" and fr.get("basis") == "axes" and calc.get("axes"):
        text = axes_calc_text(rules, calc)
    elif f == "F3" and "pass_points" in calc:
        text = str(calc.get("ladder_note") or f"통과점 {calc['pass_points']:g}")
    elif f == "F5" and "A" in calc:
        text = f"3 + A({calc['A']}) + H({calc['H']})"
    elif f == "F7" and "funding_dependent_share" in calc:
        text = f"조달 의존 고객 비중 {SHARE_LABELS.get(calc['funding_dependent_share'], calc['funding_dependent_share'])} · 내 돈 환류 {YESNO_LABELS.get(calc['own_money_returns'], calc['own_money_returns'])}"
    elif f == "F9" and calc.get("path"):
        text = " → ".join(f9_gate_text(p) for p in calc["path"])
    if rules is not None and f in ("F2", "F3") and fr.get("basis") not in V3_BASES:
        vals = judgment_values(fr, inputs)
        extra = f2_gap_text(rules, vals, company_type) if f == "F2" else f3_tier_text(rules, vals, calc)
        if extra:
            text = f"{text} · {extra}" if text else extra
    pending = fr.get("pending") or {}
    if pending:
        text = (text + " · " if text else "") + pending.get("message", "")
    return text


def private_multiples(calc: dict[str, Any]) -> tuple[float | None, float | None]:
    """비상장 표의 밸류÷ARR · ARR÷조달. v1.7 은 calc.multiples 에, v1.5 는 calc 바로 아래에 있다."""
    m = calc.get("multiples") or {}
    return (calc.get("valuation_over_arr", m.get("post_money_over_arr")),
            calc.get("arr_over_cumulative_raised", m.get("arr_over_cumulative_raised")))


# ------------------------------------------------------------------ 원자료 표

def status_summary(obs: Any, cids: list[str], columns: list[tuple[str, str]]) -> str:
    """열마다 엔진이 고르는 관측(ObsLookup 우선순위)의 status 를 센다. 관측이 없으면 `관측 없음`."""
    parts = []
    for label, metric in columns:
        counts: dict[str, int] = {}
        for cid in cids:
            o = obs.get(cid, metric)
            key = o["status"] if o is not None else "관측 없음"
            counts[key] = counts.get(key, 0) + 1
        order = ["verified", "legacy_unverified"]
        items = sorted(counts.items(), key=lambda kv: (order.index(kv[0]) if kv[0] in order else 9, kv[0]))
        # 2026-09-17 FIX-67: 상태 키를 영어 그대로 찍어 `legacy_unverified 12` 로 나왔다.
        parts.append(f"{label} " + " · ".join(f"{TERM_NAMES.get(k, k)} {v}" for k, v in items))
    return " | ".join(parts)


PRICE_STATUS_COLUMNS = [("주가", "price"), ("시총", "market_cap"), ("NTM PER", "ntm_per"), ("TTM PER", "ttm_per"), ("영업외 비중", "nonop_share"), ("P/S", "ps_ratio")]
FIN_STATUS_COLUMNS = [("현금", "cash"), ("TTM FCF", "fcf_ttm"), ("순현금/순부채", "net_cash"), ("D/EBITDA", "debt_ebitda"), ("신용", "credit_rating")]
OFFBALANCE_HEADER = "부외 약정(B종 실측 · 없으면 원본 표기)"   # 2026-10-06: 판 이름(v1.5)을 화면에 싣지 않는다


def current_values_only(rules: Any) -> bool:
    """원자료 표에 지금 계산과 맞는 값만 싣는 규칙인지. 2026-12-23 출력 리뷰: 규칙 v3.2(미확인 폭을 선언한 규칙)부터 그렇게 한다.
    그 앞 규칙은 확인된 초안이 바뀌지 않게 원본 표기를 그대로 둔다."""
    return "unknown_range" in ((getattr(rules, "payload", None) or {}).get("scoring") or {})


def offbalance_header(rules: Any) -> str:
    return "부외 약정(B종 실측)" if current_values_only(rules) else OFFBALANCE_HEADER


def listed_ps(ctx: Any, obs: Any, cid: str) -> float | None:
    """상장사 가격 표의 P/S. 상장 전 투자 가격(post-money)으로 낸 배수는 같은 줄의 시가총액과 맞지 않아 싣지 않는다."""
    value, o = obs.number(cid, "ps_ratio")
    if current_values_only(ctx.rules) and "post_money" in str(((o or {}).get("basis") or {}).get("formula") or ""):
        return None
    return value
CREDIT_NOTE = "신용등급·CDS 는 점수 입력이 아니라 교차검증 지표다(채점 규칙 2.8)."


def vendor_mark(obs: Any, cid: str, metric: str) -> str:
    """엔진이 고르는 관측에 `vendor_not_in_source_policy` 가 있으면 칸 옆에 † 를 붙인다."""
    o = obs.get(cid, metric)
    return VENDOR_MARK if o is not None and (o.get("basis") or {}).get("vendor_not_in_source_policy") else ""


def raw_caption(ctx: Any) -> str:
    legacy_n = sum(1 for o in ctx.observations if o["status"] == "legacy_unverified")
    # 2026-09-15 FIX-52: '모든 값은 legacy_unverified' 라고 적었는데 재무 표의 현금·TTM FCF·순현금은 verified 였다(리뷰 A).
    # 2026-10-06 사용자 지시: '기준선 v1.5 에서 넘어온' 처럼 옛 판을 가리키지 않고 지금 상태(사용자 원본·다시 확인 안 함)로 쓴다.
    return (f"사용자 원본 값으로 들어와 다시 확인하지 않은 관측(`legacy_unverified` {legacy_n}건, 출처 SRC-v15-html·SRC-v15-md·SRC-v15-rule)은 "
            "점수 계산에 쓰일 때 그 사실을 표시한다(D-08). **표마다 실측(verified)과 사용자 원본 값이 섞여 있다** — 각 표 아래에 열별 관측 상태를 적는다. "
            "상장사 주가는 USD 이고 TSMC 는 ADR(1주=보통주 5주, 재무 TWD), Alibaba 는 ADS(재무 CNY) 기준이다. `—` 는 관측 없음, "
            "원문 상태(미공시·적자·∞)는 그대로 표기한다.")


def listed_f6_parameters(rules: Any) -> set[str]:
    """상장 트랙 가운데 하나라도 쓰는 ⑥ 잣대. 비상장은 자기 곡선(policies.f6.private_*)으로 매기므로 세지 않는다.
    규칙 v3.2 부터 신규 상장 트랙도 PER·EV/매출만 써서 매출 성장(P3)은 어느 상장 트랙에도 없다."""
    return {pid for tid, t in rules.payload["policies"]["f6"]["tracks"].items() if tid != "private" for pid in t["parameters"]}


def price_notice(ctx: Any) -> str:
    if is_layered(ctx.rules):
        # 2026-10-14 규칙 v3.0: 잣대마다 곡선(연속값)이라 한 칸 조정·구간 경계 표시가 없다.
        growth = " · 매출 성장**을" if "P3" in listed_f6_parameters(ctx.rules) else "**을"
        return (f"⑥ 상장 점수는 **PER(성장 조정) · EV/매출(시총에서 순현금을 뺀 값 ÷ 매출){growth} 곡선으로 재서 더한 뒤 "
                "**입력 신뢰도**로 깎은 값이다. "
                "아래 표의 NTM PER·TTM PER·P/S·영업외 비중 열은 사용자 원본 참고값이고 점수는 이 열이 아니라 원자료에서 다시 계산한다. "
                "곡선은 연속값이라 구간 경계 표시가 없다.")
    if ctx.rules.f6_mode == "parameters":
        return ("⑥ 상장 점수는 **PER · EV/매출(시총에서 순현금을 뺀 값 ÷ 매출) · 매출 성장** 셋을 더한 뒤 "
                "**입력 신뢰도**로 한 칸을 조정한 값이다. "
                "아래 표의 NTM PER·TTM PER·P/S·영업외 비중 열은 사용자 원본 참고값이고 점수는 이 열이 아니라 원자료에서 다시 계산한다. "
                "경계 열의 ⚠️ 는 구간 경계까지 거리가 ±3% 이내라는 표시이며 점수를 바꾸지 않는다.")
    return ("NTM PER 만 ⑥ 점수에 개입한다. TTM PER·P/S·영업외 비중은 참고·왜곡 탐지용이며 영업외 30% 이상이면 TTM PER 은 무효로 본다. "
            "경계 열의 ⚠️ 는 구간 경계(20·29·42·62·90)까지 거리가 ±3% 이내라는 표시이며 점수를 바꾸지 않는다.")


def private_notice(ctx: Any) -> str:
    if is_layered(ctx.rules):
        return ("비상장 배수는 상장사 PER과 직접 견줄 수 없다. 점수는 규칙의 비상장 곡선(성장 조정 배수, 그 재료가 없으면 P/S 곡선)으로 낸다. "
                "경계 표시는 붙이지 않는다.")
    if ctx.rules.f6_mode == "parameters":
        return ("비상장 배수는 상장사 PER과 직접 견줄 수 없다. 점수는 **밸류/매출 구간표**로 내고, "
                "**매출 성장과 자본 효율을 둘 다 채울 때만** 한 칸 올려 준다. 경계 표시는 붙이지 않는다.")
    return "비상장 배수는 상장사 PER과 직접 비교할 수 없다. 점수는 정성 예외(C-12)이며 경계 표시를 적용하지 않는다."


def vendor_policy_note(ctx: Any) -> str:
    """2026-09-15 FIX-54 1단계 S4: `vendor_not_in_source_policy` 관측 26건이 초안·HTML 에 드러나지 않았다(3차 리뷰 D)."""
    flagged = [o for o in ctx.observations if (o.get("basis") or {}).get("vendor_not_in_source_policy")]
    if not flagged:
        return ""
    by_metric: dict[str, int] = {}
    for o in flagged:
        by_metric[o["metric"]] = by_metric.get(o["metric"], 0) + 1
    detail = " · ".join(f"{m} {n}건" for m, n in sorted(by_metric.items()))
    text = (f"{VENDOR_MARK} **원천 정책 밖 공급사 값 {len(flagged)}건**({detail}). 관측 basis 에 `vendor_not_in_source_policy` 가 붙은 사용자 원본 값이다 — "
            "상류가 StockAnalysis 이거나 그 주가로 계산한 값이고, StockAnalysis 는 원천 장부에 `not_adopted · legacy_upstream` 으로만 올라 있다. "
            "표에서는 엔진이 실제로 고른 칸에만 † 를 붙인다.")
    # 2026-10-01 재무 계산 리뷰(low): 새 실행은 시가총액을 직접 받아(verified) 엔진이 고른 칸에 † 가 없는데도
    # '⑥ 은 실측하지 않은 값 위에 서 있다' 고 적었다. 엔진이 고른 시가총액에 † 가 있을 때만 그 문장을 붙인다.
    from .inputs import ObsLookup

    lookup = ObsLookup(ctx.observations)
    mc_flagged = [cid for cid in ctx.run["companies"] if vendor_mark(lookup, cid, "market_cap")]
    if mc_flagged:
        text += (" 시가총액은 **PER과 EV/매출 두 곳 모두의 입력**이라 † 가 붙은 기업의 ⑥ 은 우리가 실측하지 않은 값 위에 서 있다"
                 "(그렇다고 점수를 깎지는 않는다).")
    else:
        text += " 이번 실행의 ⑥ 은 직접 받은 시가총액(verified)으로 계산했다 — † 는 참고 열(NTM PER 등)에만 남는다."
    return text


def cash_definition_note(ctx: Any) -> str:
    """`현금` 열과 `순현금/순부채` 열은 다른 것을 센다. 같은 행에서 맞춰 볼 수 없다는 사실을 규칙 블록에서 읽어 적는다."""
    sep = ((ctx.rules.payload.get("policies", {}).get("f6") or {}).get("net_cash") or {}).get("scope_separation") or {}
    sites = {s.get("metric"): s for s in sep.get("sites", [])}
    cash, net = sites.get("cash", {}), sites.get("net_cash", {})
    # 규칙의 `site` 문구가 `F9 G3 런웨이`·`F6 P2 → EV 조정` 처럼 번호를 담고 있다. 표시할 때 이름으로 옮긴다.
    body = ("**현금 두 정의** — `현금` 열은 `cash` 관측(" + (cash.get("site") or "런웨이") + ", 질문 `" + (cash.get("question") or "") +
            "`)이고, `순현금/순부채` 열은 `net_cash` 관측(" + (net.get("site") or "EV 조정") + ", 질문 `" + (net.get("question") or "") +
            "`)으로 시장성 유가증권을 포함한다. **같은 행의 두 열은 서로 맞춰 볼 수 없다** — 순현금은 현금 열에서 차입을 뺀 값이 아니다"
            "(규칙 policies.f6.net_cash.scope_separation). 비상장·일부 기업은 원문 기준이 달라 제한현금 포함 여부도 다를 수 있다.")
    return rename_codes(body)


def credit_lines(ctx: Any, results: dict[str, Any]) -> list[str]:
    """확정 미인출 여신 설명. 2026-09-15 FIX-54 2단계: amazon 지연인출 $17.5B 가 기준일 28일 뒤 소멸한다는 조건이 초안에 없었다.

    런웨이 분자에 들어간 verified `undrawn_credit` 만 적는다. 구성요소에 `undrawn_terminates_on`(미인출분 소멸일) ·
    `matures_on_month`(만기 월)가 있으면 실행 기준일에서 며칠·몇 달 뒤인지 붙인다.
    """
    from datetime import date

    as_of = date.fromisoformat(ctx.run["as_of"])
    names = {c["company_id"]: c["display_name"] for c in results["companies"]}
    # 2026-12-16 출력 리뷰: 이어받은 옛 분기 관측까지 함께 나와 어느 값이 지금 값인지 알 수 없었다. 실적 반영 실행(refreshed_at 있음)은
    # 회사마다 기준일이 가장 늦은 관측 하나만 적는다. refreshed_at 이 없는 확인된 실행의 초안은 그대로 둔다.
    newest_only = bool(ctx.run.get("refreshed_at"))
    verified = [o for o in ctx.observations if o["metric"] == "undrawn_credit" and o["status"] == "verified" and o.get("value") is not None]
    latest = {}
    for o in verified:
        if o["company_id"] not in latest or o["as_of"] > latest[o["company_id"]]["as_of"]:
            latest[o["company_id"]] = o
    out = []
    for o in verified:
        if newest_only and latest[o["company_id"]] is not o:
            continue
        notes = []
        for comp in (o.get("basis") or {}).get("components") or []:
            label = f"{comp.get('facility', '')} {fmt_usd(comp.get('capacity'))}".strip()
            if comp.get("undrawn_terminates_on"):
                end = date.fromisoformat(comp["undrawn_terminates_on"])
                # 2026-10-06 출력·재무 리뷰: 소멸일이 기준일보다 앞서면 `기준일 -6일 뒤` 로 찍혔다.
                if end < as_of:
                    notes.append(f"{label} 는 {end.isoformat()} 에 인출 시한이 끝나 미인출분이 소멸했다")
                else:
                    notes.append(f"{label} 는 {end.isoformat()} 까지 인출하지 않으면 미인출분이 소멸한다 — 기준일({as_of.isoformat()}) {(end - as_of).days}일 뒤")
            elif comp.get("matures_on_month"):
                notes.append(f"{label} 는 {comp['matures_on_month']} 만기다(연장은 대주 승인 조건)")
        # 런웨이는 관측 기준일의 공시 약정으로 계산한다. 그 뒤 소멸한 약정도 들어 있다.
        tail = (" " + " · ".join(notes) + f". 런웨이는 {o['as_of']} 공시 기준 약정으로 계산했다.") if notes else ""
        out.append(f"확정 미인출 여신 — {names.get(o['company_id'], o['company_id'])} {fmt_usd(o['value'])}({o['observation_id']}, {o['as_of']}).{tail}")
    return out


def c04_line(ctx: Any) -> str:
    """런웨이 계산에 무엇을 완충으로 넣는지.

    2026-09-17 FIX-67 재작성. 뜻은 그대로다 — 완충은 현금과 확정 미인출 여신뿐이고, 신용등급으로 추정한
    조달 여력은 넣지 않는다(`calc_f9._runway` 가 `undrawn_credit` 관측만 더한다).
    """
    has_credit = any(o["metric"] == "undrawn_credit" and o["status"] == "verified" for o in ctx.observations)
    return ("**런웨이를 잴 때 완충으로 세는 것은 현금과 조건이 확인된 확정 미인출 여신뿐이다.** "
            "신용등급이 좋아 더 빌릴 수 있을 것이라는 추정은 넣지 않는다 — 금액과 조건이 공시로 확인된 것만 센다."
            # 2026-09-17 FIX-69 M3: `확인된 여신은 런웨이에 들어가 있다` 가 tesla 에서 거짓이었다 —
            # 현금흐름이 흑자라 런웨이를 아예 계산하지 않는다. 전체를 싸잡지 않는다.
            + (" 다만 여신이 확인된 기업이라도 **현금흐름이 흑자로 판정되면 런웨이를 계산하지 않아** "
               "그 여신이 점수에 닿지 않는다." if has_credit else ""))


def offbalance_cell(obs: Any, cid: str, rules: Any = None) -> str:
    """2026-09-15 FIX-53 3단계: 엔진이 G4 에 쓰는 verified offbalance_B 가 있으면 그 값을 찍는다.

    legacy `offbalance_note` 는 v1.5 원문 문구라 amazon 이 `미개시 리스 $106B` 로 나왔는데 엔진은 267,279M 을 썼다.
    원문 문구는 지우지 않고 대체 표시로 뒤에 둔다.
    """
    legacy = ((obs.get(cid, "offbalance_note") or {}).get("value") or "—")[:60]
    b = obs.get(cid, "offbalance_B")
    if b is not None and b["status"] == "verified" and b.get("value") is not None:
        # 2026-10-06 사용자 지시: 대체된 원문 문구를 취소선으로 함께 싣지 않는다. 현재 값만 싣는다.
        return f"{fmt_usd(b['value'])} B종(verified)"
    # 2026-12-23 출력 리뷰: 원본 표기(2026-09-02)가 지금 ⑧ 판단의 약정 금액과 달라 현재 값으로 읽혔다.
    return "—" if current_values_only(rules) else legacy


# ------------------------------------------------------------------ 방법·한계

def f9_policy(ctx: Any, key: str) -> Any:
    return (ctx.rules.payload.get("policies", {}).get("f9") or {}).get(key)


# 2026-09-17 FIX-72 M2: 칸 수를 세는 표가 두 곳에 있었고 한쪽이 인라인 인덱싱이라 값이 표를 벗어나면
# 방법 절 렌더가 IndexError 로 죽었다(`cap_steps=4`). **표는 한 벌만 두고 범위 밖은 숫자로 적는다.**
_COUNT_WORDS = ("", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉")


def _count(n: int) -> str:
    """칸 수를 세는 말. 표 범위를 벗어나면 숫자를 그대로 쓴다 — 죽지 않는다."""
    n = abs(int(n))
    return _COUNT_WORDS[n] if 0 < n < len(_COUNT_WORDS) else str(n)


def _steps(step: int) -> str:
    """감점 칸 수를 한국어 구로. 문장에 숫자를 박지 않고 계산 코드가 돌려준 값을 옮긴다.

    2026-09-17 FIX-71 R2: 전에는 0 일 때 `감점이 없고` 를 돌려줘 뒤에 `을 깎는다` 를 이어 붙이면
    문장이 깨졌다. **서술을 통째로** 돌려줘 이어 붙일 일이 없게 한다.
    """
    return "감점이 없다" if int(step) == 0 else f"{_count(step)} 칸을 깎는다"


def _f6_growth_adjusted_lines(ctx: Any, f6p: dict[str, Any], params: dict[str, Any], nonop: dict[str, Any], p4: dict[str, Any],
                              tol: float, newly_names: list[str], newly_params: list[str], newly_by_basis: bool,
                              population_count: int, newly_listed_count: int, f6_judgment_count: int) -> list[str]:
    """규칙 v2.1 ⑥ 방법 문장. 산식·경계·문턱을 규칙 JSON 에서 읽는다(숫자를 박지 않는다)."""
    p1 = params["P1"]
    ga = p1["growth_adjusted"]
    adj = p1.get("earnings_adjustment") or {}
    lo, hi = adj.get("effective_tax_rate_range") or (0, 0.5)
    floor = next((t.get("floor") for t in f6p["tracks"].values() if "P1" in (t.get("parameters") or [])), None)
    pga = f6p.get("private_growth_adjusted") or {}
    private_bands = (f6p.get("private_bands") or {}).get("bands") or []
    p3 = params.get("P3") or {}
    lines = [
        "**⑥ 가격은 지금 값이 미래 성장을 얼마나 먼저 치렀는지를 본다.** 상장사는 성장 조정 PER 과 EV/매출을 재서 더하고, 마지막에 "
        "입력을 믿을 수 있는지로 한 칸을 조정한다.",
        "  - **아홉 항목 가운데 사람이 판단을 적지 않는 것은 이 항목 하나뿐이다.** 여기 들어가는 값은 모두 등록된 관측이고, 어느 회사가 "
        "어떤 잣대를 받는지도 관측의 기간 단위가 정한다."
        + (f" 판단 기록에는 비상장 {_count(f6_judgment_count)} 곳의 점수가 남아 있지만 **이번 규칙은 그 점수를 쓰지 않고 관측에서 다시 계산한다.**"
           if f6_judgment_count else ""),
        f"  - **성장 조정 PER** — 시가총액을 조정 순이익으로 나눈 PER 을 최근 1년 매출 성장률(%)로 나눈다. {_band_text(p1['bands'], '')}. "
        f"조정 순이익이 0 이하이면 {ga['nonpositive_earnings_score']}, 매출 성장이 {ga['growth_floor']:.0%} 미만이면 {ga['below_floor_score']} 이다. "
        "이익이 나빠져서 이 점수가 좋아지는 일은 없다. 매출 성장이 이익 성장을 대신한다는 한계가 있다.",
    ]
    if adj:
        lines.append(f"  - **이익 조정** — 조정 순이익은 순이익에서 지분증권 평가·처분 손익을 세후로 뺀 값이다(실효세율 = 공시 법인세 ÷ 세전이익). "
                     "회사 전체 실효세율을 그 손익에 적용하는 것은 조정 가정이다. 평가손익·법인세·세전이익 관측이 없거나 실효세율이 "
                     f"{lo:.0%}~{hi:.0%} 밖이면 보고 순이익을 쓰고, 그때는 아래 입력 신뢰도의 영업외 조건이 살아 있다.")
    lines += [
        f"  - **EV/매출** — 시가총액에서 순현금을 뺀 값을 최근 1년 매출로 나눈다. {_band_text(params['P2']['bands'], '배')}.",
        f"  - **입력 신뢰도** — 앞의 것들을 더한 값에서 한 칸을 더 깎는 자리다. 이익 조정을 하지 못한 회사는 **영업외 손익의 크기가** 세전이익의 "
        f"{float(nonop['threshold']):.0%} **이상**이면 걸리고, 최근 1년이 아닌 기간을 썼거나 비교할 전년이 없거나 자료가 너무 오래됐어도 걸린다."
        + (f" 여러 개가 걸려도 {_count(p4['cap_steps'])} 칸까지만 깎는다." if int(p4["cap_steps"]) else ""),
    ]
    if floor is not None:
        lines.append(f"  - 상장사 합은 {floor} 아래로 내려가지 않는다.")
    if newly_names and p3.get("bands"):
        lines.append("  - **상장한 지 얼마 안 돼 전년 1년치 매출을 복원할 수 없는 회사는 " + "·".join(newly_names) + " 둘로 소계를 낸다.** "
                     "매출 성장은 가장 최근 분기를 전년 같은 분기와 견주고 "
                     + " · ".join(f"{b['lower']:.0%} 이상이면 {b['score']}" if b.get("lower") is not None else f"그 아래는 {b['score']}"
                                  for b in p3["bands"])
                     + f" 이다. 이번 {population_count}개사 중 {_count(newly_listed_count)} 곳이 그 경우다."
                     + (" 어느 회사가 여기 드는지는 그 회사 매출 관측이 어느 기간 단위인지로 가른다." if newly_by_basis else ""))
    lines.append(f"  - 구간 경계에서 {tol:.0%} 안에 든 값에는 표시를 달지만 **점수는 바꾸지 않는다.**")
    if (f6p.get("net_cash") or {}).get("status") == "working_definition":
        lines.append("  - **EV/매출의 순현금은 아직 확정되지 않은 작업 정의로 잰다.** 정의가 확정되면 EV/매출을 다시 계산한다.")
    if pga:
        lines.append(f"  - **비상장사는 P/S(기업가치 ÷ 보정 매출)를 보정 매출 성장률(%)로 나눈다.** {_band_text(pga['bands'], '')}. "
                     f"성장이 {pga['growth_floor']:.0%} 미만이면 {pga['below_floor_score']} 이다. 보정 매출 성장은 실측 매출의 전년 대비이고 "
                     "ARR·런레이트는 쓰지 않는다. **보정 매출과 그 전년 값 관측이 없으면 P/S 구간표("
                     + " · ".join(f"{b['lower']:g}배 이상이면 {b['score']}" if b.get("lower") is not None else f"그 아래는 {b['score']}"
                                  for b in private_bands)
                     + ")로 점수를 내고 한 칸 승격 보정은 없다.** 이 배수는 상장사의 PER 과 직접 견줄 수 없는 수치다.")
    return lines


def _band_text(bands: list[dict[str, Any]], unit: str = "%") -> str:
    """구간표를 문장으로. 숫자를 박지 않고 규칙의 `bands` 를 그대로 읽는다."""
    parts = []
    for b in bands:
        edge = b.get("upper", b.get("lower"))
        if edge is None:
            parts.append(f"그 밖은 {b['score']}")
        elif "upper" in b:
            parts.append(f"{edge:g}{unit} 미만이면 {b['score']}")
        else:
            parts.append(f"{edge:g}{unit} 이상이면 {b['score']}")
    return " · ".join(parts)


# 2026-09-17 FIX-74: 사다리·산식·조합표가 기계 계산인 것처럼 적혀 있었다. **그 입력이 전부 사람 판단이다.**
# 어느 항목이 어떤 방식인지 문장에 박지 않고 `judgments.json` 의 `kind` 에서 읽는다.
# `kind` 는 사람이 **무엇을 적었는지**를 말한다 — 점수 자체인지, 판정 입력인지.
JUDGMENT_ROLES = {
    "score": "점수 자체",
    "criteria": "기준마다 통과 여부",
    "grade": "동맹과 적대 등급",
    "matrix": "두 축의 판정",
    "gate_inputs": "관문 입력",
    # 2026-10-08 규칙 v2.0: ① 은 채널과 네 질문을 판정한다.
    "lockin": "채널과 네 질문의 판정",
    # 2026-10-12 규칙 v2.1
    "survival": "층별 보유표와 AI 무관 매출 몫",
    "axes": "네 축의 재료와 칸",
    # 2026-10-14 규칙 v3.0
    "business": "사업마다 락인·가격·대체 공급과 구성 사업",
    "layer_paths": "층마다 세 경로의 칸",
    "layer_cp": "층마다 상대와 수익모델·모방·가속도",
    "holdings": "열한 층 보유표와 매출 줄",
    "alliance": "동맹 관계와 적대 전선",
}
# 사람이 매긴 것을 엔진이 어떤 장치로 환산하는지. 규칙의 산식 자체는 아래 `mode` 색인에 있고
# 여기서는 **판단과 점수 사이에 무엇이 끼어 있는지**만 한 마디로 적는다.
# 기준 사다리의 판정값과 조합표 칸이 화면에서 무엇으로 읽혀야 하는지. 규칙은 키만 들고 있다.
CRITERIA_WEIGHT_LABELS = {"pass": "통과", "partial": "부분 통과", "fail": "실패"}
MATRIX_AXIS_LABELS = {
    "small|no": "의존 작음/환류 없음", "small|yes": "의존 작음/환류 있음",
    "large|no": "의존 큼/환류 없음", "large|yes": "의존 큼/환류 있음",
}
CONVERSION_NOTES = {
    # 2026-10-08 규칙 v2.0: ① 판단이 `lockin` 일 때만 닿는다(옛 실행의 ① 은 점수 자체라 이 표를 읽지 않는다).
    "F1": "엔진은 회수 루프와 전환비용 중 높은 판정으로 기본 점수를 정하고 가격 실측·대체 공급·지속성 할인을 더해 0~5 로 자른다",
    "F3": "엔진은 그 결과를 사다리에 태워 칸을 고른다",
    # 2026-10-13: 규칙 v2.1 에서 ④⑧ 이 판정 입력 환산이 됐는데 이 표에 줄이 없어 방법 절에 두 항목 카드가 빠졌다(사용자 지적).
    "F4": "엔진은 수직계열화 축(보유표 칸 값의 합)과 다각화 축(AI 무관 매출 몫의 구간)을 각각 상한으로 자른 뒤 더한다",
    "F5": "엔진은 기본 3점에 동맹을 더하고 적대를 뺀다",
    "F7": "엔진은 그 조합을 표에서 찾아 칸을 고른다",
    "F8": "엔진은 고객·약정 축은 숫자로, 공급·지정학 축은 고른 칸으로 정하고 네 축 가운데 가장 낮은 칸을 점수로 쓴다",
}
# 사람이 정하는 **판단 입력**이 각각 무엇을 묻는지. ⑨ 의 뜻은 `calc_f9` 가 그 값을 읽어 무엇을
# 가르는지에서 가져왔고 이 절의 관문 설명과 같은 말을 쓴다. ⑦ 의 두 축은 `factors.F7.matrix` 의
# `small|no` 꼴 키가 가리키는 것이다.
JUDGMENT_INPUT_NAMES = {
    # ⑨ 관문 입력 — 첫째 관문부터 넷째 관문 순서다.
    "bep_retreat": "흑자 전환 시점을 뒤로 미뤘는지",
    "operating_result_reviewed": "영업손익이 흑자인지 적자인지",
    "fcf_trend": "잉여현금흐름 추세가 안정인지 나빠지는지",
    "buffer_erosion": "현금 완충이 깎이고 있는지",
    "direction_A": "적자 폭이 줄고 있다는 첫째 판정",
    "direction_B": "적자 폭이 줄고 있다는 둘째 판정",
    "coverage_comparable": "계약 수입과 약정을 견줄 수 있는지",
    "fcf_not_disclosed_reason": "현금흐름을 공시하지 않은 사유",
    # ⑦ 조합표의 두 축.
    "funding_dependent_share": "조달 의존 고객 비중",
    "own_money_returns": "자기 자금 환류",
    # ③ 사다리의 기준 넷. 이름은 `calc_qual` 의 대기 사유와 `rules.f3_ladder` 의 주석이 쓰는 말이다.
    "imitation": "모방불가",
    "revenue_model": "수익모델",
    "acceleration": "가속도",
    "door_closed": "문이 닫혔는지",
    # 2026-10-08 규칙 v2.0: ③ 가속도 지표 단계, ① 채널·네 질문·지속성 할인. 이름은 규칙 `factors.F1.questions`·
    # `channels.labels`·`factors.F3.acceleration_tiers` 와 `rules.md` 3절 ① 이 쓰는 말이다. AI 수익화는 점수 밖이라 넣지 않는다.
    "acceleration_tier": "가속도 지표 단계",
    "acceleration_growth_rates": "가속도 성장률 두 개",
    "channel_consumer": "소비자 채널",
    "channel_work": "업무 채널",
    "channel_trade": "거래 채널",
    "loop": "회수 루프",
    "switching": "전환비용",
    "substitutes": "대체 공급",
    "pricing": "가격 실측",
    "pricing_sustained_quarters": "가격 실측 지속 분기 수",
    "durability_discount": "지속성 할인",
}


def judgment_roles(ctx: Any) -> dict[str, list[str]]:
    """factor 별로 사람이 무엇을 적었는지 `judgments.json` 의 `kind` 를 세어 돌려준다.

    규칙의 `mode` 가 아니라 **실제 판단**을 본다. 규칙이 산식을 정해 두어도 그 산식에 들어가는 값을
    사람이 적었다면 그 점수는 사람 판단에서 나온 것이다.
    """
    out: dict[str, dict[str, int]] = {}
    for j in ctx.judgments:
        out.setdefault(j["factor"], {})
        out[j["factor"]][j["kind"]] = out[j["factor"]].get(j["kind"], 0) + 1
    return {f: sorted(k, key=lambda x: -out[f][x]) for f, k in out.items()}


def judgment_input_names(ctx: Any, factor: str) -> list[str]:
    """그 항목에서 사람이 정하는 입력이 무엇인지 `judgments.json` 의 `inputs` 키로 읽어 나열한다."""
    keys = {k for j in ctx.judgments if j["factor"] == factor for k in (j.get("inputs") or {})}
    # **이름표에 뜻이 있는 것만 내보낸다.** 없는 키를 그대로 쓰면 내부 코드가 화면에 실린다(FIX-73).
    order = list(JUDGMENT_INPUT_NAMES)
    return [JUDGMENT_INPUT_NAMES[k] for k in sorted(keys & set(order), key=order.index)]


# 2026-09-17 FIX-76 S2: 본문에 실리면 안 되는 **작업 메모** 표기. 결정 번호·과제 번호·이관 도구 이름·
# 내부 상태값이다. 출처 표기(`별표 A`)는 남긴다 — 읽는 사람이 원문을 찾아갈 수 있어야 한다.
_WORKNOTE_RE = re.compile(
    r"\s*(?:\(|（)?(?:C-\d+[^)）.]*|FIX-\d+[^)）.]*|HANDOVER[^)）.]*|carried_score|"
    r"pending_rule_decision|needs_rule_decision)(?:\)|）)?")


def strip_worknotes(text: str) -> str:
    """결정 번호·과제 번호·내부 상태값을 덜어 낸다. 남은 겹공백과 빈 괄호도 정리한다.

    원본이 자기 화면 배치를 가리키는 말(`↓ 판정 흐름은 바로 아래`)도 뗀다 — 우리 리포트에서는
    가리키는 것이 없어 틀린 말이 된다. `별표 A` 같은 **출처 표기는 남긴다.**
    """
    out = _WORKNOTE_RE.sub(" ", text)
    out = re.sub(r"[↓↑][^\n]*?(?:바로 아래|바로 위|아래에|위에)[^\n]*", "", out)
    out = re.sub(r"^\s*지표\s*—\s*", "", out)          # 카드에 제목이 따로 있어 겹친다
    out = re.sub(r"\(\s*[,·]?\s*\)", "", out)
    out = re.sub(r"\s*—\s*(?=[.,]|$)", "", out)
    out = re.sub(r"[ \t]{2,}", " ", out).strip(" ·,—\n")
    # 강조 표시가 홀수로 남으면 뒤가 통째로 굵게 나온다. 짝이 안 맞으면 마지막 하나를 뗀다.
    if out.count("**") % 2:
        out = out[::-1].replace("**", "", 1)[::-1]
    return out.strip(" ·,—")


_CONCEPTS: dict[str, Any] | None = None


def factor_concepts() -> dict[str, Any]:
    """사용자 원본 `02 9가지 factor 뜯어보기` 를 옮겨 둔 자료를 읽는다.

    2026-09-17 FIX-76: **이 항목이 무엇을 재는가**가 산출물에 통째로 빠져 있었다(사용자 지적).
    채점 기준·환산 방법과는 다른 층이라 섞지 않는다. 문장은 원본 그대로이고 여기서 짓지 않는다.
    """
    global _CONCEPTS
    if _CONCEPTS is None:
        import json
        path = Path(__file__).resolve().parents[2] / "scorecard" / "factor-concepts.json"
        _CONCEPTS = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"items": {}}
    return _CONCEPTS


def factor_concept(ctx: Any, fid: str) -> dict[str, Any]:
    """그 항목의 개념 설명. 지금 규칙과 달라진 자리에는 `stale`·`renamed` 가 붙어 있다."""
    item = dict(factor_concepts().get("items", {}).get(fid) or {})
    if not item:
        return {}
    # 2026-09-17 FIX-77: 원본의 그림 표시(`🆕`·`⚠️`)는 v1.5 안에서만 뜻이 서던 것이다.
    # 본문과 같은 규칙으로 밝히거나 뺀다.
    # 2026-10-06: 원본 문장은 파일에서 고치지 않고(사용자가 쓴 문장이다) `별표 X` 만 지금 규칙 이름으로 옮긴다.
    for key in ("definition", "question", "metrics"):
        if item.get(key):
            item[key] = rule_names(split_worknote(str(item[key]))[0])
    item["examples"] = [rule_names(split_worknote(str(x))[0]) for x in (item.get("examples") or [])]
    # 이름이 바뀌었으면 **지금 이름**을 제목으로 쓰고 원본 이름은 아래에 남긴다.
    now = str(ctx.rules.factor(fid)["label"])
    src = f"{item.get('mark', '')} {item.get('name', '')}".strip()
    if src.replace(" ", "") != now.replace(" ", ""):
        item["renamed"] = {"now": now, "source": src}
    else:
        item.pop("renamed", None)
    return item


def factor_criteria(ctx: Any, fid: str) -> list[str]:
    """그 항목을 **무엇을 보고 매기는지**를 규칙에서 읽는다.

    2026-09-17 FIX-75: 규칙 `note` 에 적힌 채점 기준(② 의 세 경로 이름, ① 의 부품형 상한,
    ④ 의 출하만 인정, ③ 의 기준 배점)이 산출물 어디에도 나오지 않아 **점수를 만드는 방식만 보이고
    무엇을 보고 매기는지는 보이지 않았다**(사용자 지적). 문장을 새로 짓지 않고 규칙 값을 옮긴다.
    """
    f = ctx.rules.factor(fid)
    out: list[str] = []
    # 2026-09-17 FIX-76 S2: 여기 규칙 `note` 를 그대로 실었더니 `HANDOVER 사다리`·`C-03 확정`·
    # `carried_score` 같은 **작업 메모**가 본문에 실렸다(사용자 지적). 기준은 **별표 원문**에서 가져오고
    # 규칙 `note` 는 감사 기록으로 보낸다.
    # 2026-10-08 규칙 v2.0: ① 락인은 원본 지표 문장(부품 상한을 담고 있다) 대신 규칙의 채널·네 질문·사다리를 싣는다.
    if f.get("mode") == "lockin":
        return lockin_criteria(f)
    # 2026-10-13 규칙 v2.1: ④⑧ 은 원본 지표 문장(사업 부문 수·자체 칩 출하 등) 대신 규칙의 보유표·네 축을 싣는다.
    if f.get("mode") == "survival":
        return survival_criteria(f)
    if f.get("mode") == "axes":
        return axes_criteria(f)
    # 2026-10-19 규칙 v3.0: 층·사업 단위 다섯 방식은 원본 지표 문장(① 부품 상한, ③ 통과점 0~3 등 옛 규칙) 대신 v3.0 판정 재료를 싣는다.
    if f.get("mode") in V3_CRITERIA:
        return V3_CRITERIA[f["mode"]](ctx.rules, f)
    # 2026-10-19 pilot9 출력 리뷰(N5): v3.0 ⑥ 카드가 원본 지표 문장('NTM PER … 이 둘만 점수에 개입')을 실어, 같은 카드의
    # '지금 규칙은 NTM 을 쓰지 않는다' 와 어긋났다. 층 규칙에서는 네 잣대와 트랙을 규칙 값에서 읽는다.
    if f.get("mode") == "parameters" and is_layered(ctx.rules):
        return f6_parameter_criteria(ctx.rules)
    metrics = (factor_concept(ctx, fid) or {}).get("metrics") or ""
    if metrics:
        out.append(strip_worknotes(metrics))
    cap = f.get("component_only_cap")
    # 같은 말이 `note` 에 이미 있으면 두 번 적지 않는다.
    if cap is not None and f"상한 {cap}" not in str(f.get("note", "")):
        out.append(f"소비자·업무 채널이 없는 부품형 회사는 이 항목의 상한이 **{cap}점**이다.")
    weights = f.get("criteria_weights")
    if weights:
        out.append("기준마다 " + " · ".join(
            f"{CRITERIA_WEIGHT_LABELS.get(k, k)} {v:g}점" for k, v in weights.items())
            + " 을 주고, 그 합으로 사다리 칸을 고른다.")
    ladder = f.get("ladder")
    if ladder:
        def _pts(step: dict[str, Any]) -> str:
            lo, hi = step["points"][0], step["points"][-1]
            return f"{lo:g}점" if lo == hi else f"{lo:g}~{hi:g}점"
        out.append("사다리는 " + " · ".join(f"{_pts(x)} → {x['score']}점" for x in ladder) + " 다."
                   + (" **맨 윗칸은 모방불가를 통과해야 열린다.**"
                      if any(x.get("requires_imitation_pass") for x in ladder) else ""))
    if f.get("score5_requires_door_closed"):
        out.append("최고점 5점은 사다리만으로 닿지 않는다 — **문이 닫혔는지**를 따로 통과해야 한다.")
    if f.get("score5_requires_generation_gap"):
        out.append("최고점 5점은 통과 수만으로 닿지 않는다 — **세대 격차**를 따로 채워야 한다.")
    if f.get("formula"):
        out.append(f"산식은 `{f['formula']}` 이고 동맹 A 는 "
                   + "·".join(f"{x:g}" for x in f.get("A_allowed", []))
                   + ", 적대 H 는 " + "·".join(f"{x:g}" for x in f.get("H_allowed", [])) + " 중 하나다.")
    if f.get("matrix"):
        out.append("조합표는 " + " · ".join(
            f"{MATRIX_AXIS_LABELS.get(k, k)} {v}점" for k, v in f["matrix"].items()) + " 다.")
    # **기준이 규칙에 없는 항목이 있다.** 비어 있다는 사실 자체가 읽는 사람에게 필요한 정보다.
    if not out:
        out.append("**이 항목은 규칙이 채점 기준을 적어 두지 않았다.** 범위와 점수를 만드는 방식만 정해져 "
                   "있어, 무엇을 보고 그 점수를 주었는지는 각 회사 카드의 근거 문장에서 읽어야 한다.")
    return out


def f6_parameter_criteria(rules: Any) -> list[str]:
    """⑥ 가격(네 잣대)을 무엇을 보고 매기는지. 잣대 이름·질문과 트랙별 잣대는 규칙 `policies.f6` 에서 읽는다."""
    p = rules.payload["policies"]["f6"]
    names = {**{k: v["label"] for k, v in p["parameters"].items()}, "P4": p["p4"]["label"]}
    marks = " · ".join(f"**{v['label']}**({v['question']})" for v in p["parameters"].values())
    tracks = " · ".join(f"{t['label']} {'·'.join(names[x] for x in t['parameters'])}" for t in p["tracks"].values())
    return [f"잣대는 {marks} 이고, **{p['p4']['label']}**({p['p4']['question']}) 판정으로 점수를 깎는다.",
            f"회사 종류마다 쓰는 잣대가 다르다 — {tracks}."]


def _v3_business_criteria(rules: Any, f: dict[str, Any]) -> list[str]:
    b = f["parts"]["B"]
    return ["**사업 나누기** — 공시된 매출 줄을 기본 단위로 쓰고, 같은 층 안이라도 고객 유형(소비자·업무·거래)이 다르면 나눈다. "
            "하나를 떠나면 다른 서비스의 실질적 편익도 잃는 연결이 근거로 확인될 때만 묶는다.",
            f"**A 락인**은 참여자 효과(다른 참여자 때문에 생기는 편익)와 전환비용 가운데 높은 쪽이다. **B 가격 실측**은 가격 변화 뒤 최근 "
            f"{b.get('sustained_quarters', 2)}개 분기 그 사업 매출이 1년 전 같은 분기보다 늘었는지다. **C 대체 공급**은 동급 대체재가 "
            "출하되는지와 독립 측정의 격차다. **D 시장 순위·E 점유율 방향**은 시장 정의표가 정한 조사기관 정기 자료의 순위와 1년 점유율 변화다.",
            f"AI 수익화가 '예'가 아닌 구성 사업은 최고 {f['ai_cap']['cap']}점이다. 미확인인 점수 부분은 그 부분 만점의 40% 로 센다."]


def _v3_paths_criteria(rules: Any, f: dict[str, Any]) -> list[str]:
    months = rules.payload["layers"]["time_window_months"]
    return ["**성능 도약**은 독립 측정에서 1위가 되고 2위가 그 수준에 오기까지의 격차(개월)다. 벤더 발표는 1차 근거가 아니고, 비교는 같은 "
            "하네스끼리만 한다.",
            f"**패러다임 적응**은 새 판에 맞춘 제품의 채택과 그 1년 배수다. **표준 선점**은 최근 {months}개월 안에 주요 회사가 새로 지원한 "
            "규격이 있을 때만 세고, 그 규격을 지원하는 주요 제품이 속한 층에서 센다.",
            "독립 측정이 없는 층은 (패러다임 적응 + 표준 선점) × 2 다."]


def _v3_cp_criteria(rules: Any, f: dict[str, Any]) -> list[str]:
    im = f.get("imitation") or {}
    return ["**별도 수익모델**은 상대가 내 방식을 따르면 상대 자신의 수입원이 무너지는가다. 그 상대가 지금 시장에 없으면 수익모델·모방 "
            "불가능성은 0 이다.",
            f"**모방 불가능성**은 나 말고 같은 방식을 이미 쓰는 회사 수로 가른다(없으면 최고 {im.get('blocked', 8)}, 한 곳이면 최고 "
            f"{im.get('conflict_pending', 5)}, 두 곳 이상이면 {im.get('copied', 0)}). **가속도**는 같은 정의의 AI 귀속 지표로 두 기간 성장 "
            "배수를 구해 나눈 값이다.",
            "진입 순서는 점수에 넣지 않는다. 늦게 들어왔다는 사실만으로는 점수가 없다."]


def _v3_holdings_criteria(rules: Any, f: dict[str, Any]) -> list[str]:
    layers = rules.payload["layers"]
    names = v3_layer_names(rules)
    cells = layers["cell_values"]
    cell_names = {"sold": "판매", "self": "자체 사용", "preparing": "준비 중", "none": "없음"}
    return [f"**열한 층 보유표** — 열한 층({' · '.join(names[k] for k in layers['order'])})마다 "
            + " · ".join(f"{cell_names.get(k, k)} {v:g}" for k, v in cells.items()) + " 으로 적는다. "
            f"AI 사슬 조건 층({' · '.join(names[k] for k in layers['ai_chain_conditional'])})은 그 칸이 AI 를 나를 때만 수직계열화에 센다.",
            "**매출 줄** — 공시 매출 줄의 최근 4개 분기 합을 층에 붙여 층 매출 몫을 낸다. ①②③ 은 이 몫으로 가중 평균한다.",
            "**AI 무관 매출**은 누가 왜 돈을 내는지로 가른다. 광고·소비자 기기·구독·기업용 소프트웨어처럼 AI 호황이 꺼져도 남는 수요다. "
            "금액은 알지만 AI 무관 여부를 모르는 줄은 그 금액의 40% 를 AI 무관으로 센다."]


def _v3_alliance_criteria(rules: Any, f: dict[str, Any]) -> list[str]:
    return ["**동맹**은 받은 것이 아니라 맺은 것을 센다. 조달과 동맹을 가르는 네 질문으로 거르고, 경쟁사 편입은 상대가 떠날 수 없을 때만 "
            "센다. 금액은 쓰지 않는다.",
            "**적대**는 진행 중인 규제 조사·소송·시장 차단만 센다. 비용형은 사업 구조를 건드리지 않는 벌금·조사이고, 구조형은 주요 고객이 곧 "
            "경쟁자이거나 사업의 정당성 자체를 겨냥한 적대다. 회사가 원고인 소송과 끝난 사건은 세지 않는다.",
            "긴장·구제 조치·구조형 여부가 미확인이면 나쁜 쪽에서 좋은 쪽으로 40% 간 값을 쓴다."]


V3_CRITERIA = {"business": _v3_business_criteria, "layer_paths": _v3_paths_criteria, "layer_cp": _v3_cp_criteria,
               "holdings": _v3_holdings_criteria, "alliance": _v3_alliance_criteria}


def lockin_criteria(f: dict[str, Any]) -> list[str]:
    """① 락인과 가격결정력을 무엇을 보고 매기는지. 문장의 값은 규칙 `factors.F1` 에서 읽는다(`rules.md` 3절 ①)."""
    channels = f.get("channels") or {}
    names = [str(channels.get("labels", {}).get(k, k)) for k in channels.get("keys") or []]
    ladder = f.get("ladder") or {}
    base = ladder.get("base_by_strength") or {}
    strength = " · ".join(f"{VERDICT_LABELS.get(k, k)} {v}" for k, v in base.items())
    out = [f"**실질 채널은 {'·'.join(names)} 셋이다.** 고객이 조직인 공급자(칩·파운드리·클라우드 인프라·기업 소프트웨어)는 "
           f"업무 채널로 본다. 매출·사용자 기여가 유의미한 채널만 세고, 셋 다 없으면 {channels.get('none_score', 0)}점이다. "
           "채널 유형만을 이유로 상한을 두지 않는다.",
           "**가장 강한 채널에 네 질문을 판정한다** — " + " · ".join(
               f"**{q.get('label', k)}**: {q.get('question', '')}" for k, q in (f.get("questions") or {}).items()) + "."]
    pricing = ladder.get("pricing_step") or {}
    subs = ladder.get("substitutes_step") or {}
    out.append(f"락인 강도는 회수 루프와 전환비용 중 높은 판정이다({strength}). 여기에 가격 실측 통과 {int(pricing.get('pass', 0)):+d} · "
               f"실패 {int(pricing.get('fail', 0)):+d}, 대체 공급 실패 {int(subs.get('fail', 0)):+d}, "
               f"지속성 할인 {int(ladder.get('durability_discount_step', -1)):+d} 을 더해 {f['range'][0]}~{f['range'][1]} 로 자른다. "
               f"**최고점은 가격 실측 통과가 있어야만 나오고**, 회수 루프와 전환비용이 둘 다 미확인이면 점수를 만들지 않는다.")
    cond = (f.get("durability_discount") or {}).get("condition")
    if cond:
        out.append(f"지속성 할인은 {cond}일 때 건다. 공급 부족에서 나온 가격결정력을 영구 해자로 읽지 않기 위한 장치다.")
    ai = (f.get("display_only_inputs") or {}).get("ai_monetized_in_channel")
    gate = (f.get("ladder") or {}).get("top_score_requires_ai_monetized")
    if ai and gate:
        # 2026-10-12 규칙 v2.1 첫 실행 출력 리뷰: v2.1 에서는 AI 수익화가 5점 조건이라 '점수에 들어가지 않는다' 는 문장이 틀렸다.
        out.append(f"**{ai.get('label', 'AI 수익화')}**({ai.get('question', '')})는 5점 조건이다. 가장 강한 채널 고객·매출의 과반이 AI 에 따로 "
                   "돈을 낸다는 공시 숫자와 AI 로 그 채널의 가격을 올렸다는 공시나 회사 1차 발표가 함께 있어야 '예'이고, '예' 가 아니면 "
                   f"① 은 최고 {gate['cap']}점이다.")
    elif ai:
        out.append(f"**{ai.get('label', 'AI 수익화')}**({ai.get('question', '')})는 점수에 들어가지 않고 표시만 한다. "
                   "같은 점수라도 AI 로 가격을 올려 받은 경우와 AI 없이 받은 경우를 가른다.")
    return out


def _band_list(bands: list[dict[str, Any]], fmt: Any) -> str:
    """`lower` 내림차순 구간표를 '문턱 이상 점수 · … · 그 아래 점수' 로 적는다."""
    return " · ".join(f"{fmt(b['lower'])} 이상 {b['score']:g}" if b.get("lower") is not None else f"그 아래 {b['score']:g}"
                      for b in bands)


def survival_criteria(f: dict[str, Any]) -> list[str]:
    """④ 호황 이후 비전을 무엇을 보고 매기는지(규칙 v2.1). 문장의 값은 규칙 `factors.F4` 에서 읽는다."""
    layers = f.get("layers") or {}
    labels = [str((layers.get("labels") or {}).get(k, k)) for k in layers.get("keys") or []]
    cells = f.get("cell_values") or {}
    cell_names = {"sold": "판매", "self": "자체 사용", "none": "없음", "preparing": "준비 중"}
    out = [f"**층별 보유표** — {' · '.join(labels)} 여섯 층마다 "
           + " · ".join(f"{cell_names.get(k, k)} {v:g}" for k, v in cells.items()) + " 으로 적는다. "
           + str(f.get("cell_value_note", ""))]
    if layers.get("model_vs_app"):
        out.append(f"모델 층과 응용 층은 {layers['model_vs_app']}")
    out.append(f"**수직계열화 축**은 보유표 칸 값의 합이고 상한 {f['vertical_cap']:g} 이다. **다각화 축**은 AI 무관 매출 몫의 구간"
               f"({_band_list(f.get('non_ai_share_tiers') or [], lambda x: f'{x:.0%}')})이고 상한 {f['diversification_cap']:g} 이다. "
               f"두 축을 더해 {f['range'][0]}~{f['range'][1]} 가 된다. " + str(f.get("non_ai_share_note", "")))
    if f.get("comparison_group"):
        # 규칙 문장에 든 내부 키 이름은 화면에 싣지 않는다.
        out.append(f"비교 그룹은 {str(f['comparison_group']).replace('(primary_layer)', '')}")
    if f.get("double_count_rule"):
        out.append(str(f["double_count_rule"]))
    return out


def axes_criteria(f: dict[str, Any]) -> list[str]:
    """⑧ 비대칭 의존을 무엇을 보고 매기는지(규칙 v2.1). 문장의 값은 규칙 `factors.F8` 에서 읽는다."""
    names = f.get("axis_labels") or {}
    ladder = f.get("ladder") or {}
    out = [f"**{' · '.join(str(names.get(k, k)) for k in f.get('axes') or [])} 네 축**을 본다. "
           + str(f.get("combine_note", "")),
           "사다리는 " + " · ".join(f"**{k}** {v}" for k, v in ladder.items()) + "."]
    cust = f.get("customer") or {}
    if cust:
        out.append(f"**고객 축**은 {cust.get('share', '')}으로 잰다({_band_list(cust.get('bands') or [], lambda x: f'{x:.0%}')}). "
                   f"전용 자산·약정이면 {cust['dedicated_majority']['lower']:.0%} 이상 {cust['dedicated_majority']['score']} · "
                   f"{cust['dedicated_nearly_all']['lower']:.0%} 이상 {cust['dedicated_nearly_all']['score']} 이다. "
                   + str(cust.get("dedicated_note", "")))
    com = f.get("commitment") or {}
    if com:
        out.append(f"**약정 축**은 {com.get('multiple', '')}이다({_band_list(com.get('bands') or [], lambda x: f'{x:g}배')}). "
                   + str(com.get("scope_note", "")) + " " + str(com.get("display_note", "")))
    sup = f.get("supply") or {}
    if sup:
        out.append(f"**공급 축**은 {sup.get('rung_choice', '')} " + str((sup.get("layers_none_floor") or {}).get("rule", "")))
    geo = f.get("geopolitics") or {}
    if geo:
        out.append(f"**지정학 축**은 {geo.get('rung_choice', '')}")
    st = f.get("statuses") or {}
    if st:
        out.append("축의 상태는 " + " · ".join(str(v) for v in st.values())
                   + f" 이다(기본값 {f.get('unknown_default')}). " + str(f.get("unknown_default_note", "")))
    return out


def method_sections(ctx: Any, results: dict[str, Any]) -> list[tuple[str | None, list[str]]]:
    """방법 절을 **항목별로 갈라** 돌려준다. `(factor_id, 문장들)` 이고 `None` 은 여러 항목에 걸치는 문단이다.

    2026-09-17 FIX-67 전면 재작성 → FIX-68·69 정정. **문장이 규칙을 잘못 말하지 않게** 숫자와 칸 수를
    규칙·계산 코드에서 읽어 쓴다(FIX-69 L1). 결정 번호는 문장에서 빼 `관련 결정` 줄로 보낸다.
    2026-09-17 FIX-75: 평평한 목록이라 어느 문장이 어느 항목 것인지 읽는 사람이 알 수 없었다.
    """
    # 2026-10-14 규칙 v3.0: 아래 문장은 v2.x 의 구간표·칸 수를 전제로 한다. 층 정의가 있는 규칙은 v3.0 방법 절을 쓴다.
    if is_layered(ctx.rules):
        return method_sections_v3(ctx, results)
    from .calc_f9 import G4_MISSING_DOWNGRADE_STEP, _coverage_step, _runway_step
    f9 = ctx.rules.payload["policies"]["f9"]
    f6p = ctx.rules.payload["policies"]["f6"]
    floor = f9_policy(ctx, "floor")
    bep = f9_policy(ctx, "g1_bep_retreat_score")
    keep = f9_policy(ctx, "g3_runway_keep_years")
    one_step = f9_policy(ctx, "g3_runway_one_step_years")
    cover = f9_policy(ctx, "g4_coverage_keep")
    tol = f6p["boundary_tolerance"]
    runway_mid = _runway_step((float(keep) + float(one_step)) / 2, ctx.rules)
    runway_deep = _runway_step(float(one_step) / 2, ctx.rules)
    coverage_short = _coverage_step(float(cover) / 2, ctx.rules)
    population_count = int(results["population"]["scored"]) + len(results["population"]["incomplete"])
    newly_listed_count = sum(
        1 for company in results["companies"]
        if (((company.get("factors") or {}).get("F6") or {}).get("calc") or {}).get("track") == "listed_newly"
    )
    bep_retreat_count = sum(
        1 for company in results["companies"]
        if any(
            step.get("gate") == "G1" and str(step.get("band", "")).startswith("BEP 후퇴")
            for step in ((((company.get("factors") or {}).get("F9") or {}).get("calc") or {}).get("path") or [])
        )
    )
    f6_judgment_count = len({j["company_id"] for j in ctx.judgments if j["factor"] == "F6"})
    bands = f9["g1_bands_proposed"]
    deep = min(b["score"] for b in bands)
    mid = next((b for b in bands if b["score"] == deep + 1), None)
    shallow = next((b for b in bands if b["score"] == deep + 2), None)
    params = f6p["parameters"]
    # 2026-09-17 FIX-72 M1: 신규 상장 트랙은 P3 를 분기 대 전년 동기 분기로 잰다. 판정 기준도 규칙에서 읽는다.
    newly = f6p["tracks"].get("listed_newly") or {}
    newly_params = newly.get("parameters") or []
    newly_by_basis = "period_basis" in str(newly.get("select", ""))
    newly_names = [rc_name for pid, rc_name in F6_PARAM_LABELS.items() if pid in newly_params]
    p4 = f6p["p4"]
    nonop = next(c for c in p4["conditions"] if c["id"] == "nonop_share")
    # 비상장 승격 조건 — 실측만 받는 제한이 있는지 규칙에서 읽는다(FIX-69 H2).
    pc = f6p["private_correction"]
    growth_cond = next((c for c in pc["conditions"] if c["id"] == "arr_growth"), {})
    actual_only = "actual" in (growth_cond.get("accepted_kinds") or [])
    # C-16 이 판정 불가를 어떻게 처리하는지(FIX-69 H1).
    c16 = next((r["choice"] for r in ctx.run.get("decisions", []) if r["id"] == "C-16"), None)
    # 2026-09-17 FIX-71 R3: `한 칸` 이 박혀 있어 `_g4` 의 감점과 서로를 읽지 않았다. 코드에서 읽는다.
    c16_text = (_steps(G4_MISSING_DOWNGRADE_STEP) if c16 == "downgrade" else
                "그대로 둔다" if c16 == "hold" else "아직 정해지지 않아 점수를 만들지 않는다")
    # 2026-09-17 FIX-70: 첫째 관문에서 막힌 뒤 계산한 값을 점수에 넣는지(C-05). 선택을 읽어 쓴다.
    c05 = next((r["choice"] for r in ctx.run.get("decisions", []) if r["id"] == "C-05"), None)
    c05_text = ("**이번 실행은 그 값을 점수에 반영한다.**" if c05 == "apply" else
                "**이번 실행은 그 값을 기록만 하고 점수에 넣지 않는다.**" if c05 == "diagnose_only" else
                "**점수에 넣을지가 정해지지 않아 그 회사는 점수를 만들지 않는다.**")

    f6 = ([
        "**⑥ 가격은 지금 값이 비싼지를 본다.** 상장사는 아래 잣대를 각각 재서 더하고, 마지막에 입력을 "
        "믿을 수 있는지로 한 칸을 조정한다.",
        # 2026-09-17 FIX-74: 아홉 항목 가운데 사람 판단을 거치지 않는 것이 이 하나뿐이라는 사실이
        # 어디에도 적혀 있지 않았다. 판단 기록에 남은 비상장 점수를 이번 규칙이 쓰지 않는 것도 함께 적는다.
        "  - **아홉 항목 가운데 사람이 판단을 적지 않는 것은 이 항목 하나뿐이다.** 여기 들어가는 값은 모두 "
        "등록된 관측이고, 어느 회사가 어떤 잣대를 받는지도 관측의 기간 단위가 정한다."
        + (f" 판단 기록에는 비상장 {_count(f6_judgment_count)} 곳의 점수가 남아 있지만 **이번 규칙은 그 점수를 쓰지 않고 관측에서 "
           "다시 계산한다.**" if ctx.rules.f6_mode == "parameters" and any(
               j["factor"] == "F6" for j in ctx.judgments) else ""),
        f"  - **PER** — 시가총액을 최근 1년 순이익으로 나눈다. {_band_text(params['P1']['bands'], '배')}.",
        f"  - **EV/매출** — 시가총액에서 순현금을 뺀 값을 최근 1년 매출로 나눈다. {_band_text(params['P2']['bands'], '배')}.",
        f"  - **매출 성장** — 최근 1년 매출을 그 전 1년과 견준다. "
        + " · ".join(f"{b['lower']:.0%} 이상이면 {b['score']}" if b.get("lower") is not None else f"그 아래는 {b['score']}"
                     for b in params["P3"]["bands"]) + ". "
        + ("**아래 신규 상장 트랙에서는 1년치가 없어 가장 최근 분기를 전년 같은 분기와 견준다.** "
           "구간은 같은 것을 쓴다." if "P3" in newly_params else ""),
        f"  - **입력 신뢰도** — 앞의 것들을 더한 값에서 한 칸을 더 깎는 자리다. **영업외 손익의 크기가** 세전이익의 "
        f"{float(nonop['threshold']):.0%} **이상**이거나(마이너스 쪽으로 큰 경우도 걸린다), 최근 1년이 아닌 기간"
        "(회계연도 값이나 전년 동기 대비 분기 값)을 썼거나, 비교할 전년이 없거나, 자료가 너무 오래됐을 때 걸린다."
        + (f" 여러 개가 걸려도 {_count(p4['cap_steps'])} 칸까지만 깎는다."
           if int(p4["cap_steps"]) else " 다만 이번 규칙에서는 이 자리로 깎지 않는다."),
        "  - **다만 상장한 지 얼마 안 돼 전년 1년치 매출을 복원할 수 없는 회사는 "
        + "·".join(newly_names) + " 둘로만 소계를 낸다.** PER 은 재지 않고, 매출 성장은 앞서 적은 대로 "
        f"분기끼리 견준다. 이번 {population_count}개사 중 {_count(newly_listed_count)} 곳이 그 경우다."
        + (" 어느 회사가 여기 드는지는 상장 시점이 아니라 **그 회사 매출 관측이 어느 기간 단위인지**로 가른다."
           if newly_by_basis else ""),
        f"  - 구간 경계에서 {tol:.0%} 안에 든 값에는 표시를 달지만 **점수는 바꾸지 않는다.**",
        # 2026-09-18 FIX-79 S1: 상장사 카드마다 같은 경고로 찍히던 것을 여기 한 번만 적는다.
        *(["  - **EV/매출의 순현금은 아직 확정되지 않은 작업 정의로 잰다.** 사용자 원본 값에서 거꾸로 세운 "
           "정의라, 정의가 확정되면 EV/매출을 다시 계산한다. 상장사 전부에 해당하는 사정이라 기업 카드에는 "
           "적지 않는다."] if (f6p.get("net_cash") or {}).get("status") == "working_definition" else []),
        # 2026-09-17 FIX-71 R1: 한 문단 안에서 `매출` 이 세 가지를 가리켰다(P2 의 매출 · P3 의 매출 · ARR).
        "  - **비상장사는 다르게 본다.** 기업가치를 **연 매출**로 나눈 배수 하나로 점수를 내고, "
        "**연 매출 성장**과 자본 효율이 **둘 다** 좋을 때만 한 칸 올려 준다. "
        + ("여기서 성장을 재는 값은 매출액이 아니라 **연간 반복 매출(ARR)** 이고, **실제로 거둔 ARR 만 센다** — "
           "최근 실적을 열두 달로 늘려 잡은 런레이트는 받지 않아, 수치가 기준을 넘어도 그것이 런레이트면 "
           "올려 주지 않는다. " if actual_only else " ")
        + "이 배수는 상장사의 PER과 직접 견줄 수 없는 수치다.",
    ] if ctx.rules.f6_mode == "parameters" else [
        "**⑥ 가격은 지금 값이 비싼지를 본다.** 상장사는 예상 PER 구간으로, 비상장사는 배수를 계산하되 점수는 정성 예외로 정한다.",
    ])
    # 2026-10-12 규칙 v2.1 첫 실행 재무 계산 리뷰: 위 문장은 P1 PER·P3 매출 성장·비상장 한 칸 승격을 적어 v2.1 계산과 달랐다.
    # 규칙이 성장 조정 P1 을 선언하면 그 산식·이익 조정·비상장 성장 조정 배수를 규칙 값에서 읽어 적는다.
    if ctx.rules.f6_mode == "parameters" and (params.get("P1") or {}).get("growth_adjusted"):
        f6 = _f6_growth_adjusted_lines(ctx, f6p, params, nonop, p4, tol, newly_names, newly_params, newly_by_basis,
                                       population_count, newly_listed_count, f6_judgment_count)

    g1 = [
        "**⑨ 적자 깊이는 관문 네 개를 차례로 지난다.** 앞 관문의 결과에 따라 뒤 관문이 달라진다.",
        "  - 관문을 지나면 다음 관문으로 간다. 관문마다 깎인 것을 더한 값이 이 항목의 점수다.",
        # 2026-09-17 FIX-74: 관문을 수치로만 지나는 것처럼 읽혔다. 관문마다 사람이 정한 값이 함께 들어간다.
        "  - **이 항목은 관측 수치만으로 나오지 않는다.** 재무 수치와 함께 **사람이 정한 값이 관문마다 들어간다.** "
        "판단 기록에 등록된 것은 " + " · ".join(f"`{x}`" for x in judgment_input_names(ctx, "F9")) + " 다. "
        "그래서 아래 구간과 칸 수는 기계가 정하지만, **그 구간에 들어갈 값 가운데 일부는 사람이 정한 것**이다.",
        "  - **앞 관문에서 잴 것이 없으면 뒤 관문을 건너뛴다.** 기업 카드에는 `생략` 으로 나온다. "
        "현금흐름을 공시하지 않아 한 해 소진액을 알 수 없으면 런웨이를 계산할 방법이 없는 경우가 그것이다.",
        "  - **첫째 관문은 본업이다.** 최근 1년 영업손익으로 판정한다.",
        f"    - 회사가 흑자 전환 시점을 뒤로 미뤘다고 밝히면 이 항목은 최저점 {bep} 를 준다. 채점규칙 원문이 손실 폭과 "
        "**무관한 독립 조건**으로 적어 놓았다. 그래서 손실이 얕아도, 영업이익이 나고 있어도 최저점이 된다. "
        f"**이 처리가 맞는지는 2026년 11월에 다시 본다.** 이번 {population_count}개사 중 이 조항이 걸린 회사는 "
        + ("없다." if bep_retreat_count == 0 else f"{_count(bep_retreat_count)} 곳이다."),
        "    - 다만 비상장사가 영업손익을 아예 공시하지 않으면 이 조항을 쓰지 않고 비상장사용 경로로 보낸다. "
        "공시 의무가 없어 못 본 것을 적자로 셀 수는 없기 때문이다.",
        "    - 그 밖에는 영업손익률로 나눈다. "
        + (f"{shallow['min_margin']:.0%} 까지의 손실은 {shallow['score']}, " if shallow else "")
        + (f"{mid['min_margin']:.0%} 까지는 {mid['score']}, " if mid else "")
        + f"그보다 깊으면 {deep} 다. 영업이익이 나면 이 관문을 통과한다.",
        f"  - **둘째 관문은 현금이다.** 최근 1년 잉여현금흐름을 본다. 흑자이고 추세가 안정이면 "
        f"{_steps(f9['g2_fcf_positive_stable'])}. 흑자라도 나빠지고 있으면 {_steps(f9['g2_fcf_positive_deteriorating'])}. "
        f"마이너스면 {_steps(f9['g2_fcf_negative'])}. 비상장사가 공시하지 않으면 "
        f"{_steps(f9['g2_private_not_disclosed'])}.",
        f"  - **셋째 관문은 런웨이다.** 현금과 조건이 확인된 확정 미인출 여신을 더해 한 해 소진액으로 나눈다. "
        f"{keep:g}년 이상이면 {_steps(0)}. {one_step:g}년 이상 {keep:g}년 미만이면 {_steps(runway_mid)}. "
        f"{one_step:g}년 밑이면 {_steps(runway_deep)}. 여기서도 경계 {tol:.0%} 안은 표시만 한다. "
        "**앞 관문에서 현금흐름이 흑자로 판정되면 이 관문에 닿지 않는다** — 버틸 기간을 물을 일이 없기 때문이다.",
        f"  - **넷째 관문은 약정 커버리지다.** 계약으로 확보한 수입을 갚기로 한 약정으로 나눈다.",
        f"    - 숫자가 둘 다 있으면 {cover:g}배 이상일 때 {_steps(0)}. 그 아래면 {_steps(coverage_short)}.",
        "    - 기간이나 범위가 서로 달라 견줄 수 없으면 숫자를 만들지 않는다.",
        f"    - **회사가 공시하지 않았다는 것이 확인되면** 숫자가 없어도 {c16_text}. 이 처리는 아직 확정되지 않은 "
        "규칙이고 이번 실행에서 고른 선택이다.",
        "    - 다만 **우리가 수집하지 못했거나 미공시인지 확인되지 않은 경우**는 여기로 보내지 않고 자료 대기로 "
        "남긴다. 수집 공백을 기업의 위험으로 바꾸지 않기 위해서다.",
        f"  - 이 항목의 최저점은 {floor} 이며 그보다 더 내려가지 않는다.",
        f"    - 적자로 판정돼도 **적자 폭이 줄고 있다는 판정이 둘 다 서면 {_count(f9['g1_direction_relief_step'])} 칸을 "
        f"되돌려 준다**(되돌려도 {f9['g1_direction_relief_cap']} 보다 위로는 못 간다). 이번 실행에서는 그 판정이 "
        "서지 않아 점수가 바뀐 회사가 없다. 기업 카드에는 `방향 완화` 로 나온다.",
        "  - **첫째 관문에서 막힌 회사는 둘째 관문을 건너뛰고 셋째·넷째만 따로 계산한다.** 본업이 이미 "
        "적자로 판정됐으므로 현금흐름의 방향을 다시 묻지 않는다. 기업 카드에는 `진단` 으로 나온다. "
        + c05_text
        + " 기록만 남기는 쪽도 선택지에 있고 **어느 쪽이 맞는지는 아직 정해지지 않았다.** "
        "다만 이미 최저점이면 더 내려갈 곳이 없어 계산하지 않는다.",
        "  - **아직 정하지 못한 것이 셋이다.** 수치가 정확히 0 일 때 어떻게 볼지, 현금 완충이 깎이는 속도를 "
        "어떻게 셀지, 현금흐름 추세의 안정과 악화를 기계가 어떻게 가를지다.",
    ]

    # 2026-09-17 FIX-74: 사다리·산식·조합표를 기계 계산처럼 적고 ①④⑧ 만 판단인 것처럼 갈라 놓았다.
    # **실제로는 일곱이 전부 사람 판단에서 나온다.** 어느 항목이 어느 쪽인지 `kind` 를 세어 읽는다.
    roles = judgment_roles(ctx)
    # ⑥ 은 판단 기록에 점수가 남아 있어도 이번 규칙이 관측에서 다시 계산한다(`compute_private` 가
    # 그 판단을 무시하고 경고만 남긴다). 판단 파일에 있다는 것과 그 점수가 쓰였다는 것은 다르다.
    ignored = {"F6"} if ctx.rules.f6_mode == "parameters" else set()
    judged = [f for f in FACTOR_LABELS if f in roles and f not in ignored and f != "F9"]
    plain = [f for f in judged if roles[f][0] == "score" and f != "F2"]
    converted = [(f, roles[f][0]) for f in judged if roles[f][0] != "score"]
    judged_company_sets = [
        {j["company_id"] for j in ctx.judgments if j["factor"] == fid}
        for fid in judged
    ]
    judged_company_count = len(set.intersection(*judged_company_sets)) if judged_company_sets else 0

    def _names(ids: list[str]) -> str:
        return " · ".join(factor_label(ctx.rules, f) for f in ids)

    def carried_note(fid: str) -> str:
        """같은 항목 안에서 판정 입력이 남지 않아 숫자만 넘어온 회사가 있으면 그 수를 적는다."""
        n = sum(1 for j in ctx.judgments if j["factor"] == fid and j["kind"] == "score")
        return (f" 다만 {_count(n)} 곳은 그 판정이 남아 있지 않아 **점수 숫자만 넘어왔고** 엔진이 "
                "다시 환산하지 못한다." if n else "")

    overview = [
        f"**{_names(judged)} {_count(len(judged))} 항목은 모두 사람 판단에서 나온다.** 판단 기록을 세어 보면 "
        f"이번 실행 {population_count}개사 "
        + ("전부가" if judged_company_count == population_count else f"중 {_count(judged_company_count)}곳이")
        + " 이 항목들에 사람이 적은 판단을 입력으로 갖는다. **사다리·산식·조합표는 사람이 매긴 것을 "
        "정해진 표로 환산하는 장치이지 판단을 대신하는 것이 아니다.** 그래서 이 항목들은 모두 점수보다 근거 "
        "문장을 읽어야 한다. 항목마다 사람이 무엇을 적고 엔진이 무엇을 했는지는 아래 각 칸에 적는다.",
    ]
    # 2026-09-17 FIX-75: 문장이 어느 항목 것인지 표시가 없어 한 덩어리로 읽혔다(사용자 지적).
    # 항목마다 갈라 두고 `method_lines` 는 이것을 펴서 돌려준다 — 초안과 HTML 이 같은 원천을 쓴다.
    scored = {f: [f"사람이 **{JUDGMENT_ROLES['score']}**를 적는다. 환산할 산식이 아예 없어 적힌 점수가 "
                  "그대로 이 항목의 점수가 된다. **점수보다 근거 문장을 읽어야 한다.**"] for f in plain}
    for f, kind in converted:
        if f not in CONVERSION_NOTES:
            continue
        inputs = judgment_input_names(ctx, f)
        scored[f] = [f"사람이 **{fix_josa(JUDGMENT_ROLES[kind], '', '을')}** 정하고"
                     + (f"({' · '.join(inputs)})" if len(inputs) > 1 else "")
                     + f", {CONVERSION_NOTES[f]}." + carried_note(f)]
    # 2026-09-17 FIX-71 N3: 규칙이 정한 방식과 이번 실행에서 실제로 쓴 방식을 함께 드러낸다.
    f2_judged = {j["company_id"] for j in ctx.judgments if j["factor"] == "F2"}
    f2_carried = {j["company_id"] for j in ctx.judgments if j["factor"] == "F2" and j["kind"] == "score"}
    f2_rule = (
        "규칙은 조건을 몇 개 통과했는지 세어 점수로 바꾸도록 "
        f"정해 두었다({', '.join(f'{k}개 {v}점' for k, v in sorted(ctx.rules.factor('F2')['path_mapping'].items()))}, "
        "최고점은 통과 수만으로 닿지 않고 세대 격차를 따로 채워야 한다)."
    )
    # 2026-10-08 규칙 v2.0: 세대 격차를 시간으로 정하고 벤더 발표만 있는 성능 주장은 부분 통과로 계산한다. 규칙 키가 있을 때만 적는다.
    gap = ctx.rules.factor("F2").get("generation_gap_months") or {}
    if gap:
        part = (gap.get("by_company_type") or {}).get("부품")
        f2_rule += (f" 세대 격차는 세 축 가운데 두 축 이상에서 독립 측정 1위이고 2위가 그 수준에 도달하는 데 "
                    f"{gap.get('default')}개월" + (f"(칩·파운드리는 대량 출하 기준 {part}개월)" if part else "")
                    + " 이상 걸린 경우다.")
    if ctx.rules.factor("F2").get("leap_requires_independent_measurement"):
        f2_rule += " 벤더 발표만 있는 성능 주장은 통과로 적어도 성능 도약 부분 통과로 계산한다."
    if f2_carried:
        if f2_carried == f2_judged:
            execution = (
                "**이번 실행에서는 규칙 방식으로 계산하지 않았다.** "
                f"② 판단 {len(f2_carried)}개사 모두 어느 경로를 통과했는지 판정 입력이 기록돼 있지 않아 "
                "사람이 매긴 점수를 그대로 쓴다."
            )
        else:
            execution = (
                "**이번 실행에서는 두 방식이 함께 쓰였다.** "
                f"② 판단 {len(f2_judged)}개사 중 {len(f2_carried)}곳은 어느 경로를 통과했는지 판정 입력이 "
                f"기록돼 있지 않아 사람이 매긴 점수를 그대로 썼고, 나머지 {len(f2_judged - f2_carried)}곳은 경로 판정을 "
                "입력으로 규칙 방식에 따라 계산했다."
            )
        scored.setdefault("F2", []).append(
            f"{execution} {f2_rule} 카드의 ② 점수를 보고 통과 수를 거꾸로 셈하면 안 된다.")
    else:
        scored.setdefault("F2", []).append(f2_rule)
    scored["F6"] = f6
    scored["F9"] = [c04_line(ctx)] + g1
    common = [
        "**모르는 값을 0 으로 바꾸지 않는다.** 자료가 없으면 그 항목은 점수를 만들지 않고 대기 상태로 남으며, "
        "그 회사는 공식 순위에서 빠진다. **예외가 하나 있다** — 런웨이를 잴 때 미인출 여신이 확인되지 않으면 "
        "0 으로 센다. 완충은 확인된 것만 세기로 했기 때문이고, 없는 여신을 있다고 보지 않으려는 처리다.",
    ]
    return ([(None, overview)]
            + [(f, scored[f]) for f in FACTOR_LABELS if scored.get(f)]
            + [(None, common)])


def method_lines(ctx: Any, results: dict[str, Any]) -> list[str]:
    """방법 절의 문장을 한 줄씩 편 목록. 절 경계를 모르는 쪽(초안 본문)이 쓴다."""
    return [line for _fid, lines in method_sections(ctx, results) for line in lines]


def conflict_lines(ctx: Any) -> list[str]:
    """이해상충과 제3자 재검토 약속. 2026-09-16 FIX-55 2단계(4차 리뷰 A 분담): 재검토 대상·시점·발동 조건이 산출물 어디에도 없었다.

    문장을 손으로 적지 않고 출처·규칙에서 읽는다 — 규칙이 바뀌면 이 절도 따라 바뀌어야 한다.
    """
    out = []
    # 2026-09-16 FIX-56 1단계(5차 리뷰 B): 문구 집합의 크기를 세어 문구가 같은 두 출처가 하나로 합쳐졌다(6건 → 5종).
    # 읽는 사람이 세고 싶은 것은 **표기된 출처의 수**이므로 출처 건수로 센다.
    flagged = [s for s in ctx.sources.get("items", []) if s.get("conflict_of_interest")]
    if flagged:
        private_count = sum(1 for cid in ctx.run["companies"] if not ctx.companies[cid]["listed"])
        out.append(f"**이해상충** — 이 채점표는 Anthropic 이 만든 Claude 가 작성했고 Anthropic 이 채점 대상에 들어 있다. 이해상충이 표기된 출처가 "
                   f"{len(flagged)}건이고 문장은 References 의 각 출처 줄에 있다. 비상장 {private_count}사의 수치는 회사 자체 발표(이해당사자 1차 자료)에서 온다.")
    # 2026-09-16 FIX-56 2단계(5차 리뷰 D low): 전에는 `비 Claude` 가 든 긴장을 통째로 세어 **권장까지 약속으로** 읽혔다.
    # 이제 긴장이 스스로 선언한 갈래(third_party_recheck)를 읽는다.
    tensions = sorted((ctx.rules.payload.get("open_tensions") or []), key=lambda x: x["id"])
    by_kind: dict[str, list[dict[str, Any]]] = {}
    # 2026-09-17 FIX-62: 해소된 긴장은 아직 남은 약속이 아니다. 건수에서 빼되 이행된 사실은 아래에 따로 적는다.
    done = [t for t in tensions if t.get("status") == "resolved"]
    for t in tensions:
        kind = t.get("third_party_recheck")
        if kind and t.get("status") != "resolved":
            by_kind.setdefault(kind, []).append(t)

    # 2026-09-18 FIX-80 S3: `TEN-RC-02(anthropic.F1, 2026-11)` 처럼 번호로 적어 무엇을 다시 보는지 읽히지
    # 않았다. 긴장의 제목과 시점을 말로 적는다. 번호와 판단 ID 는 감사 기록의 `다시 볼 것` 표에 있다.
    def _ids(items: list[dict[str, Any]], scope_key: str | None = None) -> str:
        return " · ".join(f"{str(t.get('subject') or t['id']).rstrip('. ')} — {t['recheck_at']} 에 다시 본다"
                          for t in items)

    committed = by_kind.get("committed") or []
    if committed:
        out.append(f"**제3자 재검토 약속**(규칙 파일 긴장 목록) — 비 Claude 세션 재판정이 **확정**된 긴장 {len(committed)}건: {_ids(committed)}.")
    partial = by_kind.get("partial") or []
    if partial:
        out.append(f"  - **일부만 확정** {len(partial)}건 — {_ids(partial, 'third_party_scope')}. 이 가운데 일부 판단만 "
                   "비 Claude 세션이 보고, 나머지는 재채점 때 판단자가 본다.")
    recommended = by_kind.get("recommended") or []
    if recommended:
        out.append(f"  - **권장일 뿐 약속이 아닌 것** {len(recommended)}건 — {_ids(recommended)}. "
                   "규칙이 `비 Claude 세션 권장` 으로 적은 자리이고 재판정자를 정해 두지 않았다.")
    if done:
        out.append(f"  - **이미 해소된 긴장** {len(done)}건 — " +
                   " · ".join(f"{str(t.get('subject') or t['id']).rstrip('. ')} — {t['resolved_at']} 에 결론이 났다"
                              for t in done) +
                   ". 재판정이 끝나 남은 약속에서 뺐다. 결론은 규칙 `open_tensions` 의 `resolution` 에 있다.")
    c03 = next((d for d in ctx.rules.payload.get("decisions", []) if d["id"] == "C-03"), None)
    recheck = (c03 or {}).get("pending_recheck") or {}
    if recheck:
        # 2026-09-17 FIX-78 S3: `HANDOVER 120행`·`pending_recheck` 가 그대로 실렸다. 출처는 문서 이름으로
        # 적고 행 번호와 내부 상태값은 감사 기록으로 보낸다.
        what = source_names(str(recheck.get("what", "")))
        trigger = source_names(str(recheck.get("trigger", "")))
        when = source_names(str(recheck.get("when", "")))
        out.append(f"  - anthropic ②5 재검토 — {what} 시점 {when} · 발동 조건 `{trigger}` "
                   "(C-03 이 재검토 대기로 걸어 둔 항목이다). 이번 실행은 이 판단을 재판정하지 않았다.")
    return out


def recheck_promise_lines(ctx: Any) -> list[str]:
    """감사 기록에 싣는 제3자 재검토 약속(conflict_lines 에서 이해상충 고지를 뺀 나머지)."""
    return [line for line in conflict_lines(ctx) if not line.startswith("**이해상충**")]


def limitations(ctx: Any) -> list[str]:
    """2026-09-15 FIX-54 1단계 S4: 한 줄 경고로만 있던 한계를 짧은 절 하나로. 문장은 규칙 파일에서 읽는다."""
    out = []
    f6 = ctx.rules.payload.get("policies", {}).get("f6") or {}
    cond = {c["id"]: c for c in ((f6.get("p4") or {}).get("conditions") or [])}.get("nonop_share") or {}
    sv = cond.get("stored_vs_recomputed") or {}
    if sv:
        ex = sv.get("exceptions") or {}
        explained = "; ".join(f"{k} — {v}" for k, v in (ex.get("explained") or {}).items()) or "없음"
        unexplained = "; ".join(f"{k} — {v}" for k, v in (ex.get("unexplained") or {}).items()) or "없음"
        # 2026-09-17 FIX-67: 내부 상태값(`resolved_stored_was_right`)과 번호를 그대로 찍던 것을 풀어 쓴다.
        out.append("**원자료 표의 `영업외 비중` 열은 점수에 쓰지 않는다.** 그 열은 사용자 원본 값이고, "
                   "입력 신뢰도 판정은 원자료에서 다시 계산한 값(세전이익에서 영업이익을 뺀 뒤 세전이익으로 나눈 값)을 쓴다. "
                   f"두 값이 다른 회사가 있다. 설명된 차이: {explained} 설명 못 한 차이: {unexplained}")
    nc = f6.get("net_cash") or {}
    if nc:
        questions = nc.get("open_questions") or []
        out.append("**순현금의 정의가 아직 확정되지 않았다.** 지금은 확정 정의가 아니라 작업용 정의"
                   "(현금과 시장성 유가증권을 더하고 총차입금과 리스부채를 뺀 값)를 쓴다. 확정 정의가 나오면 "
                   f"⑥ 의 EV/매출을 다시 계산해야 한다. 아직 답하지 못한 질문이 {len(questions)}건이다.")
        skipped = 0
        for q in questions:
            # 취소한 문장은 빼고, 자를 때 강조·코드 표시가 반쯤 남지 않게 기호를 걷어 낸 뒤 자른다.
            q = re.sub(r"~~.*?~~\s*", "", q).replace("**", "").replace("`", "").strip()
            if is_layered(ctx.rules):
                # 2026-10-19 pilot8 출력 리뷰 F-5: 규칙 파일 문장 앞의 정정 표지([정정 날짜 작업 번호])가 리포트에 실렸다.
                q = re.sub(r"^\[정정[^\]]*\]\s*", "", q)
                # 2026-10-19 pilot9 출력 리뷰(N11): 160자에서 문장이 끊기고("agreeme…") 이 실행에 없는 회사의 질문이 실렸다.
                # 층 규칙에서는 자르지 않고, 회사를 들되 이 실행의 회사를 하나도 들지 않은 질문은 뺀다.
                named = [cid for cid, c in ctx.companies.items()
                         if re.search(rf"(?<![A-Za-z]){re.escape(str(c.get('display_name') or cid))}(?![A-Za-z])", q, re.I)
                         or re.search(rf"(?<![A-Za-z-]){re.escape(cid)}(?![A-Za-z-])", q, re.I)]
                if named and not set(named) & set(ctx.run["companies"]):
                    skipped += 1
                    continue
                out.append("  - " + q)
                continue
            out.append("  - " + (q if len(q) <= 160 else q[:157] + "…"))
        if skipped:
            out.append(f"  - 나머지 {skipped}건은 이 실행에 없는 회사에 관한 질문이다.")
    # 2026-10-12 규칙 v2.1 첫 실행 재무 계산 리뷰: 이익 조정의 가정과 비상장 ⑥ 의 구간표 복귀가 한계 절에 없었다.
    adj = ((f6.get("parameters") or {}).get("P1") or {}).get("earnings_adjustment")
    if adj:
        listed = [c for c in ctx.run["companies"] if (ctx.companies.get(c) or {}).get("listed")]
        with_gains = {o["company_id"] for o in ctx.observations
                      if o["metric"] == adj["gains_metric"] and o["status"] in ("verified", "legacy_unverified") and o.get("value") is not None}
        missing = [ctx.companies[c]["display_name"] for c in listed if c not in with_gains]
        out.append("**⑥ 이익 조정은 가정을 담는다.** 지분증권 평가·처분 손익에 회사 전체 실효세율을 적용하고, 그 손익의 비지배 몫은 미미하다고 본다. "
                   "평가손익을 같은 정의로 가를 수 있는 회사만 조정했고"
                   + (f", 나머지({', '.join(missing)})는 보고 순이익을 썼다"
                      + ("." if "P1" in f6["tracks"].get("listed_newly", {}).get("parameters", []) else "(신규 상장 트랙은 PER 을 재지 않는다).")
                      if missing else "."))
    pga = f6.get("private_growth_adjusted")
    if pga:
        rev, prior = pga["growth_inputs"]
        have = {(o["company_id"], o["metric"]) for o in ctx.observations
                if o["status"] in ("verified", "legacy_unverified") and o.get("value") is not None}
        fallback = [ctx.companies[c]["display_name"] for c in ctx.run["companies"]
                    if not (ctx.companies.get(c) or {}).get("listed") and not {(c, rev), (c, prior)} <= have]
        if fallback:
            ps = "P/S 곡선으로" if is_layered(ctx.rules) else "P/S 구간표로"
            out.append(f"**비상장 ⑥ 은 {', '.join(fallback)} 모두 {ps} 매겼다.** 성장 조정 배수에 필요한 실측 보정 매출과 그 전년 값이 "
                       "같은 등급의 공개 자료로 확인되지 않아서다. 성장 조정 배수로 매기면 점수가 크게 달라질 수 있다.")
    # 2026-10-06 사용자 지시: 본문 한계 절에는 이해상충 고지만 둔다. 재검토 약속(규칙 긴장 목록)은 감사 기록으로 보낸다.
    out += [line for line in conflict_lines(ctx) if line.startswith("**이해상충**")]
    return out


# ------------------------------------------------------------------ 규칙 v3.0 (2026-10-14)
# 층·사업 단위 판단과 연속값을 초안이 읽는 최소 경로. 규칙에 layers 가 있는 실행에서만 탄다 — 옛 실행의 출력은 그대로다.

V3_BASES = {"business", "layer_paths", "layer_cp", "holdings", "alliance"}
HOSTILITY_BAND_LABELS = {"minimal": "최소", "cost": "비용형", "structural": "구조형", "structural_multi_front": "구조형 복수 전선",
                         "multi": "다발형", "structural_unknown": "구조형 여부 미확인"}


def is_layered(rules: Any) -> bool:
    return bool((getattr(rules, "payload", None) or {}).get("layers"))


def v3_layer_names(rules: Any) -> dict[str, str]:
    """열한 층과 층 밖 사업의 이름(rules.layers)."""
    spec = rules.payload["layers"]
    return {**spec["labels"], spec["outside"]["id"]: spec["outside"]["label"]}


def _score_text(value: Any) -> str:
    """표시용 점수(층·사업 점수와 산식 줄). 계산은 반올림하지 않은 값으로 하고, 화면에는 소수 둘째 자리까지만 보인다."""
    return "—" if value is None else f"{round(float(value), 2):g}"


def _share_text(weight: float) -> str:
    """층 매출 몫. 1% 미만이면 소수 한 자리로 보인다(2026-10-15: Alphabet 응용 0.34% 가 '× 0%' 로 보였다)."""
    return f"{weight * 100:.1f}%" if 0 < weight < 0.01 else f"{weight * 100:.0f}%"


def _anchor_text(curve: dict[str, Any], fmt: Any, *, low: str = "") -> str:
    """곡선 기준점을 '0% −8, 30% 이상 −16' 처럼 읽는다. 마지막 기준점 뒤는 그 점수로 잘린다. 첫 기준점 앞에도 값이 있는 곡선은
    `low=" 이하"` 로 그 앞도 잘린다고 적는다."""
    points = curve["anchors"]
    return ", ".join(f"{fmt(x)}{' 이상' if i == len(points) - 1 else low if i == 0 else ''} {s:g}" for i, (x, s) in enumerate(points))


def layered_calc_text(fr: dict[str, Any], rules: Any) -> str:
    """v3.0 산식 줄. 층·사업 항목은 층마다 점수 × 층 매출 몫, ④ 는 세 부분, ⑤ 는 12 + 동맹 + 적대다."""
    calc = fr.get("calc") or {}
    names = v3_layer_names(rules)
    basis = fr.get("basis")
    if basis == "holdings" and calc.get("score") is not None:
        text = (f"수직계열화 {_score_text(calc['vertical'])}(칸 합 {_score_text(calc['vertical_raw'])}) + "
                f"다각화 {_score_text(calc['diversification'])}(AI 무관 {calc['non_ai_share'] * 100:.0f}%) + "
                f"그 분야의 힘 {_score_text(calc['field_strength'])}")
        company_margin = calc.get("non_ai_margin_source") == "company"
        if calc.get("field_strength_share_factor") is not None:   # 2026-12-23 규칙 v3.2
            text += (f"(이익률 점수 {_score_text(calc['field_strength_margin_score'])} × 몫 배수 {_score_text(calc['field_strength_share_factor'])}"
                     f"{', 회사 전체 이익률로 대신' if company_margin else ''})")
        elif company_margin:
            text += "(회사 전체 이익률로 대신)"
        return text
    if basis in ("layer_paths", "layer_cp") and calc.get("layers"):
        return " + ".join(f"{names.get(u, u)} {_score_text(d.get('score'))} × {_share_text(d['weight'])}" for u, d in calc["layers"].items())
    if basis == "business" and calc.get("layer_scores"):
        weights = calc.get("layer_weights") or {}
        return (f"사업 {len(calc.get('businesses') or {})}개 → "
                + " + ".join(f"{names.get(u, u)} {_score_text(s)} × {_share_text(weights.get(u, 0))}"
                             for u, s in calc["layer_scores"].items()))
    if basis == "alliance" and "A" in calc:
        return (f"{calc['neutral']} + 동맹 {_score_text(calc['A'])} + 적대 {_score_text(calc['H'])}"
                f"({HOSTILITY_BAND_LABELS.get(calc.get('band'), calc.get('band'))})")
    return ""


def unit_judgments(ctx: Any, company_id: str, factor: str, *, used_layers: Any = None) -> list[dict[str, Any]]:
    """한 회사·항목의 층·사업 판단. 층 순서(열한 층, 층 밖 사업)·사업 id 순이다.

    2026-10-15: `used_layers`(②③ 결과의 calc.layers)를 주면 계산에 쓴 층의 판단만 돌려준다. 매출 몫 0 층은 매기지 않고
    그 층의 판단은 계산에 쓰지 않으므로, 초안에 근거로 실으면 점수와 무관한 낡은 문장이 읽힌다."""
    order = [*ctx.rules.payload["layers"]["order"], ctx.rules.payload["layers"]["outside"]["id"]]
    items = [j for j in ctx.judgments if j["company_id"] == company_id and j["factor"] == factor and ("layer" in j or "business" in j)
             and (used_layers is None or "layer" not in j or j["layer"] in used_layers)]
    return sorted(items, key=lambda j: (order.index(j["layer"]) if j.get("layer") in order else len(order), j.get("business") or ""))


def unit_name(ctx: Any, judgment: dict[str, Any]) -> str:
    """층 판단은 층 이름, 사업 판단은 구성 사업 이름들."""
    if judgment.get("layer"):
        return v3_layer_names(ctx.rules).get(judgment["layer"], judgment["layer"])
    return " · ".join(c["name"] for c in judgment["inputs"].get("components") or []) or judgment.get("business", "")


def layer_table_rows(rules: Any, factors: dict[str, dict[str, Any]]) -> list[list[str]]:
    """회사 한 곳의 층별 점수 표. 층 매출 몫은 ④ 보유표의 매출 줄에서 온다. 무게가 없으면 빈 목록이다."""
    weights = (factors["F4"].get("calc") or {}).get("layer_weights") or {}
    if not weights:
        return []
    names = v3_layer_names(rules)
    f1 = (factors["F1"].get("calc") or {}).get("layer_scores") or {}
    f2 = {u: d.get("score") for u, d in ((factors["F2"].get("calc") or {}).get("layers") or {}).items()}
    f3 = {u: d.get("score") for u, d in ((factors["F3"].get("calc") or {}).get("layers") or {}).items()}
    order = [*rules.payload["layers"]["order"], rules.payload["layers"]["outside"]["id"]]
    return [[names.get(u, u), _share_text(weights[u]), _score_text(f1.get(u)), _score_text(f2.get(u)), _score_text(f3.get(u))]
            for u in order if u in weights]


def market_table_rows(factors: dict[str, dict[str, Any]]) -> list[list[str]]:
    """2026-10-15 규칙 v3.0 ① D·E: 시장이 정해진 구성 사업의 시장 위치 표. 시장이 하나도 없으면 빈 목록이다."""
    rows = []
    for _bid, b in ((factors["F1"].get("calc") or {}).get("businesses") or {}).items():
        for c in b.get("components") or []:
            m = c.get("market")
            if not m:
                continue
            share = f"{m['share'] * 100:.1f}%" if m.get("share") is not None else "—"
            prior = f"{m['share_prior'] * 100:.1f}%" if m.get("share_prior") is not None else "—"
            change = f"{m['change_pp']:+.1f}%p" if m.get("change_pp") is not None else "—"
            rank = f"{m['rank']}위" if m.get("rank") is not None else ("상위 목록 밖" if m.get("D_level") == "other" else "—")
            # 2026-10-15: 부분 반영이면 반영 비율과 잰 값을 함께 보인다(rules.md ① 「부분 반영」).
            weight = f"{_score_text(c['weight'] * 100)}%" if "weight" in c else "100%"
            rows.append([c["name"], m.get("label", m.get("market_id", "")), rank, f"{share} ← {prior}", change, weight,
                         *(_score_text(c[k]) + ("(미확인)" if k in c.get("unknown_parts", b.get("unknown_parts", [])) else "") for k in ("D", "E"))])
    return rows


def rescaled_text(rules: Any, fid: str, old: Any, old_rules: Any) -> str | None:
    """척도가 다른 옛 규칙의 점수를 범위 비율로 환산한 참고값('2(×4 환산 8)'). v3.0 실행에서 범위가 다를 때만, 아니면 None.
    환산값은 점수가 아니다 — 옛 판단을 새 규칙으로 다시 매긴 값이 아니라 눈금만 맞춘 것이다."""
    if not is_layered(rules) or old_rules is None or old is None:
        return None
    lo_n, hi_n = rules.factor_range(fid)
    lo_o, hi_o = old_rules.factor_range(fid)
    if (lo_n, hi_n) == (lo_o, hi_o) or hi_o == lo_o:
        return None
    ratio = (hi_n - lo_n) / (hi_o - lo_o)
    return f"{old:g}(×{ratio:g} 환산 {round(old * ratio, 2):g})"


RESCALED_NOTE = ("척도가 다른 규칙과 견준 칸은 괄호에 범위 비율로 환산한 참고값을 적었다. 환산값은 옛 판단을 새 규칙으로 다시 매긴 점수가 "
                 "아니라 눈금만 맞춘 것이다.")

def carried_cutoff_caveat(ctx: Any) -> bool:
    """'이어받은 근거·트리거에 컷오프 이후 사건이 남아 있고 다시 확인하지 않았다' 는 단서를 적을지.

    2026-10-19 pilot9 출력 리뷰(N5): 층 규칙의 정기 실행은 판단을 모두 다시 매기는데도 이 단서가 실렸다. 남는 이어받은 판단
    (재판단 범위 밖의 ⑥·⑨ 입력)은 2026-09-02 기준선 판단이라 컷오프 뒤 사건을 담을 수 없다. 층 규칙에서는 정보 컷오프 뒤에
    검토한 이어받은 판단(`status: carried`)이 있을 때만 적는다. 옛 규칙은 승인된 초안이 바뀌지 않게 그대로 적는다."""
    if not is_layered(ctx.rules):
        return True
    cutoff = str(ctx.run.get("info_cutoff") or ctx.run.get("as_of") or "")
    return any(j.get("status") == "carried" and str(j.get("reviewed_at") or "") > cutoff for j in ctx.judgments)


CAUSE_ROUNDING = "🔢 반올림 자릿수"


def source_url_text(src: dict[str, Any]) -> str:
    """출처의 주소 칸. 2026-10-19 pilot10 출력 리뷰 F-6: 여러 회사를 한 번에 받는 묶음 출처(SEC companyfacts·yfinance)는 단일 url 이
    없어 'URL 미제공' 으로만 보였다. 회사별 주소(`publisher_url` 목록)가 있으면 그 수를 적는다."""
    if src.get("url"):
        return str(src["url"])
    pub = src.get("publisher_url")
    if isinstance(pub, list) and pub:
        return f"회사별 주소 {len(pub)}개(출처 장부 publisher_url)"
    return "URL 미제공"


def score_change_causes(ctx: Any, results: dict[str, Any], prev_results: dict[str, Any]) -> dict[tuple[str, str], str]:
    """이전 실행 대비 점수가 바뀐 칸마다 원인을 추정한다. 키는 (회사, 항목)이다.

    2026-10-19 pilot9 출력 리뷰(N1): 판단 수정 시각이 일 단위라 같은 날 앞선 실행에서 고친 판단까지 이번 실행의 수정으로 셌고,
    정수 반올림만으로 바뀐 칸을 판단·규칙·관측으로 갈라 적었다. 판단 수정은 이전 실행의 같은 판단과 판정 재료를 견줘 가리고
    (이전 실행의 판단 파일이 없으면 이번 실행 생성일 뒤의 수정 이력으로 가린다), 이전 점수를 이번 규칙의 자릿수로 반올림한 값이
    이번 점수와 같으면 반올림 자릿수 때문으로 본다."""
    import json

    from . import engine
    from .schema import FACTOR_IDS, judgment_key

    prior = (ctx.run.get("continued_from") or {}).get("run_id")
    prev_items: dict[Any, dict[str, Any]] | None = None
    try:
        payload = json.loads((engine.run_dir(prior) / "judgments.json").read_text(encoding="utf-8"))
        prev_items = {judgment_key(j): j for j in payload.get("items") or []}
    except (OSError, ValueError, TypeError, AttributeError):
        prev_items = None
    created = ctx.run.get("created_at") or ""
    revised: set[tuple[str, str]] = set()
    for j in ctx.judgments:
        if prev_items is not None:
            p = prev_items.get(judgment_key(j))
            if p is None or p.get("inputs") != j.get("inputs") or p.get("score") != j.get("score"):
                revised.add((j["company_id"], j["factor"]))
        elif any(str(h.get("revised_at") or "") >= created
                 and ((h.get("previous") or {}).get("inputs") != j.get("inputs")
                      or (h.get("previous") or {}).get("score") != j.get("score"))
                 for h in (j.get("revision_history") or [])):
            revised.add((j["company_id"], j["factor"]))
    prev = {c["company_id"]: c for c in prev_results.get("companies") or []}
    # 2026-12-23 출력 리뷰: ⑥·⑨ 를 무조건 관측 때문으로 적어, 산식이 바뀐 칸도 가격·재무가 움직인 것처럼 읽혔다. 규칙 버전이
    # 다르면 이번 자료를 이전 규칙으로 다시 계산해 가른다. 확인된 실행의 화면이 바뀌지 않게 규칙 v3.2 부터 한다.
    old_rules = None
    if current_values_only(ctx.rules) and prev_results.get("rule_version") not in (None, ctx.rules.version):
        old_rules = engine.load_rules(prev_results["rule_version"])
        obs, lookup = engine.ObsLookup(ctx.observations), engine.JudgmentLookup(ctx.judgments)
        compute = {"F6": engine.compute_f6, "F9": engine.compute_f9}
    causes: dict[tuple[str, str], str] = {}
    for c in results["companies"]:
        p = prev.get(c["company_id"])
        if p is None:
            continue
        for f in FACTOR_IDS:
            new, old = c["factors"][f]["score"], p["factors"][f]["score"]
            if new == old:
                continue
            old_track = (p["factors"][f].get("calc") or {}).get("track")
            new_track = (c["factors"][f].get("calc") or {}).get("track")
            if (c["company_id"], f) in revised:
                cause = "✍️ 판단 수정"
            elif old is not None and new is not None and ctx.rules.round_score(old) == new:
                cause = CAUSE_ROUNDING
            elif old_rules is not None and f in compute:
                same_rule = compute[f](ctx.companies[c["company_id"]], obs, lookup, old_rules, ctx.run)["score"]
                cause = ("📐 규칙" if same_rule == old else "📊 관측(가격·재무)" if same_rule == new else "📐 규칙·📊 관측")
            elif f == "F6" and old_track and new_track and old_track != new_track:
                cause = f"📐 규칙(트랙 {old_track}→{new_track})·📊 관측"
            elif f in ("F6", "F9"):
                cause = "📊 관측(가격·재무)"
            else:
                cause = "📐 규칙"
            causes[(c["company_id"], f)] = cause
    return causes


def rule_change_note(ctx: Any, prev_results: dict[str, Any], causes: Any) -> str:
    """규칙이 바뀌어 움직인 칸을 회사의 변화로 읽지 않게 하는 한 문장. 앞에 빈칸을 붙여 이어 쓴다."""
    old = prev_results.get("rule_version")
    if not (current_values_only(ctx.rules) and old and old != ctx.rules.version and any("📐" in c for c in causes)):
        return ""
    return f" 이전 실행은 규칙 {old}, 이번 실행은 규칙 {ctx.rules.version} 으로 계산했다. 원인이 규칙인 칸은 산식이 바뀐 결과이고 회사가 달라진 것이 아니다."


def _curve_note(curve: dict[str, Any] | None) -> str:
    if not curve:
        return ""
    if curve.get("note"):
        return str(curve["note"])
    return ", ".join(f"{x:g} → {s:g}" for x, s in curve["anchors"]) + (" (로그 축)" if curve.get("x_transform") == "log2" else "")


def method_sections_v3(ctx: Any, results: dict[str, Any]) -> list[tuple[str | None, list[str]]]:
    """규칙 v3.0 방법 절. 숫자는 규칙 파일에서 읽는다(rules.md 원문이 원본이다)."""
    rules = ctx.rules
    f = rules.payload["factors"]
    layers = rules.payload["layers"]
    share = float(rules.payload["scoring"].get("unknown_share", 0))
    months = layers["time_window_months"]
    names = v3_layer_names(rules)
    p1, p2, p3 = (f["F1"]["parts"][k] for k in ("A", "B", "C"))
    d_unknown = rules.unknown_points(f["F1"]["parts"]["D"]["max"])
    f2, f3, f4, f5 = f["F2"], f["F3"], f["F4"], f["F5"]
    gates = f3["gates"]
    acc = f3["acceleration"]["curve"]["anchors"]
    f6p = rules.payload["policies"]["f6"]
    f9 = rules.payload["policies"]["f9"]
    # 2026-12-23 규칙 v3.2 의 새 키. 없는 규칙에서는 아래 덧붙는 문장이 모두 빈 글자라 확인된 실행의 문장이 그대로다.
    adoption, fast = f2.get("adoption"), f3["acceleration"].get("fast_growth")
    full_at, g2 = f4["field_strength"].get("share_full_at"), f9.get("g2_fcf_margin_curve")
    listed_params = listed_f6_parameters(rules)

    def pct(x: float) -> str:
        return f"{x:.0%}"

    overview = [
        "**①~⑤ 는 사람이 판정 재료를 적고 엔진이 규칙의 사다리·곡선·관문으로 환산한다.** ①②③ 은 회사가 파는 층마다"
        "(① 은 층 안의 사업마다) 매기고, ④ 보유표의 매출 줄로 낸 층 매출 몫으로 가중 평균한다. "
        # 2026-10-19 사용자 결정: 자릿수는 규칙의 scoring.score_decimals(0 이면 정수)에서 읽는다.
        + ("항목 점수는 정수로 반올림하고" if not int(ctx.rules.payload["scoring"].get("score_decimals") or 0)
           else f"항목 점수는 소수 {int(ctx.rules.payload['scoring']['score_decimals'])}자리로 한 번 반올림하고")
        + " 총점은 반올림한 항목 점수를 더한다.",
    ]
    sections: dict[str, list[str]] = {
        "F1": [f"사업마다 A 락인(0~{p1['max']})·B 가격 실측(0~{p2['max']})·C 대체 공급(0~{p3['max']})을 함께 매기고, "
               f"D 시장 순위·E 점유율 방향(각 0~{f['F1']['parts']['D']['max']})을 구성 사업마다 더한다. AI 수익화가 '예'가 아닌 구성 사업은 "
               f"최고 {f['F1']['ai_cap']['cap']}점이다. "
               + (f"D·E 는 구성 사업의 시장 정의표(시장 {len(f['F1']['markets']['files'])}개, 규칙이 파일 해시로 묶음)와 시장 관측으로 잰다. "
                  f"시장이 정해지지 않았거나 자료가 모자란 부분은 미확인({_score_text(d_unknown)}점)이고, 조사기관 상위 목록 밖이면 D 는 0 이다. "
                  f"시장이 사업의 일부만 재거나 시장의 일부만 재는 간접 자료면 반영 비율 × 잰 점수 + (1 − 반영 비율) × 미확인 점수로 반영한다"
                  f"(덮는 비율을 모르면 {_score_text(f['F1']['markets']['partial_weight'] * 100)}%)."
                  if (f["F1"].get("markets") or {}).get("files") else
                  f"시장 정의표가 아직 없어 D·E 는 모든 사업이 미확인({_score_text(d_unknown)}점씩)이다.")
               + (f" {SHIPS_UNMEASURED_TEXT} C 는 {_score_text(p3['levels']['ships_unmeasured'])}점이다."
                  if "ships_unmeasured" in p3["levels"] else "")],
        "F2": [f"층마다 성능 도약(0~{max(f2['leap'].values())})·패러다임 적응(0~{max(f2['adaptation'].values())})·표준 선점"
               f"(0~{max(f2['standard'].values())})을 더한다. 독립 측정이 없는 층({', '.join(names.get(x, x) for x in f2['no_benchmark_layers'])})은 "
               f"(적응 + 표준) × {f2['no_benchmark_formula']['multiplier']} 다. 표준은 최근 {months}개월 안에 새로 지원한 주요 회사가 있을 때만 센다."
               + (f" 패러다임 적응은 새 판용 제품에 채택 지표(고객 수·사용량·매출)가 있으면 그 지표가 1년 사이 몇 배가 됐는지로 매긴다"
                  f"({_anchor_text(adoption['curve'], _times, low=' 이하')}). 지표는 있으나 배수를 모르면 {_score_text(adoption_unknown(rules))} 이다."
                  if adoption else "")],
        "F3": [f"층마다 별도 수익모델(0~{max(f3['revenue_model'].values())})·모방 불가능성(0~{max(f3['imitation'].values())})·가속도"
               f"(0~{f3['acceleration']['max']})를 더한다. 가속도는 두 기간 성장 배수의 비가 {acc[0][0]:g} 이하면 {acc[0][1]:g}, "
               f"{acc[-1][0]:g} 이상이면 {acc[-1][1]:g} 이고 그 사이는 비례한다. 가속도가 {gates['slow_cap']['below']} 미만이면 층 최고 "
               f"{gates['slow_cap']['cap']}, 모방 불가능성이 만점이 아니면 최고 {gates['imitation_gate']['cap']}, 최근 {months}개월 안에 문 닫힘 "
               f"증거가 없으면 최고 {gates['door_closed_gate']['cap']} 이다. 수입원이 위협받는 상대가 지금 시장에 없으면 수익모델·모방은 0 이다."
               + (f" 이번 분기의 지표가 1년 전 같은 분기의 {_times(fast['min_multiple'])} 이상이면 가속도를 {fast['floor']:g} 아래로 내리지 않는다. "
                  "성장 배수가 클수록 같은 증가 폭에도 비가 내려가기 때문이다." if fast else "")],
        "F4": [f"수직계열화(AI 사슬 조건을 채운 칸 값 합 ÷ {f4['vertical']['full_at']} × {f4['vertical']['max']}, 최고 {f4['vertical']['max']}) + "
               f"다각화(AI 무관 매출 몫 {_anchor_text(f4['diversification']['curve'], pct)}) + 그 분야의 힘(AI 무관 부문 영업이익률 "
               f"{_anchor_text(f4['field_strength']['curve'], pct)}{'. 이 이익률 점수에 몫 배수를 곱한다' if full_at else ''})이다. "
               "부문 이익률을 공시하지 않으면 회사 전체 영업이익률로 대신하고 표시한다."
               + (f" 몫 배수는 AI 무관 매출 몫 ÷ {pct(full_at)}(최고 1)이다. 매출의 작은 부분만 차지하는 사업은 이익률이 높아도 회사를 "
                  "떠받치지 못하기 때문이다." if full_at else "")],
        "F5": [f"중립점 {f5['neutral']} + 동맹(지분 동맹·경쟁사 편입·상업 동맹 폭, 최고 {f5['alliance']['max']}) + 적대"
               f"({f5['hostility']['min']}~0)다. 한 관계는 점수가 가장 높아지는 한 부분에만 넣고, 적대는 진행 중인 전선만 센다. 금액은 쓰지 않는다."],
        "F6": ["관측에서 계산한다. 상장사는 잣대마다 곡선으로 점수를 내 더한다. "
               + " · ".join(f"{prm.get('label') or F6_PARAM_LABELS.get(pid, pid)} 곡선은 {_curve_note(prm.get('curve'))}"
                            for pid, prm in f6p["parameters"].items() if prm.get("curve") and pid in listed_params)
               + f". 입력 신뢰도로 최대 {f6p['p4']['cap_steps']} 를 깎는다. 비상장사의 곡선과 트랙별 바닥은 규칙 파일 policies.f6 에 있다."],
        "F7": ["두 축의 판정(조달 의존 고객 비중 · 내 돈 환류)을 조합표에서 찾는다. "
               + ", ".join(f"비중 {SHARE_LABELS.get(k.split('|')[0])}·환류 {YESNO_LABELS.get(k.split('|')[1])} {v}"
                           for k, v in f["F7"]["matrix"].items()) + " 이다."],
        "F8": [f"고객·약정·공급·지정학 네 축 가운데 가장 낮은 칸에 {f['F8']['score_multiplier']} 를 곱한다."],
        "F9": [f"관문 넷을 차례로 지난다. 본업 영업손실률({_anchor_text(f9['g1_loss_curve'], pct)}, 이익이면 통과), "
               + (f"현금(최근 1년 잉여현금흐름 ÷ 매출 {_anchor_text(g2, pct, low=' 이하')}), " if g2 else "") +
               f"런웨이({_anchor_text(f9['g3_runway_curve'], lambda x: f'{x:g}년')}), "
               f"약정 커버리지({_anchor_text(f9['g4_coverage_curve'], lambda x: f'{x:g}배')})를 곡선으로 잇고, 약정 커버리지의 미공시가 확인되면 "
               f"{f9.get('g4_not_disclosed_score')} 다. "
               + ("현금 비율이 0% 이상이면 현금 관문에서 끝나고, 0% 미만이면 런웨이와 약정 커버리지의 감점을 이어서 더한다. " if g2 else "")
               + f"이 항목의 최저점은 {f9['floor']} 이다."],
    }
    common = [
        f"**과점 점수 부분의 값이 미확인이면 그 부분 만점의 {share:.0%} 로 계산하고 미확인을 표시한다.** 층 매출 몫·AI 무관 몫을 내는 "
        "재료가 미확인이면 판정 대기이고 그 회사는 공식 순위에서 빠진다. 함정 항목은 각 항목의 처리를 따른다.",
    ]
    labelled = {fid: [f"**{factor_label(rules, fid)}.** {text}" for text in lines] for fid, lines in sections.items()}
    return [(None, overview)] + [(fid, labelled[fid]) for fid in FACTOR_LABELS if labelled.get(fid)] + [(None, common)]


# ------------------------------------------------------------------ 층 규칙 카드의 점수 구조(2026-10-20)
# 사용자 지시: 만점이 없어 점수의 높고 낮음이 읽히지 않았고, 층별 점수 표의 ①②③ 과 ① 의 A~E·②③ 의 부분이 무엇인지 리포트에
# 없었다. 만점 글자, 층별 점수 표, 부분 정의와 부분 점수표를 여기서 만들고 HTML 카드와 초안이 같은 데이터를 그린다.

F1_PART_HINTS = {"A": "고객이 떠나기 어려운가", "B": "값을 올려도 그 사업 매출이 느는가", "C": "동급 대체재가 없는가",
                 "D": "자기 시장에서 몇 위인가", "E": "1년 사이 점유율이 오르는가"}
# 폰에서 표 한 행이 여러 줄로 접혀 점수 몇 개가 화면을 다 차지했다. 머리글은 짧게 쓰고 뜻은 표 위 목록에 둔다.
F1_PART_SHORT = {"A": "A 락인", "B": "B 가격", "C": "C 대체", "D": "D 순위", "E": "E 점유율"}
# '* 는' 으로 시작하면 초안(마크다운)에서 목록 기호로 읽힌다.
UNKNOWN_MARK_NOTE = "별표(*)는 확인되지 않아 그 부분 만점의 {pct}% 로 계산한 값이다."
MARKET_PARTIAL_NOTE = ("반영은 시장 자료가 사업이나 시장의 일부만 잴 때 점수에 넣은 비율이다. 나머지는 미확인 점수(1.6)로 채운다. "
                       "시장 정의표가 없는 사업은 이 표에 없고 D·E 가 미확인이다.")
LAYER_SUMMARY_NOTE = ("이 회사가 판매하는 층마다 ①②③ 을 따로 매긴 점수다. 맨 아래 회사 점수는 층 점수를 층 매출 몫으로 "
                      "가중 평균해 정수로 반올림한 값이다. 층 점수가 어떻게 나왔는지는 아래 ①②③ 항목에 있다.")


def _num(value: Any) -> str:
    return str(int(value)) if float(value).is_integer() else f"{float(value):g}"


def factor_bound(rules: Any, fid: str) -> str:
    """점수 옆에 적는 끝값 글자. 과점 항목은 '만점 20', 함정 항목은 0 이 가장 좋아 '최저점 -20' 이다.
    '/20' 처럼 사선으로 적으니 이름 뒤에 붙은 기호가 무슨 뜻인지 읽히지 않았다(2026-10-20 사용자 지시)."""
    lo, hi = rules.factor_range(fid)
    return f"만점 {_num(hi)}" if fid in rules.payload["scoring"]["moat_factors"] else f"최저점 {_num(lo)}"


def group_bound(rules: Any, moat: bool) -> str:
    """과점 합계의 만점과 함정 합계의 최저점(규칙 `scoring.moat_max`·`trap_min_active`)."""
    scoring = rules.payload["scoring"]
    return f"만점 {_num(scoring['moat_max'])}" if moat else f"최저점 {_num(scoring['trap_min_active'])}"


def short_name(name: str) -> str:
    """표에 쓰는 사업·시장 이름은 괄호 앞까지다. 전체 이름은 사업별 근거의 머리와 근거 문장에 있다."""
    head = re.split(r"[(（]", str(name), maxsplit=1)[0].strip()
    return head or str(name)


def _pt(value: Any, unknown: bool) -> str:
    """부분 점수 칸. 미확인으로 계산한 값에는 * 를 붙인다(표 아래 설명)."""
    return _score_text(value) + ("*" if unknown else "")


def _layer_order(rules: Any) -> list[str]:
    layers = rules.payload["layers"]
    return [*layers["order"], layers["outside"]["id"]]


def layer_summary(rules: Any, factors: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """카드 머리의 층별 점수 표. 몫이 0 인 판매 층은 표에서 빼고 한 줄로 모으고, 맨 아래에 회사 점수 줄을 둔다."""
    rows = layer_table_rows(rules, factors)
    if not rows:
        return None
    weights = (factors["F4"].get("calc") or {}).get("layer_weights") or {}
    keys = [u for u in _layer_order(rules) if u in weights]
    kept = [row for u, row in zip(keys, rows) if weights[u] > 0]
    zero = [row[0] for u, row in zip(keys, rows) if not weights[u] > 0]
    fids = ("F1", "F2", "F3")
    kept.append(["회사 점수", _share_text(sum(weights[u] for u in keys if weights[u] > 0)), *(_num(factors[f]["score"]) for f in fids)])
    notes = [LAYER_SUMMARY_NOTE]
    if zero:
        notes.append(f"판매하지만 붙은 매출 줄이 없어 몫이 0 인 층: {' · '.join(zero)}. 이 층들은 ④ 수직계열화에만 들고 ①②③ 은 매기지 않는다.")
    return {"title": f"층별 점수: 판매 층마다 매긴 ①②③ (각 만점 {_num(rules.factor_range('F1')[1])})",
            "head": ["층", "층 매출 몫", *(factor_label(rules, f) for f in fids)], "rows": kept, "notes": notes}


# 2026-12-23 규칙 v3.2 ① C 의 새 칸(`ships_unmeasured`). 다른 칸은 정수라 표의 소수 값이 무엇인지 풀어 준다.
SHIPS_UNMEASURED_TEXT = "대체재가 출하되는 것은 확인했으나 성능·품질 격차를 잰 자료가 없을 때"


def _f1_parts(rules: Any, factors: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    spec = rules.factor("F1")
    parts, cap = spec["parts"], spec["ai_cap"]["cap"]
    pct = f"{rules.payload['scoring']['unknown_share'] * 100:g}"
    names = v3_layer_names(rules)
    order = {u: i for i, u in enumerate(_layer_order(rules))}
    ships = parts["C"]["levels"].get("ships_unmeasured")
    rows, has_ships = [], False
    for b in ((factors["F1"].get("calc") or {}).get("businesses") or {}).values():
        shared_unknown = set(b.get("unknown_parts") or [])
        has_ships = has_ships or (ships is not None and "C" not in shared_unknown and b.get("C") == ships)
        for comp in b.get("components") or []:
            comp_unknown = set(comp.get("unknown_parts") or [])
            total = _score_text(comp.get("score"))
            if comp.get("ai_cap_applied"):
                total += f"(상한, 원래 {_score_text(comp.get('raw'))})"
            rows.append(((order.get(comp.get("layer"), len(order)), -(comp.get("revenue") or 0)),
                         [short_name(comp["name"]), names.get(comp.get("layer"), comp.get("layer") or "—"),
                          *(_pt(b.get(k), k in shared_unknown) for k in ("A", "B", "C")),
                          *(_pt(comp.get(k), k in comp_unknown) for k in ("D", "E")), total]))
    if not rows:
        return None
    rows.sort(key=lambda r: r[0])
    hi = _num(rules.factor_range("F1")[1])
    tables = [{"title": "사업별 점수", "head": ["사업", "층", *(F1_PART_SHORT[k] for k in parts), "사업 점수"],
               "sub": [None, None, *(f'만점 {_num(p["max"])}' for p in parts.values()), f"만점 {hi}"],
               "rows": [r for _k, r in rows], "text_cols": set(), "note": UNKNOWN_MARK_NOTE.format(pct=pct)}]
    market_rows = [[short_name(r[0]), short_name(r[1]), *r[2:]] for r in market_table_rows(factors)]
    if market_rows:
        tables.append({"title": "D·E 계산 자료: 시장 순위와 점유율 방향",
                       "head": ["구성 사업", "시장", "순위", "점유율", "변화", "반영", F1_PART_SHORT["D"], F1_PART_SHORT["E"]],
                       "sub": [None, None, None, "최근 ← 1년 전", None, None, f'만점 {_num(parts["D"]["max"])}', f'만점 {_num(parts["E"]["max"])}'],
                       "rows": market_rows, "text_cols": {1}, "note": MARKET_PARTIAL_NOTE})
    return {"lead": f"① 은 사업마다 아래 다섯 부분을 더한다(만점 {hi}).",
            "items": [(f'{k} {p["label"]}', f'만점 {_num(p["max"])}', F1_PART_HINTS[k]) for k, p in parts.items()],
            "after": f"AI 수익화가 '예'가 아닌 사업은 최고 {_num(cap)} 이다. 층 점수는 그 층 안 사업 점수를 매출 몫으로 평균한 값이다."
                     + (f" C 의 {_score_text(ships)} 는 {SHIPS_UNMEASURED_TEXT}의 값이다." if has_ships else ""),
            "tables": tables}


def _layer_parts_rows(rules: Any, factors: dict[str, dict[str, Any]], f: str) -> list[tuple[str, str, dict[str, Any]]]:
    """②③ 층 계산 가운데 매출 몫이 있는 층만, 층 순서대로 (이름, 몫, 계산) 으로."""
    names = v3_layer_names(rules)
    weights = (factors["F4"].get("calc") or {}).get("layer_weights") or {}
    layers = (factors[f].get("calc") or {}).get("layers") or {}
    return [(names.get(u, u), _share_text(weights[u]), layers[u]) for u in _layer_order(rules) if u in layers and weights.get(u, 0) > 0]


def _times(x: float) -> str:
    return f"{x:g}배"


def adoption_unknown(rules: Any) -> float:
    """규칙 v3.2 ②: 채택 지표는 있으나 1년 배수를 모를 때의 패러다임 적응 점수(곡선의 낮은 끝에서 높은 끝으로 미확인 비율만큼 간 값)."""
    anchors = rules.factor("F2")["adoption"]["curve"]["anchors"]
    lo, hi = float(anchors[0][1]), float(anchors[-1][1])
    return lo + float(rules.payload["scoring"]["unknown_share"]) * (hi - lo)


def _f2_parts(rules: Any, factors: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    spec = rules.factor("F2")
    rows = _layer_parts_rows(rules, factors, "F2")
    if not rows:
        return None
    leap_max, ad_max, st_max = (_num(max(spec[k].values())) for k in ("leap", "adaptation", "standard"))
    mult = _num(spec["no_benchmark_formula"]["multiplier"])
    pct = f"{rules.payload['scoring']['unknown_share'] * 100:g}"
    names = v3_layer_names(rules)
    no_bench = " · ".join(names.get(u, u) for u in spec["no_benchmark_layers"])
    hi = _num(rules.factor_range("F2")[1])
    body = []
    for name, share, d in rows:
        unk = set(d.get("unknown_parts") or [])
        nb = d.get("no_benchmark")
        body.append([name, share, "측정 없음" if nb else _pt(d.get("leap"), "leap" in unk),
                     _pt(d.get("adaptation"), bool(unk & {"adaptation", "adoption_multiple"})),
                     _pt(d.get("standard"), False), _score_text(d.get("score")) + (f"(합 × {mult})" if nb else "")])
    note, adoption = UNKNOWN_MARK_NOTE.format(pct=pct), spec.get("adoption")
    if any("adoption_multiple" in (d.get("unknown_parts") or []) for _n, _s, d in rows):
        # 2026-12-23 규칙 v3.2: 이 별표는 만점의 40% 가 아니다. 곡선의 양 끝 사이 값이라 따로 설명한다.
        ends = adoption["curve"]["anchors"]
        note += (f" 패러다임 적응의 {_score_text(adoption_unknown(rules))}* 은 예외다. 채택 지표는 있으나 1년 배수를 확인하지 못해 "
                 f"{ends[0][1]:g}~{ends[-1][1]:g} 사이에서 낮은 쪽부터 {pct}% 간 값이다.")
    return {"lead": f"② 는 층마다 아래 세 경로를 더한다(만점 {hi}).",
            "items": [("성능 도약", f"만점 {leap_max}", "독립 측정에서 1위인가"),
                      ("패러다임 적응", f"만점 {ad_max}", "새 판용 제품을 내고 채택이 느는가"),
                      ("표준 선점", f"만점 {st_max}", "경쟁사가 내 규격을 따르는가")],
            "after": ((f"새 판용 제품에 채택 지표가 있으면 패러다임 적응은 그 지표가 1년 사이 몇 배가 됐는지로 매긴다({_anchor_text(adoption['curve'], _times, low=' 이하')}). "
                       if adoption else "")
                      + f"성능을 잴 독립 측정이 없는 층({no_bench})은 (패러다임 적응 + 표준 선점) × {mult} 로 계산한다. "
                      "회사 ② 는 층 점수를 층 매출 몫으로 가중 평균한 값이다."),
            "tables": [{"title": "층별 경로 점수", "head": ["층", "층 매출 몫", "성능 도약", "패러다임 적응", "표준 선점", "층 점수"],
                        "sub": [None, None, f"만점 {leap_max}", f"만점 {ad_max}", f"만점 {st_max}", f"만점 {hi}"],
                        "rows": body, "text_cols": set(), "note": note}]}


def _f3_parts(rules: Any, factors: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    spec = rules.factor("F3")
    rows = _layer_parts_rows(rules, factors, "F3")
    if not rows:
        return None
    rm_max, im_max = (_num(max(spec[k].values())) for k in ("revenue_model", "imitation"))
    ac_max = _num(spec["acceleration"]["max"])
    g = spec["gates"]
    years = _num(int(rules.payload["layers"]["time_window_months"]) / 12)
    # 관문 조건은 표 위 정의에 있다. 칸에는 상한과 관문 이름만 적어 한 줄에 둔다.
    gate_text = {"slow": f"최고 {_num(g['slow_cap']['cap'])}(가속도)", "imitation": f"최고 {_num(g['imitation_gate']['cap'])}(모방)",
                 "door_closed": f"최고 {_num(g['door_closed_gate']['cap'])}(문 닫힘)"}
    fast = spec["acceleration"].get("fast_growth")   # 2026-12-23 규칙 v3.2
    pct = f"{rules.payload['scoring']['unknown_share'] * 100:g}"
    hi = _num(rules.factor_range("F3")[1])
    body = []
    for name, share, d in rows:
        unk = set(d.get("unknown_parts") or [])
        gates = " · ".join(([f"최저 {_num(fast['floor'])}(고성장)"] if d.get("fast_growth_floor_applied") else [])
                           + [gate_text.get(k, k) for k in d.get("caps_applied") or []])
        if d.get("active") is False:
            gates = "상대 없음(0)" + (f" · {gates}" if gates else "")
        body.append([name, share, _pt(d.get("revenue_model"), "revenue_model" in unk), _pt(d.get("imitation"), "imitation" in unk),
                     _pt(d.get("acceleration"), "acceleration" in unk), _score_text(d.get("raw")), gates or "—", _score_text(d.get("score"))])
    return {"lead": f"③ 은 층마다 아래 세 부분을 더한다(만점 {hi}).",
            "items": [("별도 수익모델", f"만점 {rm_max}", "상대가 돈 받는 것을 공짜·헐값으로 주고 다른 곳에서 거두는가"),
                      ("모방 불가능성", f"만점 {im_max}", "상대가 따라 하면 상대의 주 수입원이 무너지는가"),
                      ("가속도", f"만점 {ac_max}", "그 층에서 내 성장이 빨라지는가")],
            "after": (f"관문 셋이 층 점수의 상한을 건다. 가속도가 {_num(g['slow_cap']['below'])} 미만이면 최고 {_num(g['slow_cap']['cap'])}, "
                      f"모방 불가능성이 만점({im_max})이 아니면 최고 {_num(g['imitation_gate']['cap'])}, 최근 {years}년 안에 상대의 가격 결정력이 "
                      f"무너졌거나 점유율이 넘어온 증거가 없으면 최고 {_num(g['door_closed_gate']['cap'])} 이다. 수입원이 위협받는 상대가 지금 "
                      "시장에 없으면 수익모델·모방 불가능성은 0 이다. "
                      + (f"이번 분기의 지표가 1년 전 같은 분기의 {_times(fast['min_multiple'])} 이상이면 가속도를 {_num(fast['floor'])} 아래로 내리지 않는다(고성장). "
                         if fast else "")
                      + "회사 ③ 은 층 점수를 층 매출 몫으로 가중 평균한 값이다."),
            "tables": [{"title": "층별 부분 점수", "head": ["층", "층 매출 몫", "수익모델", "모방 불가능성", "가속도", "세 부분 합", "걸린 관문", "층 점수"],
                        "sub": [None, None, f"만점 {rm_max}", f"만점 {im_max}", f"만점 {ac_max}", None, None, f"만점 {hi}"],
                        "rows": body, "text_cols": {6}, "note": UNKNOWN_MARK_NOTE.format(pct=pct)}]}


_FACTOR_PARTS = {"F1": _f1_parts, "F2": _f2_parts, "F3": _f3_parts}


def factor_parts(rules: Any, factors: dict[str, dict[str, Any]], f: str) -> dict[str, Any] | None:
    """①②③ 항목의 부분 정의(lead·items·after)와 부분 점수표(tables). 층 규칙이 아니거나 그 항목이 아니면 None."""
    if f not in _FACTOR_PARTS or not is_layered(rules):
        return None
    parts = _FACTOR_PARTS[f](rules, factors)
    # 별표 설명은 표에 별표가 있을 때만 붙인다(2026-10-20 초안 재생성 확인 리뷰: 별표 없는 ②③ 표 13개에도 붙었다).
    for tb in (parts or {}).get("tables", []):
        if str(tb.get("note") or "").startswith("별표(*)") and not any("*" in str(cell) for row in tb["rows"] for cell in row):
            tb["note"] = None
    return parts


# ------------------------------------------------------------------ 순위 묶음과 미확인 폭(2026-12-23, 규칙 v3.2 rules.md 5절)
# 1~2점 차이도 순위로만 보이고, 미확인이 총점을 얼마나 움직일 수 있는지 리포트에 없었다. 초안과 HTML 이 같은 표를 그린다.

def rank_group_view(rules: Any, results: dict[str, Any]) -> dict[str, Any] | None:
    """종합 순위표 아래의 표. 결과에 묶음 번호가 없는 규칙(v3.1 이하)은 None 이라 확인된 실행의 초안·HTML 이 그대로다."""
    ranking = results["ranking"]
    if not any("rank_group" in r for r in ranking):
        return None
    scoring = rules.payload["scoring"]
    ranges = {c["company_id"]: c.get("unknown_range") for c in results["companies"]}

    def width(cid: str) -> str:
        r = ranges.get(cid)
        return f"{r['low']} ~ {r['high']}" if r else "—"
    gap = scoring["meaningless_gap"]
    return {"title": "순위 묶음과 미확인 폭", "head": ["기업", "묶음", "조정총점", "미확인 폭"],
            "rows": [[r["display_name"], str(r["rank_group"]), str(r["total"]), width(r["company_id"])] for r in ranking],
            "notes": [f"**묶음**: {str(gap['note']).rstrip('.')}. 여러 회사가 이어진 묶음은 양 끝의 차이가 {gap['points']:g}점을 넘을 수 있다.",
                      "**미확인 폭**: 과점 항목(①~⑤)에서 확인하지 못한 부분을 모두 가장 낮은 점수로 두었을 때와 모두 가장 높은 점수로 두었을 때의 "
                      f"조정총점이다. 지금 총점은 그 부분을 낮은 쪽에서 {float(scoring['unknown_share']):.0%} 간 값으로 계산했다. 폭은 점수와 순위에 쓰지 않는다."]}


def same_group_text(rules: Any, results: dict[str, Any]) -> str:
    """첫 화면의 '2위와 N점 차' 뒤에 붙이는 말. 단독 1위와 그다음 회사가 같은 묶음이면 그 사실을, 아니면 빈 글자를 돌려준다."""
    ranking = results["ranking"]
    if len(ranking) < 2 or ranking[0].get("rank_group") is None or ranking[1]["rank_group"] != ranking[0]["rank_group"]:
        return ""
    return f" · {rules.payload['scoring']['meaningless_gap']['points']:g}점 미만이라 같은 묶음"


# ------------------------------------------------------------------ 실적 반영 실행 표시(2026-10-22, 규칙 v3.1 rules.md 2.9)
# 회사마다 마지막으로 판단 전부를 다시 매긴 날(run.refreshed_at)을 리포트에 적는다. 실적 반영 실행은 회사마다 이 날짜가 다르다.
# refreshed_at 이 없는 실행(v3.0 이하)은 아무것도 붙이지 않아 확인된 실행의 초안 해시가 그대로다.

def refreshed_label(ctx: Any, company_id: str) -> str | None:
    """'반영 기준 YYYY-MM-DD'. 실행에 회사별 갱신일이 없으면 None."""
    day = (ctx.run.get("refreshed_at") or {}).get(company_id)
    if not day:
        return None
    # 2026-12-16 출력 리뷰: 범위에 들어 이번 실행에서 다시 매긴 항목이 있으면 카드 제목의 옛 반영 기준일과 부딪혔다. 그 항목을 함께 적는다.
    again = rejudged_factors(ctx, company_id)
    if again:
        return f"반영 기준 {day}({''.join(again)} 은 {ctx.run['as_of']} 에 다시 매김)"
    return f"반영 기준 {day}"


def rejudged_factors(ctx: Any, company_id: str) -> list[str]:
    """갱신 회사가 아닌 회사에서 이번 실행이 다시 매긴 항목의 번호(①…). 실행 생성일 이후 검토일을 가진 판단으로 가린다."""
    updated = (ctx.run.get("continued_from") or {}).get("updated_companies") or []
    created = str(ctx.run.get("created_at") or "")[:10]
    if not updated or company_id in updated or not created:
        return []
    fids = sorted({j["factor"] for j in ctx.judgments if j["company_id"] == company_id and str(j.get("reviewed_at") or "") >= created})
    return ["①②③④⑤⑥⑦⑧⑨"[int(f[1:]) - 1] for f in fids]


def update_run_sentence(ctx: Any) -> str | None:
    """개요의 기준 시점 줄에 덧붙이는 한 문장. 실적 반영 실행이 아니면 None."""
    updated = (ctx.run.get("continued_from") or {}).get("updated_companies") or []
    if not updated:
        return None
    names = ", ".join(ctx.companies[c]["display_name"] if c in ctx.companies else c for c in updated)
    reason = (ctx.run.get("update_scope") or {}).get("reason") or ""
    price_day = ctx.run.get("price_as_of") or ctx.run["as_of"]
    return (f"이 실행은 일부 회사만 다시 매긴 실행이다({reason}). {names} 의 판단은 전부 이 기준일에 다시 매겼고, 가격은 모든 회사가 "
            f"가격 기준일 {price_day} 의 종가이며, 나머지 회사의 판단은 각 회사 카드의 반영 기준일에 매긴 것을 이어받았다"
            + ("(카드에 적은 항목은 이 기준일에 다시 매겼다)." if any(rejudged_factors(ctx, c) for c in ctx.run.get("companies") or []) else "."))


# 2026-11-15 사용자 요청: 국면 탭의 시장 지표(점수 밖). 기준일 값은 collect --kind market 이 찍은 관측이고,
# HTML 은 같은 행에 지금 값·변화 칸을 더한다(assets/market_live.js). 관측이 하나도 없는 실행은 None 이라 표가 없다.
MARKET_ROWS = (
    ("ust10y_yield", None, "미국채 10년물 금리", "pct"),
    ("ig_oas", None, "투자등급 회사채 스프레드", "pct"),
    ("hy_oas", None, "하이일드 회사채 스프레드", "pct"),
    ("baa_spread", None, "회사채 Baa − 10년물(무디스)", "pct"),
    ("gpu_rent_hourly", "H100 SXM", "GPU 임대료 H100 SXM", "usd"),
    ("gpu_rent_hourly", "H200", "GPU 임대료 H200", "usd"),
    ("gpu_rent_hourly", "B200", "GPU 임대료 B200", "usd"),
    ("token_blended_price", None, "토큰 혼합 단가(프런티어)", "usd"),
)
MARKET_UNIT_TEXT = {"ust10y_yield": "%", "ig_oas": "%p", "hy_oas": "%p", "baa_spread": "%p", "gpu_rent_hourly": "$/GPU·시간",
                    "token_blended_price": "$/100만 토큰"}


def market_value_text(metric: str, value: float | None) -> str:
    if value is None:
        return "미확인"
    if metric in ("ust10y_yield", "ig_oas", "hy_oas", "baa_spread"):
        return f"{value:.2f}{MARKET_UNIT_TEXT[metric]}"
    return f"${value:.2f}"


def market_view(ctx: Any) -> dict[str, Any] | None:
    from .schema import MARKET_COMPANY_ID

    obs = [o for o in ctx.observations if o["company_id"] == MARKET_COMPANY_ID]
    rows = []
    for metric, gpu, label, kind in MARKET_ROWS:
        items = [o for o in obs if o["metric"] == metric and (gpu is None or (o.get("basis") or {}).get("gpu") == gpu)]
        o = max(items, key=lambda x: (x["as_of"], x["observation_id"])) if items else None
        if o is None:
            continue
        basis = o.get("basis") or {}
        if metric == "gpu_rent_hourly":
            extra = f"호가 {basis.get('offers', 0)}건 · GPU {basis.get('gpus', 0)}장"
        elif metric == "token_blended_price":
            extra = f"연구소 {len(basis.get('picks') or [])}곳의 최고가 모델 중간값"
        else:
            extra = f"FRED {basis.get('series', '')}"
        rows.append({"key": f"{metric}:{gpu}" if gpu else metric, "metric": metric, "gpu": gpu, "label": label, "kind": kind,
                     "unit": MARKET_UNIT_TEXT[metric], "value": o["value"], "text": market_value_text(metric, o["value"]),
                     "as_of": o["as_of"], "source_id": o["source_id"], "extra": extra, "picks": basis.get("picks")})
    if not rows:
        return None
    picks = next((r["picks"] for r in rows if r["metric"] == "token_blended_price" and r["picks"]), None)
    notes = ["점수에 쓰지 않는 참고 값이다. 기준일 값은 이 실행이 받은 값이고 확인 기록에 함께 묶인다.",
             "금리·스프레드는 가격 기준일 이하 가장 최근 값이다. GPU 임대료와 토큰 단가는 지난날 값을 다시 받을 수 없어 받은 날 값이다.",
             "GPU 임대료는 vast.ai 장터에서 지금 빌릴 수 있는 on-demand 호가의 GPU 한 장 시간당 단가를 GPU 수로 가중한 중간값이다. 공개 장터라 표본이 얇다.",
             "토큰 혼합 단가는 OpenRouter 정가로 연구소마다 최근 180일 안에 나온 유료 텍스트 모델 가운데 입력 3 : 출력 1 혼합 단가가 가장 높은 모델을 골라 그 중간값을 낸 것이다."]
    if picks:
        notes.append("고른 모델: " + ", ".join(f"{p['model']} ${p['blended']:.2f}" for p in picks) + ".")
    return {"rows": rows, "notes": notes,
            "head": ["지표", "기준일 값", "값 날짜", "원천"],
            "md_rows": [[r["label"], r["text"], r["as_of"], r["extra"]] for r in rows]}
