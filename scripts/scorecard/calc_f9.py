# ⑨ 적자 깊이 factor 계산: G1 본업 → G2 현금 → G3 런웨이 → G4 약정 커버리지 게이트를 정책 파라미터와 결정 오버라이드로 적용
from __future__ import annotations

from typing import Any

from .inputs import JudgmentLookup, ObsLookup, factor_result, obs_note, pending_info
from .rules import RuleSet, decision_choice, piecewise
from .schema import MISSING_TYPE_FOR_DISCLOSURE_POLICY

FACTOR = "F9"
UNKNOWN_INPUTS = {
    "fcf_trend": "unknown",
    "bep_retreat": "unknown",
    "buffer_erosion": "unknown",
    "direction_A": "unknown",
    "direction_B": "unknown",
    "coverage_comparable": "unknown",
}


def _pending_status(pending: dict[str, Any] | None) -> str:
    """G4 등에서 올라온 pending 의 kind 로 factor 상태를 정한다: data → pending_data, judgment → needs_judgment, rule → needs_rule_decision."""
    kind = (pending or {}).get("kind")
    return {"data": "pending_data", "judgment": "needs_judgment"}.get(kind, "needs_rule_decision")


def _clamp(score: int, floor: int) -> int:
    return max(floor, score)


def _g1_loss_band(margin: float, rules: RuleSet) -> int | float:
    # 2026-10-14 규칙 v3.0: 손실률 곡선(g1_loss_curve)이 있으면 연속값이다(손실률 0% −8, 30% 이상 −16). 없으면 지금 구간표.
    curve = rules.f9.get("g1_loss_curve")
    if curve is not None:
        return piecewise(curve, -float(margin))
    for band in rules.f9["g1_bands_proposed"]:
        lower = band["min_margin"]
        if lower is None or margin >= lower:
            return int(band["score"])
    return int(rules.f9["floor"])


def _runway(cash: float, undrawn: float, burn: float) -> float:
    return (cash + undrawn) / burn


def _runway_boundary(runway: float, rules: RuleSet) -> dict[str, Any]:
    """G3 런웨이 임계(keep·one_step 년수) 중 가장 가까운 것에 대한 경계 표시. **점수를 바꾸지 않는다.**

    2026-09-15 FIX-53 2단계: P1~P4 에는 경계 표시가 있는데 G3 에는 없었다. alibaba 런웨이가 미인출 여신 등록으로
    3년 임계 바로 위가 되어 드러났다. F6 와 **같은 tolerance** 를 쓴다 — 자리마다 다른 관대함을 두지 않는다.

    2026-09-16 FIX-57 1단계(6차 리뷰 B): **그 도입 사례 자체에는 표시가 붙지 않는다.** alibaba 는 임계 3년 대비
    +3.3213% 라 허용폭 3% 밖이고 `flag` 는 false 다. 장치는 설계대로 동작하며 주석이 그것을 `+3.3%` 로 적어
    "잡혔다" 고 읽히게 했다. **허용폭은 이번에 바꾸지 않았다** — 표시 폭은 점수와 무관하지만 기준을 손대면
    같은 잣대 문제가 된다. 거리 자체는 초안이 `임계 3년 대비 +3.3%` 로 늘 보여 주므로 읽는 사람이 놓치지 않는다.
    폭 적정성은 미결 C-27 이다.
    """
    # 2026-10-14 규칙 v3.0: 런웨이 곡선이 있으면 임계에서 점수가 뚝 떨어지지 않아 표시하지 않는다.
    if rules.f9.get("g3_runway_curve") is not None:
        return {"flag": False, "nearest_boundary": None, "distance_ratio": None,
                "tolerance": float(rules.f6["boundary_tolerance"]), "continuous": True}
    marks = [float(rules.f9["g3_runway_keep_years"]), float(rules.f9["g3_runway_one_step_years"])]
    nearest = min(marks, key=lambda b: abs(runway - b) / b)
    return rules.f6_threshold_boundary_flag(runway, nearest)


# 2026-09-17 FIX-71 R3: 확인된 미공시일 때 C-16 `downgrade` 가 깎는 칸. 설명 문장이 이 값을 읽는다.
G4_MISSING_DOWNGRADE_STEP = -1


def _coverage_step(coverage: float, rules: RuleSet) -> int | float:
    """약정 커버리지 감점. 2026-09-17 FIX-68 S2: 설명 문장이 이 값을 읽어 쓰도록 함수로 뽑았다.

    2026-10-14 규칙 v3.0: 커버리지 곡선(g4_coverage_curve)이 있으면 연속값이다(1배 이상 0, 0배 −4)."""
    curve = rules.f9.get("g4_coverage_curve")
    if curve is not None:
        return piecewise(curve, coverage)
    return 0 if coverage >= float(rules.f9["g4_coverage_keep"]) else -1


