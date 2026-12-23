# 승인된 실행 결과를 단일 파일 대시보드 HTML 로 렌더하고 history.csv 를 갱신하는 scorecard 빌더 (dashboard-design 스킬 기준 준수)
from __future__ import annotations

import html as html_lib
import json
import math
import re
from pathlib import Path
from typing import Any

from report_contract_lib import rel

from .engine import HISTORY_CSV, load_context, load_results, run_dir
from .paths import run_paths
from .inputs import ObsLookup
from .render_csv import append_history, history_rows
from . import render_common as rc
from .render_common import GATE_LABELS, METHOD_LABELS, SHARE_LABELS, YESNO_LABELS, factor_calc_text, inline_html  # noqa: F401 — 테스트·호환용 재노출
from .render_md import (DISCLAIMER, REVIEW_AREAS, STATUS_LABEL, TRIGGER_C14_NOTE, TRIGGER_COLUMNS, active_trigger_rows, fmt_num,
                        fmt_pct, fmt_score, fmt_usd)
from .schema import FACTOR_IDS, MOAT_FACTORS, TRAP_FACTORS, SchemaError, load_json_strict, sha256_file, validate_approval
from .stages import approval_mismatches, current_hashes, load_baseline, lock_path

GENERATOR = "stock-report-harness scorecard-builder"
SHORT = {"F1": "①", "F2": "②", "F3": "③", "F4": "④", "F5": "⑤", "F6": "⑥", "F7": "⑦", "F8": "⑧", "F9": "⑨"}
TYPE_CLASS = {"소비자": "consumer", "업무": "work", "거래": "trade", "부품": "part", "소비자·업무": "mix", "혼합": "mix"}


def dot_class(c: dict[str, Any]) -> str:
    """산점도 점의 색 이름. 규칙 v2.1 ④ 보유표가 있으면 비교 그룹(주 레이어), 없으면 지금처럼 주채널 유형이다."""
    calc = (c["factors"].get("F4") or {}).get("calc") or {}
    layer = calc.get("primary_layer")
    if layer:
        return f"layer-{layer}"
    # 2026-10-13: 보유표는 있는데 판매 칸이 없어 비교 그룹이 없는 회사는 범례의 '비교 그룹 없음' 색이다.
    return "layer-none" if calc.get("layers") or calc.get("cells") else TYPE_CLASS.get(c["type"], "mix")
OBS_STATUS_LABELS = {
    "verified": "검증 완료", "legacy_unverified": "사용자 원본 값·다시 확인 안 함", "not_applicable": "해당 없음",
    "not_disclosed": "미공시", "collection_failed": "수집 실패", "source_conflict": "출처 충돌",
    "incompatible_basis": "기준 비교 불가", "parse_failed": "파싱 실패",
    # 2026-09-16 FIX-58 1단계(7차 리뷰 D): 스키마에 있는데 라벨 사전에만 없어 원문 키가 그대로 나왔다.
    "unavailable": "산출 불가",
}
DECISION_STATUS = {"pending": "미결", "resolved": "확정", "documented": "문서화"}
CODE_RE = re.compile(r"C-\d{2}(?![\d\w/-])")
GLOSSARY_SLOT = "<!--scorecard:glossary-->"
# 2026-10-07 사용자 요청: 리포트 상단 탭. 첫 탭은 요약 카드와 순위표(지도는 그 아래)다. id 는 `tab-` 뒤에 붙는다.
TABS = (("summary", "요약"), ("companies", "기업 상세"), ("raw", "원자료"), ("triggers", "트리거"),
        ("method", "방법·규칙"), ("sources", "출처"))
def esc(value: Any) -> str:
    return html_lib.escape(str(value), quote=True)


def _flabel(rules: Any, fid: str) -> str:
    """항목 이름. 결정의 `affects` 처럼 항목이 아닌 값이 섞일 수 있는 자리는 그 값을 그대로 둔다(2026-10-08)."""
    return rc.factor_label(rules, fid) if fid in rc.FACTOR_LABELS else str(fid)


# ------------------------------------------------------------------ 색 도우미

def score_class(score: int | float | None, rules: Any = None, fid: str | None = None) -> str:
    if score is None:
        return "g0"
    # 2026-10-19 규칙 v3.0: 항목이 0~20 이라 0~5 눈금이 맞지 않는다. 만점 대비 비율로 같은 다섯 칸을 쓴다(20% 마다 한 칸).
    if rules is not None and fid and rc.is_layered(rules):
        hi = rules.factor_range(fid)[1]
        return "g0" if score <= 0 else f"g{min(5, max(1, math.floor(score / hi * 5 + 1e-9)))}"
    # 2026-10-12 규칙 v2.1: 0.5 단위 점수(예: 4.5)는 아래 정수 칸의 색을 쓴다.
    return {5: "g5", 4: "g4", 3: "g3", 2: "g2", 1: "g1"}.get(math.floor(score), "g0")


def trap_class(score: int | None, rules: Any = None, fid: str | None = None) -> str:
    if score is None:
        return "g0"
    # 2026-10-19 규칙 v3.0: 함정 항목 범위(−12~−20)의 비율로 옛 칸(0·−1·−2·−3 ÷ −5)을 그대로 옮긴다.
    if rules is not None and fid and rc.is_layered(rules):
        frac = score / rules.factor_range(fid)[0] if score else 0
        return "g5" if frac == 0 else "g4" if frac <= 0.2 else "g3" if frac <= 0.4 else "g2" if frac <= 0.6 else "g1"
    if score == 0:
        return "g5"
    if score >= -1:
        return "g4"
    if score >= -2:
        return "g3"
    if score >= -3:
        return "g2"
    return "g1"


def total_class(total: int | None, rules: Any = None) -> str:
    if total is None:
        return "g0"
    # 2026-10-19 규칙 v3.0: 과점 만점이 25 에서 100 으로 4배라 총점 문턱(15·12·6·1)도 같은 비율로 늘린다.
    if rules is not None and rc.is_layered(rules):
        k = rules.payload["scoring"]["moat_max"] / 25
        total = total / k
    if total >= 15:
        return "g5"
    if total >= 12:
        return "g4"
    if total >= 6:
        return "g3"
    if total >= 1:
        return "g2"
    return "g1"


# ------------------------------------------------------------------ CSS

# 2026-10-19 규칙 v3.0: 층·사업 단위 카드 블록과 카드 안 표. 층 정의가 있는 실행에만 붙여 옛 실행의 HTML 은 바이트 그대로다.
V3_CSS = """
:root{--g1:#ec6a6d}
.sc.bg-g0{color:var(--tx)}
.card[open] .cbody>*{min-width:0}
.scwrap{overflow-x:auto}
.scwrap svg{min-width:640px}
:root{--cat-layer-power:#c9b458;--cat-layer-foundry:#f0a05c;--cat-layer-chip_design:#e6c35c;--cat-layer-systems:#e08a6c;
  --cat-layer-dev_platform:#6fc7d9;--cat-layer-data_platform:#8fb0f0;--cat-layer-application:#f28cc0;
  --cat-layer-user_platform:#b195f5;--cat-layer-device:#9ad16a;--cat-layer-outside:#8a93a3}
.cv3{grid-column:1/-1;margin-bottom:6px}
.ctab{margin:14px 0 6px;font-size:var(--fs-sm);color:var(--tx2);font-weight:600}
.cnote{color:var(--tx3);font-size:var(--fs-sm);margin:6px 0 0;line-height:1.6}
details.unit{margin:8px 0 0;border-left:2px solid var(--line);padding:2px 0 2px 12px}
details.unit[open]{border-left-color:var(--acc)}
details.unit>summary{cursor:pointer;display:flex;justify-content:space-between;gap:12px;align-items:baseline;list-style:none;min-height:24px;padding:2px 0}
details.unit>summary::-webkit-details-marker{display:none}
details.unit>summary:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
details.unit>summary .uname{font-weight:600;color:var(--tx);min-width:0;overflow-wrap:anywhere}
details.unit>summary .uname::before{content:"▸ ";color:var(--tx3)}
details.unit[open]>summary .uname::before{content:"▾ "}
details.unit>summary .usc{color:var(--tx2);font-variant-numeric:tabular-nums;white-space:nowrap}
table.layers td .lw{display:block;font-size:var(--fs-sm);font-variant-numeric:tabular-nums}
/* 2026-10-20 사용자 지시: 열한 층 보유표가 오른쪽으로 잘린 줄 몰랐다. 머리글·칸을 접어 넓은 화면에서는 한 화면에 넣는다. */
table.layers th:not(.name),table.layers td:not(.name){padding:10px 6px;white-space:normal;word-break:keep-all}
/* 표가 화면보다 넓으면 위에 안내를 띄우고(JS 가 .scrollhint 를 만든다), 끝까지 밀지 않았으면 오른쪽 끝을 흐린다. */
.scrollhint{font-size:var(--fs-sm);color:var(--tx2);margin:0 0 6px;text-align:right}
/* 2026-10-20 사용자 지시: ①②③ 항목 안의 부분 정의와 부분 점수표 */
.fparts{margin:6px 0 10px}
/* 2026-10-20 사용자 지시: 과점·함정 두 칸이면 부분 점수표와 설명이 반쪽 폭에 갇혀 읽히지 않는다. 층 규칙 카드는 한 칸으로 쌓는다. */
.card[open] .cbody{grid-template-columns:1fr}
.cgrp+.cgrp{margin-top:14px;padding-top:10px;border-top:1px solid var(--line)}
/* 2026-10-20 사용자 지시: 칸을 접으면 폰에서 이름이 'Go ogl e' 처럼 쪼개지고 행 하나가 여러 줄이 됐다. 칸은 접지 않고
   한 행을 한 줄로 둔다(시장 이름·관문도 짧은 글자로 쓴다). 폰에서는 첫 열을 고정하고 옆으로 민다. */
.fparts table,.cv3 table{font-size:var(--fs-sm)}
.fparts th,.fparts td,.cv3 th,.cv3 td{padding:8px 8px;white-space:nowrap}
@media(max-width:640px){
  .fparts table,.cv3 table{border-collapse:separate;border-spacing:0}
  .fparts th.name,.fparts td.name,.cv3 th.name,.cv3 td.name{position:sticky;left:0;z-index:2;background:var(--bg2);max-width:9em;overflow:hidden;text-overflow:ellipsis}
  .fparts th.name,.cv3 th.name{background:var(--bg3)}
}
.fdef{color:var(--tx2);font-size:var(--fs-sm);line-height:1.6;margin:6px 0 0}
.fdefl{color:var(--tx2);font-size:var(--fs-sm);line-height:1.6;margin:4px 0 0;padding-left:18px}
/* 2026-10-20 사용자 지시: 점수 옆 만점. 점수보다 작고 흐리게 둔다. */
.fsc .fmax{font-weight:600;font-size:var(--fs-sm);color:var(--tx3)}
.thmax{display:block;font-size:var(--fs-sm);font-weight:400}
.tablewrap.more{-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 40px),rgba(0,0,0,.25));mask-image:linear-gradient(to right,#000 calc(100% - 40px),rgba(0,0,0,.25))}
"""


def css(layered: bool = False) -> str:
    return _BASE_CSS.strip() + ("\n" + V3_CSS.strip() if layered else "")


_BASE_CSS = """
:root{
  --bg:#0e1116;--bg2:#161a22;--bg3:#1d222c;--line:#2b313d;
  --tx:#e6e9ee;--tx2:#a3abba;--tx3:#7c8595;
  --g5:#1eb287;--g4:#4ad39c;--g3:#e9be4a;--g2:#f08a47;--g1:#e04e52;--g0:#4c5566;
  --acc:#5ea6f6;--warn:#e6a23c;--dang:#e04e52;
  --acc-soft:rgba(94,166,246,.10);--acc-line:rgba(94,166,246,.30);--acc-text:#bcd6fa;
  --good-soft:rgba(74,211,156,.09);--good-line:rgba(74,211,156,.28);--good-text:#a9edd0;
  --bad-soft:rgba(224,78,82,.09);--bad-line:rgba(224,78,82,.28);--bad-text:#f4a5a7;
  --warn-soft:rgba(230,162,60,.10);--warn-line:rgba(230,162,60,.32);--warn-text:#f6d8a3;
  --cat-consumer:#5ea6f6;--cat-work:#4ad39c;--cat-trade:#b195f5;--cat-part:#f0a05c;--cat-mix:#f28cc0;
  /* 2026-10-12 규칙 v2.1: 산점도를 비교 그룹(④ 주 레이어)으로 칠한다. */
  --cat-layer-chip:#f0a05c;--cat-layer-server:#e6c35c;--cat-layer-platform:#b195f5;--cat-layer-cloud:#4ad39c;
  --cat-layer-model:#5ea6f6;--cat-layer-app:#f28cc0;--cat-layer-none:#8a93a3;
  /* 2026-09-17 FIX-75: 방법 절의 아홉 항목이 똑같이 생긴 블록으로 이어져 구분이 되지 않았다(사용자 지적).
     과점 다섯은 차가운 쪽, 함정 넷은 따뜻한 쪽에서 고르되 서로 섞이지 않는 색조를 준다. */
  --f1:#5ea6f6;--f2:#b195f5;--f3:#4ad39c;--f4:#6fd0d8;--f5:#f28cc0;
  --f6:#f0a05c;--f7:#e6a23c;--f8:#e0798f;--f9:#e04e52;
  --cat-trade-soft:rgba(177,149,245,.14);--cat-part-soft:rgba(240,160,92,.14);--cat-mix-soft:rgba(242,140,192,.14);
  /* 2026-09-17 FIX-65 S2: 본문 14 → 16px. 표는 본문보다 한 단계만 아래(15px)로 둔다. */
  --fs-sm:14px;--fs-md:15px;--fs-base:16px;--fs-lg:18px;--fs-2xl:24px;--fs-3xl:30px;
}
*{box-sizing:border-box;margin:0;padding:0}
html{font-size:var(--fs-base)}
body{background:var(--bg);color:var(--tx);font-family:'Pretendard Variable','Pretendard',-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic',sans-serif;line-height:1.7;-webkit-font-smoothing:antialiased;padding:0 0 64px;font-variant-numeric:tabular-nums}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px}
h1{font-size:clamp(26px,4vw,34px);font-weight:800;letter-spacing:-.02em;line-height:1.25}
h2{font-size:clamp(18px,2.4vw,24px);font-weight:700;margin:48px 0 8px;letter-spacing:-.01em}
h2 .num{color:var(--acc);margin-right:8px}
h3{font-size:var(--fs-lg);font-weight:700;margin:24px 0 8px}
p{font-size:var(--fs-base)}
.sub{color:var(--tx2);font-size:var(--fs-md)}
.mono{font-variant-numeric:tabular-nums}
.num-cell{text-align:right}
a{color:var(--acc);text-decoration:none;overflow-wrap:anywhere}
a:hover{text-decoration:underline}
header{background:var(--bg2);border-bottom:1px solid var(--line);padding:32px 0 24px;margin-bottom:8px}
.badge{display:inline-block;background:var(--acc-soft);color:var(--acc);border:1px solid var(--acc-line);padding:4px 10px;border-radius:99px;font-size:var(--fs-sm);font-weight:600;margin-bottom:12px}
.lede{color:var(--tx2);font-size:var(--fs-base);margin-top:12px;max-width:760px;line-height:1.75}
.notice{border:1px solid var(--warn-line);border-left:3px solid var(--warn);background:var(--warn-soft);border-radius:8px;padding:14px 16px;font-size:var(--fs-md);color:var(--warn-text);margin:16px 0}
.notice.info{border-color:var(--acc-line);border-left-color:var(--acc);background:var(--acc-soft);color:var(--acc-text)}
.notice.bad{border-color:var(--bad-line);border-left-color:var(--dang);background:var(--bad-soft);color:var(--bad-text)}
.notice.good{border-color:var(--good-line);border-left-color:var(--g4);background:var(--good-soft);color:var(--good-text)}
.notice b{color:inherit}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(178px,100%),1fr));gap:12px;margin:20px 0}
.kpi{background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:18px 18px;min-width:0}
.kpi .k{font-size:var(--fs-sm);color:var(--tx3);font-weight:600}
.kpi .v{font-size:var(--fs-3xl);font-weight:800;margin:4px 0 2px;letter-spacing:-.02em;overflow-wrap:anywhere}
.kpi .d{font-size:var(--fs-md);color:var(--tx2)}
.chartbox{background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:20px;margin:20px 0;min-width:0}
.chartbox svg{width:100%;height:auto;display:block}
.legend{display:flex;flex-wrap:wrap;gap:12px 16px;margin-top:12px;font-size:var(--fs-md);color:var(--tx2)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:middle}
.tablewrap{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--bg2)}
table{border-collapse:collapse;width:100%;font-size:var(--fs-md)}
th,td{padding:14px 12px;text-align:center;border-bottom:1px solid var(--line);white-space:nowrap;vertical-align:middle}
th{background:var(--bg3);font-weight:700;font-size:var(--fs-sm);line-height:20px;color:var(--tx2)}
th.sort{cursor:pointer;user-select:none}
th.sort:hover{color:var(--tx)}
th[aria-sort="ascending"]::after{content:" ▲";font-size:var(--fs-sm)}
th[aria-sort="descending"]::after{content:" ▼";font-size:var(--fs-sm)}
th.name,td.name{text-align:left;padding-left:14px}
td.text,th.text{text-align:left;white-space:normal;min-width:180px;line-height:1.65}
tbody tr.row{cursor:pointer}
tbody tr.row:hover{background:var(--acc-soft)}
.rk{display:inline-flex;align-items:center;justify-content:center;min-width:24px;height:24px;padding:0 6px;border-radius:6px;background:var(--bg3);font-size:var(--fs-sm);font-weight:700;color:var(--tx2)}
.rk.top{background:var(--good-soft);color:var(--g4)}
/* 2026-10-13 사용자 지시: ① AI 수익화 두 조건 설명 상자와, 판정 줄의 (가)·(나) 표지 색 */
.cond{display:inline-block;padding:0 6px;margin:0 1px;border-radius:6px;font-weight:700;border:1px solid transparent;white-space:nowrap}
.cond-a{background:var(--acc-soft);color:var(--acc-text);border-color:var(--acc-line)}
.cond-b{background:var(--warn-soft);color:var(--warn-text);border-color:var(--warn-line)}
.condbox{margin:24px 0;padding:20px 22px;border:1px solid var(--line);border-radius:12px;background:var(--bg2);line-height:1.75}
.condbox h3{margin:0 0 12px}
.condbox>p{margin:8px 0}
.condrow{display:grid;grid-template-columns:auto 1fr;gap:16px;align-items:start;margin:18px 0}
.condrow .cond{font-size:var(--fs-lg);padding:4px 12px}
.condrow p{margin:6px 0 0}
.condres{margin-top:18px;padding-top:14px;border-top:1px dashed var(--line)}
/* 2026-10-13 사용자 지시: 토큰 단가 지수는 국면 지표 탭 맨 위에 큰 숫자로 */
.tokhero{margin:16px 0 28px;padding:18px 20px;border:1px solid var(--acc-line);border-radius:12px;background:var(--acc-soft)}
.tokhero h3{margin:0 0 4px}
.tokhero .kpis{margin:14px 0 10px}
.kpi.tok .v{font-size:calc(var(--fs-3xl) * 1.3);color:var(--acc-text)}
.kpi.tok .v .u{font-size:var(--fs-md);font-weight:600;color:var(--tx2);letter-spacing:0}
.kpi.tok .d.src{font-size:var(--fs-sm);color:var(--tx3);margin-top:6px}
.sc{display:inline-flex;align-items:center;justify-content:center;min-width:26px;height:24px;padding:0 4px;border-radius:6px;font-weight:700;font-size:var(--fs-md);color:#0b0d11}
.sc.g0{color:var(--tx)}
.bg-g5{background:var(--g5)}.bg-g4{background:var(--g4)}.bg-g3{background:var(--g3)}.bg-g2{background:var(--g2)}.bg-g1{background:var(--g1)}.bg-g0{background:var(--g0)}
.c-g5{color:var(--g5)}.c-g4{color:var(--g4)}.c-g3{color:var(--g3)}.c-g2{color:var(--g2)}.c-g1{color:var(--g1)}.c-g0{color:var(--tx3)}
/* 2026-09-17 FIX-65 S1: SVG `<text>`·`<tspan>` 은 `color` 가 아니라 `fill` 로 칠해진다. 위 등급 클래스를
   그대로 달면 글자가 상속 기본값(검정)으로 떨어져 어두운 차트에서 사라진다. 같은 이름에 fill 을 준다. */
svg .c-g5{fill:var(--g5)}svg .c-g4{fill:var(--g4)}svg .c-g3{fill:var(--g3)}svg .c-g2{fill:var(--g2)}svg .c-g1{fill:var(--g1)}svg .c-g0{fill:var(--tx3)}
.tot{font-weight:800;font-size:var(--fs-lg)}
.divider{border-left:2px solid var(--line)}
/* 2026-10-13 사용자 지시: AI 수익화는 ① 의 부가 조건이라 독립 항목처럼 보이지 않게 ① 열과 같은 바탕으로 묶는다 */
th.f1grp,td.f1grp,th.f1sub,td.f1sub{background:var(--bg3)}
th.f1sub,td.f1sub{border-left:1px dashed var(--line)}
.subof{display:block;font-size:var(--fs-sm);font-weight:400;color:var(--tx3)}
.pending-list{list-style:none;margin:12px 0 0}
.pending-list li{padding:11px 14px;border:1px solid var(--warn-line);background:var(--warn-soft);border-radius:8px;margin:6px 0;font-size:var(--fs-md);color:var(--warn-text)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(340px,100%),1fr));gap:12px;margin-top:14px}
.card{background:var(--bg2);border:1px solid var(--line);border-radius:12px;overflow:hidden;min-width:0}
.card[open]{grid-column:1/-1;border-color:var(--acc-line)}
.card>summary{padding:16px 18px;cursor:pointer;list-style:none;display:flex;align-items:flex-start;gap:8px 12px;min-height:44px;flex-wrap:wrap}
.card>summary::-webkit-details-marker{display:none}
.card[open]>summary{border-bottom:1px solid var(--line)}
/* 이름 쪽이 최소 190px 을 요구하게 해서, 점수 칸이 길어져도 기업명이 한두 글자 폭으로 접히지 않고
   점수 칸이 다음 줄로 내려가게 한다. min-width:0 은 자기 줄에서의 축소만 허용한다. */
.chead{flex:1 1 190px;min-width:0}
.cname{font-weight:700;font-size:var(--fs-lg);display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.pill{font-size:var(--fs-sm);font-weight:700;padding:2px 7px;border-radius:99px;background:var(--bg3);color:var(--tx2)}
.pill.consumer{background:var(--acc-soft);color:var(--cat-consumer)}
.pill.work{background:var(--good-soft);color:var(--cat-work)}
.pill.trade{background:var(--cat-trade-soft);color:var(--cat-trade)}
.pill.part{background:var(--cat-part-soft);color:var(--cat-part)}
.pill.mix{background:var(--cat-mix-soft);color:var(--cat-mix)}
.pill.warn{background:var(--warn-soft);color:var(--warn-text)}
/* 카드에서 먼저 읽혀야 하는 것은 한 줄 요약이다. 출처 표시는 그 아래 작은 캡션으로 내린다. */
.cquote{font-size:var(--fs-base);color:var(--tx2);margin-top:6px;padding-left:10px;border-left:2px solid var(--acc-line);line-height:1.55}
.cprov{font-size:var(--fs-sm);color:var(--tx3);margin-top:4px;line-height:1.4}
.cscore{text-align:right;flex:1 1 auto;min-width:0}
.cscore .t{font-size:var(--fs-3xl);font-weight:800;letter-spacing:-.03em;line-height:1}
.cscore .s{font-size:var(--fs-sm);color:var(--tx3);margin-top:3px}
.crank{font-size:var(--fs-sm);color:var(--tx3);margin-top:4px;line-height:1.45}
.cbody{padding:8px 18px 16px}
.card[open] .cbody{display:grid;grid-template-columns:1fr 1fr;gap:0 28px;align-items:start}
.cgrp{min-width:0}
.cgh{font-size:var(--fs-sm);font-weight:800;letter-spacing:.04em;padding:6px 0 2px}
.cgh.p{color:var(--g4)}.cgh.n{color:var(--g2)}
.frow{padding:10px 0;border-bottom:1px solid var(--line);font-size:var(--fs-md)}
.frow:last-child{border-bottom:none}
.fhead{display:flex;align-items:baseline;gap:8px;margin-bottom:4px;flex-wrap:wrap}
.flab{color:var(--tx2);font-weight:700;font-size:var(--fs-md);white-space:nowrap}
.fsc{font-weight:900;font-size:var(--fs-base);min-width:22px;white-space:nowrap}
/* flex:1 1 auto + min-width:0 이면 남은 폭이 20px 이어도 줄바꿈 없이 눌려서 한두 글자씩 접힌다.
   basis 를 주면 그 폭이 안 나올 때 아예 다음 줄로 내려간다. */
.fst{color:var(--tx3);font-size:var(--fs-sm);flex:1 1 160px;min-width:0;line-height:1.4}
.fcalc{color:var(--tx3);font-size:var(--fs-sm);margin:2px 0 4px;overflow-wrap:anywhere}
.fsrc{color:var(--tx3);font-size:var(--fs-sm);margin:4px 0 2px}
.figures td.mono,.figures th:not(.name):not(.text){text-align:right}
.fpts{margin:0;padding-left:18px;color:var(--tx);line-height:1.7}
/* 2026-09-17 FIX-65 S2: `Apple·NVIDIA·AMD·Broadcom·MediaTek` 처럼 가운뎃점으로 이어진 토큰이 한 낱말로
   취급돼 좁은 화면에서 카드 밖으로 잘려 나갔다. 다른 목록과 같은 줄바꿈 규칙을 준다. */
.fpts li{margin:6px 0;overflow-wrap:anywhere}
.fpts li.warn{color:var(--warn-text)}
/* 2026-09-18 FIX-79: 점수를 깎은 사유와 참고용 경고가 같은 딱지였다. 사유는 빨강 계열, 상한은 주황, 참고는 옅게. */
.fpts li.warn.note{color:var(--tx2)}
.fpts li.warn.note .wk{color:var(--tx2);background:var(--bg3);border-color:var(--line)}
.fpts li.warn.cut{color:var(--tx)}
.fpts li.warn.cut .wk{color:var(--bad-text);background:var(--bad-soft);border-color:var(--bad-line)}
.fpts li.warn.cap .wk{color:var(--warn-text);background:var(--warn-soft);border-color:var(--warn-line)}
.fpts li.warn .wk{display:inline-block;font-size:var(--fs-sm);font-weight:700;color:var(--warn-text);background:var(--warn-soft);border:1px solid var(--warn-line);border-radius:4px;padding:0 6px;margin-right:6px}
/* 2026-10-07 사용자 지시: 판단 근거 세 칸. 판정(위 목록) 아래에 올릴 근거와 내릴 근거를 나란히 둔다. */
.fdir{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:8px 0 2px}
.fdir>div{border:1px solid var(--line);border-radius:8px;padding:8px 10px;min-width:0}
.fdir .fup{background:var(--good-soft);border-color:var(--good-line)}
.fdir .fdown{background:var(--bad-soft);border-color:var(--bad-line)}
.fdir .fdh{font-size:var(--fs-sm);font-weight:700;margin-bottom:2px}
.fdir .fup .fdh{color:var(--good-text)}
.fdir .fdown .fdh{color:var(--bad-text)}
.fdir .fpts{padding-left:16px}
.fdir .none{color:var(--tx3);font-size:var(--fs-sm);margin:2px 0}
.cite{font-size:var(--fs-sm);color:var(--tx3)}
.cite a{white-space:nowrap}
@media(max-width:860px){.fdir{grid-template-columns:1fr}}
/* 2026-10-07 사용자 요청: 상단 탭. 머리 아래에 붙어 있고 좁은 화면에서는 가로로 밀어 본다. JS 가 없으면 탭 바는 숨고 패널은 모두 보인다. */
.tabs{position:sticky;top:0;z-index:30;display:flex;gap:4px;overflow-x:auto;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 0 8px;margin:4px 0 8px;scrollbar-width:none}
.tabs::-webkit-scrollbar{display:none}
/* 좁은 화면에서 뒤쪽 탭이 잘려 있으면 오른쪽 끝을 흐리게 해 더 있다는 것을 알린다(JS 가 .more 를 세운다). */
.tabs.more{-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(to right,#000 calc(100% - 48px),transparent)}
.tabs button{flex:0 0 auto;min-height:40px;padding:8px 14px;border:1px solid transparent;border-radius:8px;background:transparent;color:var(--tx2);font:inherit;font-size:var(--fs-md);font-weight:600;cursor:pointer}
.tabs button:hover{color:var(--tx);background:var(--bg2)}
.tabs button[aria-selected="true"]{color:var(--acc-text);background:var(--acc-soft);border-color:var(--acc-line)}
.tabs button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.tabpanel>h2:first-child{margin-top:18px}
.tabpanel [id]{scroll-margin-top:72px}
@media print{.tabs{display:none}.tabpanel[hidden]{display:block!important}}
/* 2026-10-07: 트리거 표 두 덩어리. 왼쪽 메타 칸은 좁게 고정하고 오른쪽 글 칸이 나머지를 쓴다. */
.trig th:first-child,.trig td.tmeta{width:190px;min-width:0}
.trig td.tmeta{white-space:normal;text-align:left;vertical-align:top;line-height:1.6;color:var(--tx2);font-size:var(--fs-sm)}
.trig td.tmeta .mono{color:var(--tx);font-weight:700}
.trig td.tmeta a{white-space:nowrap;overflow-wrap:normal}
.trig td.text{vertical-align:top;overflow-wrap:anywhere}
.trig td.text p{margin:0 0 8px}
.trig td.text p:last-child{margin-bottom:0}
.trig .tk{display:inline-block;font-size:var(--fs-sm);color:var(--tx2);margin-right:6px}
@media(max-width:640px){.trig thead{display:none}.trig td.tmeta,.trig td.text{display:block;width:auto}.trig td.tmeta{border-bottom:0;padding-bottom:4px}}
.fpts li.d2{margin-left:14px;color:var(--tx2);list-style:circle}
.fpts del{color:var(--tx3)}
details.blk{background:var(--bg2);border:1px solid var(--line);border-radius:10px;margin:10px 0;overflow:hidden}
details.blk>summary{padding:12px 16px;cursor:pointer;font-weight:700;font-size:var(--fs-base);list-style:none;display:flex;justify-content:space-between;min-height:44px;align-items:center}
details.blk>summary::-webkit-details-marker{display:none}
details.blk>summary::after{content:'▾';color:var(--tx3)}
details.blk[open]>summary::after{content:'▴'}
details.blk .inner{padding:0 16px 14px}
ul.tight{margin:10px 0 0 20px;font-size:var(--fs-md);color:var(--tx);line-height:1.7}
ul.tight li{margin:8px 0;overflow-wrap:anywhere}
footer{margin-top:48px;padding-top:20px;border-top:1px solid var(--line);color:var(--tx3);font-size:var(--fs-md)}
footer p{margin:6px 0;font-size:var(--fs-md)}
.w8{font-weight:800}.b{font-weight:700}.big{font-size:var(--fs-lg)}.narrow,td.text.narrow,th.text.narrow{min-width:0}
.mt-8{margin-top:8px}.mt-12{margin-top:12px}.mt-14{margin-top:14px}
tr.priv{opacity:.75}
.pill.legacy{background:var(--warn-soft);color:var(--warn-text);margin-right:4px}
.pill.no{background:var(--bad-soft);color:var(--bad-text)}
/* C-번호는 hover 가 없는 터치에서도 눌러서 뜻을 볼 수 있어야 한다. 앵커 링크라 키보드 Tab 으로도 닿는다. */
.ccode{display:inline-block;min-height:24px;line-height:24px;padding:0 5px;border-radius:5px;background:var(--acc-soft);border:1px solid var(--acc-line);color:var(--acc-text);font-weight:700;font-variant-numeric:tabular-nums;text-decoration:none;white-space:nowrap}
.ccode:hover,.ccode:focus-visible{background:var(--acc-line);color:var(--tx);text-decoration:none}
.cdec{background:var(--bg2);border:1px solid var(--line);border-radius:10px;margin:8px 0;overflow:hidden;scroll-margin-top:16px}
.cdec:target{border-color:var(--acc);box-shadow:0 0 0 1px var(--acc-line)}
.cdec>summary{padding:14px 16px;cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-height:44px;font-size:var(--fs-md)}
.cdec>summary::-webkit-details-marker{display:none}
.cdec>summary::after{content:'▾';color:var(--tx3);margin-left:auto}
.cdec[open]>summary::after{content:'▴'}
.cdec>summary .id{font-weight:800;font-variant-numeric:tabular-nums;color:var(--acc-text)}
.cdec>summary .ttl{color:var(--tx2);flex:1 1 200px;min-width:0;line-height:1.45}
.cdec .inner{padding:0 14px 14px;border-top:1px solid var(--line);margin-top:-1px}
/* 2026-09-17 FIX-65 S3: `방법과 규칙` 이 긴 문장을 한 덩어리 목록으로 쏟아내 어디서 끊어 읽을지
   알 수 없었고, 문장 중간의 C-번호는 링크를 눌러 다른 절로 뛰어야 뜻을 알 수 있었다.
   줄마다 블록으로 떼고 그 자리에서 결정 요약을 펼쳐 보게 한다(hover 가 아니라 클릭이라 터치에서도 된다). */
.mblk{background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:12px 0;min-width:0}
.mblk .mtag{display:inline-flex;align-items:center;justify-content:center;min-width:34px;height:34px;border-radius:8px;background:var(--acc-soft);border:1px solid var(--acc-line);color:var(--acc-text);font-size:var(--fs-lg);font-weight:800;margin-bottom:8px}
.mblk .mtext{font-size:var(--fs-md);line-height:1.8;color:var(--tx);overflow-wrap:anywhere}
.mblk .mtext+.mtext{margin-top:8px}
/* 2026-09-17 FIX-75: 항목별 카드. 기업별 상세와 같은 접기 구조이고, 왼쪽 띠와 번호 배지가 항목 색이다. */
.fcard .fdef{font-size:var(--fs-md);color:var(--tx2);line-height:1.5}
.fsec>h4 span{font-weight:400;color:var(--tx3);margin-left:8px}
.fsec .fq{font-size:var(--fs-lg);font-weight:700;color:var(--fc,var(--acc));line-height:1.55;margin-bottom:10px}
.fsec .fex{background:var(--bg3);border-radius:8px;padding:12px 14px;margin-top:8px}
.fsec .fex p{font-size:var(--fs-md);line-height:1.8;color:var(--tx2)}
.fsec .fex p+p{margin-top:10px}
.fnote{margin-top:10px;font-size:var(--fs-sm);line-height:1.7;color:var(--tx3);border-left:2px solid var(--line);padding-left:10px}
.fnote.warn{color:var(--warn-text);border-left-color:var(--warn-line);background:var(--warn-soft);padding:8px 10px;border-radius:0 6px 6px 0}
.fcards{display:flex;flex-direction:column;gap:10px;margin-top:12px}
.fcard{border:1px solid var(--line);border-left:4px solid var(--fc,var(--acc));border-radius:10px;background:var(--bg2);overflow:hidden}
.fcard>summary{display:flex;align-items:center;gap:14px;padding:14px 16px;cursor:pointer;list-style:none;min-height:44px}
.fcard>summary::-webkit-details-marker{display:none}
.fcard>summary::after{content:'▾';color:var(--tx3);margin-left:auto;font-size:var(--fs-lg)}
.fcard[open]>summary::after{content:'▴'}
.fcard[open]>summary{border-bottom:1px solid var(--line)}
/* 번호가 본문 글자에 묻혀 보이지 않았다 — 배지로 세우고 크게 키운다. */
.fcard .fnum{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:10px;font-size:var(--fs-2xl);font-weight:800;line-height:1;color:var(--fc,var(--acc));background:color-mix(in srgb,var(--fc,var(--acc)) 12%,transparent);border:1px solid color-mix(in srgb,var(--fc,var(--acc)) 32%,transparent)}
.fcard .fmeta{display:flex;flex-direction:column;gap:4px;min-width:0}
.fcard .fttl{font-size:var(--fs-lg);font-weight:700;color:var(--tx);line-height:1.3}
.fcard .fsub{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;font-size:var(--fs-sm);color:var(--tx2)}
.fcard .frange{font-variant-numeric:tabular-nums;color:var(--tx3)}
.fbadge{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:var(--fs-sm);font-weight:700;border:1px solid}
.fbadge.human{color:var(--warn-text);background:var(--warn-soft);border-color:var(--warn-line)}
.fbadge.measured{color:var(--good-text);background:var(--good-soft);border-color:var(--good-line)}
.fbadge.human.soft{color:var(--acc-text);background:var(--acc-soft);border-color:var(--acc-line)}
.fbadge.mixed{color:var(--tx2);background:var(--bg3);border-color:var(--line)}
.fbody{padding:14px 16px 16px}
.fsec+.fsec{margin-top:16px;border-top:1px dashed var(--line);padding-top:14px}
.fsec>h4{font-size:var(--fs-sm);font-weight:700;color:var(--tx3);letter-spacing:.02em;margin-bottom:8px}
.fsec .mtext{font-size:var(--fs-md);line-height:1.8;color:var(--tx);overflow-wrap:anywhere}
.fsec .mtext+.mtext{margin-top:8px}
.mlist{margin:8px 0 0 2px;padding-left:16px;display:flex;flex-direction:column;gap:7px}
.mlist li{font-size:var(--fs-md);line-height:1.75;color:var(--tx2);overflow-wrap:anywhere}
.mlist .mlist{margin-top:7px;padding-left:15px;border-left:1px solid var(--line)}
.mlist .mlist li{color:var(--tx3)}
.frowlink{color:var(--tx);text-decoration:none;border-bottom:1px dotted var(--line)}
.frowlink:hover{color:var(--acc-text)}
@media(max-width:520px){
  .fcard>summary{gap:10px;padding:12px}
  .fcard .fnum{width:38px;height:38px;font-size:var(--fs-lg)}
  .fbody{padding:12px}
  .mlist{padding-left:14px}
}
.fcard[data-factor="F1"]{--fc:var(--f1)}
.fcard[data-factor="F2"]{--fc:var(--f2)}
.fcard[data-factor="F3"]{--fc:var(--f3)}
.fcard[data-factor="F4"]{--fc:var(--f4)}
.fcard[data-factor="F5"]{--fc:var(--f5)}
.fcard[data-factor="F6"]{--fc:var(--f6)}
.fcard[data-factor="F7"]{--fc:var(--f7)}
.fcard[data-factor="F8"]{--fc:var(--f8)}
.fcard[data-factor="F9"]{--fc:var(--f9)}
.mdecs{margin-top:12px;border-top:1px dashed var(--line);padding-top:10px}
.mdecs>.lbl{display:block;font-size:var(--fs-sm);font-weight:700;color:var(--tx3);margin-bottom:6px}
.mdec{border:1px solid var(--line);border-radius:8px;background:var(--bg3);margin:6px 0;overflow:hidden}
.mdec>summary{display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-height:44px;padding:8px 12px;cursor:pointer;list-style:none;font-size:var(--fs-sm)}
.mdec>summary::-webkit-details-marker{display:none}
.mdec>summary::after{content:'▾';color:var(--tx3);margin-left:auto}
.mdec[open]>summary::after{content:'▴'}
.mdec>summary .id{font-weight:800;color:var(--acc-text);font-variant-numeric:tabular-nums}
.mdec>summary .gist{color:var(--tx2);flex:1 1 200px;min-width:0;line-height:1.6}
.mdec .full{padding:0 12px 12px;font-size:var(--fs-sm);line-height:1.75;color:var(--tx);border-top:1px solid var(--line);padding-top:10px;overflow-wrap:anywhere}
.mdec .full .pick{display:block;margin-top:8px;color:var(--tx3)}
/* 2026-09-17 FIX-66: 본문 코드 → 색인. 절마다 첫 등장에만 이름을 같이 보인다. */
/* 문장 속 링크라 WCAG 2.5.8 의 inline 예외에 들지만, 좁은 화면에서 실제로 누를 수 있어야 한다.
   좌우 여백으로 24px 를 채우고 음수 마진으로 글줄 간격은 그대로 둔다. */
.tcode{display:inline-block;min-width:24px;min-height:24px;line-height:20px;padding:2px 5px;margin:0 -3px;text-align:center;border-radius:4px;border-bottom:1px dotted var(--tx3);color:inherit;text-decoration:none;font-variant-numeric:tabular-nums;white-space:nowrap}
.tcode:hover,.tcode:focus-visible{background:var(--acc-soft);border-bottom-color:var(--acc);color:var(--acc-text);text-decoration:none}
.tcode.first{border-bottom:none}
.tcode .tname{margin-left:4px;padding:1px 6px;border-radius:5px;background:var(--bg3);color:var(--tx2);font-size:.85em;font-weight:600}
.ixblk{background:var(--bg2);border:1px solid var(--line);border-radius:10px;margin:10px 0;overflow:hidden}
.ixblk>summary{padding:14px 16px;cursor:pointer;list-style:none;display:flex;align-items:baseline;gap:6px 12px;flex-wrap:wrap;min-height:44px;font-size:var(--fs-md)}
.ixblk>summary::-webkit-details-marker{display:none}
.ixblk>summary::after{content:'▾';color:var(--tx3);margin-left:auto}
.ixblk[open]>summary::after{content:'▴'}
.ixblk .ixlead{color:var(--tx2);flex:1 1 260px;min-width:0;line-height:1.6;font-size:var(--fs-sm)}
.ixbody{border-top:1px solid var(--line);padding:6px 16px 14px}
.ixrow{display:grid;grid-template-columns:minmax(118px,max-content) minmax(110px,24ch) 1fr;gap:4px 16px;align-items:baseline;padding:11px 0;border-bottom:1px solid var(--line);scroll-margin-top:16px}
.ixrow:last-child{border-bottom:none}
.ixrow:target{background:var(--acc-soft);border-radius:8px;padding-left:8px;padding-right:8px}
.ixid{font-weight:800;color:var(--acc-text);font-variant-numeric:tabular-nums;word-break:keep-all}
.ixname{font-weight:700;color:var(--tx);min-width:0}
.ixnote{color:var(--tx2);line-height:1.7;min-width:0;overflow-wrap:anywhere;font-size:var(--fs-sm)}
.ixsrc{display:block;margin-top:4px;color:var(--tx3);font-size:.9em}
/* 결정 요약이 내부 메모일 때 이 실행에서 무엇을 뜻하는지 덧붙이는 자리(FIX-66 S3). */
.runnote{display:block;margin-top:8px;padding-left:10px;border-left:2px solid var(--acc-line);color:var(--tx2);line-height:1.7}
@media(max-width:640px){.ixrow{grid-template-columns:1fr;gap:2px}.ixrow .ixnote{margin-top:4px}}
/* 상태와 근거는 다른 정보인데 붙어 한 단어처럼 읽혔다(`승계 manual`). 라벨을 달아 가른다. */
.fst{display:inline-flex;flex-wrap:wrap;gap:4px 8px;align-items:baseline}
.fst .k{color:var(--tx3);font-size:.88em}
.fst .sep{color:var(--line)}
.fst .weak{color:var(--warn-text)}
/* 2026-09-17 FIX-65 S4: 14행짜리 막대를 폰 폭에 비율로 욱여넣으면 글자가 6px 로 줄어 읽히지 않는다.
   좌표계를 720 으로 좁게 잡고 여기서 아래 하한·상한을 준다 — 좁은 화면은 이 칸 안에서만 가로로 스크롤된다. */
.mtwrap{overflow-x:auto}
.mtwrap svg{min-width:560px;max-width:860px;margin:0 auto}
.dl{display:grid;grid-template-columns:auto 1fr;gap:9px 16px;font-size:var(--fs-md);margin-top:12px}
.dl dt{color:var(--tx3);font-weight:700;white-space:nowrap}
.dl dd{color:var(--tx);min-width:0;overflow-wrap:anywhere;line-height:1.7}
@media(max-width:520px){.dl{grid-template-columns:1fr;gap:2px}.dl dd{margin-bottom:8px}}
.m-only{display:none}
@media(max-width:860px){.card[open] .cbody{grid-template-columns:1fr}}
@media(max-width:1180px){
  /* 표가 가로로 스크롤되는 폭이면 행 이름을 놓치지 않게 첫 두 열을 고정한다.
     sticky 는 border-collapse:collapse 에서 테두리를 못 끌고 오므로 separate 로 바꾼다. */
  #mainTable{border-collapse:separate;border-spacing:0}
  /* 2026-10-13: 순위 열을 빼서 기업명 열이 첫 열이다. */
  #mainTable th.name,#mainTable td.name{position:sticky;left:0;z-index:2;background:var(--bg2)}
  #mainTable th.name{background:var(--bg3)}
  #mainTable tbody tr.row:hover td{background:var(--bg2)}
  /* 자료 확보 표도 가로로 스크롤되므로 기업명을 고정한다. 열은 숨기지 않는다 — 모든 항목이 그대로 남아야 한다. */
  #availTable{border-collapse:separate;border-spacing:0}
  #availTable th.name,#availTable td.name{position:sticky;left:0;z-index:2;background:var(--bg2);max-width:132px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #availTable th.name{background:var(--bg3)}
  #availTable td.text{min-width:150px}
  /* 2026-10-12 규칙 v2.1: 층별 보유표도 가로로 스크롤되므로 기업명을 고정한다. */
  table.layers{border-collapse:separate;border-spacing:0}
  table.layers th.name,table.layers td.name{position:sticky;left:0;z-index:2;background:var(--bg2);max-width:132px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  table.layers th.name{background:var(--bg3)}
}
@media(max-width:640px){
  .cards{grid-template-columns:1fr}
  .kpi .v,.cscore .t{font-size:var(--fs-2xl)}
  .m-only{display:inline}
  #mainTable th:not(.keep),#mainTable td:not(.keep){display:none}
  #mainTable th.name,#mainTable td.name{max-width:132px;overflow:hidden;text-overflow:ellipsis}
}
"""


