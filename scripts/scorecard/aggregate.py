# factor 결과를 과점·함정·조정총점으로 합산하고 완료 기업만으로 동점 공동 순위를 계산
from __future__ import annotations

from typing import Any

from .schema import MOAT_FACTORS, TRAP_FACTORS

COMPLETE_STATUSES = {"ok", "carried_score"}


def _score_sum(values: list[Any]) -> int | float:
    """2026-10-12 규칙 v2.1: 점수가 0.5 단위일 수 있다. 정수면 int 로 둬야 v2.0 이하 결과(와 그 해시)가 그대로다.

    2026-10-14 규칙 v3.0: 항목 점수가 소수면(규칙 scoring.score_decimals) 더할 때 부동소수 찌꺼기(12.600000000000001)가 생긴다. 여섯째 자리에서
    정리한다. 정수·0.5 단위의 합은 이 정리로 바뀌지 않는다."""
    total = round(sum(float(v) for v in values), 6)
    return int(total) if total.is_integer() else total


def summarize_company(company: dict[str, Any], factors: dict[str, dict[str, Any]]) -> dict[str, Any]:
    complete = all(factors[f]["status"] in COMPLETE_STATUSES for f in MOAT_FACTORS + TRAP_FACTORS)
    moat = _score_sum([factors[f]["score"] for f in MOAT_FACTORS]) if all(factors[f]["score"] is not None for f in MOAT_FACTORS) else None
    trap = _score_sum([factors[f]["score"] for f in TRAP_FACTORS]) if all(factors[f]["score"] is not None for f in TRAP_FACTORS) else None
    # 2026-10-15: 과점·함정만 정리하고 조정총점은 그냥 더해 v3.0 시범 실행에 22.220000000000002 가 남았다
    total = _score_sum([moat, trap]) if complete and moat is not None and trap is not None else None
    pending = [
        {"factor": f, "status": factors[f]["status"], **(factors[f]["pending"] or {})}
        for f in MOAT_FACTORS + TRAP_FACTORS
        if factors[f]["status"] not in COMPLETE_STATUSES
    ]
    carried = [f for f in MOAT_FACTORS + TRAP_FACTORS if factors[f]["status"] == "carried_score"]
    return {
        "company_id": company["company_id"],
        "display_name": company["display_name"],
        "type": company["type"],
        "listed": company["listed"],
        "reference": bool(company.get("reference", False)),
        "factors": factors,
        "moat": moat,
        "trap": trap,
        "total": total,
        "complete": complete,
        "pending": pending,
        "carried_factors": carried,
        "rank": None,
    }


def rank_companies(summaries: list[dict[str, Any]], *, meaningless_gap: float | None = None) -> dict[str, Any]:
    """`meaningless_gap`(2026-12-23 규칙 v3.2): 순위표에서 이웃한 총점 차이가 이 폭보다 작으면 같은 묶음 번호를 준다.
    순위와 점수는 바꾸지 않는다. 묶음의 경계는 언제나 이 폭 이상 벌어진 자리라, 이어진 묶음의 양 끝은 폭보다 더 벌어질 수 있다.
    선언하지 않은 규칙은 묶음을 싣지 않는다(확인된 실행의 결과 해시를 지킨다)."""
    scored = [s for s in summaries if s["complete"] and not s["reference"]]
    totals = [s["total"] for s in scored]
    for s in scored:
        s["rank"] = 1 + sum(1 for t in totals if t > s["total"])
    ranking = sorted(scored, key=lambda s: (-s["total"], -(s["moat"] or 0), s["company_id"]))
    if meaningless_gap is not None:
        group = 0
        for prev, s in zip([None, *ranking], ranking):
            if prev is None or prev["total"] - s["total"] >= meaningless_gap:
                group += 1
            s["rank_group"] = group
    incomplete = [s for s in summaries if not s["complete"] and not s["reference"]]
    return {
        "ranking": [
            {"rank": s["rank"], "company_id": s["company_id"], "display_name": s["display_name"], "moat": s["moat"], "trap": s["trap"], "total": s["total"],
             **({"rank_group": s["rank_group"]} if meaningless_gap is not None else {})}
            for s in ranking
        ],
        "population": {
            "scored": len(scored),
            "incomplete": [
                {"company_id": s["company_id"], "display_name": s["display_name"], "reasons": s["pending"], "moat": s["moat"], "trap": s["trap"]}
                for s in incomplete
            ],
            "reference_excluded": [s["company_id"] for s in summaries if s["reference"]],
            "note": "미완료 기업은 0점으로 채우지 않고 공식 순위에서 제외한다. 동점은 공동 순위이며 다음 순위를 건너뛴다.",
        },
    }