def _g4_not_disclosed_step(rules: RuleSet) -> int:
    """확인된 미공시에 C-16 `downgrade` 가 깎는 점수. 2026-10-14 규칙 v3.0 은 정책 값(−4)을, 옛 규칙은 한 칸(−1)을 쓴다."""
    return int(rules.f9.get("g4_not_disclosed_score", G4_MISSING_DOWNGRADE_STEP))


def _runway_step(runway: float, rules: RuleSet) -> int | float:
    # 2026-10-14 규칙 v3.0: 런웨이 곡선(g3_runway_curve)이 있으면 연속값이다(3년 이상 0, 1년 −4, 0년 −8).
    curve = rules.f9.get("g3_runway_curve")
    if curve is not None:
        return piecewise(curve, runway)
    if runway >= float(rules.f9["g3_runway_keep_years"]):
        return 0
    if runway >= float(rules.f9["g3_runway_one_step_years"]):
        return -1
    return -2


def _fcf_margin(cid: str, fcf: float, fcf_obs: dict[str, Any], obs: ObsLookup) -> tuple[float | None, dict[str, Any] | None, str | None]:
    """2026-12-23 규칙 v3.2 게이트 2: 최근 1년 FCF ÷ 최근 1년 매출. (비율, 매출 관측, 만들지 못한 이유)를 돌려준다.

    신규 상장 회사의 `revenue_ttm` 은 분기값이라 12개월 매출 지표(`revenue_ttm_full`)를 먼저 읽는다. 기간 기준이 다르면 비율을 만들지 않는다."""
    revenue, rev_obs = obs.number(cid, "revenue_ttm_full")
    if revenue is None:
        revenue, rev_obs = obs.number(cid, "revenue_ttm")
    if revenue is None:
        return None, rev_obs, "최근 1년 매출 관측이 없다"
    if revenue <= 0:
        return None, rev_obs, "최근 1년 매출이 0 이하다"
    fcf_basis, rev_basis = (((o or {}).get("basis") or {}).get("period_basis") for o in (fcf_obs, rev_obs))
    if fcf_basis != rev_basis:
        return None, rev_obs, f"FCF 기간 기준 {fcf_basis!r} 과 매출 {rev_basis!r} 이 다르다"
    return fcf / revenue, rev_obs, None