# ------------------------------------------------------------------ JS

V3_JS = """
(function(){
  // 2026-10-20 사용자 지시: 가로로 넘치는 표는 처음 보는 사람이 옆에 열이 더 있는 줄 모른다.
  // 넘칠 때만 표 위에 안내를 띄우고, 끝까지 밀지 않았으면 오른쪽 끝을 흐린다. 숨은 탭·닫힌 카드의 표는 열릴 때 다시 잰다.
  const wraps=[...document.querySelectorAll('.tablewrap')]; if(!wraps.length) return;
  function check(w){
    if(!w.offsetParent) return;
    const over=w.scrollWidth>w.clientWidth+2;
    let hint=w.previousElementSibling;
    if(!(hint&&hint.classList.contains('scrollhint'))){
      if(!over) return;
      hint=document.createElement('p'); hint.className='scrollhint'; hint.textContent='표가 화면보다 넓다. 옆으로 밀면 열이 더 있다 →'; w.before(hint);
    }
    hint.hidden=!over;
    w.classList.toggle('more',over&&w.scrollLeft+w.clientWidth<w.scrollWidth-2);
  }
  function all(){wraps.forEach(check);}
  wraps.forEach(w=>w.addEventListener('scroll',()=>check(w),{passive:true}));
  addEventListener('resize',all);
  document.addEventListener('toggle',all,true);
  document.addEventListener('click',e=>{if(e.target.closest('.tabs [data-tab]')) setTimeout(all,0);});
  addEventListener('hashchange',()=>setTimeout(all,0));
  all();
})();
"""


def js(layered: bool = False) -> str:
    return _base_js() + ("\n" + V3_JS.strip() if layered else "")


def _base_js() -> str:
    return """
(function(){
  // 2026-10-07 사용자 요청: 한 페이지가 길어 절을 상단 탭으로 나눈다. JS 가 없으면 모든 패널이 보인다(hidden 은 JS 가 세운다).
  const panels=[...document.querySelectorAll('.tabpanel')]; if(!panels.length) return;
  const tabs=[...document.querySelectorAll('.tabs [data-tab]')];
  const bar=document.querySelector('.tabs');
  function activate(id,remember){
    if(!panels.some(p=>p.id===id)) return false;
    panels.forEach(p=>{p.hidden=(p.id!==id);});
    tabs.forEach(t=>{const on=t.dataset.tab===id; t.setAttribute('aria-selected',on?'true':'false'); t.tabIndex=on?0:-1;
      if(on&&bar&&!bar.hidden) bar.scrollLeft=Math.max(0,t.offsetLeft-(bar.clientWidth-t.offsetWidth)/2);});
    if(remember) history.replaceState(null,'','#'+id);
    moreHint();
    return true;
  }
  function moreHint(){if(bar) bar.classList.toggle('more',bar.scrollLeft+bar.clientWidth<bar.scrollWidth-2);}
  if(bar){bar.addEventListener('scroll',moreHint,{passive:true}); addEventListener('resize',moreHint);}
  // 다른 탭에 있는 요소로 가기 전에 그 요소가 든 탭을 연다(순위표 → 기업 카드, 트리거 → 인용 근거, 원자료 → 색인).
  window.reportShow=function(el){const p=el&&el.closest('.tabpanel'); if(p&&p.hidden) activate(p.id,false);};
  function toTop(){const head=document.querySelector('header'); const y=head?head.getBoundingClientRect().bottom+scrollY:0; if(scrollY>y) scrollTo(0,y);}
  tabs.forEach((t,i)=>{
    t.addEventListener('click',()=>{activate(t.dataset.tab,true); toTop();});
    t.addEventListener('keydown',e=>{
      const step=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0; if(!step) return;
      e.preventDefault(); const n=tabs[(i+step+tabs.length)%tabs.length]; n.focus(); n.click();
    });
  });
  document.addEventListener('click',e=>{
    const a=e.target.closest('a[href^="#"]'); if(!a) return;
    const el=document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
    if(el) window.reportShow(el);
  },true);
  // 2026-10-07 출력 리뷰 round 9: 처음 열 때는 숨긴 패널이 없어 reportShow 가 아무것도 하지 않았고 패널 여섯 개가 모두 보였다.
  // 해시가 가리키는 요소의 패널을 직접 연다. 패널 밖 요소(투자 유의 등)면 첫 탭을 연다.
  function fromHash(scroll){
    const id=decodeURIComponent(location.hash.slice(1)); const el=id&&document.getElementById(id);
    if(!el) return false;
    const p=el.classList.contains('tabpanel')?el:el.closest('.tabpanel');
    if(!p) return false;
    activate(p.id,false);
    if(scroll&&p!==el) el.scrollIntoView({block:'start'});
    return true;
  }
  addEventListener('hashchange',()=>fromHash(true));
  if(bar) bar.hidden=false;
  if(!fromHash(true)) activate(panels[0].id,false);
  moreHint();
})();
(function(){
  const table=document.getElementById('mainTable'); if(!table) return;
  const tbody=table.tBodies[0];
  const head=[...table.tHead.rows[0].cells];
  let sortKey='total',dir=-1;
  function val(tr,k){const cell=tr.querySelector('[data-k="'+k+'"]'); if(!cell) return null; const n=Number(cell.dataset.v); return Number.isFinite(n)?n:cell.textContent.trim();}
  function draw(){
    const rows=[...tbody.rows];
    rows.sort((a,b)=>{const x=val(a,sortKey),y=val(b,sortKey); if(typeof x==='string'||typeof y==='string') return dir*String(x).localeCompare(String(y)); return dir*(x-y);});
    rows.forEach(r=>tbody.appendChild(r));
    head.forEach(th=>{th.removeAttribute('aria-sort'); if(th.dataset.k===sortKey) th.setAttribute('aria-sort',dir<0?'descending':'ascending');});
  }
  head.forEach(th=>{ if(!th.dataset.k) return; th.classList.add('sort'); th.setAttribute('tabindex','0');
    const go=()=>{const k=th.dataset.k; dir=(sortKey===k)?-dir:-1; sortKey=k; draw();};
    th.addEventListener('click',go); th.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();go();}}); });
  tbody.addEventListener('click',e=>{const tr=e.target.closest('tr.row'); if(!tr) return; const card=document.getElementById('card-'+tr.dataset.company); if(!card) return; if(window.reportShow) window.reportShow(card); card.open=true; card.scrollIntoView({behavior:'smooth',block:'start'});});
  draw();
})();
(function(){
  // C-번호를 누르면 사전 항목으로 이동하는 데서 그치지 않고 그 자리에서 펼친다.
  // details 는 :target 만으로 열리지 않으므로 open 을 직접 세운다. hover 에는 의존하지 않는다.
  function openHash(smooth){
    const id=decodeURIComponent(location.hash.slice(1)); if(!id) return;
    const el=document.getElementById(id); if(!el||el.tagName!=='DETAILS') return;
    if(window.reportShow) window.reportShow(el);
    el.open=true; el.scrollIntoView({behavior:smooth?'smooth':'auto',block:'start'});
  }
  document.addEventListener('click',e=>{
    const a=e.target.closest('a.ccode'); if(!a) return;
    const el=document.getElementById(a.getAttribute('href').slice(1)); if(el) el.open=true;
  });
  addEventListener('hashchange',()=>openHash(true));
  openHash(false);
})();
""".strip()


# ------------------------------------------------------------------ 산점도 (Python 결정론적 배치)

def scatter_svg(results: dict[str, Any], caps: dict[str, float | None], rules: Any = None) -> str:
    W, H = 900, 470
    M = {"t": 24, "r": 28, "b": 52, "l": 62}
    iw, ih = W - M["l"] - M["r"], H - M["t"] - M["b"]
    scored = [c for c in results["companies"] if c["complete"] and not c["reference"]]
    if not scored:
        return '<p class="sub">완료 기업이 없어 산점도를 그리지 않는다.</p>'
    xs = (min(12, min(c["moat"] for c in scored)), max(23, max(c["moat"] for c in scored)))
    ys = (min(-19, min(c["trap"] for c in scored)), 1)
    x_step, y_step = 2, 3
    # 2026-10-19 규칙 v3.0: 100점 척도라 축을 과점 기준선(80·56)까지 넓히고 눈금 간격을 키운다. 옛 규칙의 그림은 그대로다.
    layered = rules is not None and rc.is_layered(rules)
    if layered:
        scoring = rules.payload["scoring"]
        hi, lo = scoring["moat_candidate_threshold"], scoring.get("moat_weak_threshold")
        xs = (min(10 * math.floor(min(c["moat"] for c in scored) / 10), (lo or hi) - 6), max(hi + 6, max(c["moat"] for c in scored) + 4))
        ys = (min(-24, 6 * math.floor(min(c["trap"] for c in scored) / 6)), 1)
        x_step, y_step = 10, 6

    def X(v: float) -> float:
        return M["l"] + (v - xs[0]) / (xs[1] - xs[0]) * iw

    def Y(v: float) -> float:
        return M["t"] + (ys[1] - v) / (ys[1] - ys[0]) * ih

    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="과점 factor 대비 함정 감점 산점도. 오른쪽일수록 과점 구조가 강하고 위일수록 함정이 얕다">']
    for v in range(int(math.floor(xs[0])), int(math.ceil(xs[1])) + 1, x_step):
        parts.append(f'<line x1="{X(v):.1f}" y1="{M["t"]}" x2="{X(v):.1f}" y2="{M["t"] + ih}" style="stroke:var(--line)"/><text x="{X(v):.1f}" y="{M["t"] + ih + 22}" style="fill:var(--tx3)" font-size="14" text-anchor="middle">{v}</text>')
    v = 0
    while v >= ys[0]:
        parts.append(f'<line x1="{M["l"]}" y1="{Y(v):.1f}" x2="{M["l"] + iw}" y2="{Y(v):.1f}" style="stroke:var(--line)"/><text x="{M["l"] - 12}" y="{Y(v) + 4:.1f}" style="fill:var(--tx3)" font-size="14" text-anchor="end">{v}</text>')
        v -= y_step
    if not layered:
        parts.append(f'<line x1="{X(20):.1f}" y1="{M["t"]}" x2="{X(20):.1f}" y2="{M["t"] + ih}" style="stroke:var(--g5)" stroke-width="1.5" stroke-dasharray="5 4" opacity=".65"/><text x="{X(20) + 7:.1f}" y="{M["t"] + 14}" style="fill:var(--g5)" font-size="14" font-weight="600">과점 후보군 20점</text>')
    else:
        tag = " (잠정)" if scoring.get("baseline_note") else ""
        for value, label, color in ((hi, f"과점 후보군 {hi:g}점{tag}", "var(--g5)"), (lo, f"승자 되기 어려움 {lo:g}점{tag}", "var(--g2)")):
            if value is None:
                continue
            parts.append(f'<line x1="{X(value):.1f}" y1="{M["t"]}" x2="{X(value):.1f}" y2="{M["t"] + ih}" style="stroke:{color}" stroke-width="1.5" stroke-dasharray="5 4"/>'
                         f'<text x="{X(value) - 7:.1f}" y="{M["t"] + 14}" style="fill:{color}" font-size="14" font-weight="600" text-anchor="end">{esc(label)}</text>')
    parts.append(f'<text x="{M["l"] + iw / 2:.1f}" y="{H - 10}" style="fill:var(--tx2)" font-size="15" text-anchor="middle" font-weight="600">과점 factor (높을수록 구조가 강함) →</text>')
    parts.append(f'<text transform="translate(17,{M["t"] + ih / 2:.1f}) rotate(-90)" style="fill:var(--tx2)" font-size="15" text-anchor="middle" font-weight="600">← 함정 감점 (위일수록 얕음)</text>')
    groups: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for c in scored:
        groups.setdefault((c["moat"], c["trap"]), []).append(c)
    entries = []
    for (moat, trap), group in sorted(groups.items()):
        sizes = [(caps.get(c["company_id"]) or 0.5e12) / 1e12 for c in group]
        r = max(7.0, min(30.0, 8 + math.sqrt(max(sizes)) * 9))
        color = f"var(--cat-{dot_class(group[0])})"
        names = " · ".join(short_name(c["display_name"]) for c in group)
        entries.append({"x": X(moat), "y": Y(trap), "r": r, "color": color, "names": names, "total": group[0]["total"], "group": group})
    placed = [{"x": e["x"], "y": e["y"], "w": e["r"] * 2 + 8, "h": e["r"] * 2 + 8} for e in entries]
    for e in entries:
        desc = " · ".join(f'{c["display_name"]} 주채널 {c["type"]} · 과점 {c["moat"]} 함정 {c["trap"]} 조정 {c["total"]}' for c in e["group"])
        parts.append(f'<g><title>{esc(desc)}</title><circle cx="{e["x"]:.1f}" cy="{e["y"]:.1f}" r="{e["r"]:.1f}" style="fill:{e["color"]}" opacity=".18"/><circle cx="{e["x"]:.1f}" cy="{e["y"]:.1f}" r="{e["r"]:.1f}" fill="none" style="stroke:{e["color"]}" stroke-width="2" opacity=".9"/></g>')
        if len(e["group"]) > 1:
            for k, c in enumerate(e["group"]):
                parts.append(f'<circle cx="{e["x"] + (k - (len(e["group"]) - 1) / 2) * 8:.1f}" cy="{e["y"]:.1f}" r="2.6" style="fill:var(--cat-{dot_class(c)})"/>')
        else:
            parts.append(f'<circle cx="{e["x"]:.1f}" cy="{e["y"]:.1f}" r="3" style="fill:{e["color"]}"/>')
    for e in sorted(entries, key=lambda x: x["y"]):
        label = f'{e["names"]}  {e["total"]}점'
        w, hh = len(label) * 8.6 + 12, 22
        sx = e["r"] + w / 2 + 8
        cands = [(0, -(e["r"] + 10)), (0, e["r"] + 20), (sx, 4), (-sx, 4), (0, -(e["r"] + 28)), (0, e["r"] + 38), (sx, -16), (-sx, 22), (sx, 26), (-sx, -20),
                 (0, -(e["r"] + 46)), (0, e["r"] + 56), (sx, -34), (-sx, 40), (sx, 44), (-sx, -38), (sx + 30, 4), (-sx - 30, 4), (0, -(e["r"] + 64)), (0, e["r"] + 74)]

        def clashes(x: float, y: float) -> int:
            n = sum(1 for b in placed if abs(b["x"] - x) < (b["w"] + w) / 2 + 5 and abs(b["y"] - (y - hh / 2 + 7)) < (b["h"] + hh) / 2 + 6)
            if x - w / 2 < M["l"] - 10 or x + w / 2 > W - 4 or y - hh < 10 or y > H - M["b"] + 6:
                n += 9
            return n

        px, py, best = e["x"], e["y"] - (e["r"] + 10), 10 ** 9
        for dx, dy in cands:
            n = clashes(e["x"] + dx, e["y"] + dy)
            if n == 0:
                px, py, best = e["x"] + dx, e["y"] + dy, 0
                break
            if n < best:
                best, px, py = n, e["x"] + dx, e["y"] + dy
        placed.append({"x": px, "y": py - hh / 2 + 7, "w": w, "h": hh})
        if math.hypot(px - e["x"], py - e["y"]) > e["r"] + 24:
            parts.append(f'<line x1="{e["x"]:.1f}" y1="{e["y"]:.1f}" x2="{px:.1f}" y2="{py + (5 if py < e["y"] else -11):.1f}" style="stroke:{e["color"]}" stroke-width="1" opacity=".4"/>')
        parts.append(f'<text x="{px:.1f}" y="{py:.1f}" text-anchor="middle" font-size="14" font-weight="700"><tspan style="fill:var(--tx)">{esc(e["names"])}</tspan> <tspan class="c-{total_class(e["total"], rules)}" font-weight="800">{e["total"]}점</tspan></text>')
    parts.append("</svg>")
    return "".join(parts)


def _baseline_sub(ctx: Any) -> str:
    """2026-10-19 규칙 v3.0: 산점도 아래 기준선 안내. 기준선이 잠정이면(scoring.baseline_note) 참고로만 읽는다고 적는다."""
    scoring = ctx.rules.payload["scoring"]
    if not rc.is_layered(ctx.rules) or not scoring.get("baseline_note"):
        return ""
    return (f' 점선은 과점 기준선 {scoring["moat_candidate_threshold"]:g}·{scoring.get("moat_weak_threshold", "—"):g} 이고 잠정이다. '
            '14개사 분포를 본 뒤 다시 정하며, 조정총점에는 적용하지 않는다.')


def _scatter_wrap(ctx: Any, svg: str) -> str:
    """2026-10-19 pilot9 출력 리뷰(N2): 320px 에서 산점도가 231px 로 줄어 글자가 4px 가 됐다. 층 규칙에서는 막대 그림처럼
    최소 폭을 주고 래퍼 안에서 가로로 민다. 옛 규칙의 그림은 그대로다."""
    return f'<div class="scwrap">{svg}</div>' if rc.is_layered(ctx.rules) else svg


def moat_trap_svg(results: dict[str, Any], rules: Any = None) -> str:
    """2026-09-17 FIX-65 S4: 기업별 과점 합계와 함정 합계를 0 기준 좌우 발산 막대로 그린다.

    산점도를 대신하지 않는다 — 산점도는 두 축의 **조합**을, 이 막대는 각 합계의 **크기**를 보여 준다.
    값은 `results.json` 의 `moat`·`trap`·`total` 을 그대로 읽고 새로 계산하지 않는다.
    """
    rows = [c for c in results["companies"] if c["complete"] and not c["reference"]]
    if not rows:
        return '<p class="sub">완료 기업이 없어 막대를 그리지 않는다.</p>'
    rows = sorted(rows, key=lambda c: (-c["total"], -c["moat"], c["display_name"]))

    # 폰 폭에서도 글자가 읽히도록 좌표계를 좁게 잡는다(아래 .mtwrap 이 min-width 로 받는다).
    W, RH, TOP, BOT = 640, 32, 34, 34
    NAME_W, TOT_W, LBL = 100, 40, 24              # 기업명 칸 · 총점 칸 · 막대 끝 숫자 자리
    H = TOP + RH * len(rows) + BOT
    # 함정 쪽이 짧으므로 0 선을 왼쪽에 붙인다. 좁은 화면에서 먼저 보이는 쪽이 과점 막대가 된다.
    zero = NAME_W + (W - NAME_W - TOT_W - 16) * 0.34
    right, left = W - TOT_W - 16 - zero - LBL, zero - NAME_W - 8 - LBL
    # **좌우 축척은 하나로 묶는다** — 따로 잡으면 같은 길이가 다른 값을 뜻해 막대를 비교할 수 없다.
    hi, lo = max(c["moat"] for c in rows), max(-c["trap"] for c in rows)
    unit = min(right / hi if hi else right, left / lo if lo else left)

    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="기업별 과점 합계와 함정 합계 막대. '
             f'0 을 기준으로 오른쪽이 과점 factor 합계, 왼쪽이 함정 factor 합계다">']
    parts.append(f'<text x="{zero + 8}" y="20" style="fill:var(--g4)" font-size="14" font-weight="700">과점 합계 →</text>')
    parts.append(f'<text x="{zero - 8}" y="20" style="fill:var(--g1)" font-size="14" font-weight="700" text-anchor="end">← 함정 합계</text>')
    parts.append(f'<text x="{W - 6}" y="20" style="fill:var(--tx2)" font-size="14" font-weight="700" text-anchor="end">조정</text>')
    for i, c in enumerate(rows):
        y = TOP + i * RH
        mid, bh = y + RH / 2, 17
        parts.append(f'<text x="{NAME_W - 10}" y="{mid + 5:.1f}" style="fill:var(--tx)" font-size="14" text-anchor="end">'
                     f'{esc(short_name(c["display_name"]))}</text>')
        mw, tw = c["moat"] * unit, -c["trap"] * unit
        parts.append(f'<rect x="{zero:.1f}" y="{mid - bh / 2:.1f}" width="{mw:.1f}" height="{bh}" rx="3" style="fill:var(--g4)" opacity=".85"/>')
        parts.append(f'<rect x="{zero - tw:.1f}" y="{mid - bh / 2:.1f}" width="{tw:.1f}" height="{bh}" rx="3" style="fill:var(--g1)" opacity=".85"/>')
        # 숫자는 막대 끝 바깥에 둔다. SVG 글자는 `fill` 로 칠한다(FIX-65 S1 에서 고친 것과 같은 규칙).
        parts.append(f'<text x="{zero + mw + 6:.1f}" y="{mid + 5:.1f}" style="fill:var(--g4)" font-size="14" font-weight="700">{c["moat"]}</text>')
        parts.append(f'<text x="{zero - tw - 6:.1f}" y="{mid + 5:.1f}" style="fill:var(--g1)" font-size="14" font-weight="700" text-anchor="end">{c["trap"]}</text>')
        parts.append(f'<text x="{W - 6}" y="{mid + 5:.1f}" class="c-{total_class(c["total"], rules)}" font-size="15" font-weight="800" text-anchor="end">{c["total"]}</text>')
    parts.append(f'<line x1="{zero:.1f}" y1="{TOP - 8}" x2="{zero:.1f}" y2="{H - BOT + 8}" style="stroke:var(--tx3)" stroke-width="1.5"/>')
    parts.append(f'<text x="{zero:.1f}" y="{H - 12}" style="fill:var(--tx3)" font-size="14" text-anchor="middle">0</text>')
    parts.append("</svg>")
    return "".join(parts)


def market_caps(ctx: Any) -> dict[str, float | None]:
    obs = ObsLookup(ctx.observations)
    return {cid: obs.number(cid, "market_cap")[0] or obs.number(cid, "post_money_valuation")[0] for cid in ctx.run["companies"]}


def short_name(name: str) -> str:
    return name.replace(" / AWS", "").replace(" / Google", "").replace(" + xAI", "").replace("🍎 ", "")


# ------------------------------------------------------------------ 섹션 렌더

def render_kpis(results: dict[str, Any], rules: Any = None) -> str:
    ranking = results["ranking"]
    if not ranking:
        return '<div class="notice bad">완료 기업이 없어 KPI 를 계산하지 않는다.</div>'
    top = [r for r in ranking if r["rank"] == 1]
    second = max((r["total"] for r in ranking if r["total"] < top[0]["total"]), default=None)
    moat_pool = [c for c in results["companies"] if not c["reference"] and c["moat"] is not None]
    max_moat = max(c["moat"] for c in moat_pool)
    moat_top = [c["display_name"] + ("" if c["complete"] else "(미완료)") for c in moat_pool if c["moat"] == max_moat]
    # 2026-10-01 출력·가독성 리뷰(high): 동점 가운데 첫 기업만 보였다. 같은 함정 점수의 기업을 모두 보인다.
    worst_trap = min(r["trap"] for r in ranking)
    worst_all = [r for r in ranking if r["trap"] == worst_trap]
    # 2026-10-19: 과점 후보 기준선을 규칙(scoring.moat_candidate_threshold)에서 읽는다. v2.x 는 20, v3.0 은 80(잠정)이다.
    scoring = rules.payload["scoring"] if rules is not None else {}
    threshold = scoring.get("moat_candidate_threshold", 20)
    cands = [c for c in moat_pool if c["moat"] >= threshold]
    pop = results["population"]
    lead = f"{len(top)}개사 공동" if len(top) > 1 else top[0]["display_name"]
    lead_d = " · ".join(r["display_name"] for r in top) if len(top) > 1 else (f"2위와 {top[0]['total'] - second}점 차{rc.same_group_text(rules, results)}" if second is not None else "단독")
    return "".join([
        f'<div class="kpi"><div class="k">{"공동" if len(top) > 1 else "단독"} 1위 (조정 {top[0]["total"]}점)</div><div class="v">{esc(lead)}</div><div class="d">{esc(lead_d)}</div></div>',
        f'<div class="kpi"><div class="k">과점 factor 최고</div><div class="v">{max_moat}점</div><div class="d">{esc(" · ".join(moat_top))}</div></div>',
        f'<div class="kpi"><div class="k">함정 최심 (완료 {pop["scored"]}개사 기준)</div><div class="v c-g1">{worst_trap}</div><div class="d">{esc(" · ".join(f"{r['display_name']} — 조정 {r['total']}점" for r in worst_all))}</div></div>',
        f'<div class="kpi"><div class="k">과점 후보군</div><div class="v">{len(cands)}개사</div><div class="d">과점 {threshold:g}점 이상{" (잠정)" if scoring.get("baseline_note") else ""}{" · " if cands else ""}{esc(" · ".join(c["display_name"] + ("" if c["complete"] else "(미완료)") for c in cands))}</div></div>',
        f'<div class="kpi"><div class="k">모집단</div><div class="v">{pop["scored"]}개사</div><div class="d">미완료 {len(pop["incomplete"])}개사 순위 제외</div></div>',
    ])


def _previous_results(ctx: Any) -> dict[str, Any] | None:
    """`run.json.continued_from` 가 가리키는 이전 실행의 results. 없거나 열 수 없으면 None 이고 비교 줄을 생략한다."""
    prev = (ctx.run.get("continued_from") or {}).get("run_id")
    if not prev or not (run_dir(prev) / "results.json").is_file():
        return None
    try:
        return load_results(prev)
    except (SchemaError, OSError, ValueError):
        return None


def _last_review(judgment: dict[str, Any]) -> str:
    """판단을 마지막으로 본 날 — 검토일과 재확인 기록(`reconfirmed`)의 날짜 가운데 가장 늦은 것."""
    return max([str(judgment.get("reviewed_at") or "")] + [str(r.get("at") or "") for r in judgment.get("reconfirmed") or []])


def _closed_by_rejudge(tension: dict[str, Any], by_pair: dict[tuple[str, str], dict[str, Any]], prior_as_of: str) -> bool:
    """쟁점이 걸린 판단이 모두 새 판단이고 이어받은 실행의 기준일 뒤에 매겨졌거나 다시 확인됐는가.

    쟁점의 판단 ID(`openai.F5.impl48`)는 다시 매기면 바뀔 수 있어 (기업, 항목) 쌍으로 지금 판단을 찾는다.
    """
    pairs = [tuple(str(jid).split(".")[:2]) for jid in tension.get("judgment_ids") or []]
    if not pairs:
        return False
    for pair in pairs:
        j = by_pair.get(pair)   # type: ignore[arg-type]
        if j is None or j.get("status") != "new" or _last_review(j) <= prior_as_of:
            return False
    return True


def render_judgment_status(ctx: Any, results: dict[str, Any]) -> str:
    """첫 화면 상자 — 이 점수들이 언제 매겨졌는지.

    2026-10-08 사용자 결정: 10월 재채점 126칸 중 87칸이 9월 2일 판단을 그대로 이어받았는데 리포트 어디에도 그 합계가 없었다.
    칸마다 붙은 승계 표시로는 "대부분 지난 판단"이라는 사실이 읽히지 않는다. 이어받은 칸 수와 검토일, 이번 실행에서 새로 매긴 칸,
    지난 실행 대비 바뀐 칸, 리뷰가 승계 예외로 넘긴 미해결 쟁점을 한 상자에 적는다. data-* 값은 검증기가 results 와 대조한다.
    """
    cells = [(c, fid, c["factors"][fid]) for c in results["companies"] if not c["reference"] for fid in FACTOR_IDS]
    carried = [(c, fid, fr) for c, fid, fr in cells if fr["status"] == "carried_score"]
    computed = [(c, fid, fr) for c, fid, fr in cells if fr["status"] == "ok" and fr.get("basis") == "computed"]
    judged = [(c, fid, fr) for c, fid, fr in cells if fr["status"] == "ok" and fr.get("basis") != "computed"]
    unscored = len(cells) - len(carried) - len(computed) - len(judged)
    by_pair = {(j["company_id"], j["factor"]): j for j in ctx.judgments}

    def dates(group: list[tuple[dict[str, Any], str, dict[str, Any]]]) -> str:
        # 2026-10-08: 다시 확인만 한 판단(`reconfirmed`)은 그 확인일을 검토일로 본다. 옛 판단에는 그 키가 없어 검토일 그대로다.
        ds = sorted({_last_review(by_pair[(c["company_id"], fid)]) for c, fid, _fr in group if (c["company_id"], fid) in by_pair} - {""})
        return "" if not ds else (ds[0] if len(ds) == 1 else f"{ds[0]} ~ {ds[-1]}")

    def per_factor(group: list[tuple[dict[str, Any], str, dict[str, Any]]]) -> str:
        n = {fid: sum(1 for _c, f, _fr in group if f == fid) for fid in FACTOR_IDS}
        return " ".join(f"{SHORT[fid]}{n[fid]}" for fid in FACTOR_IDS if n[fid])

    # `status: new` 는 "기준선 이후 다시 매김"이지 "이번 실행에서 매김"이 아니다 — 이전 실행에서 다시 매긴 판단도 `init --from-run` 으로
    # 이어지면 new 로 남는다. 그래서 이번 실행 기간(지난 실행 기준일 이후) 검토분을 따로 센다.
    prev = _previous_results(ctx)
    this_run = [(c, fid, fr) for c, fid, fr in judged
                if prev and _last_review(by_pair.get((c["company_id"], fid), {})) > str(prev["as_of"])]
    rejudge = bool((ctx.rules.payload.get("policies") or {}).get("rejudge"))
    lines: list[str] = []
    if carried:
        judged_text = (f"기준선 이후 다시 매긴 판단은 {len(judged)}칸(검토일 {esc(dates(judged))})"
                       + (f"이고 그중 지난 실행 기준일 {esc(prev['as_of'])} 이후에 매긴 것은 {len(this_run)}칸" if prev else "")) if judged else "다시 매긴 판단은 없다"
        lines.append(f"점수 {len(cells)}칸 가운데 <b>{len(carried)}칸은 이전 실행의 판단을 그대로 이어받았다</b>({esc(per_factor(carried))}). "
                     f"이어받은 판단의 검토일은 {esc(dates(carried))} 이다. {judged_text}. 관측에서 계산한 칸은 {len(computed)}칸이다"
                     + (f", 점수를 만들지 않은 칸은 {unscored}칸이다" if unscored else "") + ".")
        numbers_only = [(c, fid, fr) for c, fid, fr in carried if fr.get("basis") == "carried"]
        if numbers_only:
            lines.append(f"이어받은 칸 가운데 {len(numbers_only)}칸({esc(per_factor(numbers_only))})은 판정 입력 없이 점수 숫자만 기록돼 있어 "
                         f"엔진이 다시 계산하지 못한다.")
        lines.append("이어받은 칸은 이번 실행에서 다시 판단하지 않았으므로, 점수가 그대로라는 사실이 다시 확인했다는 뜻은 아니다.")
    else:
        lines.append(f"점수 {len(cells)}칸을 모두 이번 실행에서 매겼다 — 판단 {len(judged)}칸"
                     + (f"(검토일 {esc(dates(judged))})" if judged else "") + f", 관측 계산 {len(computed)}칸"
                     + (f", 점수를 만들지 않은 칸 {unscored}칸" if unscored else "") + ".")
    # 2026-10-09 출력·가독성 리뷰: 관측에서 계산한 칸 가운데 ⑨ 는 게이트 판정 입력을 판단으로 받는데, 그 판단은 재판단 범위
    # (`policies.rejudge.qualitative_factors`) 밖이라 이어받은 채 남는다. 상자가 "모두 이번 실행에서 매겼다" 고만 적으면 카드의
    # ⑨ 판단일(2026-09-02)과 어긋나 읽히므로, 재판단 조항이 있는 규칙에서는 그 칸 수와 검토일 범위를 한 줄 더 적는다.
    input_judged = [(c, fid, fr) for c, fid, fr in computed if fr.get("judgment_id") and (c["company_id"], fid) in by_pair]
    if rejudge and input_judged:
        inherited = sum(1 for c, fid, _fr in input_judged if by_pair[(c["company_id"], fid)].get("status") == "carried")
        symbols = "·".join(SHORT[fid] for fid in FACTOR_IDS if any(f == fid for _c, f, _fr in input_judged))
        lines.append(f"관측 계산 칸 가운데 {esc(symbols)} {len(input_judged)}칸은 게이트 판정 입력을 판단으로 함께 받고, "
                     f"그 판단의 검토일은 {esc(dates(input_judged))} 이다"
                     + (f". 그중 {inherited}칸은 이전 실행의 판단을 그대로 이어받았고 재판단 범위 밖이다." if inherited else "(재판단 범위 밖이다)."))
    if prev:
        prev_by = {c["company_id"]: c for c in prev["companies"]}
        changed = [(c["display_name"], fid, prev_by[c["company_id"]]["factors"][fid]["score"], fr["score"])
                   for c, fid, fr in cells if c["company_id"] in prev_by and prev_by[c["company_id"]]["factors"][fid]["score"] != fr["score"]]
        shown = " · ".join(f"{esc(name)} {SHORT[fid]} {fmt_score(a)}→{fmt_score(b)}" for name, fid, a, b in changed[:12])
        more = f" 외 {len(changed) - 12}칸" if len(changed) > 12 else ""
        if not rc.is_layered(ctx.rules):
            lines.append(f"지난 실행(기준일 {esc(prev['as_of'])}) 대비 점수가 바뀐 칸은 <b>{len(changed)}칸</b>이다" + (f": {shown}{more}." if changed else "."))
        else:
            # 2026-10-19 pilot9 출력 리뷰(N1·N4): 바뀐 칸 수만 적어 원인(정수 반올림)이 읽히지 않았고, 기준일이 같은 지난 실행을
            # '기준일 2026-10-14' 로만 불러 어떤 실행인지 알 수 없었다. 원인은 미리보기와 같은 함수로 추정한다.
            same_day = str(prev.get("as_of")) == str(ctx.run.get("as_of"))
            label = "기준일이 같은 지난 실행" if same_day else f"지난 실행(기준일 {esc(prev['as_of'])})"
            counts: dict[str, int] = {}
            counts_raw = list(rc.score_change_causes(ctx, results, prev).values())
            for cause in counts_raw:
                name = cause.split(" ", 1)[1] if " " in cause else cause
                counts[name] = counts.get(name, 0) + 1
            why = " · ".join(f"{esc(k)} {v}칸" for k, v in sorted(counts.items(), key=lambda kv: -kv[1]))
            lines.append(f"{label} 대비 점수가 바뀐 칸은 <b>{len(changed)}칸</b>이다" + (f": {shown}{more}. 원인(추정)은 {why} 이다.{esc(rc.rule_change_note(ctx, prev, counts_raw))}" if changed else "."))
    tens = [t for t in (ctx.rules.payload.get("open_tensions") or []) if t.get("status") == "open"]
    prior_as_of = str((ctx.run.get("continued_from") or {}).get("as_of") or "")
    if tens and prior_as_of and rejudge:
        # 2026-10-08 규칙 v2.0(rules.md 2.9): 정기 실행은 모든 판단을 다시 매긴다. 쟁점이 걸린 판단이 모두 이번 실행 기간
        # (이어받은 실행의 기준일 뒤)에 새로 매겨졌거나 다시 확인됐으면 그 쟁점은 재판단으로 닫힌 것으로 센다.
        # 재판단 조항(`policies.rejudge`)이 없는 옛 규칙의 실행은 쟁점을 판단과 따로 넘겼으므로 아래 옛 문장을 그대로 쓴다.
        closed = [t for t in tens if _closed_by_rejudge(t, by_pair, prior_as_of)]
        left = [t for t in tens if t not in closed]
        months = sorted({str(t.get("recheck_at")) for t in left if t.get("recheck_at")})
        lines.append(f"리뷰에서 지적된 쟁점 {len(tens)}건 가운데 이번 실행의 재판단으로 닫힌 것은 <b>{len(closed)}건</b>, "
                     f"남은 것은 <b>{len(left)}건</b>이다" + (f". 남은 쟁점은 {esc(' · '.join(months))} 에 다시 본다." if months else "."))
    elif tens:
        n_j = len({j for t in tens for j in (t.get("judgment_ids") or [])})
        months = sorted({str(t.get("recheck_at")) for t in tens if t.get("recheck_at")})
        lines.append(f"리뷰에서 지적됐으나 이번 실행에서 고치지 않고 재검토로 넘긴 쟁점은 <b>{len(tens)}건</b>(판단 {n_j}개)이고, "
                     f"{esc(' · '.join(months))} 에 다시 본다.")
    return (f'<div class="notice info" id="judgment-status" data-total="{len(cells)}" data-carried="{len(carried)}" '
            f'data-new="{len(judged)}" data-computed="{len(computed)}"><b>이 점수는 언제 매겨졌나.</b> ' + "<br>".join(lines) + "</div>")


def render_ranking(results: dict[str, Any], ctx: Any = None) -> str:
    rows = []
    by_id = {c["company_id"]: c for c in results["companies"]}
    rules = ctx.rules if ctx is not None else None
    # 2026-10-08 규칙 v2.0: ① 옆에 AI 수익화 열을 둔다(점수 밖 표시). 같은 ① 5점이라도 AI 로 가격을 올려 받은 회사와
    # AI 없이 받은 회사가 갈리게 한다. 규칙에 그 표시 필드가 없는 옛 실행에는 열이 없다.
    ai_spec = (((rules.factor("F1").get("display_only_inputs") or {}).get("ai_monetized_in_channel"))
               if rules is not None else None)
    judgments_by_id = {j["judgment_id"]: j for j in (getattr(ctx, "judgments", None) or [])}
    for r in results["ranking"]:
        c = by_id[r["company_id"]]
        f = c["factors"]
        # 2026-10-13 사용자 지시: 순위(#) 열을 뺀다. 행 순서와 조정총점 열이 순위를 보이고, 그 열 때문에 가로 스크롤이 생겼다.
        cells = [f'<td class="name keep" data-k="name" data-v="{esc(r["display_name"])}"><b>{esc(r["display_name"])}</b></td>']
        for x in MOAT_FACTORS:
            s = f[x]["score"]
            grp = ' class="f1grp"' if x == "F1" and ai_spec else ""
            cells.append(f'<td data-k="{x}" data-v="{s}"{grp}><span class="sc bg-{score_class(s, rules, x)}">{fmt_score(s)}</span></td>')
            if x == "F1" and ai_spec:
                j = judgments_by_id.get(f["F1"].get("judgment_id") or "")
                ai = rc.ai_monetized(rules, rc.judgment_values(f["F1"], (j or {}).get("inputs")))
                shown = ai[1] if ai else "—"
                cells.append(f'<td data-k="F1ai" data-v="{esc(shown)}" class="f1sub">{f"<span class=\"pill\">{esc(shown)}</span>" if ai else shown}</td>')
        cells.append(f'<td class="divider mono keep" data-k="moat" data-v="{r["moat"]}"><b class="big">{r["moat"]}</b></td>')
        for x in TRAP_FACTORS:
            s = f[x]["score"]
            cells.append(f'<td data-k="{x}" data-v="{s}"><span class="mono c-{trap_class(s, rules, x)}" >{fmt_score(s)}</span></td>')
        cells.append(f'<td class="mono keep b" data-k="trap" data-v="{r["trap"]}">{r["trap"]}</td>')
        cells.append(f'<td class="divider mono tot keep c-{total_class(r["total"], rules)}" data-k="total" data-v="{r["total"]}">{r["total"]}</td>')
        rows.append(f'<tr class="row" data-company="{esc(r["company_id"])}">{"".join(cells)}</tr>')
    # 2026-10-13 사용자 지시: AI 수익화는 ① 의 부가 조건(5점 조건)이지 독립 항목이 아니다. 머리글에 그 관계를 적는다.
    ai_head = (f'<th data-k="F1ai" class="f1sub" title="① 의 5점 조건이다. 점수에 더하지 않는다.">'
               f'<span class="subof">① 부가 조건</span>{esc(ai_spec.get("label") or "AI 수익화")}</th>') if ai_spec else ""
    # 2026-10-20 사용자 지시: 층 규칙 실행은 머리글 아래 줄에 만점을 적는다(열 폭이 늘지 않게 줄을 나눈다).
    layered = rules is not None and rc.is_layered(rules)

    def mx(text: str) -> str:
        return f'<span class="thmax">{text}</span>' if layered else ""
    head = ('<tr><th class="name keep" data-k="name">기업</th>'
            + "".join(f'<th data-k="{x}"{" class=\"f1grp\"" if x == "F1" and ai_spec else ""}>{SHORT[x]}{esc(rc.factor_label(rules, x)[2:])}'
                      f'{mx(rc.factor_bound(rules, x)) if layered else ""}</th>'
                      + (ai_head if x == "F1" else "")
                      for x in MOAT_FACTORS)
            + f'<th class="divider keep" data-k="moat">과점{mx(rc.group_bound(rules, True)) if layered else ""}</th>'
            + "".join(f'<th data-k="{x}">{SHORT[x]}{esc(rc.factor_label(rules, x)[2:])}{mx(rc.factor_bound(rules, x)) if layered else ""}</th>'
                      for x in TRAP_FACTORS)
            + f'<th class="keep" data-k="trap">함정{mx(rc.group_bound(rules, False)) if layered else ""}</th>'
            '<th class="divider keep" data-k="total">조정총점</th></tr>')
    return f'<div class="tablewrap"><table id="mainTable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


COND_MARKS = (("(가)", "a"), ("(나)", "b"))


def render_ai_conditions(ctx: Any) -> str:
    """규칙 v2.1 ① AI 수익화 '예' 의 두 조건을 따로 풀어 쓴 설명 상자. 5점 조건이 없는 규칙이면 빈 문자열이다.

    2026-10-13 사용자 지시: 판정 줄마다 한 문장으로 반복되는 (가)·(나) 정의가 읽히지 않는다. 한 번 넉넉하게 풀어 쓰고
    판정 줄의 표지는 같은 색으로 맞춘다. HTML 에만 둔다 — 초안 문구는 승인 해시에 묶인다."""
    gate = ((ctx.rules.factor("F1").get("ladder") or {}).get("top_score_requires_ai_monetized")) if ctx is not None else None
    if not gate:
        return ""
    rows = (("a", "(가)", "AI 에 따로 돈을 내는 쪽이 과반이다",
             "가장 강한 채널의 고객이나 매출 가운데 절반을 넘는 몫이 AI 에 <b>따로</b> 돈을 낸다는 사실이 <b>공시 숫자</b>로 확인된다. "
             "분자와 분모는 같은 범위·같은 기간이어야 한다(예: 유료 AI 좌석 ÷ 전체 유료 좌석)."),
            ("b", "(나)", "AI 때문에 값이 올랐다",
             "회사가 <b>AI 를 이유로</b> 그 채널의 가격·단가를 올렸다는 사실이 <b>공시나 회사 1차 발표</b>로 확인된다. "
             "원가 상승처럼 다른 이유를 든 인상은 (나)가 아니다."))
    items = "".join(f'<div class="condrow"><span class="cond cond-{k}">{tag}</span><div><b>{head}</b><p>{body}</p></div></div>'
                    for k, tag, head, body in rows)
    return ('<div class="condbox"><h3>① AI 수익화 \'예\' 의 두 조건</h3>'
            '<p>① 은 가장 강한 채널에서 AI 수익화가 <b>예</b> 일 때만 5점까지 받는다. 예는 아래 두 조건이 <b>함께</b> 설 때만이다.</p>'
            f'{items}'
            '<p class="condres"><b>둘 다 서면</b> 예 · <b>하나만 서거나 일부만 서면</b> 부분 · <b>둘 다 안 서면</b> 아니오 · '
            f'<b>찾지 못하면</b> 미확인. 예가 아니면 ① 은 최고 {esc(gate["cap"])}점이다.</p>'
            f'<p class="sub">{esc(gate.get("not_a_value_judgment") or "")} 기업 카드의 ① 판정 줄에서도 '
            '<span class="cond cond-a">(가)</span>·<span class="cond cond-b">(나)</span> 를 같은 색으로 표시했다.</p></div>')