def compute_f9(company: dict[str, Any], obs: ObsLookup, judgments: JudgmentLookup, rules: RuleSet, run: dict[str, Any]) -> dict[str, Any]:
    cid = company["company_id"]
    pol = rules.f9
    floor = int(pol["floor"])
    judgment = judgments.get(cid, FACTOR)
    gi = dict(UNKNOWN_INPUTS)
    if judgment is not None:
        gi.update(judgment["inputs"])
    path: list[dict[str, Any]] = []
    warnings: list[str] = []
    obs_ids: list[str] = []

    def use(o: dict[str, Any] | None) -> None:
        if o is not None:
            obs_ids.append(o["observation_id"])
            warnings.extend(obs_note(o))

    def done(score: int | None, status: str, pending: dict[str, Any] | None = None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        calc = {"path": path, "inputs": gi}
        if extra:
            calc.update(extra)
        # 2026-10-14 규칙 v3.0: 연속값이면 규칙의 자릿수(scoring.score_decimals)로 한 번 반올림한다. 옛 규칙은 그대로 돌려준다.
        score = rules.round_score(score)
        return factor_result(FACTOR, score=score, status=status, basis="computed", judgment=judgment,
                             observation_ids=obs_ids, calc=calc, warnings=warnings, pending=pending)

    # ------------------------------------------------------------------ G1 본업이 버는가
    margin, margin_obs = obs.number(cid, "operating_margin_ttm")
    use(margin_obs)
    if margin is None:
        op_income, op_obs = obs.number(cid, "operating_income_ttm")
        revenue, rev_obs = obs.number(cid, "revenue_ttm")
        # 2026-09-16 FIX-58 1단계(7차 리뷰 B): **12개월 매출 지표를 먼저 본다.** 신규 상장 트랙에서 `revenue_ttm` 은
        # P3 의 전년 동기 대조를 세우려고 분기값으로 등록된다 — F6 P2 가 `input_alternatives` 로 하는 것과 같은 처리다.
        full, full_obs = obs.number(cid, "revenue_ttm_full")
        if full is not None:
            revenue, rev_obs = full, full_obs
        use(op_obs)
        use(rev_obs)
        if op_income is not None and revenue is not None:
            # 기간 기준이 다르면 **비율을 만들지 않는다.** 12개월 손익을 한 분기 매출로 나누면 뜻이 없는 수가 나오고
            # 그 수가 G1 밴드를 정한다. 값을 만들지 않고 사유를 남겨 아래 `margin is None` 경로가 받게 한다.
            op_basis = ((op_obs or {}).get("basis") or {}).get("period_basis")
            rev_basis = ((rev_obs or {}).get("basis") or {}).get("period_basis")
            if op_basis != rev_basis:
                path.append({"gate": "G1", "result": "not_computed", "reason": "영업손익과 매출의 기간 기준이 다르다 — 대체 산출 생략",
                             "operating_income_period_basis": op_basis, "revenue_period_basis": rev_basis,
                             "revenue_observation_id": (rev_obs or {}).get("observation_id")})
                warnings.append(f"G1 대체 산출 생략 ⚠️ 영업손익 기간 기준 {op_basis!r} 과 매출 {rev_basis!r} 이 달라 "
                                "손실률을 만들지 않는다(기간이 섞인 비율이 밴드를 정하지 않게 한다)")
            elif revenue <= 0:
                return done(None, "pending_data", pending_info("data", "TTM 매출 0 이하 — 손실률 산식 무효"))
            else:
                margin = op_income / revenue
    bep_retreat = gi["bep_retreat"] == "yes"
    reviewed_sign = gi.get("operating_result_reviewed", "unknown")
    # 2026-09-17 FIX-62(사용자 결정 2026-09-17, **앞선 결정을 뒤집음**): **C-20 탐지가 `bep_retreat` 보다 먼저 선다.**
    # 비상장이고 영업손익 관측이 구조적 미공시면 BEP 후퇴가 기록돼 있어도 C-20 경로로 간다.
    #
    # 뒤집은 근거는 판정 둘이다 — 비 Claude 판정(Gemini, `validation/openai-f9-route/gemini.md`)과 9차 재무 계산
    # 재판정(체크리스트 Q11 fail · 승계 예외 불성립). 둘 다 **BEP 목표 후퇴는 전망이지 측정된 실적이 아니라는**
    # 같은 이유를 든다(채점규칙 별표 D 388~390행 `계획·발표·포지션은 0점`). 밀린 쪽(채점규칙 470·494·603행이
    # BEP 후퇴를 독립 조건으로 적고 OpenAI 에 이름으로 적용)은 규칙 decisions C-29 에 사유와 함께 남아 있다.
    # FIX-59 가 넣었던 반대 문면은 policies.f9.g1_bep_retreat_precedence 에 **뒤집힌 기록**으로 보존한다.
    if margin is None:
        if _private_undisclosed_operating(company, obs, rules, run):
            # C-20. **통과가 아니라 판정 보류다.** 단일 분기 영업흑자를 G1 통과 근거로 쓰지 않되,
            # 비상장이고 구조적으로 미공시면 영구 보류로 두지도 않고 G2 비상장 조항으로 보낸다.
            path.append({"gate": "G1", "result": "undetermined",
                         "reason": "비상장이라 TTM 영업손익이 구조적 미공시 — 판정 보류(통과 아님). "
                                   "단일 분기 영업흑자를 통과 근거로 쓰지 않는다",
                         "route": "G2 비상장 경로", "decision_id": "C-20",
                         **({"bep_retreat_not_applied": "C-29 — BEP 후퇴가 기록돼 있으나 전망이라 이 경로를 막지 않는다"}
                            if bep_retreat else {})})
            warnings.append("C-20: G1 판정 보류 후 비상장 경로 — 통과로 읽지 않는다")
            if bep_retreat:
                warnings.append("C-29: BEP 후퇴가 기록돼 있으나 **C-20 이 앞선다**(사용자 결정 2026-09-17, 앞선 결정 뒤집음) "
                                "— 전망·목표로 손실을 단정하지 않는다(별표 D 388~390행)")
        elif not bep_retreat:
            if reviewed_sign == "profit":
                # 손실률 수치는 없지만 검토된 TTM 영업흑자 부호만으로 G1 통과. 수치 확보 전까지 경고를 남긴다.
                path.append({"gate": "G1", "result": "pass", "operating_margin_ttm": None, "basis": "operating_result_reviewed=profit"})
                warnings.append("G1: TTM 영업손익 수치 없이 검토된 부호(profit)로 통과 — TTM 수치 확보 권고")
            else:
                path.append({"gate": "G1", "result": "pending", "reason": "TTM 영업손익·손실률 관측 없음(단일 분기·조정 손익으로 대체하지 않음, C-20)"})
                return done(None, "pending_data", pending_info("data", "TTM 영업손익 관측 필요(손실이면 손실률 수치 필요)"))

    if margin is not None and margin == 0 and not bep_retreat:
        path.append({"gate": "G1", "result": "zero", "reason": "영업손익 0 처리 미결(C-06)"})
        return done(None, "needs_rule_decision", pending_info("rule", "영업손익 0 의 처리 규칙 미확정(FCF 0 과 동일)", "C-06"))
    # 판정 보류(C-20)는 통과가 아니다. 다만 G1 실패 경로로도 보내지 않고 아래 G2 로 흘려보낸다.
    g1_deferred = any(p.get("gate") == "G1" and p.get("result") == "undetermined" for p in path)
    g1_pass = (not bep_retreat) and (margin is None or margin > 0)
    if g1_pass and not g1_deferred:
        if margin is not None:
            path.append({"gate": "G1", "result": "pass", "operating_margin_ttm": margin})
    elif g1_deferred:
        pass                                    # 이미 경로 기록을 남겼다. G2 로 내려간다
    else:
        # 영업적자 구간. 2026-09-17 FIX-64(9차 재판정 3회 low): **흑자 회사도 여기로 들어온다** —
        # 위 g1_pass 가 bep_retreat 를 먼저 보므로 margin 이 양수여도 통과하지 못한다(microsoft 시뮬레이션
        # +46.78% → F9 -4). 채점규칙 470행의 OR 조건대로이고 TEN-RA6-01 이 그 자리를 잡고 있다.
        if bep_retreat:
            base = int(pol["g1_bep_retreat_score"])
            # 2026-09-15 FIX-52: 문자열이 -5 로 박혀 있어 C-06 재척도(-4) 결과와 모순됐다. 정책 값을 읽는다.
            path.append({"gate": "G1", "result": "fail", "operating_margin_ttm": margin, "band": f"BEP 후퇴 → {base}", "score": base})
            # 2026-09-17 FIX-61(9차 재판정): FIX-59 가 우선순위를 확정했는데 이 문구가 아직 `결정 대기` 라고 말했다.
            warnings.append(f"C-06: BEP 후퇴 {base} 는 원문 OR 조건을 적용. **우선순위는 확정됐다** — "
                            "**C-20 비상장 경로가 앞서고**(C-29, 사용자 결정 2026-09-17으로 앞선 결정 뒤집음) "
                            "이 자리는 상장사이거나 구조적 미공시가 아닌 경우에만 선다. 그때는 손실률 밴드보다 앞선다. "
                            "C-06 의 남은 미결은 FCF·영업손익 0 처리와 완충 잠식·G2 추세 정의다")
        elif pol.get("g1_loss_curve") is not None:
            # 2026-10-14 규칙 v3.0: 손실률을 연속값으로 재므로 경계를 고르는 C-06 결정이 필요 없다(rules.md 8절 C-06).
            base = _g1_loss_band(float(margin), rules)
            path.append({"gate": "G1", "result": "fail", "operating_margin_ttm": margin, "band": "연속값(g1_loss_curve)", "score": base})
        else:
            choice = decision_choice(run, rules, "C-06")
            if choice != "proposed_v15_boundaries":
                path.append({"gate": "G1", "result": "fail", "operating_margin_ttm": margin, "band": "미결(C-06)"})
                return done(None, "needs_rule_decision", pending_info("rule", "영업손실률 구간 경계(-10%·-30%)가 미확정이라 G1 점수 보류", "C-06"))
            base = _g1_loss_band(float(margin), rules)
            path.append({"gate": "G1", "result": "fail", "operating_margin_ttm": margin, "band": "proposed_v15_boundaries", "score": base})
            warnings.append("C-06: 손실률 경계는 제안값(proposed)을 실행 단위 결정으로 적용")
        if gi["buffer_erosion"] == "yes":
            base = min(base, int(pol["g1_buffer_erosion_min_score"]))
            path.append({"gate": "G1", "adjust": f"완충 잠식 → 최소 {int(pol['g1_buffer_erosion_min_score'])}", "score": base})
        if gi["direction_A"] == "pass" and gi["direction_B"] == "pass":
            relieved = min(base + int(pol["g1_direction_relief_step"]), int(pol["g1_direction_relief_cap"]))
            path.append({"gate": "G1", "adjust": f"방향 완화 A·B 충족 → 한 단계(상한 {int(pol['g1_direction_relief_cap'])})", "score": relieved})
            base = relieved
        elif rules.payload.get("layers") and "fail" in (gi["direction_A"], gi["direction_B"]):
            # 2026-10-19 pilot8 확인 리뷰: A 가 미충족이면 B 와 상관없이 완화가 서지 않는데 B 가 미확인이라 '판정 불가' 로 적혔다.
            # 층 규칙(v3.0)부터 고친다 — 옛 규칙의 승인된 결과(경로 문구)가 바뀌지 않게.
            path.append({"gate": "G1", "adjust": "방향 완화 조건 미충족 → 유지"})
        elif "unknown" in (gi["direction_A"], gi["direction_B"]):
            path.append({"gate": "G1", "adjust": "방향 완화 판정 불가 → 유지"})
        score = _clamp(base, floor)
        if score <= floor:
            # 이미 하한이면 G3·G4 를 적용하든 진단만 하든 결과가 같다 — C-05 결정을 요구하지 않는다.
            path.append({"gate": "G3/G4", "result": "skipped", "reason": f"G1 점수가 이미 하한({floor})이라 추가 감점 불가"})
            return done(score, "ok", extra={"gate1_fail": True})
        # G3·G4 진단 (C-05: 추가 감점 여부 미결)
        diag_score = score
        fcf, fcf_obs = obs.number(cid, "fcf_ttm")
        use(fcf_obs)
        cash, cash_obs = obs.number(cid, "cash")
        use(cash_obs)
        undrawn, undrawn_obs = obs.number(cid, "undrawn_credit")
        use(undrawn_obs)
        if fcf is None or (fcf < 0 and cash is None):
            # 소진율(TTM FCF)이나 완충(현금) 관측이 없으면 런웨이 진단이 불가능하다. 조용히 건너뛰지 않는다.
            missing = "TTM FCF 관측 " + ((fcf_obs["status"] if fcf_obs else "없음") if fcf is None else "확보") + " / 현금 관측 " + ("없음" if cash is None else "확보")
            path.append({"gate": "G3", "mode": "diagnostic", "result": "pending", "reason": missing})
            if decision_choice(run, rules, "C-05") != "diagnose_only":
                return done(None, "pending_data", pending_info("data", f"G1 실패 뒤 런웨이 진단 자료 부족 — {missing}"))
        elif fcf is not None and fcf < 0 and cash is not None:
            runway = _runway(cash, undrawn or 0.0, -fcf)
            step = _runway_step(runway, rules)
            diag_score = _clamp(diag_score + step, floor)
            boundary = _runway_boundary(runway, rules)
            # 2026-09-16 FIX-58 1단계(7차 리뷰 B): C-05 `apply` 면 이 진단값이 그대로 점수가 된다. 본경로와 같은 키를
            # 남기지 않으면 게이트별 기여를 경로만 보고 읽을 수 없다.
            path.append({"gate": "G3", "mode": "diagnostic", "runway_years": runway,
                         "buffer": cash + (undrawn or 0.0), "annual_burn": -fcf,
                         "step": step, "score": diag_score, "boundary": boundary})
            if boundary["flag"]:
                warnings.append(f"⚠️ G3 런웨이 {runway:.2f}년이 임계 {boundary['nearest_boundary']:g}년의 ±{boundary['tolerance']:.0%} 안 — 점수는 그대로")
        g4 = _g4(cid, obs, gi, rules, run, use)
        # `step` 을 떼고 저장하면 G4 가 진단 점수에 얼마를 보탰는지 경로에 남지 않는다 — 본경로와 같이 남긴다.
        path.append({"gate": "G4", "mode": "diagnostic", **g4})
        if g4["step"] is None:
            g4_pending = g4.get("pending")
        else:
            g4_pending = None
            diag_score = _clamp(diag_score + g4["step"], floor)
        choice = decision_choice(run, rules, "C-05")
        if choice == "apply":
            if g4_pending:
                return done(None, _pending_status(g4_pending), g4_pending)
            score = diag_score
            path.append({"gate": "G1-after", "applied": True, "score": score})
        elif choice == "diagnose_only":
            # 명시된 결정: G1 점수를 확정하고 G3·G4 는 진단 기록만 남긴다 (R03).
            path.append({"gate": "G1-after", "applied": False, "policy": "diagnose_only (C-05 실행 결정)", "diagnostic_score": diag_score if not g4_pending else None})
        elif g4_pending and g4_pending.get("kind") != "rule":
            # 진단 자체가 자료·판단 대기라면 C-05 이전에 그 대기를 먼저 드러낸다.
            return done(None, _pending_status(g4_pending), g4_pending)
        elif diag_score != score or g4_pending:
            return done(None, "needs_rule_decision", pending_info("rule", "G1 실패 뒤 G3·G4 를 추가 감점할지(apply) 진단만 할지(diagnose_only) 미결이며 결과가 달라짐", "C-05"))
        return done(score, "ok", extra={"gate1_fail": True})

    # ------------------------------------------------------------------ G2 현금이 새는가
    fcf, fcf_obs = obs.number(cid, "fcf_ttm")
    use(fcf_obs)
    if fcf is None:
        # 확인된 비공개와 미수집(관측 없음·collection_failed·미확인)을 구분한다 (R04).
        # G4 와 같은 라벨을 읽는다 — status 는 네 뜻을 담고 있어 "우리가 안 찾은 것"을 비공개로 둔갑시킨다 (MISS-LABEL-23).
        if (not company["listed"] and fcf_obs is not None
                and fcf_obs.get("missing_type") == MISSING_TYPE_FOR_DISCLOSURE_POLICY):
            score = int(pol["g2_private_not_disclosed"])
            # 2026-09-16 FIX-56 2단계(5차 리뷰 A 분담 low): `anthropic.fcf_not_disclosed` 는 관측 id 와 생김새가 같아
            # **없는 관측을 가리키는 것처럼** 보였다. 표시용 라벨은 `reason:` 을 달아 구별하고, 실재 관측은 따로 찍는다.
            reason_id = gi.get("fcf_not_disclosed_reason") or f"reason:{cid}.fcf_not_disclosed"
            path.append({"gate": "G2", "result": "not_disclosed", "score": score, "reason_id": reason_id,
                         "reason_observation_id": fcf_obs["observation_id"],
                         "note": "비상장 FCF 미공시 + 완충이 외부 조달뿐 → 보수적으로 -2"})
            path.append({"gate": "G3", "result": "skipped", "reason": "FCF 미공시라 소진율 없음"})
            g4 = _g4(cid, obs, gi, rules, run, use)
            if g4["step"] is None:
                # **G4 가 막힌 사유와 G2 가 깎은 사유는 같을 수도 다를 수도 있다.** 둘을 한 문구로
                # 묶으면 오늘 세운 missing_type 구분(회사가 공시 안 함 / 우리가 못 구함)이 지워진다.
                # anthropic 이 그 경우다 — G2 는 FCF 확인된 미공시, G4 는 C-07 기준 비교 불가다.
                same_reason = g4.get("result") == "undetermined" and "미공시" in str(g4.get("reason", ""))
                note = ("같은 미공시 사유를 G2·G4 에서 두 번 세지 않음" if same_reason else
                        "G4 는 **다른 사유**로 막혔으나 추가 감점하지 않는다 — G2 에서 이미 깎았고 "
                        "G4 는 계산 자체가 불가해 더 깎을 근거가 없다")
                path.append({"gate": "G4", "no_extra_penalty_because": reason_id,
                             "g2_reason": "fcf_not_disclosed(확인된 미공시)",
                             "g4_reason_same_as_g2": same_reason,
                             "note": note, **{k: v for k, v in g4.items() if k not in ("step", "pending")}})
            else:
                path.append({"gate": "G4", **{k: v for k, v in g4.items() if k != "pending"}})
                score = _clamp(score + g4["step"], floor)
            return done(score, "ok")
        mtype_text = (fcf_obs or {}).get("missing_type") or ((fcf_obs["status"] if fcf_obs else "없음") + "/결측유형 미분류")
        path.append({"gate": "G2", "result": "pending", "reason": f"TTM FCF 관측 {mtype_text}"})
        hint = (f"비상장이면 확인된 비공개는 missing_type={MISSING_TYPE_FOR_DISCLOSURE_POLICY} 로 기록"
                if not company["listed"] else "상장사 TTM FCF 관측 필요")
        return done(None, "pending_data", pending_info("data", f"TTM FCF 관측 {mtype_text} — 미수집과 확인된 비공개를 구분한다. {hint}"))
    g2_curve = pol.get("g2_fcf_margin_curve")
    if g2_curve is not None:
        # 2026-12-23 규칙 v3.2: 흑자·적자의 단절과 사람이 정하던 추세 대신 FCF ÷ 매출을 잇는다. 추세는 경로에 참고로만 남긴다.
        ratio, rev_obs, why = _fcf_margin(cid, fcf, fcf_obs, obs)
        use(rev_obs)
        if ratio is None:
            path.append({"gate": "G2", "result": "pending", "fcf_ttm": fcf, "reason": why})
            return done(None, "pending_data", pending_info("data", f"게이트 2 의 FCF ÷ 매출을 만들 수 없다 — {why}"))
        score = piecewise(g2_curve, ratio)
        path.append({"gate": "G2", "result": "margin_positive" if fcf >= 0 else "margin_negative", "fcf_ttm": fcf,
                     "revenue_ttm": rev_obs["value"], "fcf_margin": ratio,
                     "fcf_trend": gi["fcf_trend"], "score": score})
        if fcf >= 0:
            return done(score, "ok")
    elif fcf > 0:
        trend = gi["fcf_trend"]
        # 2026-10-14 규칙 v3.0: 경로 기록의 점수도 정책 값을 읽는다(전에는 0·−1 이 글자로 박혀 ×4 규칙에서 점수와 어긋났다).
        if trend == "stable":
            path.append({"gate": "G2", "result": "positive_stable", "fcf_ttm": fcf, "score": int(pol["g2_fcf_positive_stable"])})
            return done(int(pol["g2_fcf_positive_stable"]), "ok")
        if trend == "deteriorating":
            path.append({"gate": "G2", "result": "positive_deteriorating", "fcf_ttm": fcf, "score": int(pol["g2_fcf_positive_deteriorating"])})
            return done(int(pol["g2_fcf_positive_deteriorating"]), "ok")
        path.append({"gate": "G2", "result": "pending", "fcf_ttm": fcf, "reason": "추세 안정/악화 판정 입력 필요"})
        return done(None, "needs_judgment", pending_info("judgment", "TTM FCF 흑자 — 추세(stable/deteriorating) 검토 입력 필요"))
    elif fcf == 0:
        path.append({"gate": "G2", "result": "zero", "reason": "FCF 0 처리 미결(C-06)"})
        return done(None, "needs_rule_decision", pending_info("rule", "FCF 0 의 처리 규칙 미확정", "C-06"))
    else:
        score = int(pol["g2_fcf_negative"])
        path.append({"gate": "G2", "result": "negative", "fcf_ttm": fcf, "score": score})

    # ------------------------------------------------------------------ G3 얼마나 버티는가
    cash, cash_obs = obs.number(cid, "cash")
    use(cash_obs)
    if cash is None:
        path.append({"gate": "G3", "result": "pending", "reason": "현금 관측 없음"})
        return done(None, "pending_data", pending_info("data", "사용 가능 현금 관측 필요(런웨이)"))
    undrawn, undrawn_obs = obs.number(cid, "undrawn_credit")
    use(undrawn_obs)
    # 2026-09-16 FIX-56 2단계(5차 리뷰 C low): **두 갈래가 같은 산식을 쓴다.** 아래 runway 는 선택과 무관하게
    # `현금 + 확정 미인출 여신` 만 센다 — include_v15 도 등급 기반 조달 여력을 추정치로 넣지 않기 때문이다.
    # 갈리는 것은 경고 문구뿐이고 점수는 어느 쪽을 골라도 같다(rules.decisions C-04 implementation_status).
    capacity_choice = decision_choice(run, rules, "C-04") or str(pol["g3_rating_capacity"])
    if capacity_choice == "include_v15":
        warnings.append("C-04: include_v15 선택 — 등급 기반 조달 여력은 숫자 관측(undrawn_credit)으로만 산입되며 추정치는 넣지 않음")
    else:
        warnings.append("C-04: 완충은 현금+확정 미인출 여신만(등급 기반 조달 여력 제외, 설계 권고)")
    runway = _runway(cash, undrawn or 0.0, -fcf)
    step = _runway_step(runway, rules)
    score = _clamp(score + step, floor)
    boundary = _runway_boundary(runway, rules)
    path.append({"gate": "G3", "runway_years": runway, "buffer": cash + (undrawn or 0.0), "annual_burn": -fcf, "step": step, "score": score,
                 "boundary": boundary})
    if boundary["flag"]:
        warnings.append(f"⚠️ G3 런웨이 {runway:.2f}년이 임계 {boundary['nearest_boundary']:g}년의 ±{boundary['tolerance']:.0%} 안 — 점수는 그대로")

    # ------------------------------------------------------------------ G4 미래 지출이 덮이는가
    g4 = _g4(cid, obs, gi, rules, run, use)
    if g4["step"] is None:
        path.append({"gate": "G4", **{k: v for k, v in g4.items() if k not in ("step", "pending")}})
        return done(None, _pending_status(g4["pending"]), g4["pending"])
    score = _clamp(score + g4["step"], floor)
    path.append({"gate": "G4", **{k: v for k, v in g4.items() if k != "pending"}, "score": score})
    return done(score, "ok")



def _private_undisclosed_operating(company: dict[str, Any], obs: ObsLookup, rules: RuleSet,
                                   run: dict[str, Any]) -> bool:
    """비상장 + TTM 영업손익이 **구조적 미공시** 인가 (C-20).

    **자료가 없다는 것만으로는 부족하다.** `missing_type == not_disclosed_confirmed` 라는 라벨이
    관측에 있어야 한다 — 우리가 안 찾은 것과 회사가 낼 의무가 없는 것을 가르는 장치이고
    MISS-LABEL-23 이 세운 것이다. 규칙에 경로 선언이 없거나 실행이 C-20 을 선택하지 않으면 False.
    """
    if company["listed"]:
        return False
    spec = (rules.f9 or {}).get("g1_private_undisclosed_route")
    if not spec:
        return False
    if decision_choice(run, rules, "C-20") != spec.get("choice_required"):
        return False
    for metric in ("operating_margin_ttm", "operating_income_ttm"):
        o = obs.get(company["company_id"], metric)
        if o is not None and o.get("missing_type") == MISSING_TYPE_FOR_DISCLOSURE_POLICY:
            return True
    return False

def _g4(cid: str, obs: ObsLookup, gi: dict[str, Any], rules: RuleSet, run: dict[str, Any], use) -> dict[str, Any]:
    """약정 커버리지. step: 0 유지 / -1 하향 / None 미결(pending 포함)."""
    contracted, c_obs = obs.number(cid, "contracted_revenue")
    offb, b_obs = obs.number(cid, "offbalance_B")
    use(c_obs)
    use(b_obs)
    out: dict[str, Any] = {}
    comparable = gi.get("coverage_comparable", "unknown")
    if comparable == "no":
        # 기간·범위가 다른 자료(ARR·연환산 약정 등)는 비교하지 않는다. 같은 범위의 계약 자료를 확보해야 하는 자료 대기다 (C-07).
        out.update({"result": "incompatible", "reason": "계약 수입과 B종 약정의 기간·범위가 달라 비교 불가(C-07) — 동일 범위 자료 확보 전 미완료", "step": None,
                    "pending": pending_info("data", "같은 범위·기간의 계약 수입/B종 약정 자료 필요(C-07, ARR 대체 금지)")})
        return out
    if comparable != "yes":
        # 비교 가능성(기간·범위·성격)은 검토 입력이다. 숫자가 있어도 확정하지 않고, 결측 정책(C-16)으로도 보내지 않는다 (R02).
        out.update({"result": "undetermined", "reason": "coverage_comparable 미확인", "contracted_revenue": contracted, "offbalance_B": offb, "step": None,
                    "pending": pending_info("judgment", "G4: 계약 수입과 B종 약정이 같은 범위·기간인지(coverage_comparable) 검토 입력 필요")})
        return out
    if contracted is not None and offb is not None:
        if offb == 0:
            out.update({"result": "no_obligations", "coverage": None, "step": 0, "note": "B종 약정 0"})
            return out
        coverage = contracted / offb
        step = _coverage_step(coverage, rules)
        out.update({"result": "computed", "coverage": coverage, "contracted_revenue": contracted, "offbalance_B": offb, "step": step})
        return out
    # 결측 유형을 구분한다: 수집 실패·파싱 실패·관측 부재는 자료 대기, 확인된 미공시만 C-16 정책 대상이다 (설계 지침 6.4).
    missing = []
    types = []
    for name, value, o in (("contracted_revenue", contracted, c_obs), ("offbalance_B", offb, b_obs)):
        if value is None:
            # status 하나로는 갈리지 않는다. not_disclosed 가 미확인·미공시·계산 대상 아님을 다 담고 있었다.
            mtype = (o or {}).get("missing_type")
            label = mtype or ((o["status"] if o else "관측 없음") + "/결측유형 미분류")
            missing.append(f"{name}({label})")
            types.append(mtype)
    if any(mt != MISSING_TYPE_FOR_DISCLOSURE_POLICY for mt in types):
        # 미분류(None)도 여기로 온다. 확인된 미공시라는 증거가 없으면 C-16 으로 보내지 않는다 (설계 지침 6.4).
        unlabeled = [m for m, mt in zip(missing, types) if mt is None]
        extra = " — 결측 유형이 분류되지 않아 확인된 미공시인지 판별 불가" if unlabeled else ""
        out.update({"result": "undetermined", "missing": missing, "step": None,
                    "pending": pending_info("data", "G4 자료 미수집/파싱 실패: " + ", ".join(missing)
                                            + " — 수집 실패를 미공시 위험으로 둔갑시키지 않음" + extra)})
        return out
    out.update({"result": "undetermined", "missing": missing,
                "reason": f"확인된 미공시({MISSING_TYPE_FOR_DISCLOSURE_POLICY})"})
    choice = decision_choice(run, rules, "C-16")
    if choice == "downgrade":
        out["step"] = _g4_not_disclosed_step(rules)
        out["policy"] = "downgrade (C-16 실행 결정)"
    elif choice == "hold":
        out["step"] = 0
        out["policy"] = "hold (C-16 실행 결정)"
    else:
        out["step"] = None
        out["pending"] = pending_info("rule", "약정 커버리지 판정 불가 시 하향/유지 규칙 미확정", "C-16")
    return out