def _mark_conditions(fragment: str) -> str:
    """① 판정 줄의 (가)·(나) 표지에 설명 상자와 같은 색을 입힌다. 태그 속성은 건드리지 않고 글자 마디만 바꾼다."""
    def sub(m: re.Match[str]) -> str:
        text = m.group(0)
        for tok, k in COND_MARKS:
            text = text.replace(tok, f'<span class="cond cond-{k}">{tok}</span>')
        return text
    return re.sub(r">[^<]+", sub, fragment)


def render_layers(results: dict[str, Any], ctx: Any) -> str:
    """규칙 v2.1 ④ 층별 보유표(전 기업 한 장)와 비교 그룹 안 순위. 보유표가 없는 옛 실행에는 빈 문자열이다."""
    rows = rc.survival_rows(results)
    if not rows:
        return ""
    names = rc.layer_labels(ctx.rules)
    keys = list(names)
    cell_cls = {"sold": "c-g5", "self": "c-g3", "preparing": "c-g2", "none": "c-g0", "unknown": "c-g0"}
    body = []
    for r in rows:
        share = r["non_ai_revenue_share"]
        cells = "".join(f'<td class="{cell_cls.get(r["layers"].get(k), "")}">{esc(rc.LAYER_VALUE_LABELS.get(r["layers"].get(k), "—"))}</td>' for k in keys)
        body.append(f'<tr data-company="{esc(r["company_id"])}"><td class="name keep"><b>{esc(r["display_name"])}</b></td>{cells}'
                    f'<td><span class="pill" style="color:var(--cat-layer-{esc(r["primary_layer"] or "none")})">{esc(names.get(r["primary_layer"], "—"))}</span></td>'
                    f'<td class="mono">{esc(f"{share * 100:.0f}%" if isinstance(share, (int, float)) else str(share))}</td>'
                    f'<td class="mono"><b>{fmt_score(r["score"])}</b></td></tr>')
    head = ('<tr><th class="name keep">기업</th>' + "".join(f"<th>{esc(names[k])}</th>" for k in keys)
            + "<th>비교 그룹</th><th>AI 무관 매출</th><th>④</th></tr>")
    groups = rc.comparison_groups(results)
    group_items = "".join(
        f'<li><b style="color:var(--cat-layer-{k})">{esc(names[k])}</b> '
        + " · ".join(f'{esc(m["display_name"])} {fmt_score(m["total"])}({m["rank"]}위)' for m in groups[k]) + "</li>"
        for k in keys if k in groups)
    return ('<h3>층별 보유표와 비교 그룹</h3>'
            '<p class="sub">회사마다 AI 사업 여섯 층을 판매·자체 사용·없음·준비 중으로 적은 표다. ④ 의 수직계열화 축은 이 표의 합(판매 1 · 자체 사용 0.5, '
            '상한 2.5)이고 다각화 축은 AI 와 무관한 최종 수요에서 나오는 매출 몫이다. 비교 그룹은 판매 칸 가운데 외부 매출이 가장 큰 층이며, '
            '잣대는 모든 회사에 같고 비교만 그룹 안에서 한다. 판매 칸이 없는 회사는 비교 그룹이 없다(—). 준비 중은 돈이 나간 실행된 투자인데 매출이 아직 0 인 칸이라 점수는 0 이고 '
            '트리거로 지켜본다. 순위에서 빠진 회사는 그룹 안 순위에도 넣지 않는다.</p>'
            f'<div class="tablewrap"><table class="layers"><thead>{head}</thead><tbody>{"".join(body)}</tbody></table></div>'
            + (f'<h3>비교 그룹 안 순위</h3><ul class="fpts">{group_items}</ul>' if group_items else ""))


def render_holdings_v3(results: dict[str, Any], ctx: Any) -> str:
    """2026-10-19 규칙 v3.0 ④ 열한 층 보유표(전 기업 한 장)와 비교 그룹 안 순위. 층 정의가 없는 실행에는 빈 문자열이다.
    칸은 판매·자체 사용·준비 중·없음 글자와, 매출 줄이 붙은 층이면 그 층의 매출 몫을 함께 적는다(색만으로 뜻을 전하지 않는다)."""
    if not rc.is_layered(ctx.rules):
        return ""
    layers = ctx.rules.payload["layers"]
    names = rc.v3_layer_names(ctx.rules)
    keys = list(layers["order"])
    ordered = sorted(results["companies"], key=lambda c: (c.get("rank") is None, c.get("rank") or 0, c["display_name"]))
    cell_cls = {"sold": "c-g5", "self": "c-g3", "preparing": "c-g2", "none": "c-g0", "unknown": "c-g0"}
    body, groups = [], {}
    for c in ordered:
        f4 = c["factors"]["F4"]
        calc = f4.get("calc") or {}
        cells, weights = calc.get("cells") or {}, calc.get("layer_weights") or {}
        if not cells:
            continue
        tds = []
        for k in keys:
            v = cells.get(k)
            share = f'<span class="lw">{esc(rc._share_text(weights[k]))}</span>' if weights.get(k, 0) > 0 else ""
            tds.append(f'<td class="{cell_cls.get(v, "")}">{esc(rc.LAYER_VALUE_LABELS.get(v, "—"))}{share}</td>')
        primary = calc.get("primary_layer")
        outside = weights.get(layers["outside"]["id"], 0)
        # 2026-10-20 사용자 지시: 표가 오른쪽으로 잘려 주 층·AI 무관 매출·④ 열이 있는 줄 몰랐다. 요약 열을 기업 열 바로 뒤로 옮긴다.
        body.append(f'<tr data-company="{esc(c["company_id"])}"><td class="name keep"><b>{esc(c["display_name"])}</b></td>'
                    f'<td>{esc(names.get(primary, "—"))}</td>'
                    f'<td class="mono">{esc(rc._share_text(calc["non_ai_share"])) if isinstance(calc.get("non_ai_share"), (int, float)) else "—"}</td>'
                    f'<td class="mono"><b>{fmt_score(f4.get("score"))}</b></td>{"".join(tds)}'
                    f'<td class="mono">{esc(rc._share_text(outside)) if outside > 0 else "—"}</td></tr>')
        if c.get("complete") and primary:
            groups.setdefault(primary, []).append(c)
    if not body:
        return ""
    f4_max = ctx.rules.factor_range("F4")[1]
    head = (f'<tr><th class="name keep">기업</th><th>주 층</th><th>AI 무관 매출</th><th>④<span class="thmax">만점 {f4_max:g}</span></th>'
            + "".join(f"<th>{esc(names[k])}</th>" for k in keys)
            + f"<th>{esc(names.get(layers['outside']['id'], '층 밖 사업'))}</th></tr>")
    values = layers["cell_values"]
    full_at = ctx.rules.factor("F4")["vertical"]["full_at"]
    # 괄호에는 그룹 안 순위와 전체 순위를 함께 적는다(전체 순위만 적으면 그룹 안 순위로 읽힌다).
    group_items = "".join(
        f'<li><b>{esc(names[k])}</b> '
        + " · ".join(f'{esc(m["display_name"])} {fmt_score(m["total"])}(그룹 안 {i}위 · 전체 {m["rank"]}위)'
                     for i, m in enumerate(sorted(groups[k], key=lambda m: (-(m["total"] or 0), m["display_name"])), 1)) + "</li>"
        for k in keys if k in groups)
    return ('<h3>열한 층 보유표와 비교 그룹</h3>'
            f'<p class="sub">회사마다 AI 사슬 열한 층을 판매·자체 사용·준비 중·없음으로 적은 표다. 칸 옆 숫자는 그 층에 붙은 매출 줄의 몫이고, '
            f'몫이 있는 층만 ①②③ 을 매긴다. ④ 수직계열화는 AI 사슬 조건을 채운 칸 값(판매 {values["sold"]:g} · 자체 사용 {values["self"]:g})의 '
            f'합이 {full_at:g} 이상이면 만점이다. 비교 그룹은 매출 몫이 가장 큰 판매 층(주 층)이고, 잣대는 모든 회사에 같으며 비교만 그룹 안에서 한다.</p>'
            f'<div class="tablewrap"><table class="layers"><thead>{head}</thead><tbody>{"".join(body)}</tbody></table></div>'
            + (f'<h3>비교 그룹 안 순위</h3><ul class="fpts">{group_items}</ul>' if group_items else ""))


def _html_table(head: list[str], rows: list[list[str]], *, text_cols: set[int] = frozenset(),
                head_sub: list[str | None] | None = None) -> str:
    """국면 지표 표. 첫 열은 이름, text_cols 는 문장 열, 나머지는 숫자 열. head_sub 는 머리글 아래 줄(만점 등)이다."""
    def cls(i: int) -> str:
        return "name" if i == 0 else ("text" if i in text_cols else "mono")

    def sub_line(i: int) -> str:
        text = (head_sub or [])[i] if i < len(head_sub or []) else None
        return f'<span class="thmax">{esc(text)}</span>' if text else ""
    th = "".join(f'<th class="{cls(i) if i == 0 or i in text_cols else ""}">{esc(h)}{sub_line(i)}</th>' for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f'<td class="{cls(i)}">{"<b>" + esc(c) + "</b>" if i == 0 else esc(c)}</td>'
                                    for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="tablewrap"><table class="figures"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


# 묶음·미확인 폭 표는 네 칸이라 320px 폭에서도 옆으로 밀지 않고 다 보이게 여백만 줄인다. 표가 있는 실행에만 붙인다.
RANK_GROUP_CSS = "@media(max-width:640px){.rgroup .figures th,.rgroup .figures td{padding-left:6px;padding-right:6px}}"


def render_rank_groups(ctx: Any, results: dict[str, Any]) -> str:
    """종합 순위표 아래의 묶음·미확인 폭 표(2026-12-23, 규칙 v3.2). 묶음 번호가 없는 결과(v3.1 이하)는 빈 글자다."""
    view = rc.rank_group_view(ctx.rules, results)
    if view is None:
        return ""
    return (f'\n<h3>{esc(view["title"])}</h3>\n<div class="rgroup">{_html_table(view["head"], view["rows"])}</div>\n'
            f'<ul class="fpts">{"".join(f"<li>{inline_html(x)}</li>" for x in view["notes"])}</ul>')


def _token_hero(ctx: Any, view: dict[str, Any]) -> str:
    """토큰 단가 지수를 국면 지표 탭 맨 위에 큰 숫자 카드로 보인다(2026-10-13 사용자 지시: 다른 메모와 같은 한 줄이라 묻혔다)."""
    items = view.get("token_items") or []
    urls = {s["source_id"]: s.get("url") for s in ((getattr(ctx, "sources", None) or {}).get("items") or [])}
    cards = []
    for t in items:
        seg = rc.TOKEN_SEGMENT_LABELS.get(t["segment"], t["segment"])
        prev = t.get("previous")
        change = (f'직전 ${prev["value"]:.2f}({esc(prev["as_of"])}) 대비 <b>{esc(rc._pct_signed(t["change"]))}</b>' if prev
                  else "직전 관측 없음(다음 실행부터 변화를 보인다)")
        url = urls.get(t["source_id"])
        src = (f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(t["source_id"])}</a>' if url else esc(t["source_id"]))
        cards.append(f'<div class="kpi tok"><div class="k">토큰 단가 지수 · {esc(seg)}</div>'
                     f'<div class="v">${t["value"]:.2f}<span class="u"> / 100만 토큰</span></div>'
                     f'<div class="d">{esc(t["as_of"])} 기준 · {change}</div><div class="d src">출처 {src}</div></div>')
    if not cards:
        cards.append('<div class="kpi tok"><div class="k">토큰 단가 지수</div><div class="v">미확인</div>'
                     '<div class="d">등록된 관측이 없다. 실행마다 공개 페이지의 최신 값과 날짜를 수동 관측으로 적는다.</div></div>')
    return (f'<div class="tokhero"><h3>토큰 단가 지수</h3><p class="sub">{esc(view.get("token_label") or "")}</p>'
            f'<div class="kpis">{"".join(cards)}</div><p class="sub">{inline_html(view.get("token_caveat") or "")}</p></div>')


def render_regime(ctx: Any, results: dict[str, Any], hero: bool = True) -> str:
    """규칙 v2.1 국면 지표(점수 없음). 초안과 같은 글자를 render_common.regime_view 에서 읽는다. 선언이 없으면 빈 문자열이다.

    hero 가 거짓이면(시장 지표 절이 있는 실행) 토큰 단가 지수 카드를 빼고 시장 지표 표의 한 줄로 보인다.
    """
    view = rc.regime_view(ctx, results)
    if view is None:
        return ""
    sub = lambda items: "".join(f'<p class="sub mt-8">{inline_html(x)}</p>' for x in items)  # noqa: E731
    # 2026-10-13 사용자 지시: 국면 지표는 요약 탭에서 빼 자기 탭에 둔다. 제목은 그 탭의 h2 가 맡는다.
    return ('<section class="regime">'
            f'<p class="sub">{inline_html(view["note"])}</p>'
            + (_token_hero(ctx, view) if hero else "")
            + '<h3>설비투자 가속도(AI 컴퓨트를 사는 회사)</h3>'
            + _html_table(view["capex_head"], view["capex_rows"], text_cols={1, 2, 7, 8}) + sub(view["capex_notes"])
            + '<h3>공급자 지원 비중</h3>' + _html_table(view["supplier_head"], view["supplier_rows"], text_cols={8})
            + sub(view["supplier_notes"])
            + '<h3>마진 두 수열(나누지 않음)</h3>'
            + (_html_table(view["margin_head"], view["margin_rows"]) if len(view["margin_head"]) > 1 else sub(["분기 값이 아직 없다."]))
            + sub([view["margin_note"]])
            + '<h3>트리거 조건</h3>' + _html_table(view["trigger_head"], view["trigger_rows"], text_cols={1, 2})
            + '</section>')


# 2026-11-15 사용자 요청: 국면 탭 시장 지표. 기준일 값 옆에 지금 값·변화 칸을 두고, 버튼을 누를 때만 공개 사이트의
# /reports/market-series.json(맥미니 finance 서버가 매일 쌓는 시계열)과 차트 라이브러리를 받아 추이를 그린다.
# 받은 값은 화면에만 보이고 실행 파일에 쓰지 않는다. 관측이 없는 실행은 CSS·스크립트·표 모두 싣지 않는다(옛 실행 바이트 불변).
MARKET_JS = Path(__file__).with_name("assets") / "market_live.js"
MARKET_TREND_NOTE = ("추이: 미국채 10년물·무디스 Baa−10년물은 2015년부터, 투자등급·하이일드 스프레드는 FRED 가 내주는 최근 3년이다. "
                     "GPU 임대료와 토큰 단가는 이 리포트 정의로 2026-11-15 부터 매일 쌓는다. 점선은 정의가 다른 참고 선이다. "
                     "GPU 는 GetDeploying 주간 중간값(CC BY 4.0, 공급자 여러 곳의 호가), 토큰은 지금 모델 목록을 과거 날짜에 대입한 재구성이라 "
                     "그 사이 사라진 모델과 가격 인하가 빠진다. D램 수출물가지수는 한국은행 ECOS 의 달러 기준 월별 값(2020=100)으로 2015년부터다. "
                     "흰 점은 이 리포트의 기준일 값이다. 차트는 TradingView Lightweight Charts 로 그린다.")
MARKET_CSS = """
.market{margin:8px 0 28px;--mkt-a:#4f97e6;--mkt-b:#c97a38}
.mktbar{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;margin:12px 0}
.mkt-btn{min-height:44px;padding:10px 18px;border:1px solid var(--acc-line);border-radius:8px;background:var(--acc-soft);color:var(--acc-text);font:inherit;font-size:var(--fs-md);font-weight:700;cursor:pointer}
.mkt-btn:hover{background:var(--acc-line)}
.mkt-btn:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.mkt-btn:disabled{opacity:.6;cursor:progress}
.mkt-status{flex:1 1 220px;min-width:0}
table.mkt td .dt{display:block;font-size:var(--fs-sm);color:var(--tx3)}
table.mkt td.mkt-now,table.mkt td.mkt-chg{color:var(--tx2)}
.mkt-range{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 10px}
.mkt-range button{min-height:44px;min-width:56px;padding:8px 14px;border:1px solid var(--line);border-radius:8px;background:transparent;color:var(--tx2);font:inherit;font-size:var(--fs-md);font-weight:600;cursor:pointer}
.mkt-range button[aria-pressed="true"]{color:var(--acc-text);background:var(--acc-soft);border-color:var(--acc-line)}
.mkt-range button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.mkt-charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(480px,100%),1fr));gap:12px;transition:opacity .15s}
.mkt-fig{margin:0;padding:12px 12px 8px;border:1px solid var(--line);border-radius:10px;background:var(--bg2);min-width:0}
.mkt-fig figcaption{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;font-size:var(--fs-md);margin-bottom:6px}
.mkt-legend{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:var(--fs-sm);color:var(--tx2)}
.mkt-legend .lk{display:inline-block;width:18px;height:0;border-top:2px solid;vertical-align:middle;margin-right:6px}
.mkt-legend .lk.dash{border-top-style:dashed}
.mkt-chart{height:260px}
.mkt-fig.big{grid-column:1/-1}
.mkt-fig.big .mkt-chart{height:440px}
.mkt-legend button{display:inline-flex;align-items:center;min-height:28px;padding:2px 10px;border:1px solid var(--line);border-radius:999px;background:transparent;color:var(--tx);font:inherit;font-size:var(--fs-sm);cursor:pointer}
.mkt-legend button[aria-pressed="false"]{color:var(--tx2);opacity:.55}
.mkt-legend button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.mkt-mode{margin:4px 0 8px;gap:6px 16px}
.mkt-group{display:flex;flex-wrap:wrap;gap:6px}
.mkt-group[hidden],.mkt-sum[hidden]{display:none}
.mkt-sum{margin:8px 0 2px;color:var(--tx)}
@media (max-width:640px){.mkt-fig.big .mkt-chart{height:320px}}
.mkt-private{margin-top:22px}
.mkt-private h4{margin:0 0 4px;font-size:var(--fs-md)}
.mkt-private .sub{margin:0 0 10px}
@media (prefers-reduced-motion:reduce){.mkt-charts{transition:none}}
"""


def render_market(ctx: Any, token_items: list[dict[str, Any]] | None = None, token_caveat: str = "") -> str:
    view = rc.market_view(ctx)
    if view is None:
        # 2026-11-15 사용자 결정: 시장 관측이 없는 실행(확인된 옛 실행 포함)도 공개 시계열로 추이를 보인다. 기준일 값 비교 표만 빠진다.
        run = getattr(ctx, "run", None) or {}
        return _market_live_only(str(run.get("price_as_of") or run.get("as_of") or ""), token_items, token_caveat)
    body = []
    for r in view["rows"]:
        base = "" if r["value"] is None else repr(float(r["value"]))
        body.append(f'<tr data-key="{esc(r["key"])}" data-kind="{esc(r["kind"])}" data-unit="{esc(r["unit"])}" data-base="{esc(base)}" '
                    f'data-asof="{esc(r["as_of"])}">'
                    f'<td class="name"><b>{esc(r["label"])}</b></td>'
                    f'<td class="mono">{esc(r["text"])}<span class="dt">{esc(r["as_of"])}</span></td>'
                    f'<td class="mono mkt-now">—</td><td class="mono mkt-chg">—</td>'
                    f'<td class="text">{esc(r["extra"])}<span class="dt">{esc(r["source_id"])}</span></td></tr>')
    # 2026-11-15 사용자 결정: 토큰 단가 지수(Silicon Data, 수동 관측)는 큰 카드 대신 이 표의 한 줄로 둔다.
    # 과거 값이 유료라 추이가 없으므로 data-key 를 달지 않는다(추이 스크립트가 빈 차트를 그리지 않게).
    for t in token_items or []:
        seg = rc.TOKEN_SEGMENT_LABELS.get(t["segment"], t["segment"])
        prev = t.get("previous")
        change = (f'직전 관측 ${prev["value"]:.2f}({prev["as_of"]}) 대비 {rc._pct_signed(t["change"])}' if prev else "직전 관측 없음")
        body.append(f'<tr><td class="name"><b>토큰 지출 지수({esc(seg)})</b></td>'
                    f'<td class="mono">${t["value"]:.2f}<span class="dt">{esc(t["as_of"])}</span></td>'
                    '<td class="mono">—</td><td class="mono">—</td>'
                    f'<td class="text">Silicon Data 공개 페이지를 손으로 읽음 · {esc(change)}<span class="dt">{esc(t["source_id"])}</span></td></tr>')
    head = "".join(f'<th class="{c}">{esc(h)}</th>' for c, h in
                   (("name", "지표"), ("", "기준일 값"), ("", "지금 값"), ("", "변화"), ("text", "원천")))
    extra_notes = ([f"토큰 지출 지수는 $/100만 토큰이고, 과거 값이 유료라 추이를 그리지 않는다. {token_caveat}".strip()]
                   if token_items else [])
    notes = "".join(f'<p class="sub mt-8">{esc(x)}</p>' for x in [*view["notes"], *extra_notes])
    return ('<section class="market" id="market-live"><h3>시장 지표(기준일 값과 지금 값)</h3>'
            '<div class="mktbar"><button type="button" class="mkt-btn">다시 받기</button>'
            '<p class="mkt-status sub" role="status" aria-live="polite">이 절이 화면에 보이면 공개 사이트가 매일 쌓는 시계열을 받아 지금 값과 추이 차트를 보인다. 버튼은 새로 받을 때 쓴다. '
            '받은 값은 이 화면에만 보이고 실행 기록에 남지 않는다.</p></div>'
            f'<div class="tablewrap"><table class="figures mkt"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
            f'<p class="sub mt-8">변화는 금리·스프레드가 bp(0.01%p), GPU 임대료·토큰 단가가 % 다.</p>{notes}'
            '<div class="mkt-range" role="group" aria-label="차트 기간" hidden></div><div class="mkt-charts"></div>'
            f'<p class="sub mt-8">{esc(MARKET_TREND_NOTE)}</p></section>')


def _market_live_only(as_of: str, token_items: list[dict[str, Any]] | None, token_caveat: str) -> str:
    """시장 관측이 없는 실행의 시장 지표 절. 표 행은 기준일 값 없이(data-base 빈 값) 지표 이름·단위만 실어 추이 스크립트가
    지금 값을 채우고 차트를 그린다. data-asof 는 차트의 흰 점(가격 기준일 값)을 찍는 데 쓴다."""
    from .market_now import FRED_SERIES

    fred = {m: s for m, s, _n in FRED_SERIES}
    body = []
    for metric, gpu, label, kind in rc.MARKET_ROWS:
        src = (f"FRED {fred[metric]}" if metric in fred else "vast.ai 장터 on-demand 호가 중간값" if metric == "gpu_rent_hourly"
               else "OpenRouter 정가, 연구소별 최고가 모델 중간값")
        body.append(f'<tr data-key="{esc(f"{metric}:{gpu}" if gpu else metric)}" data-kind="{esc(kind)}" '
                    f'data-unit="{esc(rc.MARKET_UNIT_TEXT[metric])}" data-base="" data-asof="{esc(as_of)}">'
                    f'<td class="name"><b>{esc(label)}</b></td><td class="mono mkt-now">—</td><td class="text">{esc(src)}</td></tr>')
    for t in token_items or []:
        seg = rc.TOKEN_SEGMENT_LABELS.get(t["segment"], t["segment"])
        prev = t.get("previous")
        change = (f'직전 관측 ${prev["value"]:.2f}({prev["as_of"]}) 대비 {rc._pct_signed(t["change"])}' if prev else "직전 관측 없음")
        body.append(f'<tr><td class="name"><b>토큰 지출 지수({esc(seg)})</b></td>'
                    f'<td class="mono">${t["value"]:.2f}<span class="dt">{esc(t["as_of"])}</span></td>'
                    f'<td class="text">Silicon Data 공개 페이지를 손으로 읽음 · {esc(change)}<span class="dt">{esc(t["source_id"])}</span></td></tr>')
    head = "".join(f'<th class="{c}">{esc(h)}</th>' for c, h in (("name", "지표"), ("", "지금 값"), ("text", "원천")))
    notes = ["점수에 쓰지 않는 참고 값이다. 이 실행은 기준일의 시장 지표 값을 기록하지 않아 기준일과 지금을 비교하지 않는다."]
    if token_items:
        notes.append(f"토큰 지출 지수는 $/100만 토큰이고, 과거 값이 유료라 추이를 그리지 않는다. {token_caveat}".strip())
    return (f'<section class="market" id="market-live" data-asof="{esc(as_of)}"><h3>시장 지표(지금 값과 추이)</h3>'
            '<div class="mktbar"><button type="button" class="mkt-btn">다시 받기</button>'
            '<p class="mkt-status sub" role="status" aria-live="polite">이 절이 화면에 보이면 공개 사이트가 매일 쌓는 시계열을 받아 지금 값과 추이 차트를 보인다. 버튼은 새로 받을 때 쓴다. '
            '받은 값은 이 화면에만 보이고 실행 기록에 남지 않는다.</p></div>'
            f'<div class="tablewrap"><table class="figures mkt"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
            + "".join(f'<p class="sub mt-8">{esc(x)}</p>' for x in notes)
            + '<div class="mkt-range" role="group" aria-label="차트 기간" hidden></div><div class="mkt-charts"></div>'
            f'<p class="sub mt-8">{esc(MARKET_TREND_NOTE)}</p></section>')


def render_incomplete(results: dict[str, Any], rules: Any) -> str:
    items = results["population"]["incomplete"]
    decisions = "".join(f'<li><b>{esc(d)}</b> {inline_html((rules.decision(d) or {}).get("summary", ""))}</li>' for d in results["pending_rule_decisions"])
    # 2026-09-16 FIX-58 1단계(7차 리뷰 D): 미완료가 0건이면 조기 반환해 **미결 규칙 결정이 HTML 에서 사라졌다.**
    # 둘은 다른 사실이다 — 미완료 기업이 없어도 미결 결정은 남을 수 있다.
    if not items:
        return (f'<h3>필요한 규칙 결정</h3><ul class="tight">{decisions}</ul>') if decisions else ""
    lis = []
    for i in items:
        reasons = "; ".join(f"{rc.factor_label(rules, p['factor'])} {STATUS_LABEL.get(p['status'], p['status'])}" + (f" ({p['decision_id']})" if p.get("decision_id") else "") for p in i["reasons"])
        lis.append(f'<li><b>{esc(i["display_name"])}</b> — {esc(reasons)}</li>')
    return (f'<div class="notice bad mt-14"><b>미완료 {len(items)}개사는 순위에서 제외했다.</b> 0점으로 채우지 않는다.</div>'
            f'<ul class="pending-list">{"".join(lis)}</ul>'
            + (f'<h3>필요한 규칙 결정</h3><ul class="tight">{decisions}</ul>' if decisions else ""))


def status_basis(fr: dict[str, Any]) -> str:
    """상태와 근거를 **다른 정보**로 보이게 한다. 붙여 쓰면 `승계 manual` 이 한 단어로 읽힌다(FIX-66 S2).

    `carried` 는 기준선에서 숫자만 넘어와 입력이 복원되지 않은 칸이라 근거가 가장 약하다 — 그것이 보여야 한다.
    """
    status, basis = fr["status"], fr["basis"]
    weak = ' weak' if basis == "carried" else ""
    # 2026-09-17 FIX-68 S3: 값도 한국어로 옮긴다. `carried` 는 이름 자체가 근거의 약함을 말한다.
    label = rc.BASIS_LABELS.get(basis, basis)
    return (f'<span class="k">상태</span>{esc(STATUS_LABEL.get(status, status))}'
            f'<span class="sep">|</span><span class="k">근거</span>'
            f'<span class="{("b" + weak).strip()}">{esc(label)}</span>')


# 2026-09-17 FIX-77: 본문에서 내린 작업 메모를 기업·항목별로 모아 감사 기록으로 보낸다.
# 카드를 그릴 때 채워지고 `render_audit_md` 가 읽는다.
HISTORY_BY_COMPANY: dict[str, list[tuple[str, str]]] = {}


# 2026-10-07: 올릴·내릴 근거 줄 끝의 원문 근거 표지(validate.CITE_TAIL_RE 와 같은 모양). 작게 떼어 그리고, ID 는 link_cited_evidence 가 잇는다
_CITE_TAIL = re.compile(r"\s*\[(EV-[a-z0-9-]+-\d{3}(?:\s*,\s*EV-[a-z0-9-]+-\d{3})*)\]\s*$")


def _cited_line_html(text: str) -> str:
    m = _CITE_TAIL.search(text)
    if not m:
        return inline_html(text)
    return f'{inline_html(text[:m.start()])} <span class="cite">[{esc(m.group(1))}]</span>'


def _direction_html(block: dict[str, Any]) -> str:
    """2026-10-07 사용자 지시: 세 칸 판단의 올릴 근거·내릴 근거. 빈 칸은 '없음'으로 보인다."""
    boxes = []
    for key, label in rc.EVIDENCE_DIRECTION_LABELS:
        rows = block.get(key) or []
        inner = (f'<ul class="fpts">{"".join(f"<li>{_cited_line_html(t)}</li>" for _d, t in rows)}</ul>' if rows
                 else '<p class="none">없음</p>')
        boxes.append(f'<div class="f{key}"><div class="fdh">{esc(label)}</div>{inner}</div>')
    return f'<div class="fdir">{"".join(boxes)}</div>'


_ID_LIST_RE = re.compile(r"\[('[^'\]]+'(?:, '[^'\]]+')*)\]")
_ID_PREFIX_RE = re.compile(r"^([a-z0-9_]+): ")


def _readable_note(ctx: Any, company_id: str, text: str) -> str:
    """2026-10-19 규칙 v3.0: 계산 경고의 층 id 목록(['chip_design', …])과 앞머리의 층·사업 id 를 이름으로 바꾼다(HTML 표시만,
    결과·초안은 그대로). 이름을 모르는 id 는 그대로 둔다."""
    names = dict(rc.v3_layer_names(ctx.rules))
    business = {j["business"]: rc.unit_name(ctx, j) for j in ctx.judgments
                if j["company_id"] == company_id and j.get("business") and j["factor"] == "F1"}
    text = _ID_LIST_RE.sub(lambda m: " · ".join(names.get(x, x) for x in re.findall(r"'([^']+)'", m.group(1))), text)
    m = _ID_PREFIX_RE.match(text)
    if m and m.group(1) in names:
        return f"{names[m.group(1)]} — {text[m.end():]}"
    if m and m.group(1) in business:
        return text[m.end():]   # 사업 경고는 문장 안에 구성 사업 이름이 이미 있다
    return text


def _unit_score_text(f: str, calc: dict[str, Any], judgment: dict[str, Any]) -> str:
    """층 판단은 그 층 점수, 사업 판단은 구성 사업 점수(묶음이면 구성마다)."""
    if judgment.get("layer"):
        return rc._score_text(((calc.get("layers") or {}).get(judgment["layer"]) or {}).get("score"))
    comps = ((calc.get("businesses") or {}).get(judgment.get("business")) or {}).get("components") or []
    # 묶음은 이름이 머리 왼쪽에 이미 있어 점수만 같은 순서로 잇는다(폰에서 머리가 길게 접히지 않게).
    return " · ".join(rc._score_text(c.get("score")) for c in comps)


def _unit_blocks_html(ctx: Any, c: dict[str, Any], f: str, fr: dict[str, Any], judgments_by_id: dict[str, Any],
                      reps: list[dict[str, Any]] | None, baseline_id: str, history: list[tuple[str, str]]) -> str:
    """2026-10-19 규칙 v3.0: ①②③ 은 층·사업 판단이 여럿이라 판단마다 근거를 접는 블록으로 싣는다(초안과 같은 판단·순서).
    매출 몫 0 층의 판단은 계산에 쓰지 않으므로 싣지 않는다. 판단 ID·관측 ID 는 본문에서 떼어 감사 기록으로 보낸다."""
    calc = fr.get("calc") or {}
    out = []
    for uj in rc.unit_judgments(ctx, c["company_id"], f, used_layers=calc.get("layers")):
        ub = rc.evidence_block({"judgment_id": uj["judgment_id"]}, judgments_by_id, [], baseline_id, c["company_id"], reps,
                               run_created=ctx.run.get("created_at"))
        if ub is None:
            continue
        header = str(ub.get("header") or "")
        m = re.search(r" · 판단 기록 `([^`]+)`", header)
        if m:
            history.append((f, f"판단 기록 {m.group(1)}"))
            header = header.replace(m.group(0), "")
        rows = [*ub.get("lines", []), *ub.get("up", []), *ub.get("down", [])]
        history += [(f, n) for n in ub.get("notes", [])]
        history += [(f, mm.group(0)) for _d, t in rows for mm in rc.OBS_ID_RE.finditer(str(t))]
        history += [(f, mm.group(0).strip()) for _d, t in rows for mm in rc.INTERNAL_REF_RE.finditer(str(t))]
        pts = "".join(f'<li{" class=\"d2\"" if depth > 1 else ""}>{inline_html(text)}</li>' for depth, text in ub.get("lines", []))
        out.append(f'<details class="unit"><summary><span class="uname">{esc(rc.unit_name(ctx, uj))}</span>'
                   f'<span class="usc">{esc(_unit_score_text(f, calc, uj))}</span></summary>'
                   f'<div class="fsrc">{inline_html(header)}</div>'
                   + (f'<ul class="fpts">{pts}</ul>' if pts else "")
                   + (_direction_html(ub) if ub.get("three_way") else "") + "</details>")
    return "".join(out)


def _v3_card_tables(ctx: Any, c: dict[str, Any]) -> str:
    """2026-10-19 규칙 v3.0: 기업 카드 머리의 층별 점수 표(초안과 같은 행). ① 시장 위치 표는 ① 항목 안으로 옮겼다(2026-10-20)."""
    out = ""
    summary = rc.layer_summary(ctx.rules, c["factors"])
    if summary:
        # 2026-10-20 사용자 지시: 머리글에 항목 이름, 제목에 만점, 맨 아래 줄에 회사 점수를 둔다(render_common.layer_summary).
        out += (f'<div class="ctab">{esc(summary["title"])}</div>' + _html_table(summary["head"], summary["rows"])
                + "".join(f'<p class="cnote">{esc(n)}</p>' for n in summary["notes"]))
    # 카드 본문은 넓은 화면에서 과점·함정 두 칸 격자라 표 묶음이 격자 한 줄 전체를 쓰게 감싼다.
    return f'<div class="cv3">{out}</div>' if out else ""


def _parts_html(ctx: Any, c: dict[str, Any], f: str) -> str:
    """2026-10-20 사용자 지시: ①②③ 항목 안에 부분 정의와 부분 점수표를 싣는다(render_common.factor_parts 를 그린다)."""
    p = rc.factor_parts(ctx.rules, c["factors"], f)
    if not p:
        return ""
    items = "".join(f"<li><b>{esc(name)}</b>({esc(bound)}): {esc(hint)}</li>" for name, bound, hint in p["items"])
    out = f'<p class="fdef"><b>{esc(p["lead"])}</b></p><ul class="fdefl">{items}</ul><p class="fdef">{esc(p["after"])}</p>'
    for tb in p["tables"]:
        out += (f'<div class="ctab">{esc(tb["title"])}</div>'
                + _html_table(tb["head"], tb["rows"], text_cols=tb["text_cols"], head_sub=tb["sub"])
                + (f'<p class="cnote">{esc(tb["note"])}</p>' if tb.get("note") else ""))
    return f'<div class="fparts">{out}</div>'


def render_cards(results: dict[str, Any], baseline: dict[str, Any] | None, companies: dict[str, dict[str, Any]],
                 observations: list[dict[str, Any]] | None = None, judgments: list[dict[str, Any]] | None = None,
                 reps: list[dict[str, Any]] | None = None, ctx: Any = None) -> str:
    """2026-09-15 FIX-54 1단계 S3: 기준선 evidence 만 읽던 카드를 초안과 같은 근거 블록(render_common.evidence_block)으로."""
    observations = observations or []
    HISTORY_BY_COMPANY.clear()   # 한 번 그릴 때마다 새로 모은다 — 두 번 부르면 쌓인다
    judgments_by_id = {j["judgment_id"]: j for j in (judgments or [])}
    rules = ctx.rules if ctx is not None else None
    layered = rules is not None and rc.is_layered(rules)
    base = {b["company_id"]: b for b in (baseline or {}).get("companies", [])}
    ordered = sorted(results["companies"], key=lambda c: (c["rank"] is None, c["rank"] or 0, -(c["moat"] or 0), c["company_id"]))
    out = []
    for c in ordered:
        b = base.get(c["company_id"], {})
        cls = TYPE_CLASS.get(c["type"], "mix")
        incompatible_g4 = rc.g4_incompatible(observations, c["company_id"])
        # 2026-10-06 사용자 지시: 기준선 순위를 붙이지 않는다. 이 실행의 순위만 싣는다.
        rank_text = f"{c['rank']}위(완료 {results['population']['scored']}개사 기준)" if c["rank"] else "미완료"
        refreshed = rc.refreshed_label(ctx, c["company_id"])   # 2026-10-22 규칙 v3.1: 회사별 반영 기준일(실적 반영 실행)
        if refreshed:
            rank_text += f" · {refreshed}"
        summary = ((getattr(ctx, "company_summaries", None) or {}).get(c["company_id"]) or {}).get("text")
        score_text = f"과점 {fmt_score(c['moat'])} / 함정 {fmt_score(c['trap'])}"
        if layered:   # 2026-10-20 사용자 지시: 합계 옆에 만점(함정은 최저점)을 글자로 적고, 과점과 함정 사이는 가운뎃점으로 가른다
            score_text = (f"과점 {fmt_score(c['moat'])} ({rc.group_bound(rules, True)}) · "
                          f"함정 {fmt_score(c['trap'])} ({rc.group_bound(rules, False)})")
        groups = []
        # 2026-10-07 외부 분석: factor 마다 범위가 달라(② 2~5, ⑥ 0~-7 …) '각 0~5'·'각 0~-5' 표기를 뺐다. 범위는 머리말 리드에 규칙에서 읽어 싣는다
        for label, factors, klass, total in (("과점 — 더한다", MOAT_FACTORS, "p", c["moat"]), ("함정 — 뺀다", TRAP_FACTORS, "n", c["trap"])):
            rows = []
            for f in factors:
                fr = c["factors"][f]
                history = HISTORY_BY_COMPANY.setdefault(c["company_id"], [])
                score = fr["score"]
                color = f"c-{score_class(score, rules, f) if f in MOAT_FACTORS else trap_class(score, rules, f)}"
                block = rc.evidence_block(fr, judgments_by_id, b.get("evidence", {}).get(f, []), results["baseline_id"], c["company_id"], reps,
                                          run_created=(ctx.run.get("created_at") if ctx is not None else None))
                # 2026-09-18 FIX-80 S2: 자동 산출 항목에 붙던 v1.5 참고 문단은 `점수 근거가 아니다` 를 두 번 말하며
                # 지금 쓰지 않는 수(NTM PER 25.3 · 없어진 20~29 구간)를 보였다. 본문에서 내리고 감사 기록으로 보낸다.
                # 사람 판단의 근거 문장은 점수 근거라 그대로 둔다.
                if block is not None and block.get("kind") == "baseline_reference":
                    history += [(f, "v1.5 참고 문면: " + str(t)) for _d, t in block.get("lines", [])]
                    block = None
                # 2026-09-18 FIX-80 S3: 머리줄의 판단 ID 는 감사 기록으로 보낸다(추적은 거기서 한다).
                if block is not None:
                    m = re.search(r" · 판단 기록 `([^`]+)`", str(block.get("header") or ""))
                    if m:
                        history.append((f, f"판단 기록 {m.group(1)}"))
                        block = dict(block, header=block["header"].replace(m.group(0), ""))
                pts = [f'<li{" class=\"d2\"" if depth > 1 else ""}>{inline_html(text)}</li>' for depth, text in (block or {}).get("lines", [])]
                history += [(f, n) for n in (block or {}).get("notes", [])]
                all_rows = [*(block or {}).get("lines", []), *(block or {}).get("up", []), *(block or {}).get("down", [])]
                # 2026-09-18 FIX-79: 본문에서 떼는 관측 ID 를 이력으로 남긴다.
                history += [(f, m.group(0)) for _d, t in all_rows for m in rc.OBS_ID_RE.finditer(str(t))]
                # 2026-09-18 FIX-80 S3: 본문에서 떼는 긴장·리뷰·행 번호·판단 ID 도 이력으로 남긴다.
                history += [(f, m.group(0).strip()) for _d, t in all_rows for m in rc.INTERNAL_REF_RE.finditer(str(t))]
                if block is not None and f == "F9" and incompatible_g4:
                    pts.append(f"<li>{esc(rc.G4_INCOMPATIBLE_NOTE)}</li>")
                # 2026-09-17 FIX-65 S3: 경고 문구에도 규칙 파일과 같은 강조 기호가 섞여 있어 그대로 노출됐다.
                # 2026-09-17 FIX-77: `⚠️` 를 글자로 밝히고, 경고에서도 작업 메모를 뗀다. 승계 표기는
                # 근거 머리줄이 `사용자의 판단 · 날짜` 로 이미 말하므로 여기서 한 번 더 적지 않는다.
                # 2026-09-18 FIX-79 S1: 계산 기록의 라벨을 그대로 찍어 무엇이 왜 문제인지 읽히지 않았다.
                # 값과 기준을 `calc` 에서 읽어 다시 쓰고, 점수를 깎은 사유와 참고를 다른 딱지로 가른다.
                # 앞자리 네 개만 찍던 절단(`[:4]`)도 없앴다 — 비상장 둘은 경고가 여섯이라 뒤가 잘렸다.
                # 점수를 움직인 사유(감점·상한)는 산식 줄 바로 아래에, 참고는 근거 뒤에 둔다 — 사유가 옛 서술
                # 뒤로 밀려 점수와 떨어져 있었다.
                why = []
                for n in rc.factor_notes(ctx, f, fr):
                    history += [(f, i) for i in n.get("ids") or []]
                    note_text = _readable_note(ctx, c["company_id"], n["text"]) if layered else n["text"]
                    item = (f'<li class="warn {n["kind"]}"><b class="wk">{esc(rc.NOTE_KINDS[n["kind"]])}</b> '
                            f'{inline_html(note_text)}</li>')
                    (why if n["kind"] in ("cut", "cap") else pts).append(item)
                # 2026-10-08 규칙 v2.0: 판단 입력(① 네 질문·② 세대 격차·③ 지표 단계)을 산식 줄에 싣는다.
                calc = factor_calc_text(f, fr, rules, (judgments_by_id.get(fr.get("judgment_id") or "") or {}).get("inputs"), c["type"])
                src = f'<div class="fsrc">{inline_html(block["header"])}</div>' if block is not None else ""
                # 2026-09-17 FIX-77: 근거에 남은 C-번호는 **그 결정 때문에 이 점수가 됐다**는 뜻이라
                # 지우지 않는다. 눌러서 뜻을 보는 통로는 `link_decision_codes` 가 이미 만든다 —
                # 여기에 칩을 더 달면 같은 번호가 한 번 더 찍혀 오히려 늘어난다.
                body = ((f'<ul class="fpts why">{"".join(why)}</ul>' if why else "")
                        + ((src + '<ul class="fpts">' + "".join(pts) + "</ul>") if pts else "")
                        + (_direction_html(block) if block is not None and block.get("three_way") else ""))
                if layered and f in ("F1", "F2", "F3"):   # 2026-10-20 사용자 지시: 부분 정의와 부분 점수표를 항목 맨 앞에
                    body = _parts_html(ctx, c, f) + body
                if layered and block is None and f in ("F1", "F2", "F3"):
                    body += _unit_blocks_html(ctx, c, f, fr, judgments_by_id, reps, results["baseline_id"], history)
                if f == "F1" and (rules.factor("F1").get("ladder") or {}).get("top_score_requires_ai_monetized"):
                    body = _mark_conditions(body)   # 2026-10-13 사용자 지시: (가)·(나) 표지를 설명 상자와 같은 색으로
                fmax = f'<span class="fmax"> ({rc.factor_bound(rules, f)})</span>' if layered else ""
                rows.append(f'<div class="frow"><div class="fhead"><span class="flab">{esc(rc.factor_label(rules, f))}</span><span class="fsc {color}">{fmt_score(score)}{fmax}</span><span class="fst">{status_basis(fr)}</span></div>{f"<div class=\"fcalc\">{inline_html(calc)}</div>" if calc else ""}{body}</div>')
            gmax = f" ({rc.group_bound(rules, klass == 'p')})" if layered else ""
            groups.append(f'<div class="cgrp"><div class="cgh {klass}">{esc(label)} · 합 {fmt_score(total)}{gmax}</div>{"".join(rows)}</div>')
        out.append(
            f'<details class="card" id="card-{esc(c["company_id"])}" data-company="{esc(c["company_id"])}"><summary><div class="chead"><div class="cname">{esc(c["display_name"])}<span class="pill {cls}">{esc(c["type"])}</span>'
            + ("" if c["complete"] else '<span class="pill warn">미완료</span>')
            + "</div>"
            # 2026-10-06 사용자 지시: 요약은 이 실행에서 확정한 기업 요약만 싣는다(기준선 원문 tag 를 쓰지 않는다).
            + (f'<div class="cquote">{esc(summary)}</div>' if summary else "")
            + f'<div class="crank">{esc(rank_text)}</div>'
            + f'</div><div class="cscore"><div class="t c-{total_class(c["total"], rules)}">{fmt_score(c["total"])}</div><div class="s">{esc(score_text)}</div></div></summary>'
            f'<div class="cbody">{_v3_card_tables(ctx, c) if layered else ""}{"".join(groups)}</div></details>'
        )
    return "".join(out)


def runway_text(c: dict[str, Any], obs: ObsLookup) -> str:
    value = runway_for(c, obs)
    if value is not None:
        return fmt_num(value)
    o = obs.get(c["company_id"], "runway_years")
    return esc((o.get("raw") or o["status"]) if o and o.get("value") is None else "—")


def runway_for(c: dict[str, Any], obs: ObsLookup) -> float | None:
    """G3 계산 런웨이가 있으면 그 값을, 없으면 승계 관측을 쓴다 (표와 계산이 갈라지지 않게)."""
    for p in (c["factors"]["F9"].get("calc") or {}).get("path", []):
        if p.get("gate") == "G3" and p.get("runway_years") is not None:
            return float(p["runway_years"])
    return obs.number(c["company_id"], "runway_years")[0]


def render_raw_tables(ctx: Any, results: dict[str, Any]) -> str:
    """2026-09-15 FIX-54 1단계 S3: 초안 `_raw_tables` 와 같은 캡션·경계·부외 칸·관측 상태·현금 정의를 render_common 에서 읽는다."""
    obs = ObsLookup(ctx.observations)
    val_rows, priv_rows, fin_rows, borr_rows = [], [], [], []
    for c in results["companies"]:
        cid, name = c["company_id"], c["display_name"]
        if c["listed"]:
            per, per_obs = obs.number(cid, "ntm_per")
            method = ((per_obs or {}).get("basis") or {}).get("method", "—")
            f6 = c["factors"]["F6"]
            flag = "⚠️" if rc.f6_boundary_flag(f6.get("calc") or {}) else "—"
            nonop = obs.number(cid, "nonop_share")[0]
            val_rows.append(f'<tr><td class="name"><b>{esc(name)}</b></td><td class="mono">{fmt_usd(obs.number(cid, "price")[0], 2)}</td><td class="mono">{fmt_usd(obs.number(cid, "market_cap")[0])}{rc.vendor_mark(obs, cid, "market_cap")}</td><td class="mono w8">{fmt_num(per)}{rc.vendor_mark(obs, cid, "ntm_per")}</td><td class="text narrow">{esc(METHOD_LABELS.get(method, method))}</td><td class="mono w8">{fmt_score(f6["score"])}</td><td>{flag}</td><td class="mono">{fmt_num(obs.number(cid, "ttm_per")[0])}</td><td class="mono{" c-g1" if (nonop or 0) >= 0.3 else ""}">{fmt_pct(nonop)}</td><td class="mono">{fmt_num(rc.listed_ps(ctx, obs, cid))}</td></tr>')
        else:
            v_arr, arr_raised = rc.private_multiples(c["factors"]["F6"].get("calc") or {})
            priv_rows.append(f'<tr><td class="name"><i>{esc(name)}</i></td><td class="mono">{fmt_usd(obs.number(cid, "post_money_valuation")[0])}</td><td class="mono">{fmt_usd(obs.number(cid, "arr")[0])}</td><td class="mono">{fmt_num(v_arr)}x</td><td class="mono">{fmt_usd(obs.number(cid, "cumulative_raised")[0])}</td><td class="mono">{fmt_num(arr_raised, 2)}</td><td class="mono w8">{fmt_score(c["factors"]["F6"]["score"])}</td></tr>')
        fcf, fcf_obs = obs.number(cid, "fcf_ttm")
        fcf_text = fmt_usd(fcf) if fcf is not None else esc((fcf_obs or {}).get("raw") or "—")
        fcf_cls = "c-g1" if (fcf or 0) < 0 else ("c-g5" if fcf else "c-g0")
        rating = (obs.get(cid, "credit_rating") or {}).get("value") or "—"
        fin_rows.append(f'<tr{"" if c["listed"] else " class=\"priv\""}><td class="name"><b>{esc(name)}</b></td><td class="mono">{fmt_usd(obs.number(cid, "cash")[0])}</td><td class="mono w8 {fcf_cls}">{fcf_text}</td><td class="mono">{runway_text(c, obs)}</td><td class="mono">{fmt_usd(obs.number(cid, "net_cash")[0])}{rc.vendor_mark(obs, cid, "net_cash")}</td><td class="mono">{fmt_num(obs.number(cid, "debt_ebitda")[0], 2)}</td><td>{esc(rating)}</td><td class="text">{inline_html(rc.offbalance_cell(obs, cid, ctx.rules))}</td><td class="mono w8">{fmt_score(c["factors"]["F9"]["score"])}</td></tr>')
        nb, nb_obs = obs.number(cid, "net_borrowing_ttm")
        if nb_obs is not None:
            borr_rows.append(f'<tr><td class="name"><b>{esc(name)}</b></td><td class="mono">{fmt_usd(nb) if nb is not None else esc(nb_obs.get("raw") or "—")}</td><td class="mono">{fmt_usd(obs.number(cid, "capex_ttm")[0])}</td></tr>')
    cids = [c["company_id"] for c in results["companies"]]
    listed = [c["company_id"] for c in results["companies"] if c["listed"]]
    vendor = rc.vendor_policy_note(ctx)
    parts = [
        f'<p class="sub mt-8">{inline_html(rc.raw_caption(ctx))}</p>',
        '<h3>가격 — ⑥ 원자료</h3><div class="tablewrap"><table class="figures"><thead><tr><th class="name">기업</th><th>주가</th><th>시총</th><th>NTM PER</th><th class="text narrow">산출 방법</th><th>⑥</th><th>경계</th><th>TTM PER</th><th>영업외 비중</th><th>P/S</th></tr></thead><tbody>' + "".join(val_rows) + "</tbody></table></div>",
        f'<p class="sub mt-8">열별 관측 상태: {esc(rc.status_summary(obs, listed, rc.PRICE_STATUS_COLUMNS))}</p>',
        f'<div class="notice info">{inline_html(rc.price_notice(ctx))}</div>',
        f'<div class="notice">{inline_html(vendor)}</div>' if vendor else "",
    ]
    if priv_rows:
        parts.append('<h3>비상장 — ⑥ 배수</h3><div class="tablewrap"><table class="figures"><thead><tr><th class="name">기업</th><th>post-money</th><th>ARR</th><th>밸류÷ARR</th><th>누적 조달</th><th>ARR÷조달</th><th>⑥</th></tr></thead><tbody>' + "".join(priv_rows) + f'</tbody></table></div><p class="sub mt-8">{inline_html(rc.private_notice(ctx))}</p>')
    parts.append(f'<h3>재무 — ⑨ 원자료</h3><div class="tablewrap"><table class="figures"><thead><tr><th class="name">기업</th><th>현금</th><th>TTM FCF</th><th>런웨이(년)</th><th>순현금/순부채</th><th>D/EBITDA</th><th>신용</th><th class="text">{esc(rc.offbalance_header(ctx.rules))}</th><th>⑨</th></tr></thead><tbody>' + "".join(fin_rows) + "</tbody></table></div>"
                 f'<p class="sub mt-8">열별 관측 상태: {esc(rc.status_summary(obs, cids, rc.FIN_STATUS_COLUMNS))}</p>'
                 f'<div class="notice info">{inline_html(rc.cash_definition_note(ctx))}</div>'
                 + "".join(f'<p class="sub mt-8">{inline_html(x)}</p>' for x in rc.credit_lines(ctx, results)) +
                 f'<p class="sub mt-8">{esc(rc.CREDIT_NOTE)} 부외 약정은 A(개시 리스)/B(미개시 확정)/C(우발) 분류 후 B종만 약정 커버리지에 쓴다.</p>')
    # 2026-10-12 규칙 v2.1 2-E: 현금 연결표(점수 없음). 초안과 같은 글자를 render_common 에서 읽는다.
    chain = rc.cash_chain_table(ctx, results)
    if chain:
        head = "".join(f'<th class="name">{esc(h)}</th>' if i == 0 else (f'<th class="text">{esc(h)}</th>' if i >= 10 else f"<th>{esc(h)}</th>")
                       for i, h in enumerate(chain["head"]))
        body = "".join("<tr>" + "".join(f'<td class="name"><b>{esc(c)}</b></td>' if i == 0 else
                                        (f'<td class="text">{esc(c)}</td>' if i >= 10 else f'<td class="mono">{esc(c)}</td>')
                                        for i, c in enumerate(row)) + "</tr>" for row in chain["rows"])
        parts.append(f'<h3>현금 연결표 — 점수 없음</h3><div class="tablewrap"><table class="figures"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
                     + "".join(f'<p class="sub mt-8">{inline_html(x)}</p>' for x in chain["notes"]))
    if borr_rows:
        parts.append('<h3>TTM 순차입</h3><div class="tablewrap"><table class="figures"><thead><tr><th class="name">기업</th><th>TTM 순차입</th><th>TTM capex</th></tr></thead><tbody>' + "".join(borr_rows) + "</tbody></table></div>")
    return "".join(parts)


FACTOR_MARKS = "①②③④⑤⑥⑦⑧⑨"


def _decision_gist(summary: str, limit: int = 110) -> str:
    """결정 요약의 첫 문장. **문구를 새로 쓰지 않는다** — 규칙 파일 `decisions[].summary` 에서 잘라 온다."""
    s = " ".join(str(summary).split())
    m = re.search(r"[.!?]\s", s)
    first = s[:m.start() + 1] if m and m.start() < limit else s
    return first if len(first) <= limit else first[:limit].rstrip() + "…"


def _decision_chips(ctx: Any, text: str) -> str:
    """줄에 박힌 C-번호를 모아 그 자리에서 뜻을 펼쳐 보게 한다. 링크로 뛰지 않아도 되게.

    2026-09-18 FIX-79 S2: 본문에서 내렸다. 규칙 파일의 결정 기록을 그대로 쏟아 뜻이 읽히지 않았다
    (사용자 지적). 결정 기록은 감사 기록의 `결정 기록` 절에 있다.
    """
    return ""
    out = []
    for code in dict.fromkeys(CODE_RE.findall(text)):
        d = ctx.rules.decision(code)
        if d is None:
            continue
        pick = next((r["choice"] for r in ctx.run["decisions"] if r["id"] == code), None)
        # 2026-09-17 FIX-73: 선택지 식별자가 그대로 나왔다. 이름을 앞세우고 식별자는 대조용으로 남긴다.
        pick_name = rc.CHOICE_NAMES.get(pick, pick)
        picked = (f'<span class="pick">이번 실행 선택: <b>{esc(pick_name)}</b>'
                  + (f' <code>{esc(pick)}</code>' if pick_name != pick else "")
                  + '</span>') if pick else ""
        summary = rc.source_names(str(d["summary"]))
        out.append(f'<details class="mdec"><summary><span class="id">{esc(code)}</span>'
                   f'<span class="gist">{inline_html(_decision_gist(summary))}</span></summary>'
                   f'<div class="full">{inline_html(summary)}{picked}</div></details>')
    if not out:
        return ""
    return '<div class="mdecs"><span class="lbl">관련 결정</span>' + "".join(out) + "</div>"


def method_block(ctx: Any, text: str) -> str:
    """한 줄을 독립 블록으로 만든다. **문장은 그대로 두고 배치만 바꾼다.**

    맨 앞이 factor 표시이고 그 줄이 한 factor 만 다루면 표시를 제목으로 세운다.
    `③ 사다리, ⑤ …, ⑦ …` 처럼 여러 factor 를 한 줄에 담은 것은 제목을 세우지 않는다 —
    하나만 떼면 나머지가 제목에서 빠져 오히려 잘못 읽힌다.
    """
    marks = {ch for ch in text if ch in FACTOR_MARKS}
    head, body = "", text
    if text[:1] in FACTOR_MARKS and len(marks) == 1:
        head = f'<div><span class="mtag">{esc(text[0])}</span></div>'
        body = text[1:].lstrip(" :")
    return f'<div class="mblk">{head}<p class="mtext">{inline_html(body)}</p>{_decision_chips(ctx, text)}</div>'


def _asof_dates(ctx: Any) -> tuple[str, str, str]:
    run = getattr(ctx, "run", None) or {}
    base = run.get("as_of") or ""
    return base, run.get("price_as_of") or base, run.get("info_cutoff") or base


def _asof_line(ctx: Any) -> str:
    """C-17 은 세 날짜를 **분리 기록**하라는 권고다. 값이 같으면 세 번 반복하지 말고 같다는 사실을 적는다."""
    base, price, cutoff = _asof_dates(ctx)
    if base == price == cutoff:
        return (f'기준일 · 가격 기준일 · 정보 컷오프가 모두 <b>{esc(base)}</b> 로 같다'
                f'(C-17 은 셋을 따로 기록하라는 권고이고, 이번 실행은 값이 같아 한 번만 적는다)')
    return (f'기준일 {esc(base)} · 가격 기준일 {esc(price)} · 정보 컷오프 {esc(cutoff)}'
            f'(C-17 권고대로 셋을 따로 기록했고 이번 실행은 값이 다르다)')


def audit_path(slug: str) -> Path:
    """감사 기록 산출물. HTML 과 같은 실행 묶음 `output/<slug>/` 에 `audit.md` 로 둔다."""
    return run_paths(slug).audit


def render_audit_md(ctx: Any, results: dict[str, Any], approval: dict[str, Any] | None = None) -> str:
    """2026-09-17 FIX-67 S1: 해시·입력 지문·실행 단위 선택·미결 결정 표는 **감사용 기록**이다.

    리포트를 읽는 사람에게 필요한 것이 아니어서 HTML 본문에서 빼고 이 파일로 옮긴다.
    계약 검증기가 HTML 에 요구하는 것은 `<meta name="results-hash">` 와 generator 메타·순위표·유의 문구·
    viewport 뿐이라 본문에서 빼도 계약을 깨지 않는다.
    """
    rules = ctx.rules
    base, price, cutoff = _asof_dates(ctx)
    run_decisions = {r["id"]: r["choice"] for r in ctx.run.get("decisions", [])}
    lines = [
        f"# 감사 기록 — {ctx.run['title']}",
        "",
        "이 파일은 **재현과 감사를 위한 기록**이다. 리포트 본문에서 뺀 해시·입력 지문·실행 단위 선택을 모은다.",
        f"리포트는 `{run_paths(ctx.slug).rel(run_paths(ctx.slug).html)}` 이고 여기 값들이 그 리포트를 만든 입력이다.",
        "",
        "## 규칙과 기준 시점",
        "",
        f"- 규칙 `{rules.version}` · 해시 `{rules.hash}`",
        f"- 원본 파일 `{rules.payload['source']['file']}`",
        (f"- 분석 기준일 · 가격 기준일 · 정보 컷오프가 모두 `{base}` 로 같다"
         if base == price == cutoff else
         f"- 분석 기준일 `{base}` · 가격 기준일 `{price}` · 정보 컷오프 `{cutoff}`"),
        *(["- 승계 근거와 트리거에는 컷오프 이후 사건이 원문 그대로 남아 있고 이번 실행에서 재검증하지 않았다."] if rc.carried_cutoff_caveat(ctx) else []),
        *([f"- {rc.update_run_sentence(ctx)}"] if rc.update_run_sentence(ctx) else []),
        *([f"- 회사별 마지막 전체 갱신일: " + ", ".join(f"{cid} {day}" for cid, day in sorted(ctx.run["refreshed_at"].items()))]
          if ctx.run.get("refreshed_at") else []),
        "",
        "## 입력 해시",
        "",
        "| 대상 | 해시 |",
        "| --- | --- |",
        f"| observations | `{ctx.hashes['observations']}` |",
        f"| judgments | `{ctx.hashes['judgments']}` |",
        f"| results | `{results['results_hash']}` |",
    ]
    # 2026-09-17 FIX-68 S5: 승인 시점 값을 현재 입력인 것처럼 실었다. **현재 값을 싣고** 승인 시점 값은
    # 다른 표에 따로 둔다. 둘이 다르면 승인이 무효라는 사실도 함께 적는다.
    cur = current_hashes(ctx.slug)
    lines += [f"| run | `{cur['run']}` |", f"| draft | `{cur['draft']}` |"]
    if approval:
        stale = {k: v for k, v in approval["hashes"].items() if cur.get(k) != v}
        lines += ["", "## 확인", "",
                  f"- 확인 `{approval['approval_id']}` · {approval['approved_by']} · {approval['approved_at']}"]
        if stale:
            lines += [
                "- **이 확인은 현재 무효다.** 확인 뒤에 아래 입력이 바뀌었다.",
                "",
                "| 대상 | 확인 시점 | 현재 |",
                "| --- | --- | --- |",
            ] + [f"| {k} | `{approval['hashes'][k]}` | `{cur.get(k, '—')}` |" for k in sorted(stale)]
            lines.append("")
            lines.append("- 나머지 입력은 확인 시점과 같다. 다시 확인하기 전까지 리포트는 `awaiting_user` 상태다.")
        else:
            lines.append("- 확인 시점 입력과 현재 입력이 모두 같다.")
    lines += [
        "",
        "## 실행 단위 결정",
        "",
        "규칙이 미결로 둔 항목 중 이번 실행에서 고른 선택이다. **목록에 있다고 그 선택을 계산이 실제로 "
        "읽었다는 뜻은 아니다** — 소비 여부는 각 항목의 산식과 경고에서 확인한다.",
        "",
        "| 결정 | 이번 실행 선택 |",
        "| --- | --- |",
    ]
    applied = results.get("decisions_applied") or []
    for item in applied:
        # `decisions_applied` 는 `C-05:apply` 처럼 결정과 선택을 한 문자열에 담는다.
        did, _sep, choice = str(item).partition(":")
        lines.append(f"| `{did}` | `{choice or run_decisions.get(did, '—')}` |")
    if not applied:
        lines.append("| — | 없음 |")

    # 2026-10-06 사용자 지시: 규칙 긴장 목록(제3자 재검토 약속)은 옛 판의 문면을 담아 리포트 본문이 아니라 감사 기록에 둔다.
    promises = rc.recheck_promise_lines(ctx)
    if promises:
        lines += ["", "## 제3자 재검토 약속", ""] + [p if p.startswith("  - ") else f"- {p}" for p in promises]

    pending = [d for d in rules.pending_decisions() if d.get("blocking")]
    if pending:
        lines += [
            "",
            "## 미결 규칙 결정",
            "",
            "아직 확정되지 않은 규칙 항목이다. 걸린 항목은 점수를 만들지 않고 대기 상태로 남는다.",
            "",
            "| 결정 | 요약 | 권고 | 이번 실행 |",
            "| --- | --- | --- | --- |",
        ]
        for d in pending:
            summary = " ".join(str(d["summary"]).replace("|", r"\|").split())
            reco = " ".join(str(d.get("recommendation", "")).replace("|", r"\|").split())
            lines.append(f"| `{d['id']}` | {summary} | {reco} | {run_decisions.get(d['id'], '미결')} |")

    # 2026-09-18 FIX-81: References 에 실리던 리뷰 진행 기록과, 본문에서 뗀 정정 꼬리의 원문.
    from report_contract_lib import read_markdown
    review_path = run_paths(ctx.slug).review
    if review_path.is_file():
        rfm, _b, _r, _t = read_markdown(review_path)
        rvs = rfm.get("reviewers") or []
        lines += ["", "## 검토 기록", "",
                  f"검토 방식 `{rfm.get('review_type', '—')}` · 실행 `{rfm.get('review_execution', '—')}` · "
                  f"검토한 초안 `{rfm.get('draft_hash', '—')}`", ""]
        lines += [f"- {' '.join(str(r).split())}" for r in (rvs if isinstance(rvs, list) else [rvs])]
    # 정정 꼬리는 원문을 그대로 간직한 초안에서 읽는다(알려진 한계·트리거 두 절에서 나온다).
    draft_path = run_paths(ctx.slug).draft
    draft_text = draft_path.read_text(encoding="utf-8") if draft_path.is_file() else ""
    fixes = [ln for ln in draft_text.splitlines() if re.search(r"\[[^\]]*FIX-\d+[^\]]*\]", ln)]
    if fixes:
        lines += ["", "## 정정 이력", "",
                  "본문은 정정된 현재 내용만 싣는다. 언제 어느 과제로 고쳤는지는 여기 원문으로 남긴다.", ""]
        for x in fixes:
            for m in re.finditer(r"\[[^\]]*FIX-\d+[^\]]*\]", x):
                lines.append(f"- {' '.join(m.group(0).split())[:400]}")

    # 2026-09-18 FIX-80 S3: 본문은 긴장을 번호 없이 말로 적는다. 번호·판단 ID·시점은 여기서 대조한다.
    tens = sorted(rules.payload.get("open_tensions") or [], key=lambda x: x["id"])
    if tens:
        lines += ["", "## 다시 볼 것(긴장)", "",
                  "| 번호 | 무엇 | 걸린 판단 | 다시 볼 때 | 상태 |", "| --- | --- | --- | --- | --- |"]
        for t in tens:
            what = " ".join(str(t.get("subject") or "").replace("|", "/").split())
            lines.append(f"| `{t['id']}` | {what} | {', '.join(t.get('judgment_ids') or [])} | "
                         f"{t.get('recheck_at', '—')} | {'해소 ' + str(t.get('resolved_at')) if t.get('status') == 'resolved' else '대기'} |")

    # 2026-09-18 FIX-79 S2: 본문의 C-번호 사전을 여기로 옮겼다. 사전이 `무엇에 대한 결정인가` 칸에
    # 머리줄과 **같은 문장**을 한 번 더 찍던 것은 한 번만 적는다.
    run_choice = {r["id"]: r["choice"] for r in ctx.run.get("decisions", [])}
    decisions = sorted(rules.payload.get("decisions") or [], key=lambda d: int(str(d["id"]).split("-")[1]))
    if decisions:
        lines += [
            "",
            "## 결정 기록",
            "",
            "규칙 파일이 번호를 붙여 적어 둔 설계 결정이다. 리포트 본문은 번호 없이 **그 결정이 점수에 무엇을 "
            "했는지**만 말로 적고, 결정 자체의 기록은 여기 모은다.",
            "",
            "| 결정 | 상태 | 무엇을 정했나 | 권고 | 이번 실행 선택 | 영향 항목 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for d in decisions:
            def cell(x: Any) -> str:
                return " ".join(str(x or "—").replace("|", "/").split())
            pick = run_choice.get(d["id"])
            pick_txt = f"{rc.CHOICE_NAMES.get(pick, pick)} (`{pick}`)" if pick else "—"
            lines.append(
                f"| `{d['id']}` | {DECISION_STATUS.get(d['status'], d['status'])} | {cell(d.get('summary'))} | "
                f"{cell(d.get('recommendation'))} | {cell(pick_txt)} | "
                f"{cell(', '.join(_flabel(rules, f) for f in d.get('affects', [])))} |")

    # 2026-09-17 FIX-77: 기업 카드의 근거에서 내린 작업 메모. **버리지 않고 여기서 찾을 수 있게** 한다.
    if HISTORY_BY_COMPANY:
        lines += [
            "",
            "## 기업·항목별 작업 이력",
            "",
            "리포트 본문의 근거는 **무엇을 보고 그 점수를 주었는지**만 싣는다. 언제 어느 과제로 표기가 "
            "바뀌었는지는 근거가 아니라 이력이라 여기로 옮겼다. 본문 근거 문장 자체는 그대로 남아 있다.",
            "",
            "| 기업 | 항목 | 작업 표기 |",
            "| --- | --- | --- |",
        ]
        for cid in sorted(HISTORY_BY_COMPANY):
            seen: set[tuple[str, str]] = set()
            for fid, note in HISTORY_BY_COMPANY[cid]:
                key = (fid, " ".join(str(note).split()))
                if key in seen or not key[1]:
                    continue
                seen.add(key)
                lines.append(f"| `{cid}` | {_flabel(rules, fid)} | {key[1].replace('|', '/')} |")

    # 2026-09-17 FIX-76 S2: 규칙 `factors.*.note` 에는 채점 기준과 **작업 메모**가 섞여 있다.
    # 본문은 별표 원문을 쓰고, 이 원문 메모는 감사·대조용으로 여기 모은다.
    notes = [(fid, str(rules.factor(fid).get("note") or "")) for fid in rc.FACTOR_LABELS]
    notes = [(fid, n) for fid, n in notes if n]
    if notes:
        lines += [
            "",
            "## 규칙 파일의 항목 메모",
            "",
            # 2026-10-19 규칙 v3.0: ①~⑤ 의 기준은 규칙 값으로 쓴 판정 재료라 출처 문장을 그 실행의 규칙에 맞춘다.
            ("리포트 본문의 `무엇을 보고 매기는가` 는 ①~⑤ 는 규칙 값으로 쓴 판정 재료이고 나머지는 항목 설명 원문(`scorecard/factor-concepts.json`)"
             "에서 가져온다. 이 표는 규칙 JSON 의 " if rc.is_layered(ctx.rules) else
             "리포트 본문의 `무엇을 보고 매기는가` 는 항목 설명 원문(`scorecard/factor-concepts.json`)에서 가져온다. 이 표는 규칙 JSON 의 ")
            + "`factors.*.note` 원문이며 **결정 번호와 작업 경위가 섞여 있어 본문에 싣지 않는다.** "
            "규칙 파일과 대조할 때 쓴다.",
            "",
            "| 항목 | `note` 원문 |",
            "| --- | --- |",
        ]
        for fid, n in notes:
            lines.append(f"| `{fid}` {rc.factor_label(rules, fid)} | {' '.join(n.replace('|', r'\|').split())} |")

    lines += [
        "",
        "## 내부 표기",
        "",
        "리포트 본문은 이름을 쓰고 번호는 쓰지 않는다. 코드·규칙 파일과 대조할 때 쓰는 표다.",
        "",
        "| 번호 | 리포트 표기 |",
        "| --- | --- |",
    ]
    for pid, label in rc.F6_PARAM_LABELS.items():
        lines.append(f"| `{pid}` | {label} |")
    lines.append(f"| `P4` | {rc.F6_P4_LABEL} |")
    for gid, label in rc.F9_GATE_LABELS.items():
        lines.append(f"| `{gid}` | {label} |")
    return "\n".join(lines) + "\n"


def _nested_list(lines: list[str]) -> str:
    """들여쓴 줄을 중첩 목록으로 세운다. 방법 문장은 `  - `·`    - ` 두 단계를 쓴다."""
    out, depth = [], 0
    for raw in lines:
        level = 2 if raw.startswith("    - ") else (1 if raw.startswith("  - ") else 0)
        text = raw.lstrip(" -") if level else raw
        while depth < level:
            out.append("<ul class=\"mlist\">")
            depth += 1
        while depth > level:
            out.append("</ul>")
            depth -= 1
        out.append(f'<li>{inline_html(text)}</li>' if level else f'<p class="mtext">{inline_html(text)}</p>')
    out.append("</ul>" * depth)
    return "".join(out)


def _source_badge(ctx: Any, fid: str, judged: set[str]) -> str:
    """그 점수가 **어디서 왔는지**. 방식 칸이 말하는 `어떻게 환산하는가` 와 다른 정보다.

    2026-09-17 FIX-76 S3: `사람 판단` 하나로 묶었더니 여덟 항목이 같은 말이 되고 방식 칸과도
    겹쳤다. 판단의 `kind` 를 읽어 **점수 자체인지 · 판정 입력인지 · 관측과 섞이는지**를 가른다.
    """
    if fid not in judged:
        return '<span class="fbadge measured">관측에서 계산</span>'
    kind = (rc.judgment_roles(ctx).get(fid) or ["score"])[0]
    if kind == "gate_inputs":
        return '<span class="fbadge mixed">관측 + 사람 판정</span>'
    if kind == "score":
        return '<span class="fbadge human">사람이 점수를 적음</span>'
    return '<span class="fbadge human soft">사람이 판정을 적음</span>'


def factor_card(ctx: Any, fid: str, lines: list[str], judged: set[str]) -> str:
    """항목 하나를 기업 카드와 같은 접기 카드로 그린다.

    2026-09-17 FIX-75: 방법 절이 같은 크기 블록을 끝없이 이어 붙여 어느 문장이 어느 항목 것인지
    읽는 사람이 알 수 없었다. 항목마다 카드를 세웠다.
    2026-09-17 FIX-76: **무엇을 재는가**(사용자 원본 `9가지 factor 뜯어보기`)가 통째로 빠져 있었다.
    카드를 세 층으로 나눈다 — ① 무엇을 재는가 ② 무엇을 보고 매기는가 ③ 점수를 어떻게 만드는가.
    머리에는 번호·이름·한 줄 정의만 둔다. 방식과 범위는 바로 위 표에 있어 겹쳐 적지 않는다.
    """
    f = ctx.rules.factor(fid)
    label = str(f["label"])
    mark, name = label[0], label[1:].strip()
    con = rc.factor_concept(ctx, fid)
    head_def = (f'<span class="fdef">{inline_html(con["definition"])}</span>' if con.get("definition") else "")

    secs = []
    # 2026-10-19 pilot9 출력 리뷰(N5): 원본 질문의 둘째 줄부터는 옛 판정 방식('3 + 동맹등급 + 적대등급', 'NTM PER 을 구간표에')이라
    # 층 규칙의 판정 재료와 같은 카드에서 어긋났다. 층 규칙이 기준을 규칙 값에서 읽는 ①~⑥ 은 질문 첫 줄만 싣고 원본이 낡았다는 경고도 뺀다.
    quoted = not (rc.is_layered(ctx.rules) and (f.get("mode") in rc.V3_CRITERIA or f.get("mode") == "parameters"))
    if con:
        parts = []
        if con.get("question"):
            qlines = [x for x in str(con["question"]).splitlines() if x.strip()]
            parts.append('<p class="fq">' + "<br>".join(inline_html(x) for x in (qlines if quoted else qlines[:1])) + '</p>')
        # 2026-10-06 사용자 지시: 원본 문서의 예시(examples)는 작성 당시의 기업·점수를 담아 지금 결과와 어긋나는
        # 옛 사실이 된다(예: ⑨ 'OpenAI -5', 'v1.5에서 걸린 곳은 Oracle 하나'). 리포트에는 싣지 않는다.
        if con.get("renamed"):
            parts.append(f'<p class="fnote">원본은 이 항목을 <b>{esc(con["renamed"]["source"])}</b> 라고 불렀다. '
                         f'지금 규칙의 이름은 <b>{esc(con["renamed"]["now"])}</b> 다.</p>')
        # 원본 서술이 지금 규칙과 달라진 자리에는 그 사실을 **그 자리에** 붙인다.
        if quoted and "question" in ((con.get("stale") or {}).get("fields") or []):
            parts.append(f'<p class="fnote warn">{inline_html(con["stale"]["text"])}</p>')
        secs.append(('무엇을 재는가', "".join(parts),
                     '사용자 원본 <b>9가지 factor 뜯어보기</b> 의 문장이다.'))

    criteria = rc.factor_criteria(ctx, fid)
    stale = con.get("stale") or {}
    warn = (f'<p class="fnote warn">{inline_html(stale["text"])}</p>'
            if quoted and "metrics" in (stale.get("fields") or []) else "")
    secs.append(('무엇을 보고 매기는가',
                 "".join(f'<p class="mtext">{inline_html(x)}</p>' for x in criteria) + warn,
                 '채점 규칙의 지표다.'))
    secs.append(('점수를 어떻게 만드는가', _nested_list(lines), ''))

    body = "".join(
        f'<div class="fsec"><h4>{esc(t)}{f"<span>{n}</span>" if n else ""}</h4>{inner}</div>'
        for t, inner, n in secs if inner) + _decision_chips(ctx, " ".join(lines))
    return (f'<details class="fcard" id="method-{fid}" data-factor="{fid}">'
            f'<summary><span class="fnum">{esc(mark)}</span>'
            f'<span class="fmeta"><span class="fttl">{esc(name)}</span>{head_def}</span></summary>'
            f'<div class="fbody">{body}</div></details>')


def render_method(ctx: Any, results: dict[str, Any]) -> str:
    rules = ctx.rules
    # 2026-09-17 FIX-67: `자동화` 는 `manual` 을 자동화라고 부르게 만드는 머리글이었다. 그 칸이 말하는 것은
    # **점수를 만드는 방식**이다. 값도 영어 그대로 찍지 않고 색인 항목으로 잇는다.
    # 2026-09-17 FIX-75: 표의 각 줄에서 그 항목 카드로 건너뛴다.
    sections = rc.method_sections(ctx, results)
    judged = {fid for fid in FACTOR_IDS if fid in rc.judgment_roles(ctx)
              and not (fid == "F6" and ctx.rules.f6_mode == "parameters")}
    # 2026-09-17 FIX-76 S3: 방식·범위·사람 판단 여부가 표와 카드 머리에 두 번, 카드 머리에서만 세 번
    # 나왔다(사용자 지적). **표 한 곳에 모으고** 카드 머리에는 번호·이름·한 줄 정의만 남긴다.
    rows = "".join(
        f'<tr><td class="name"><a class="frowlink" href="#method-{f}">{esc(rc.factor_label(rules, f))}</a></td>'
        f'<td class="text narrow">{_mode_cell(rules.factor(f)["mode"])}</td>'
        f'<td class="text narrow">{_source_badge(ctx, f, judged)}</td>'
        f'<td class="mono">{rules.factor(f)["range"][0]}~{rules.factor(f)["range"][1]}</td></tr>' for f in FACTOR_IDS)
    cards = "".join(factor_card(ctx, fid, lines, judged) for fid, lines in sections if fid)
    loose = "".join(method_block(ctx, x) for fid, lines in sections if not fid for x in lines)
    # 2026-09-17 FIX-67 S1: 해시·입력 지문·실행 단위 선택·미결 결정 표는 감사 기록으로 옮겼다.
    # 본문에 남는 것은 기준 시점 한 줄, 어떻게 매겼는지, 알려진 한계 셋이다.
    return (
        # 2026-10-07 출력 리뷰: '앞서 매긴' 은 이전 판을 가리켜 화면 고정 문장에서 뺐다.
        f'<p class="sub">{_asof_line(ctx)}.'
        + (' 사용자의 판단으로 이어받은 근거와 재채점 트리거에는 컷오프 이후 사건이 원문 그대로 '
           '남아 있으며 이번 실행에서 다시 확인하지 않았다.' if rc.carried_cutoff_caveat(ctx) else '')
        + (f' {esc(rc.update_run_sentence(ctx))}' if rc.update_run_sentence(ctx) else '') + '</p>'
        f'<div class="tablewrap mt-12"><table><thead><tr><th class="name">Factor</th>'
        f'<th class="text narrow">점수를 만드는 방식</th><th class="text narrow">점수의 출처</th><th>범위</th></tr></thead><tbody>{rows}</tbody></table></div>'
        + loose
        + '<h3>9가지 factor 뜯어보기</h3>'
        + '<p class="sub">카드를 누르면 세 가지가 차례로 나온다 — <b>무엇을 재는 항목인지</b>, '
          '<b>무엇을 보고 매기는지</b>, <b>점수를 어떻게 만드는지</b>. 첫째 층은 사용자 원본 '
          '<b>9가지 factor 뜯어보기</b> 절의 문장이다.</p>'
        + f'<div class="fcards">{cards}</div>'
        + '<h3>알려진 한계</h3>' + render_limitations(ctx)
        + f'<p class="sub mt-14">규칙 해시·입력 지문·실행 단위 선택·미결 규칙 결정은 '
          f'<a href="{esc(audit_path(ctx.slug).name)}">감사 기록</a>에 따로 모았다.</p>'
    )


def render_limitations(ctx: Any) -> str:
    """2026-09-15 FIX-54 1단계 S4: 초안 `## 알려진 한계` 와 같은 목록. 들여쓴 줄은 바로 앞 항목의 하위 목록이다."""
    groups: list[tuple[str, list[str]]] = []
    for x in rc.limitations(ctx):
        if x.startswith("  - ") and groups:
            groups[-1][1].append(x[4:])
        else:
            groups.append((x, []))
    # 2026-09-17 FIX-65 S3: 한 덩어리 목록이라 항목 경계가 보이지 않았다. 방법 절과 같은 블록으로 뗀다.
    out = []
    for text, subs in groups:
        inner = f'<ul class="tight">{"".join(f"<li>{inline_html(q)}</li>" for q in subs)}</ul>' if subs else ""
        out.append(f'<div class="mblk"><p class="mtext">{inline_html(text)}</p>{inner}{_decision_chips(ctx, text)}</div>')
    return "".join(out)


def load_availability(slug: str) -> dict[str, Any] | None:
    """실행 디렉터리의 자료 확보 현황 기록을 읽는다. 채점 입력이 아니라 표시용이라 승인 해시 대상이 아니다."""
    path = run_dir(slug) / "data_availability.json"
    return load_json_strict(path) if path.is_file() else None


def render_availability(avail: dict[str, Any], ctx: Any, results: dict[str, Any]) -> str:
    obs = ObsLookup(ctx.observations)
    surveyed_at = avail["surveyed_at"]
    surveys = avail.get("surveys", {})
    by_id = {c["company_id"]: c for c in results["companies"]}
    rows = []
    reflected_n = 0
    for entry in avail["companies"]:
        cid = entry["company_id"]
        c = by_id.get(cid)
        if c is None:
            continue
        o = obs.get(cid, "ntm_per") or {}
        # 이번 조사보다 이전 기준일의 관측이면 조사 결과가 점수에 들어가지 않았다는 뜻이다.
        reflected = bool(o.get("as_of")) and str(o["as_of"]) >= surveyed_at
        reflected_n += 1 if reflected else 0
        used = f'{fmt_num(o.get("value"))} · {esc(o.get("as_of") or "—")} · {esc(o.get("source_id") or "—")}' if o else "관측 없음"
        state = f'{esc(OBS_STATUS_LABELS.get(o.get("status"), o.get("status") or "—"))} · {esc(METHOD_LABELS.get((o.get("basis") or {}).get("method"), (o.get("basis") or {}).get("method") or "—"))}' if o else "—"
        quarters = " · ".join(esc(q) for q in entry["quarter_ends"])
        level = f'{entry["secured_quarters"]}/{avail["required_quarters"]}분기'
        badge = '<span class="pill no">미반영</span>' if not reflected else '<span class="pill">반영</span>'
        rows.append(
            f'<tr><td class="name"><b>{esc(c["display_name"])}</b></td><td class="mono">{quarters}</td>'
            f'<td class="mono w8 c-g2">{esc(level)}</td><td class="text narrow">{esc(entry["missing"])}</td>'
            f'<td class="text narrow">{esc(surveys.get(entry["survey"], entry["survey"]))}</td>'
            f'<td class="text narrow">{used}</td><td class="text narrow">{state}</td><td>{badge}</td></tr>'
        )
    outside = [c for c in results["companies"] if c["company_id"] not in {e["company_id"] for e in avail["companies"]}]
    for c in outside:
        rows.append(
            f'<tr class="priv"><td class="name"><i>{esc(c["display_name"])}</i></td><td class="mono">—</td><td class="mono">—</td>'
            f'<td class="text narrow">이번 조사 범위 밖</td><td class="text narrow">{"비상장 — ⑥ 은 정성 예외(C-12)" if not c["listed"] else "조사 대상 아님"}</td>'
            f'<td class="text narrow">—</td><td class="text narrow">—</td><td><span class="pill">해당 없음</span></td></tr>'
        )
    mat = "".join(
        f'<tr><td class="name"><b>{esc(m["item"])}</b></td><td class="text">{esc(m["secured"])}</td>'
        f'<td class="text">{esc(m["missing"])}</td><td class="text">{esc(m["usable"])}</td></tr>' for m in avail["materials"]
    )
    src = "".join(
        f'<tr><td class="name"><b>{esc(s["name"])}</b></td><td class="text">{esc(s["secured"])}</td><td class="text">{esc(s["limit"])}</td></tr>'
        for s in avail["sources"]
    )
    cautions = "".join(f"<li>{esc(x)}</li>" for x in avail.get("cautions", []))
    refs = "".join(f'<li>{esc(r["label"])} — <code>{esc(r["path"])}</code></li>' for r in avail.get("references", []))
    return "".join([
        f'<div class="notice bad"><b>이 조사는 점수를 바꾸지 않았다.</b> {esc(avail["headline"])} {esc(avail["score_effect"])}</div>',
        f'<div class="notice">{esc(avail["not_re_surveyed"])}</div>',
        f'<p class="sub mt-8">조사일 {esc(surveyed_at)} · 조사 범위 {esc(avail["scope"])} · 4분기 충족 {avail["companies_with_full_quarters"]}개사 · '
        f'조사 결과가 점수 입력에 반영된 기업 {reflected_n}개사. {esc(avail["collection_note"])}</p>',
        '<h3>기업별 확보 현황</h3>',
        '<div class="tablewrap"><table class="figures" id="availTable"><thead><tr><th class="name">기업</th><th>확보 분기(종료월)</th><th>확보 수준</th>'
        '<th class="text narrow">부족 자료</th><th class="text narrow">조사 원천</th><th class="text narrow">채점에 쓰인 NTM PER 관측</th>'
        f'<th class="text narrow">관측 상태·산출 방법</th><th>이번 조사 반영</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>',
        '<p class="sub mt-8">「채점에 쓰인 NTM PER 관측」은 값 · 관측 기준일 · 원천이다. 이 열의 기준일이 조사일보다 앞서면 점수는 기준선 관측으로 계산된 것이며 이번 조사와 무관하다.</p>',
        f'<details class="blk"><summary>자료 종류별 확보·부족<span></span></summary><div class="inner"><div class="tablewrap"><table class="figures"><thead><tr>'
        f'<th class="name">자료</th><th class="text">확보한 것</th><th class="text">부족하거나 미검증인 것</th><th class="text">현재 사용 가능 범위</th></tr></thead><tbody>{mat}</tbody></table></div></div></details>',
        f'<details class="blk"><summary>원천별 확보 범위와 한계<span></span></summary><div class="inner"><div class="tablewrap"><table class="figures"><thead><tr>'
        f'<th class="name">원천·접근 방식</th><th class="text">확보 또는 관측</th><th class="text">한계</th></tr></thead><tbody>{src}</tbody></table></div>'
        + (f'<h3>해석 주의</h3><ul class="tight">{cautions}</ul>' if cautions else "")
        + (f'<h3>근거 파일</h3><ul class="tight">{refs}</ul>' if refs else "")
        + '</div></details>',
    ])


# 2026-09-17 FIX-66: F·G·P 번호와 상태·근거 어휘에 뜻이 없어 읽는 사람이 코드를 해독할 수 없었다.
# **문구는 전부 규칙 파일이나 코드가 실제로 하는 일에서 끌어온다** — 여기서 새로 짓지 않는다.
# 관문 줄에서 머리말(`  - **둘째 관문은 현금이다.** `)을 떼고 설명만 남긴다.
GATE_NOTE_RE = re.compile(r"^\s*-\s*\*\*[^*]*관문은[^*]*\*\*\s*")

# `basis` 는 그 점수를 만든 방식이다. 각 설명 옆의 파일·행이 값을 붙이는 자리다.
BASIS_DOC = {
    "computed": ("관측에서 산식으로 계산", "규칙의 산식·구간에 값을 넣어 엔진이 만든 점수다. "
                 "⑥ 는 P1~P4, ⑨ 는 G1~G4 를 차례로 태운다. **⑥ 는 넣는 값이 전부 등록된 관측이지만 "
                 "⑨ 는 다르다** — 관문마다 사람이 정한 판정(`bep_retreat`·`fcf_trend`·`coverage_comparable` "
                 "등)이 재무 수치와 함께 들어간다.", "calc_f6.py:140 · calc_f9.py:89 · calc_f9.py:129"),
    "manual": ("사람이 매긴 점수", "규칙이 `mode: manual` 로 둔 칸이다(①④⑧). 엔진이 계산할 산식이 없고 "
               "판단자가 적은 점수와 근거 문장을 그대로 쓴다. **아래 `기준 사다리`·`등급 산식`·`조합표` 도 "
               "사람 판단을 입력으로 받는다** — 이 칸만 사람 판단이라는 뜻이 아니라, 사람이 적은 것이 "
               "점수 자체라는 뜻이다.", "calc_qual.py:30"),
    "carried": ("판정 입력 없이 점수만 기록된 칸", "**근거가 가장 약한 칸이다.** 점수 숫자만 있고 "
                "그 점수를 만든 판정 입력이 기록돼 있지 않아 엔진이 다시 계산하지 못한다. ② 는 C-03(경로 판정), "
                "⑦ 는 매트릭스 입력이 그 자리다. 같은 사람이 매긴 점수라도 **사람 판단**은 근거 문장이 남아 있고 "
                "이쪽은 숫자뿐이다.", "calc_qual.py:45 (F2·C-03) · calc_qual.py:157 (F7·C-09)"),
    # 2026-10-12 규칙 v2.1
    "survival": ("보유표 두 축", "④ 호황 이후 비전. 층별 보유표(칩·서버·네트워크·소프트웨어 플랫폼·클라우드·모델·응용을 판매 1·자체 사용 0.5·없음 0 으로 "
                 "적은 표)의 합을 2.5 에서 자르고, AI 와 무관한 최종 수요에서 나오는 매출 몫을 구간(80·50·20·5%)으로 바꿔 더한다. **칸과 몫을 정하는 것은 "
                 "사람이고** 엔진은 그 합을 점수로 옮긴다.", "calc_qual.compute_f4"),
    "axes": ("네 축 중 최저", "⑧ 비대칭 의존. 고객·약정·공급·지정학 네 축을 같은 사다리에 놓고 가장 낮은 칸을 쓴다. 고객·약정 축은 숫자로 칸이 정해지고 "
             "공급·지정학 축은 **사람이 칸을 고른다**. 비공개·탐색 미완 축은 정책 기본값 −1 이다.", "calc_qual.compute_f8"),
    "grade": ("등급 산식", "⑤ 아군 확보의 `3 + A + H` 처럼 판정 입력을 정해진 산식에 넣어 환산한 점수다. "
              "**그 A·H 등급을 정하는 것은 사람이다** — 산식은 사람이 매긴 등급을 점수로 옮길 뿐이다.",
              "calc_qual.py:146"),
    "matrix": ("2×2 매트릭스", "⑦ 순환금융처럼 두 축의 판정(조달 의존 고객 비중 · 자기 자금 환류)을 표에서 찾아 "
               "고른 점수다. **두 축을 정하는 것은 사람이고** 표는 그 조합을 칸으로 옮길 뿐이다.",
               "calc_qual.py:171"),
    "criteria": ("기준 사다리", "③ Last Mover 처럼 기준을 순서대로 통과해야 다음 칸으로 올라가는 사다리를 태운 "
                 "점수다. **기준마다 통과인지 아닌지를 정하는 것은 사람이다** — 사다리는 그 결과를 칸으로 "
                 "옮길 뿐이다.", "calc_qual.py:134"),
    # 2026-10-08 규칙 v2.0: ① 락인과 가격결정력. 문장은 rules.md 3절 ① 의 사다리 표를 한 문단으로 옮겼다.
    "lockin": ("네 질문 사다리", "① 락인과 가격결정력처럼 가장 강한 채널에 네 질문(회수 루프·전환비용·대체 공급·가격 실측)을 "
               "판정해 사다리에 태운 점수다. 회수 루프와 전환비용 중 높은 판정이 기본 점수가 되고(통과 4 · 부분 3 · 실패 1, "
               "실질 채널이 없으면 0), 가격 실측 통과 +1 · 실패 −1, 대체 공급 실패 −1, 지속성 할인 −1 을 더해 0~5 로 자른다. "
               "5점은 가격 실측 통과가 있어야만 나오고, 회수 루프와 전환비용이 둘 다 미확인이면 점수를 만들지 않는다. "
               "**네 질문을 판정하는 것은 사람이다** — 사다리는 그 판정을 점수로 옮길 뿐이다.", "calc_qual.compute_f1"),
}


# 2026-09-17 FIX-67 추가: Factor 표의 `mode` 일곱 값. 규칙에서 직접 확인해 적었고 근거 경로를 함께 둔다.
# **`manual` 은 사람 판단이라 근거 문장을 읽어야 하고 나머지는 입력이 같으면 기계가 같은 답을 낸다.**
MODE_DOC = {
    # 2026-10-12 규칙 v2.1
    "survival": ("보유표 두 축을 더한다", "수직계열화 축(층별 보유표의 칸 값 합, 상한 2.5)과 다각화 축(AI 무관 매출 몫의 구간, 상한 2.5)을 더한다. "
                 "점수는 0.5 단위다.", "factors.F4.cell_values · non_ai_share_tiers"),
    "axes": ("네 축 가운데 가장 낮은 칸", "고객(최대 고객 비중)·약정(약정 ÷ 매출)은 숫자로, 공급·지정학은 사람이 고른 칸으로 정하고 가장 낮은 칸이 점수다.",
             "factors.F8.customer · commitment · combine"),
    "manual": ("사람이 직접 매긴다", "산식이 없다. 판단자가 점수와 근거 문장을 적고 엔진은 그대로 옮긴다. "
               "**아래 네 방식도 사람 판단을 입력으로 받는다** — 다른 것이 기계 계산이고 이것만 판단인 것이 "
               "아니라, 사람이 적는 것이 점수 자체냐 판정 입력이냐가 다를 뿐이다. ⑥ 을 뺀 여덟 항목은 모두 "
               "점수보다 근거 문장을 읽어야 한다.",
               "factors.F1·F4·F8.mode · calc_qual.compute_manual"),
    "paths": ("조건을 몇 개 통과했는지 센다", "통과 수를 점수로 바꾼다(0개 2점 · 1개 3점 · 2개 4점). "
              "5점은 통과 수만으로 닿지 않고 세대 격차라는 별도 조건을 채워야 한다. **어느 조건을 통과했는지 "
              "정하는 것은 사람이고**, 지금은 그 판정 입력이 기록돼 있지 않아 사람이 매긴 점수 숫자를 쓴다.",
              "factors.F2.path_mapping · score5_requires_generation_gap"),
    "ladder": ("채운 만큼 사다리를 오른다", "기준 점수를 합해 칸을 고른다(0점 1점 · 0.5~1점 2점 · 1.5~2점 3점 · "
               "2.5~3점 4점). **4점 칸은 모방불가를 통과해야 열리고** 못 넘으면 3점에서 끊긴다. "
               "5점은 다시 별도 조건(문이 닫혔는지)을 요구한다. **기준마다 통과·부분·실패를 정하는 것은 "
               "사람이다** — 사다리는 그 판정을 칸으로 옮기는 장치다.",
               "factors.F3.ladder · requires_imitation_pass · score5_requires_door_closed"),
    "formula": ("산식에 넣는다", "기본 3점에서 동맹을 더하고 적대를 뺀다(동맹 0~2 · 적대 0~-3). "
                "**동맹과 적대 등급을 매기는 것은 사람이다.**",
                "factors.F5.formula · A_allowed · H_allowed"),
    # 2026-10-12 규칙 v2.1 첫 실행 출력 리뷰: 잣대 이름과 칸 점수를 박아 두어 v2.1(성장 조정 PER, 큼·돌아옴 −3)과 어긋났다. 판마다 맞는 말로 쓴다.
    "parameters": ("여러 수치를 재서 더한다", "가격 잣대(PER·EV/매출 등, 무엇을 쓰는지는 방법 절에 있다)를 각각 구간표에 넣어 더하고, "
                   "입력 신뢰도가 그 소계를 한 칸까지 내린다. **아홉 항목 가운데 사람 판단이 들어가지 않는 "
                   "것은 이 방식뿐이다** — 넣는 값이 전부 등록된 관측이다.",
                   "policies.f6.parameters · policies.f6.p4"),
    "matrix": ("두 축의 조합표에서 꺼낸다", "조달 의존 고객 비중과 자기 자금 환류 두 축으로 칸을 고른다"
               "(칸마다 점수는 규칙의 조합표에 있다). **두 축을 정하는 것은 사람이다.**", "factors.F7.matrix"),
    "gates": ("관문을 차례로 통과시킨다", "앞 관문에서 막히면 뒤는 생략하거나 진단만 한다. **관문마다 "
              "재무 수치와 사람 판정이 함께 들어간다** — 흑자 전환 후퇴 여부, 현금흐름 추세, 커버리지를 "
              "견줄 수 있는지가 사람이 정하는 값이다.",
              "factors.F9.mode · calc_f9.compute_f9 · calc_f9.py:129"),
    # 2026-10-08 규칙 v2.0: ① 은 네 질문 판정을 사다리로 환산한다.
    "lockin": ("네 질문을 사다리에 태운다", "회수 루프와 전환비용 중 높은 판정으로 기본 점수를 정하고(통과 4 · 부분 3 · "
               "실패 1), 가격 실측·대체 공급·지속성 할인으로 한 칸씩 더하거나 빼 0~5 로 자른다. 5점은 가격 실측 통과가 "
               "있어야 열린다. **채널과 네 질문을 판정하는 것은 사람이다.**",
               "factors.F1.ladder · durability_discount"),
    # 2026-10-19 규칙 v3.0: 층·사업 단위 다섯 방식(rules.md 2.10·3절·⑤).
    "business": ("사업마다 다섯 부분을 더한다", "사업마다 A 락인·B 가격 실측·C 대체 공급을 판정하고, D 시장 순위·E 점유율 방향은 규칙이 "
                 "해시로 묶은 시장 정의표와 관측으로 잰다. 사업 점수는 층 안에서 매출 몫으로, 층 점수는 층 매출 몫으로 가중 평균한다. "
                 "**사업을 나누고 A~C 를 판정하는 것은 사람이다.**", "factors.F1.parts · markets"),
    "layer_paths": ("층마다 세 경로를 더한다", "판매 층마다 성능 도약·패러다임 적응·표준 선점을 더하고, 독립 측정이 없는 층은 "
                    "(적응 + 표준) × 2 로 잰다. 층 매출 몫으로 가중 평균한다. **경로마다 판정하는 것은 사람이고** 격차 개월·채택 배수·"
                    "표준 지원 시점은 근거로 적는다.", "factors.F2.leap · adaptation · standard"),
    "layer_cp": ("층마다 카운터 포지셔닝을 잰다", "판매 층마다 별도 수익모델·모방 불가능성·가속도를 더하고 관문(가속도·모방·문 닫힘)으로 "
                 "층 최고 점수를 자른다. 층 매출 몫으로 가중 평균한다. **전략·상대·모방 정도를 판정하는 것은 사람이고** 가속도는 지표 "
                 "배수로 계산한다.", "factors.F3.parts · gates"),
    "holdings": ("보유표 세 부분을 더한다", "열한 층 보유표의 칸 값 합으로 수직계열화를, AI 무관 매출 몫으로 다각화를, AI 무관 부문 "
                 "이익률로 그 분야의 힘을 매겨 더한다. **칸과 매출 줄의 층·AI 무관 여부를 정하는 것은 사람이고** 금액은 공시에서 옮긴다.",
                 "factors.F4.vertical · diversification · field_strength"),
    "alliance": ("동맹 세 부분과 적대 띠", "중립점에 동맹(지분·경쟁사 편입·상업 동맹 폭)을 더하고 적대 띠(최소·비용형·구조형·다발형)를 "
                 "뺀다. 한 관계는 점수가 가장 높은 한 부분에만 넣는다. **관계의 자격과 전선의 성격을 판정하는 것은 사람이다.**",
                 "factors.F5.alliance · hostility"),
}
# 2026-10-08 규칙 v2.0: ② 가 경로 입력으로만 판단되는 규칙(벤더 발표 조항 `leap_requires_independent_measurement` 가 있다)에서는
# "판정 입력이 기록돼 있지 않다" 는 문장이 맞지 않다. 그 규칙의 실행에서만 끝 문장을 바꾼다.
PATHS_DOC_CARRIED_TAIL = "지금은 그 판정 입력이 기록돼 있지 않아 사람이 매긴 점수 숫자를 쓴다."
PATHS_DOC_INPUT_TAIL = "엔진은 그 판정 입력으로 점수를 계산한다."


def _mode_doc(rules: Any, mode: str) -> tuple[str, str, str]:
    """방식 색인 한 줄. 규칙에 따라 갈리는 문장(사람이 직접 매기는 항목 목록·② 경로 입력)을 그 실행의 규칙으로 맞춘다."""
    name, note, src = MODE_DOC[mode]
    if mode == "paths" and rules.factor("F2").get("leap_requires_independent_measurement"):
        note = note.replace(PATHS_DOC_CARRIED_TAIL, PATHS_DOC_INPUT_TAIL)
    if mode == "gates" and not _uses_fcf_trend(rules):
        note = note.replace(", 현금흐름 추세", "")
    # 2026-12-23 규칙 v3.2: 채택 배수가 ② 적응 점수를, AI 무관 매출 몫이 ④ 그 분야의 힘을 함께 정한다.
    if mode == "layer_paths" and rules.factor("F2").get("adoption"):
        note = note.replace("격차 개월·채택 배수·표준 지원 시점은 근거로 적는다", "채택 배수는 적응 점수를 정하며, 격차 개월·표준 지원 시점은 근거로 적는다")
    if mode == "holdings" and rules.factor("F4")["field_strength"].get("share_full_at"):
        note = note.replace("AI 무관 부문 이익률로 그 분야의 힘을", "AI 무관 부문 이익률과 그 매출 몫으로 그 분야의 힘을")
    return name, note, src


def _uses_fcf_trend(rules: Any) -> bool:
    """⑨ 현금 관문을 사람이 정한 추세(`fcf_trend`)로 매기는 규칙인가. 규칙 v3.2 부터는 FCF ÷ 매출 곡선이라 추세가 점수에 들어가지 않는다."""
    return "g2_fcf_margin_curve" not in rules.payload["policies"]["f9"]


_MANUAL_COUNT = {1: "하나", 2: "둘", 3: "셋", 4: "넷"}


def _manual_marks(rules: Any) -> str:
    """규칙이 `mode: manual` 로 둔 항목의 번호(옛 규칙은 ①④⑧, 규칙 v2.0 은 ④⑧)."""
    return "".join(SHORT[f] for f in FACTOR_IDS if rules.factor(f)["mode"] == "manual")


def _mode_cell(mode: str) -> str:
    """Factor 표의 방식 칸. 영어 값 대신 한국어 설명을 보이고 색인으로 잇는다."""
    doc = MODE_DOC.get(mode)
    if doc is None:
        return esc(mode)
    name = rc.MODE_LABELS.get(mode, mode)
    return (f'<a class="tcode first" href="#idx-{_anchor_id(name)}">{esc(doc[0])}'
            f'<span class="tname">{esc(name)}</span></a>')


def _gate_docs(ctx: Any, results: dict[str, Any]) -> list[tuple[str, str, str]]:
    """관문 넷의 번호·이름·설명.

    **규칙 파일에는 게이트 이름 키가 없다.** 이름은 `render_common.F9_GATE_LABELS` 가 들고 있고, 설명은
    ⑨ 방법 문장의 해당 관문 줄에서 읽는다(문장을 여기서 새로 쓰지 않는다).
    """
    lines = rc.method_lines(ctx, results)
    out = []
    for code, name in rc.F9_GATE_LABELS.items():
        hit = next((x for x in lines if f"관문은 {name}" in x), "")
        note = GATE_NOTE_RE.sub("", hit).strip()
        out.append((code, name, note))
    return out


def _anchor_id(code: str) -> str:
    """색인 앵커. 이름에 공백·슬래시가 있어도 링크가 서게 한다."""
    return re.sub(r"[^\w가-힣-]+", "-", str(code)).strip("-") or "x"


def _index_rows(rows: list[tuple[str, ...]], anchor: str = "idx") -> str:
    out = []
    for row in rows:
        code, name, note = row[0], row[1], row[2]
        src = row[3] if len(row) > 3 else ""
        # 2026-09-18 FIX-80 S3: `factors.F1·F4·F8.mode · calc_qual.py:30` 은 코드 위치라 읽는 사람의 정보가 아니다.
        srcpart = ""
        internal = row[4] if len(row) > 4 else ""
        if internal:
            srcpart = f'<span class="ixsrc">내부 표기 <code>{esc(internal)}</code></span>' + srcpart
        out.append(f'<div class="ixrow" id="{anchor}-{_anchor_id(code)}"><span class="ixid">{esc(code)}</span>'
                   f'<span class="ixname">{inline_html(name)}</span>'
                   f'<span class="ixnote">{inline_html(note)}{srcpart}</span></div>')
    return "".join(out)


def index_terms(ctx: Any) -> dict[str, str]:
    """본문 코드 → (첫 등장에 덧붙일 이름). 빈 문자열이면 링크만 걸고 이름은 붙이지 않는다."""
    # 2026-09-17 FIX-67: P·G 번호는 본문에서 사라졌다. 남은 것은 factor 코드와 긴장 번호다.
    terms: dict[str, str] = {f: "" for f in FACTOR_IDS}
    for x in ctx.rules.payload.get("open_tensions") or []:
        terms[x["id"]] = ""
    return terms


def render_code_index(ctx: Any, results: dict[str, Any]) -> str:
    """본문의 F·G·P·상태·근거 코드를 한자리에 모은다. 본문 코드가 여기로 이어진다."""
    rules = ctx.rules
    # 2026-09-17 FIX-68 S3: `자동화 manual` 로 나갔다. `manual` 은 자동화가 아니고 값도 영어였다.
    factors = [(f, f"{rules.factor(f)['label']}",
                f"점수를 만드는 방식 {rc.MODE_LABELS.get(rules.factor(f)['mode'], rules.factor(f)['mode'])}"
                f" · 범위 {rules.factor(f)['range'][0]}~{rules.factor(f)['range'][1]}") for f in FACTOR_IDS]
    f6 = rules.payload["policies"]["f6"]
    # 2026-09-17 FIX-67: 본문에서 번호가 사라졌으므로 색인도 이름 기준이다. 번호는 내부 표기로만 남는다.
    params = [(rc.F6_PARAM_LABELS.get(pid, pid), spec["label"], spec.get("question", ""), "", pid)
              for pid, spec in sorted(f6["parameters"].items())]
    p4 = f6.get("p4") or {}
    if p4.get("label"):
        params.append((rc.F6_P4_LABEL, p4["label"],
                       f"{p4.get('question', '')} — 낱개 항목이 아니라 ⑥ 소계를 한 칸 내리는 자리다", "", "P4"))
    gates = [(name, f"{i+1}번째 관문", note, "", code)
             for i, (code, name, note) in enumerate(_gate_docs(ctx, results))]
    statuses = [(k, v, d) for k, v, d in [
        ("ok", STATUS_LABEL["ok"], "이번 실행에서 점수가 만들어졌다. 관측에서 계산한 칸과 사람이 "
         "다시 매긴 칸이 여기 든다 — 어느 쪽인지는 **근거** 칸과 근거 머리줄이 말한다"),
        ("carried_score", STATUS_LABEL["carried_score"], "**사용자가 매긴 판단**을 그대로 이어받았고 "
         "이번 실행에서 다시 매기지 않았다. 근거 머리줄에 **사용자의 판단 · 판단일** 이 함께 나온다. "
         "판정 입력까지 남아 있는지는 **근거** 칸이 갈라 말한다 — **점수만 기록** 이면 그 입력이 없다는 뜻이다"),
        ("needs_judgment", STATUS_LABEL["needs_judgment"], "사람의 판정 입력이 없어 점수를 만들지 않았다"),
        ("needs_rule_decision", STATUS_LABEL["needs_rule_decision"], "미결 규칙 결정(C-번호)이 걸려 점수를 만들지 않았다"),
    ] if k in {c["factors"][f]["status"] for c in results["companies"] for f in FACTOR_IDS} or k in {"ok", "carried_score"}]
    used_basis = {c["factors"][f]["basis"] for c in results["companies"] for f in FACTOR_IDS}
    # 2026-10-08 규칙 v2.0: 사람이 직접 매기는 항목이 ①④⑧ 에서 ④⑧ 로 줄었다. 그 목록을 규칙의 `mode` 에서 읽는다.
    marks = _manual_marks(rules)
    trend = "" if _uses_fcf_trend(rules) else "`fcf_trend`·"
    bases = [(rc.BASIS_LABELS.get(k, k), BASIS_DOC[k][0], BASIS_DOC[k][1].replace("(①④⑧)", f"({marks})").replace(trend, ""), BASIS_DOC[k][2], k)
             for k in BASIS_DOC if k in used_basis]
    used_modes = [m for m in MODE_DOC if any(rules.factor(f)["mode"] == m for f in FACTOR_IDS)]
    modes = [(rc.MODE_LABELS.get(m, m), *_mode_doc(rules, m), m) for m in used_modes]
    # 2026-09-17 FIX-78 S3: 긴장 제목에 `HANDOVER` 가 그대로 들어 있었다. 문서 이름으로 옮긴다.
    tensions = [(x["id"], rc.source_names(str(x.get("subject", ""))), f"재검토 {x.get('recheck_at', '—')}"
                 f"{' · 해소됨' if x.get('status') == 'resolved' else ''}")
                for x in sorted(rules.payload.get("open_tensions") or [], key=lambda x: x["id"])]
    groups = [
        ("factor", "Factor F1~F9", "점수를 내는 9개 항목이다. 본문에서는 ①~⑨ 로도 쓴다.", factors),
        ("mode", "점수를 만드는 방식", "Factor 표의 두 번째 칸이 이 값이다. "
         + (f"<b>사람이 직접 매기는 {_MANUAL_COUNT.get(len(marks), str(len(marks)))}({marks}){'는' if len(marks) == 1 else '은'} "
            "근거 문장을 읽어야 하고, 나머지는 입력이 같으면 기계가 같은 답을 낸다.</b>" if marks else
            # 2026-10-19 pilot10 출력 리뷰 F-4: 직접 매기는 항목이 없는 규칙(v2.1 이상)에서 '사람이 직접 매기는 0()은' 으로 깨졌다.
            "<b>사람이 점수를 직접 매기는 항목은 없다. 사람은 판정 재료를 적고, 입력이 같으면 기계가 같은 답을 낸다.</b>"), modes),
        ("param", "⑥ 가격을 만드는 네 칸", "앞 셋을 더해 소계를 내고 입력 신뢰도가 소계를 한 칸 내린다.", params),
        ("gate", "⑨ 적자 깊이의 관문 넷", "이 순서대로 통과·실패를 판정한다. 앞에서 막히면 뒤는 생략하거나 진단만 한다.", gates),
        ("status", "상태(status)", "그 칸이 <b>이번 실행에서 어떻게 처리됐는지</b>를 말한다.", statuses),
        ("basis", "근거(basis)", "그 점수를 <b>무엇으로 만들었는지</b>를 말한다. 상태와 근거는 다른 정보이고 카드에서 나란히 보인다.", bases),
        # 2026-09-18 FIX-80 S3: 긴장은 번호 대신 말로 `알려진 한계` 에 적고, 번호 목록은 감사 기록으로 옮겼다.
    ]
    out = ['<h3 id="code-index">용어 색인</h3>',
           '<p class="sub">본문의 코드를 누르면 여기로 온다. 아래 뜻은 규칙 파일과 계산 코드에서 가져온 것이고 이 자리에서 새로 쓰지 않았다.</p>']
    for key, title, lead, rows in groups:
        if not rows:
            continue
        out.append(f'<details class="ixblk" id="ix-{key}" open><summary><b>{title}</b>'
                   f'<span class="ixlead">{lead}</span></summary>'
                   # 2026-09-17 FIX-68: `조합표`·`사람 판단` 처럼 방식과 근거가 같은 이름을 쓴다.
                   # 묶음마다 앵커를 갈라야 두 행이 서로를 가리지 않는다. 본문이 링크하는 둘만 `idx` 를 쓴다.
                   f'<div class="ixbody">{_index_rows(rows, "idx" if key in ("factor", "mode", "ten") else f"idx-{key}")}</div>'
                   f'</details>')
    return "".join(out)


def _decision_run_note(ctx: Any, did: str) -> str:
    """결정 요약이 내부 메모라서 그대로는 뜻이 통하지 않는 자리에, 이 실행의 값을 덧붙인다.

    **규칙 파일의 문면은 건드리지 않는다.** 여기서 만드는 문장은 표시용이고 실행값에서만 끌어온다.
    """
    if did != "C-17":
        return ""
    base, price, cutoff = _asof_dates(ctx)
    if not base:
        return ""
    same = base == price == cutoff
    return ("요약은 이 결정이 만들어진 계기를 적은 기록이다. 권고대로 세 날짜를 따로 기록하며, "
            + (f"이번 실행에서는 기준일·가격 기준일·정보 컷오프가 모두 <b>{esc(base)}</b> 로 같다."
               if same else
               f"이번 실행에서는 기준일 <b>{esc(base)}</b> · 가격 기준일 <b>{esc(price)}</b> · "
               f"정보 컷오프 <b>{esc(cutoff)}</b> 로 다르다."))


def render_glossary(ctx: Any, results: dict[str, Any], used_ids: list[str]) -> str:
    """화면에 노출된 C-번호마다 제목·의미·현재 결정·점수 영향을 펼쳐 보게 한다 (hover 의존 없음)."""
    blocks = []
    for did in used_ids:
        d = ctx.rules.decision(did)
        if d is None:
            continue
        choice = next((r["choice"] for r in ctx.run.get("decisions", []) if r["id"] == did), None)
        status = DECISION_STATUS.get(d["status"], d["status"])
        hits = [(c["display_name"], p["factor"], p["status"]) for c in results["companies"] for p in c["pending"] if p.get("decision_id") == did]
        if choice:
            state = f"이번 실행에서 <b>{esc(choice)}</b> 로 결정해 적용했다."
        elif did in results["pending_rule_decisions"]:
            state = "이번 실행에서 <b>결정하지 않았다</b>. 해당 factor 는 점수를 만들지 않고 대기 상태로 남는다."
        elif d["status"] == "pending":
            state = "규칙 파일에서 미결이지만 이번 실행의 채점 경로에는 걸리지 않았다."
        else:
            state = "규칙 파일에 이미 반영된 항목이라 실행 단위 선택이 필요하지 않다."
        if hits:
            impact = " · ".join(f"{esc(n)} {esc(rc.factor_label(ctx.rules, f))} {esc(STATUS_LABEL.get(s, s))}" for n, f, s in hits)
            impact = f"{impact} — 이 기업들은 순위에서 제외되며 0 점으로 채우지 않는다."
        elif choice:
            impact = "적용한 선택이 채점 경로에 반영되었다."
        else:
            impact = "이번 실행의 점수에는 영향을 주지 않았다."
        # 2026-09-17 FIX-66 S3: 요약이 **결정을 만든 계기를 적은 내부 메모**인 경우가 있다(C-17 의
        # `기준일 9/2 인데 9/3~9/7 사건이 섞임`). 규칙 파일은 고칠 수 없으므로(승인이 깨진다) 원문을 그대로
        # 두고 이 실행에서 무엇을 뜻하는지를 옆에 덧붙인다.
        summary_html = inline_html(d["summary"])
        note = _decision_run_note(ctx, did)
        if note:
            summary_html += f'<span class="runnote">{note}</span>'
        rows = [("무엇에 대한 결정인가", summary_html), ("권고", inline_html(d.get("recommendation") or "—")),
                ("선택지", ", ".join(esc(x) for x in d.get("choices", [])) or "규칙 파일에 선택지 정의 없음"),
                ("영향 factor", ", ".join(esc(_flabel(ctx.rules, f)) for f in d.get("affects", [])) or "—"),
                ("이번 실행 상태", state), ("점수 영향", impact)]
        dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
        # 글자 수로 자르면 `**` 쌍이 열린 채 끊긴다. 문장 단위로 잘라 온 뒤 표시 변환을 건다.
        head = inline_html(_decision_gist(d["summary"], 72))
        blocks.append(
            f'<details class="cdec" id="dec-{esc(did)}"><summary><span class="id">{esc(did)}</span>'
            f'<span class="pill{" warn" if d["status"] == "pending" else ""}">{esc(status)}</span>'
            f'<span class="ttl">{head}</span></summary><div class="inner"><dl class="dl">{dl}</dl></div></details>'
        )
    if not blocks:
        return ""
    return ('<h3 id="c-glossary">C-번호 사전</h3>'
            '<p class="sub">본문의 C-번호를 누르면 이 목록의 해당 항목으로 이동한다. 항목을 누르면 뜻과 현재 상태가 펼쳐진다.</p>'
            + "".join(blocks))


# 2026-09-17 FIX-66: F·G·P 도 색인으로 잇는다. 다만 셋은 본문에 수백 번 나와 **전부 링크하면 문장이 묻힌다**
# (F 201 · G 111 · P 152회). **절마다 첫 등장 한 번만** 링크하고, 그 한 번에 이름을 같이 보인다.
# 앞에 `.` 이 붙으면 판단 id(`alphabet.F9`), 뒤에 `-` 가 붙으면 작업 코드(`F5-IMPL-48`)라 건드리지 않는다.
# 2026-09-17 FIX-67: P·G 번호는 본문에서 사라졌다(이름으로 바꿨다). 남은 코드는 factor 와 긴장뿐이다.
TERM_RE = re.compile(r"(?<![.\w가-힣])(F[1-9]|TEN-[A-Z0-9-]+)(?![\w.-])")


def link_decision_codes(document: str, known: set[str], placeholder: str,
                        terms: dict[str, str] | None = None) -> str:
    """본문 텍스트의 코드를 색인 항목 앵커로 바꾼다. 태그 속성·style·script 는 건드리지 않는다."""
    terms = terms or {}
    # 링크는 **기업 카드마다 한 번**, 이름은 **절마다 한 번**이다. 전부 걸면 문장이 묻히고(F 201 · P 152회),
    # 절마다 한 번만 걸면 접힌 카드를 펼친 사람이 통로를 못 만난다.
    seen_link: set[str] = set()
    seen_name: set[str] = set()

    def one_term(m: re.Match[str]) -> str:
        code = m.group(1)
        if code not in terms or code in seen_link:
            return code
        seen_link.add(code)
        name = terms[code] if code not in seen_name else ""
        seen_name.add(code)
        tail = f'<span class="tname">{name}</span>' if name else ""
        cls = "tcode first" if tail else "tcode"
        return f'<a class="{cls}" href="#idx-{_anchor_id(code)}">{code}{tail}</a>'

    def sub_text(m: re.Match[str]) -> str:
        text = m.group(1)
        out = text
        # 2026-09-18 FIX-79 S2: 번호를 결정 사전으로 잇던 자리다. 사전을 감사 기록으로 옮겼으므로
        # 링크 대신 번호를 걷는다. 대부분은 `inline_html` 이 먼저 걷고, 여기서는 날 텍스트로 들어온 것을 잡는다.
        # 규칙에 있는 번호가 들어 있을 때만 걷는다 — 규칙에 없는 `C-99` 는 번호가 아닐 수 있다.
        if "C-" in out and any(c in known for c in CODE_RE.findall(out)):
            out = rc.strip_decision_codes(out)
        if terms:
            out = TERM_RE.sub(one_term, out)
        return m.group(0) if out == text else ">" + out + "<"

    def run(chunk: str) -> str:
        # 절(`<h2`)에서 둘 다 비우고, 기업 카드(`<details class="card"`)에서는 링크 기록만 비운다.
        pieces = re.split(r'(<h2[\s>]|<details class="card")', chunk)
        done = []
        for piece in pieces:
            if piece.startswith("<h2"):
                seen_link.clear()
                seen_name.clear()
                done.append(piece)
            elif piece.startswith('<details class="card"'):
                seen_link.clear()
                done.append(piece)
            else:
                done.append(re.sub(r">([^<>]*)<", sub_text, piece))
        return "".join(done)

    parts = re.split(r"(<style>.*?</style>|<script>.*?</script>)", document, flags=re.S)
    for i in range(0, len(parts), 2):
        if placeholder in parts[i]:
            before, _, after = parts[i].partition(placeholder)
            # 색인 절 자체는 자기 자신을 가리키지 않게 둔다.
            parts[i] = run(before) + placeholder + run(after)
        else:
            parts[i] = run(parts[i])
    return "".join(parts)


def _render_active_triggers(ctx: Any) -> str:
    """2026-09-30 레인 F: triggers.json 의 감시 중 트리거. 초안·연구 단계와 같은 열이고 미래 점수는 싣지 않는다(C-14)."""
    rows, others = active_trigger_rows(ctx)
    if not rows:
        body = '<p class="sub">감시 중인 트리거 없음</p>'
    else:
        # 2026-10-07 사용자 요청: 짧은 값(ID·기업·Factor·기한·근거)이 넓은 열을 차지하고 읽을 글(관찰 사실·조건·재검토)이
        # 좁은 열에 눌렸다. 왼쪽 좁은 칸에 짧은 값을 세로로 쌓고, 오른쪽 넓은 칸에 글을 둔다. 초안·연구의 마크다운 표는 그대로다.
        def row(r: list[Any]) -> str:
            tid, company, factors, observation, condition, deadline, evidence, recheck = r
            meta = (f'<div class="mono">{esc(tid)}</div><div>{esc(short_name(company))}</div><div>{esc(factors)}</div>'
                    f'<div>기한 {esc(deadline)}</div><div>{esc(evidence)}</div>')
            text = "".join(f'<p><b class="tk">{esc(label)}</b> {esc(value)}</p>'
                           for label, value in (("관찰 사실", observation), ("조건", condition), ("재검토", recheck)))
            return f'<tr><td class="tmeta">{meta}</td><td class="text">{text}</td></tr>'
        head = f'<th class="text">트리거</th><th class="text">{esc(" · ".join(TRIGGER_COLUMNS[3:5] + TRIGGER_COLUMNS[7:]))}</th>'
        body = (f'<div class="tablewrap"><table class="trig"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(row(r) for r in rows)}</tbody></table></div>')
    notes = ([f"그 밖의 상태(fired·expired·withdrawn) {others}건은 triggers.json 에 있다."] if others else []) + [TRIGGER_C14_NOTE]
    return body + "".join(f'<p class="sub mt-8">{esc(x)}</p>' for x in notes)


def render_triggers(ctx: Any, triggers: list[dict[str, Any]]) -> str:
    """2026-09-15 FIX-54 1단계 S3: 초안과 같은 `왜 중요한가` 칸(대체 수치 ⚠️ · source_text_corrections)과 각주.

    2026-09-30 레인 F: `ctx.triggers`(triggers.json)가 있으면 그것을 그리고, 없으면 기준선 트리거를 그린다."""
    if ctx.triggers is not None:
        return _render_active_triggers(ctx)
    if not triggers:
        return '<p class="sub">등록된 트리거 없음</p>'
    reps = rc.replacements(ctx)
    rows = "".join(f'<tr><td class="mono">{esc(t["trigger_id"])}</td><td class="text"><b>{esc(t["title"])}</b></td><td class="text">{inline_html(rc.trigger_why(ctx, t, reps))}</td><td class="text">{esc(t["impact_raw"])}</td></tr>' for t in triggers)
    return ('<div class="notice"><span class="pill legacy">기준선 원문 · 과거 기록</span> 이 표는 기준선에서 그대로 옮긴 문장이며 이번 실행에서 재검증하지 않았다. '
            '따라서 표 안의 비교 문장과 경계 언급은 위 04 지표 원자료의 이번 실행 산출과 다를 수 있다.</div>'
            f'<div class="tablewrap"><table><thead><tr><th>ID</th><th class="text">항목</th><th class="text">왜 중요한가(v1.5 원문)</th><th class="text">영향(원문)</th></tr></thead><tbody>{rows}</tbody></table></div>'
            + "".join(f'<p class="sub mt-8">{inline_html(x)}</p>' for x in rc.trigger_notes(ctx)))


def review_line(ctx: Any, review_fm: dict[str, Any]) -> str:
    """References 끝의 검토 한 줄. 리뷰 파일에서 읽어 쓴다.

    2026-09-18 FIX-81: 여기 리뷰 진행 기록(라운드·커밋 해시·`needs_fix`·과제 번호)이 통째로 실렸다.
    읽는 사람에게 필요한 것은 **몇 영역을 독립 검토했고 결과가 어땠는지**다. 기록은 감사 기록의 `검토 기록` 절로 옮겼다.
    """
    reviewers = review_fm.get("reviewers") or []
    reviewers = reviewers if isinstance(reviewers, list) else [reviewers]
    areas = {key: name for key, name, _ in REVIEW_AREAS}
    got = []
    for r in reviewers:
        key, _, rest = str(r).partition(":")
        got.append((areas.get(key.strip(), key.strip()), rest.strip().split(" ")[0] if rest.strip() else ""))
    if not got:
        return ""
    verdicts = {v for _n, v in got}
    words = {1: "한", 2: "두", 3: "세", 4: "네", 5: "다섯"}
    head = f"{words.get(len(got), len(got))} 영역({' · '.join(n for n, _v in got)}) 독립 검토를 거쳤다"
    head += " — 모두 통과했다." if verdicts == {"pass"} else f" — 판정은 {', '.join(f'{n} {v}' for n, v in got)} 이다."
    import hashlib
    cur = hashlib.sha256(run_paths(ctx.slug).draft.read_bytes()).hexdigest()
    if review_fm.get("draft_hash") and review_fm["draft_hash"] != cur:
        head += " 검토 뒤 초안의 표시 형식만 다시 그렸다(점수·판단·근거는 검토한 그대로다)."
    return head + " 검토 기록은 감사 기록에 있다."


def render_references(ctx: Any, review_fm: dict[str, Any]) -> str:
    items = "".join(f'<li><b>{esc(s.get("source_id"))}</b> — {inline_html(s.get("title"))} · {esc(s.get("publisher") or "")} · {esc(s.get("accessed_at") or "")} · {esc(rc.source_url_text(s))}' + (f' · 이해상충: {inline_html(s["conflict_of_interest"])}' if s.get("conflict_of_interest") else "") + "</li>" for s in ctx.sources.get("items", []))
    return f'<ul class="tight">{items}</ul><p class="sub" style="margin-top:10px">{esc(review_line(ctx, review_fm))}</p>'


# ------------------------------------------------------------------ 문서

EV_ID_RE = re.compile(r"(?<![\w#-])(EV-[a-z0-9-]+-\d{3})(?![\w-])")
CITED_SLOT = "<!--CITED-EVIDENCE-->"


def link_cited_evidence(document: str, ctx: Any) -> str:
    """2026-10-01 출력·가독성 재리뷰(M1): 초안의 '인용 근거' 표에 해당하는 것이 HTML 에 없어 근거 ID 를 찾아갈 수 없었다.
    본문(텍스트 노드)의 근거 ID 를 '인용 근거' 절의 해당 줄로 연결하고, 그 절을 References 앞에 둔다."""
    evidence = {e["evidence_id"]: e for e in (ctx.evidence or [])}
    head, sep, body = document.partition("<body>")
    if not sep or not evidence:
        return document.replace(CITED_SLOT, "")
    cited = sorted({m.group(1) for m in EV_ID_RE.finditer(re.sub(r"<[^>]+>", " ", body))} & set(evidence))
    if not cited:
        return document.replace(CITED_SLOT, "")
    # 태그 밖 텍스트에서만 바꾼다(속성·이미 걸린 링크 안은 건드리지 않는다).
    body = re.sub(r">([^<>]*)<", lambda m: ">" + EV_ID_RE.sub(
        lambda x: f'<a href="#ev-{x.group(1)}">{x.group(1)}</a>' if x.group(1) in evidence else x.group(1), m.group(1)) + "<", body)
    urls = {s["source_id"]: s.get("url") for s in ctx.sources.get("items", [])}
    rows = []
    for eid in cited:
        e = evidence[eid]
        url = urls.get(e["source_id"])
        title = f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(e["title"])}</a>' if url else esc(e["title"])
        status = {"confirmed": "확정", "candidate": "후보"}.get(e.get("status", "candidate"), e.get("status", "candidate"))
        # 2026-10-07: 문장 → 원문 → 인용 위치를 한 줄에서 따라가게 본문 발췌와 위치를 싣는다. 제목만 있는 근거는 '제목만 확인'
        same = " ".join(e["excerpt"].split()).casefold() == " ".join(e["title"].split()).casefold()
        quote = ('<span class="sub">제목만 확인</span>' if same else f'“{esc(e["excerpt"])}”'
                 + (f'<br><span class="sub">위치: {esc(e["locator"])}</span>' if e.get("locator") else ""))
        rows.append(f'<tr id="ev-{esc(eid)}"><td class="mono">{esc(eid)}</td><td>{esc(short_name(ctx.companies[e["company_id"]]["display_name"]))}</td>'
                    f'<td class="text">{title}</td><td class="text">{quote}</td><td class="mono">{esc((e["published_at_utc"] or "—")[:10])}</td><td>{esc(status)}</td></tr>')
    table = (f'<h3 id="cited-evidence">인용 근거</h3><p class="sub">본문이 인용한 근거 {len(cited)}건. 제목을 누르면 원문이 열린다.</p>'
             f'<div class="tablewrap"><table><thead><tr><th>근거 ID</th><th>기업</th><th>제목(원문)</th><th>본문 발췌 · 위치</th><th>발행일</th><th>상태</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table></div>')
    return (head + sep + body).replace(CITED_SLOT, table)


def _range_text(ctx: Any, factors: tuple[str, ...]) -> str:
    """factor 범위를 규칙에서 읽어 같은 범위끼리 묶는다. 예: '①·④·⑤ 0~5점, ② 2~5점'."""
    groups: dict[tuple[int, int], list[str]] = {}
    for f in factors:
        lo, hi = ctx.rules.payload["factors"][f]["range"]
        groups.setdefault((lo, hi), []).append(ctx.rules.payload["factors"][f]["label"].split()[0])
    return ", ".join(f"{'·'.join(marks)} {hi}~{lo}점" if hi <= 0 else f"{'·'.join(marks)} {lo}~{hi}점"
                     for (lo, hi), marks in groups.items())


def _f6_note(ctx: Any) -> str:
    # 2026-10-07 외부 분석: ⑥ 이름이 '가격'이라 낮은 점수가 '주가가 비싸다'로만 읽혔다. 파라미터 모드는 성장·이익의 질까지 합친다
    if ctx.rules.payload["factors"]["F6"].get("mode") != "parameters":
        return ""
    return " ⑥ 가격은 PER·EV/매출 배수에 매출 성장률과 영업외 이익 비중 보정을 합친 점수라, 낮은 점수가 곧 주가가 비싸다는 뜻은 아니다."


def render_document(ctx: Any, results: dict[str, Any], baseline: dict[str, Any] | None, triggers: list[dict[str, Any]], review_fm: dict[str, Any], approval: dict[str, Any], avail: dict[str, Any] | None = None) -> str:
    rc.set_company_names(ctx.companies)
    # 2026-10-07 사용자 요청: 'Alphabet / Google'·'SpaceX + xAI' 같은 긴 이름이 표 칸을 넓혀 화면 이름만 줄인다. 해시 대상(results·draft)은 그대로다.
    results = {**results, **{k: [{**c, "display_name": short_name(c["display_name"])} for c in results[k]] for k in ("companies", "ranking")}}
    run = ctx.run
    title = run["title"]
    subtitle = f"규칙 {ctx.rules.version} · 기준일 {run['as_of']} · {results['population']['scored']}개사 순위"
    present: list[str] = []
    for c in results["companies"]:
        if c["complete"] and not c["reference"] and c["type"] not in present:
            present.append(c["type"])
    # 2026-10-08: 부품 채널 상한 표기는 규칙 F1 에 `component_only_cap` 이 있을 때만 단다(규칙 v2.0 에는 없다).
    cap = ctx.rules.factor("F1").get("component_only_cap")
    legend = "".join(f'<span><i style="background:var(--cat-{TYPE_CLASS.get(t, "mix")})"></i>{esc(t)}{f" (① 상한 {cap}점)" if t == "부품" and cap is not None else ""}</span>' for t in present)
    # 2026-10-12 규칙 v2.1: ④ 보유표가 있으면 점을 비교 그룹으로 칠하고 범례도 그룹으로 바꾼다.
    groups = rc.comparison_groups(results)
    if groups:
        names = rc.layer_labels(ctx.rules)
        legend = "".join(f'<span><i style="background:var(--cat-layer-{k})"></i>{esc(names[k])}</span>' for k in names if k in groups)
        if any(r["complete"] and not r["primary_layer"] for r in rc.survival_rows(results)):
            legend += '<span><i style="background:var(--cat-layer-none)"></i>비교 그룹 없음</span>'
    # 2026-10-19 규칙 v3.0: 점은 ④ 주 층(매출 몫이 가장 큰 판매 층) 색이라 범례도 열한 층 이름으로 바꾼다.
    if rc.is_layered(ctx.rules):
        names = rc.v3_layer_names(ctx.rules)
        primaries = {(c["factors"]["F4"].get("calc") or {}).get("primary_layer") for c in results["companies"] if c["complete"] and not c["reference"]}
        legend = "".join(f'<span><i style="background:var(--cat-layer-{k})"></i>{esc(names[k])}</span>'
                         for k in ctx.rules.payload["layers"]["order"] if k in primaries)
        if None in primaries:
            legend += '<span><i style="background:var(--cat-layer-none)"></i>비교 그룹 없음</span>'
    # 2026-10-08 사용자 지시: 리포트 머리의 이해상충 고지 상자를 싣지 않는다(10-07 Mac mini 공개본에서 먼저 지움).
    # 한계 절의 이해상충 문장과 출처 줄의 표기는 그대로 둔다.
    anthropic_note = ""
    # for c in results["companies"]:
    #     if c["company_id"] == "anthropic":
    #         anthropic_note = f'<div class="notice">⚠️ <b>이해상충 고지</b> — 이 채점표는 Anthropic 이 만든 Claude 가 작성했으며 Anthropic 이 평가 대상에 포함된다(과점 factor {fmt_score(c["moat"])}점). 투자 판단에 사용할 경우 감안할 것.</div>'
    survey_note = ""
    if avail:
        survey_note = (
            f'<div class="notice info"><b>점수의 출처를 먼저 밝힌다.</b> 이 표의 점수는 기준선 {esc(run["baseline_id"])} 입력을 규칙 '
            f'{esc(ctx.rules.version)} 로 다시 계산한 결과다. {esc(avail["surveyed_at"])} NTM 자료 조사는 미발표 4개 분기 컨센서스를 채우지 못해'
            f'(대상 {len(avail["companies"])}개사 모두 {avail["required_quarters"]}분기 미충족) 점수 입력으로 들어가지 않았다. '
            f'무엇을 확보했고 무엇이 없는지는 <a href="#availability">05 자료 확보 현황</a>에 있다.</div>'
        )
    availability = (f'<h2 id="availability"><span class="num">05</span>자료 확보 현황</h2>{render_availability(avail, ctx, results)}') if avail else ""
    n = 5 if avail else 4
    # 2026-10-13 사용자 지시: 국면 지표(점수 없음)가 순위표를 밀어내지 않게 자기 탭에 둔다. 선언이 없는 옛 실행에는 탭이 없다.
    tokens = rc.regime_view(ctx, results) or {}
    # 시장 관측이 없는 실행도 국면 탭이 있으면 공개 시계열로 추이를 보인다. 국면 선언도 시장 관측도 없는 옛 실행은 그대로 탭이 없다.
    market = (render_market(ctx, tokens.get("token_items"), tokens.get("token_caveat") or "")
              if tokens or rc.market_view(ctx) is not None else "")
    regime = market + render_regime(ctx, results, hero=not market)
    tabs = (TABS[0], ("regime", "국면 지표"), *TABS[1:]) if regime else TABS
    regime_panel = (f'<section class="tabpanel" id="tab-regime" role="tabpanel" aria-labelledby="tabbtn-regime">\n'
                    f'<h2>국면 지표 — 점수 없음</h2>\n{regime}\n</section>\n') if regime else ""
    conditions = render_ai_conditions(ctx)
    rank_groups = render_rank_groups(ctx, results)
    document = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="{GENERATOR}">
<meta name="report-slug" content="{esc(ctx.slug)}">
<meta name="results-hash" content="{esc(results["results_hash"])}">
<meta name="approval-id" content="{esc(approval["approval_id"])}">
<meta name="rule-version" content="{esc(ctx.rules.version)}">
<title>{esc(title)}</title>
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(subtitle)}">
<link rel="preconnect" href="https://cdn.jsdelivr.net">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.min.css">
<style>{css(rc.is_layered(ctx.rules)) + (chr(10) + MARKET_CSS.strip() if market else "") + (chr(10) + RANK_GROUP_CSS if rank_groups else "")}</style>
</head>
<body>
<header><div class="wrap">
  <div class="badge">{esc(ctx.rules.version)} · 기준일 {esc(run["as_of"])} · 채점 {len(run["companies"])}개사 · 순위 {results["population"]["scored"]}개사 · 확인 {esc(approval["approval_id"][:8])}</div>
  <h1>{esc(title)}</h1>
  <p class="lede">AI 시대에 <b>누가 90년 과점을 만들 구조를 갖췄나</b>를 9개 항목으로 채점했다. <b>과점 factor 5개({esc(_range_text(ctx, MOAT_FACTORS))})</b>에서 더하고 <b>함정 factor 4개({esc(_range_text(ctx, TRAP_FACTORS))})</b>에서 뺀다.{_f6_note(ctx)} 점수는 규칙과 입력에서 계산된 결과이며 손으로 고치지 않는다.</p>
  {survey_note}
  {anthropic_note}
</div></header>
<div class="wrap">
<nav class="tabs" role="tablist" aria-label="리포트 구역" hidden>{"".join(f'<button type="button" role="tab" id="tabbtn-{tid}" data-tab="tab-{tid}" aria-controls="tab-{tid}" aria-selected="{"true" if i == 0 else "false"}">{esc(label)}</button>' for i, (tid, label) in enumerate(tabs))}</nav>
<section class="tabpanel" id="tab-summary" role="tabpanel" aria-labelledby="tabbtn-summary">
<div class="kpis" id="kpis">{render_kpis(results, ctx.rules)}</div>
{render_judgment_status(ctx, results)}
<h2><span class="num">01</span>종합 순위표</h2>
<p class="sub">열 제목을 누르면 정렬되고, 행을 누르면 해당 기업 카드가 열린다.<span class="m-only"> 폰에서는 합계 열만 보이고 factor 별 점수는 카드에서 본다.</span></p>
{render_ranking(results, ctx)}{rank_groups}
{conditions}
{render_incomplete(results, ctx.rules)}
{render_layers(results, ctx)}{render_holdings_v3(results, ctx)}
<h2><span class="num">02</span>과점 × 함정 지도</h2>
<div class="chartbox">{_scatter_wrap(ctx, scatter_svg(results, market_caps(ctx), ctx.rules))}<div class="legend">{legend}<span>원 크기 = 시총(비상장은 최근 post-money)</span></div><p class="sub mt-8">완료 {results["population"]["scored"]}개사만 표시한다. 미완료 {len(results["population"]["incomplete"])}개사는 함정 합계가 확정되지 않아 좌표가 없다.{_baseline_sub(ctx)}</p></div>
<h3>기업별 과점 합계와 함정 합계</h3>
<div class="chartbox"><div class="mtwrap">{moat_trap_svg(results, ctx.rules)}</div><p class="sub mt-8">0 을 기준으로 오른쪽이 <b>과점 factor 5개</b>의 합계, 왼쪽이 <b>함정 factor 4개</b>의 합계다. 오른쪽 끝 숫자가 둘을 더한 조정 총점이고 위에서부터 그 순서로 세웠다. 산점도와 같은 값을 다른 방식으로 본다 — 산점도는 두 축의 조합을, 이 막대는 각 합계의 크기를 보여 준다.</p></div>
</section>
{regime_panel}<section class="tabpanel" id="tab-companies" role="tabpanel" aria-labelledby="tabbtn-companies">
<h2><span class="num">03</span>기업별 상세</h2>
<p class="sub">카드를 누르면 9개 factor 의 점수·상태·산식·근거가 펼쳐진다. {inline_html(rc.card_evidence_note(run["baseline_id"], html=True, three_way=rc.has_three_way(ctx), has_summaries=bool(getattr(ctx, "company_summaries", None))))}</p>
{conditions}
<div class="cards" id="cards">{render_cards(results, baseline, ctx.companies, ctx.observations, ctx.judgments, rc.replacements(ctx), ctx)}</div>
</section>
<section class="tabpanel" id="tab-raw" role="tabpanel" aria-labelledby="tabbtn-raw">
<h2><span class="num">04</span>지표 원자료</h2>
{render_raw_tables(ctx, results)}
{availability}
</section>
<section class="tabpanel" id="tab-triggers" role="tabpanel" aria-labelledby="tabbtn-triggers">
<h2><span class="num">0{n + 1}</span>다음 재채점 트리거</h2>
{render_triggers(ctx, triggers)}
</section>
<section class="tabpanel" id="tab-method" role="tabpanel" aria-labelledby="tabbtn-method">
<h2><span class="num">0{n + 2}</span>채점 방법과 규칙</h2>
{render_method(ctx, results)}
{GLOSSARY_SLOT}
</section>
<section class="tabpanel" id="tab-sources" role="tabpanel" aria-labelledby="tabbtn-sources">
<h2><span class="num">0{n + 3}</span>References</h2>
{CITED_SLOT}
{render_references(ctx, review_fm)}
</section>
<footer id="disclaimer" aria-label="투자 유의사항">
<p>{esc(DISCLAIMER)}</p>
<p>단위 — $M / $B / $T · 실행 {esc(ctx.slug)} · 확인 {esc(approval["approved_by"])} {esc(approval["approved_at"])} · 생성기 {GENERATOR}</p>
</footer>
</div>
<script>{js(rc.is_layered(ctx.rules))}</script>
{("<script>" + MARKET_JS.read_text(encoding="utf-8") + "</script>" + chr(10)) if market else ""}</body>
</html>
"""
    # 2026-10-01 꼬리말의 "정성적 평가이므로 1~3점 차이에 통계적 의미를 두지 않는다. 순위 자체보다 같은 규칙 버전 안에서
    # 점수의 변화 방향을 추적하는 것이 목적이다." 문장을 뺐다. v1.5 원문 문구를 옮긴 것인데, 사용자가 점수 차이를 읽는 법을
    # 보고서가 정하지 않기로 했다(실행마다 자료 오류가 나오는 상태라 차이의 의미를 단정할 수 없다).
    document = re.sub(r"<th(?=[ >])", '<th scope="col"', document)
    used = sorted({m.group(0) for m in CODE_RE.finditer(document) if ctx.rules.decision(m.group(0)) is not None})
    document = link_decision_codes(document, set(used), GLOSSARY_SLOT, index_terms(ctx))
    # 2026-09-18 FIX-79 S2: C-번호 사전은 규칙 파일의 설계 결정 기록을 그대로 쏟아 뜻이 읽히지 않았다
    # (사용자 지적). 본문에서 내리고 감사 기록의 `결정 기록` 절로 옮긴다. 색인에는 그 자리만 알린다.
    note = (f'<p class="sub mt-14">규칙이 번호(C-번호)를 붙여 기록한 설계 결정은 본문에 싣지 않는다. '
            f'결정 기록은 <a href="{esc(audit_path(ctx.slug).name)}">감사 기록</a>의 <b>결정 기록</b> 절에 있다.</p>')
    index = re.sub(r">([^<>]*)<", lambda m: ">" + rc.strip_decision_codes(m.group(1)) + "<",
                   render_code_index(ctx, results))
    return link_cited_evidence(document.replace(GLOSSARY_SLOT, index + note), ctx)


# ------------------------------------------------------------------ 빌드

def build_scorecard(slug: str) -> tuple[Path, list[Path], None]:
    from validate_report_contract import ValidationResult, print_result

    from .validate import validate_scorecard

    precheck = validate_scorecard(slug, require_html=False, check_html_if_present=False, result=ValidationResult(slug=slug))
    if not precheck.ok:
        print_result(precheck)
        raise SystemExit("Cannot build until pre-build contract errors are fixed")
    approval_path = run_dir(slug) / "approval.json"
    if not approval_path.is_file():
        raise SystemExit(f"awaiting_user: 사용자 확인 없음 — 사람이 `node server.js --approvals` 로 확인 페이지(http://127.0.0.1:3000/approve/{slug})를 열어 확인하면 곧바로 빌드된다")
    approval = validate_approval(load_json_strict(approval_path), slug)
    if approval_mismatches(approval["hashes"], current_hashes(slug)):
        raise SystemExit("awaiting_user: 확인 이후 규칙/자료/판단/결과가 바뀌어 확인이 무효 — 다시 검토·확인")
    ctx = load_context(slug)
    results = load_results(slug)
    baseline, _obs, triggers = load_baseline(ctx.run["baseline_id"])
    paths = run_paths(slug)
    from report_contract_lib import read_markdown

    review_fm, _b, _r, _t = read_markdown(paths.review)
    document = render_document(ctx, results, baseline, triggers, review_fm, approval, load_availability(slug))
    paths.html.write_text(document, encoding="utf-8")
    # 2026-09-17 FIX-67 S1: 감사 기록을 리포트와 나란히 낸다. HTML 방법 절이 이 파일을 링크한다.
    audit_path(slug).write_text(render_audit_md(ctx, results, approval), encoding="utf-8", newline="\n")
    print(f"audit: {rel(audit_path(slug))}")
    rows = history_rows(results, approval, ctx.rules.hash, str(ctx.run.get("change_type") or "baseline-recompute"))
    added, skipped = append_history(HISTORY_CSV, rows)
    print(f"history.csv: +{added} rows (중복 {skipped} 건너뜀)")
    postcheck = validate_scorecard(slug, require_html=True, check_html_if_present=True, result=ValidationResult(slug=slug))
    print_result(postcheck)
    if not postcheck.ok:
        raise SystemExit("Build produced artifacts that failed contract validation")
    # 2026-10-02 빌드가 끝난 실행의 잠금을 지운다. 승인·빌드 뒤에도 남아서, 잠금 주인(터미널 번호)이 바뀐 같은 세션까지
    # 그 실행에 쓰지 못했다. 실패한 빌드는 여기까지 오지 않으므로 잠금이 남는다.
    lock_path(slug).unlink(missing_ok=True)
    return paths.html, [HISTORY_CSV], None
