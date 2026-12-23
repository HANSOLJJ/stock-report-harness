# scorecard 단계 실행: init(실행 생성) → collect → research → calculate(+preview) → draft → review-template → confirm·approve·revoke·summary. 순서·해시 결속·실행 잠금을 코드에서 강제한다.
from __future__ import annotations

import copy
import getpass
import json
import os
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from report_contract_lib import frontmatter_value, read_markdown, rel

from . import evidence_lib
from .baseline_import import BASELINE_AS_OF, SRC_HANDOVER, SRC_HANDOVER_SHA256, SRC_HTML, SRC_MD, SRC_RULE, baseline_judgments
from .collect_filings import DEFAULT_FORMS, collect_company_filings
from .collect_news import collect_company_news
from .collect_prices import fetch_quote, price_observations, price_source_entry
from .engine import BASELINE_DIR, RunContext, companies_for_run, compute, input_hashes, load_companies, load_context, load_results, results_path, run_dir, write_results
from .evidence_lib import source_entry, upsert_sources, utc_now_iso
from .paths import run_paths
from .render_md import REVIEW_AREAS, render_draft, render_plan, render_preview, render_research, render_review_template
from .rules import load_rules
from .schema import (APPROVAL_REQUIRED_HASHES, APPROVAL_VIA, FACTOR_IDS, JUDGMENT_CLI_ONLY_INPUTS, JUDGMENT_CLI_ONLY_TYPES, JUDGMENT_DIRECTION_FIELDS,
                     JUDGMENT_INPUT_CHOICES, JUDGMENT_REVISION_FIELDS, MARKET_COMPANY_ID, PROPOSAL_DIRECTION_AFTER, judgment_rule_conflict, v3_shape_conflict, RECONFIRM_KEY, SUMMARY_FACTOR, SchemaError, approval_file_present, approval_id_for, factor_unit, judgment_body, judgment_edit_kind, judgment_evidence_ids, judgment_key, load_json_strict, reconfirm_evidence_ids,
                     sha256_file, sha256_obj, validate_approval, validate_cross_refs, validate_evidence, validate_judgments,
                     validate_observations, validate_proposals, validate_run, validate_sources, validate_triggers, write_json)


def today() -> str:
    return date.today().isoformat()


def load_baseline(baseline_id: str) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    d = BASELINE_DIR / baseline_id
    scores = load_json_strict(d / "scores.json")
    observations = load_json_strict(d / "observations.json")
    triggers = load_json_strict(d / "triggers.json")["items"] if (d / "triggers.json").is_file() else []
    if scores.get("schema") != "scorecard.baseline/1":
        raise SchemaError(f"기준선 {baseline_id} scores.json schema 불일치")
    return scores, observations, triggers


# ------------------------------------------------------------------ init


@dataclass
class _Inputs:
    """`init` 이 만드는 입력 묶음. 기준선에서 새로 만들 때와 이전 실행에서 이어받을 때 이것만 갈린다."""

    observations: dict[str, Any]
    judgments: dict[str, Any]
    sources: dict[str, Any]
    assumptions: list[str]
    baseline_note: str
    continued_from: dict[str, Any] | None = None
    evidence: dict[str, Any] | None = None   # 이어받기만. 판단·트리거가 인용한 근거(2026-10-01 레인 N, V2-2)
    triggers: dict[str, Any] | None = None


def _inputs_from_baseline(slug: str, *, baseline_id: str, selected: list[str], as_of: str, created: str,
                          rules: Any, registry: dict[str, dict[str, Any]], scores: dict[str, Any],
                          base_obs: dict[str, Any]) -> _Inputs:
    """기준선 v1.5 에서 입력을 만든다. 2026-09-21 ADD-03 이전의 `init_run` 본문을 그대로 옮긴 것이다."""
    observations = {
        "schema": "scorecard.observations/1",
        "run_id": slug,
        "as_of": as_of,
        "note": f"기준선 {baseline_id} 관측 승계. 새 관측은 status=verified 와 출처 ID 를 붙여 추가한다",
        "items": [dict(o) for o in base_obs["items"] if o["company_id"] in selected],
    }
    validate_observations(observations, registry, slug)
    judgments = {
        "schema": "scorecard.judgments/1",
        "run_id": slug,
        "note": f"기준선 {baseline_id} 판정표 승계(status=carried). 신규 판단은 status=new 로 교체한다",
        "items": [j for j in baseline_judgments(scores, slug, registry) if j["company_id"] in selected],
    }
    unit_note = _drop_company_level_unit_judgments(judgments, rules)
    sources = {
        "schema": "scorecard.sources/1",
        "run_id": slug,
        # 2026-09-16 FIX-56 2단계(5차 리뷰 A 분담): SRC_RULE 만 None 이라 새 실행을 만들면 채점규칙 384행 고지가 다시 비었다.
        # 지금 값은 FIX-52 가 데이터만 고친 결과다 — 생성 코드에 넣어야 다음 실행에도 남는다.
        "items": [
            {"source_id": SRC_HTML, "title": f"AI기업_채점표_{baseline_id}.html (D·VAL·EARN·FIN·BORR·TRIG)", "publisher": "내부 기준선", "url": None, "accessed_at": created, "sha256": scores["source"]["html_sha256"], "conflict_of_interest": "작성자 Claude=Anthropic (긴장 #4·#11)", "note": "과거 기록"},
            {"source_id": SRC_MD, "title": f"AI기업_채점표_{baseline_id}.md (순위표·원자료)", "publisher": "내부 기준선", "url": None, "accessed_at": created, "sha256": scores["source"]["md_sha256"], "conflict_of_interest": "작성자 Claude=Anthropic (긴장 #4·#11)", "note": "과거 기록"},
            {"source_id": SRC_RULE, "title": "AI기업_채점규칙_v1.5.md (③ 사다리·별표 G·별표 I·⑨ 적용표·⑥ 비상장)", "publisher": "내부 규칙", "url": None, "accessed_at": created, "sha256": rules.payload["source"]["sha256"], "conflict_of_interest": "작성자 Claude=Anthropic — 채점규칙 384행 이해상충 고지(ARC-AGI 하네스 규칙이 결과적으로 Anthropic ②5 를 지켰다, 운영이력 긴장 #4·#11, 제3자 재검토 예정)", "note": "규칙 원문 판정표"},
            # 2026-09-16 FIX-57 2단계: 판단이 HANDOVER 행 번호를 인용하므로 생성 목록에 있어야 한다(없으면 새 실행에서 인용 대상이 사라진다).
            {"source_id": SRC_HANDOVER, "title": "AI기업_채점표_HANDOVER.md (자동화 핸드오버 — 원자료 출처표·기계화 재고·작성자 이해상충)", "publisher": "내부 기준선", "url": None, "accessed_at": created, "sha256": SRC_HANDOVER_SHA256, "conflict_of_interest": "작성자 Claude=Anthropic — HANDOVER 75행 `3-7. 작성자 이해상충. Claude=Anthropic` (긴장 #4·#11)", "note": "저장소에 커밋되지 않고 v1.5 원본 셋과 같은 곳에 보존돼 있다"},
        ],
    }
    assumptions = [
        f"원자료와 정성 판단은 기준선 {baseline_id}({scores['as_of']})에서 승계했으며 이번 실행에서 재검증되지 않았다(legacy_unverified)",
        "미결 규칙 결정(C-xx)은 run.json.decisions 에 명시된 것만 적용한다",
        "가격 기준일·재무 기간·정보 컷오프는 분리 기록한다(C-17)",
    ]
    if unit_note:
        assumptions.append(unit_note)
    note = f"기준선 `{baseline_id}` ({scores['as_of']}, HTML `{scores['source']['html_sha256'][:12]}…`)의 점수·판정표·원자료를 승계"
    return _Inputs(observations, judgments, sources, assumptions, note)


def _drop_company_level_unit_judgments(judgments: dict[str, Any], rules: Any) -> str | None:
    """2026-10-14 규칙 v3.0: 층·사업 단위 항목(①②③)의 회사 단위 판단은 옮기지 않는다. 층·사업 계산이 읽을 수 없고, 남기면
    승계 검사가 research 를 막는데 지울 길이 없다. 근거·트리거는 그대로 옮겨 새 층·사업 판단이 다시 인용한다.
    옮기지 않은 것이 있으면 run.json assumptions 에 넣을 문장을 돌려준다."""
    keep, dropped = [], []
    for j in judgments["items"]:
        unit = factor_unit(rules.payload, j["factor"])
        (dropped if unit != "company" and unit not in j else keep).append(j)
    if not dropped:
        return None
    judgments["items"] = keep
    factors = sorted({j["factor"] for j in dropped})
    return (f"규칙 {rules.version} 은 {', '.join(factors)} 를 층·사업마다 매긴다. 회사 단위로 매긴 판단 {len(dropped)}건은 옮기지 않았고, "
            "이 실행에서 층·사업 판단을 새로 매긴다")


def _drop_v3_shape_conflicts(judgments: dict[str, Any], rules: Any) -> str | None:
    """2026-10-15: 새 규칙의 판정 재료 모양에 맞지 않는 층·사업 판단은 옮기지 않는다. 모양 검사는 상태와 관계없이 막아 carried 로
    넘겨도 실행이 열리지 않는다. 옮기지 않은 것이 있으면 run.json assumptions 에 넣을 문장을 돌려준다."""
    keep, dropped = [], []
    for j in judgments["items"]:
        (dropped if v3_shape_conflict(j, rules.payload) is not None else keep).append(j)
    if not dropped:
        return None
    judgments["items"] = keep
    ids = ", ".join(j["judgment_id"] for j in dropped)
    return f"규칙 {rules.version} 의 판정 재료 모양에 맞지 않는 판단 {len(dropped)}건({ids})은 옮기지 않았고, 이 실행에서 필요하면 새로 매긴다"


def _drop_listed_f6_judgments(judgments: dict[str, Any], registry: dict[str, dict[str, Any]]) -> str | None:
    """2026-12-15 Anthropic 상장: 비상장 때 매긴 ⑥ 수동 점수 판단은 상장한 회사에서 옮기지 않는다. 상장사 ⑥ 은 가격 관측으로
    자동 계산하고 수동 점수를 검증기가 막는다. 옮기지 않은 것이 있으면 run.json assumptions 에 넣을 문장을 돌려준다."""
    keep, dropped = [], []
    for j in judgments["items"]:
        listed = registry.get(j["company_id"], {}).get("listed")
        (dropped if j["factor"] == "F6" and j.get("kind") == "score" and listed else keep).append(j)
    if not dropped:
        return None
    judgments["items"] = keep
    ids = ", ".join(j["judgment_id"] for j in dropped)
    return f"상장한 회사의 비상장 ⑥ 수동 판단 {len(dropped)}건({ids})은 옮기지 않았고, 이 실행에서 ⑥ 은 가격 관측으로 계산한다"


def _load_prior_run(prior_slug: str) -> dict[str, Any]:
    path = run_dir(prior_slug) / "run.json"
    if not path.is_file():
        raise SchemaError(f"이어받을 실행이 없다: {rel(path)}")
    return validate_run(load_json_strict(path), prior_slug)


def _inputs_from_run(prior_slug: str, prior_run: dict[str, Any], *, slug: str, selected: list[str],
                     added: list[str], as_of: str, baseline_id: str, rules: Any,
                     registry: dict[str, dict[str, Any]], updated: list[str] | None = None) -> _Inputs:
    """이전 실행의 관측·판단·출처를 그대로 이어받는다.

    2026-09-21 ADD-03. 기준선에서 다시 만들면 9라운드에 걸쳐 고친 것이 전부 사라진다.
    **판단 항목에는 아무 표시도 찍지 않는다** — `status: carried` 는 `calc_qual._status_for` 가 읽어
    factor 를 `carried_score` 로 내리고 `inputs.carried_note` 가 경고를 붙이는 값이다. 재작성하면
    기존 기업의 점수 상태가 움직인다. 이어받았다는 사실은 `run.continued_from` 에만 적는다.
    """
    d = run_dir(prior_slug)
    prior_obs = load_json_strict(d / "observations.json")
    prior_jud = load_json_strict(d / "judgments.json")
    src_path = d / "sources.json"
    if not src_path.is_file():
        raise SchemaError(f"이어받을 실행에 sources.json 이 없다: {rel(src_path)} — 관측이 인용한 출처가 장부에서 사라진다")

    observations = {
        "schema": "scorecard.observations/1",
        "run_id": slug,
        "as_of": as_of,
        "note": f"이전 실행 {prior_slug} 관측 이어받기. 새 관측은 status=verified 와 출처 ID 를 붙여 추가한다",
        # 2026-10-12 규칙 v2.1 2-C-1: 시장 지표(_market, 토큰 지수)는 회사 선택과 무관하게 이어받아 실행마다 한 점씩 쌓는다.
        "items": [o for o in prior_obs["items"] if o["company_id"] in selected or o["company_id"] == MARKET_COMPANY_ID],
    }
    validate_observations(observations, registry, slug)
    judgments = {
        "schema": "scorecard.judgments/1",
        "run_id": slug,
        "note": f"이전 실행 {prior_slug} 판단 이어받기 — 판단 내용은 한 글자도 바꾸지 않았다. 신규 기업 판단만 추가한다. "
                "수정 이력은 옮기지 않았고 이전 실행의 judgments.json 에 있다",
        # 2026-12-23: 이력은 실행마다 사본이 쌓여 12-q3 판단 파일(8.2MB)의 80%였다. 새 실행에는 그 실행에서 고친 이력만 남긴다.
        "items": [judgment_body(j) for j in prior_jud["items"] if j["company_id"] in selected],
    }
    unit_note = _drop_company_level_unit_judgments(judgments, rules)
    shape_note = _drop_v3_shape_conflicts(judgments, rules)
    listed_note = _drop_listed_f6_judgments(judgments, registry)
    # 출처는 **통째로** 옮긴다. 기준선 4건으로 덮으면 실행 도중 늘어난 출처가 사라져
    # 관측의 `source_id` 가 장부에서 사라진다.
    sources = {**load_json_strict(src_path), "run_id": slug}
    # 2026-10-01 레인 N(V2-2): 트리거와, 판단·트리거가 인용한 근거 항목을 함께 옮긴다. 옮기지 않으면 출처 장부에는 근거의
    # 출처가 있는데 근거 항목만 없어 다음 실행의 모든 단계가 교차 참조에서 멈춘다. 근거는 확정 상태 그대로 옮긴다.
    prior_paths = run_paths(prior_slug)
    triggers = evidence = None
    if prior_paths.triggers.is_file():
        prior_trg = load_json_strict(prior_paths.triggers)
        items = [t for t in prior_trg.get("items", []) if t.get("company_id") in selected]
        triggers = {**prior_trg, "run_id": slug, "items": items} if items else None
    # 2026-10-14: evidence_ids 칸만이 아니라 재확인 기록·판정 재료 안의 근거도 인용이다(v21 의 Alphabet ⑤ 재확인이 Anthropic·Amazon 근거를 가리킨다).
    cited = {e for j in judgments["items"] for e in judgment_evidence_ids(j)}
    cited |= {e for t in (triggers or {}).get("items", []) for e in (t.get("evidence_ids") or [])}
    # 2026-10-08: 올릴·내릴 근거 문장 끝의 [EV-…] 표지가 가리키는 근거도 옮긴다. 세 칸·표지(2026-10-07)가 들어온 뒤 판단은
    # evidence_ids 칸보다 표지로 훨씬 많은 근거를 인용하는데(10월 재채점 570건 대 56건) 칸만 보고 옮겨 다음 실행에서
    # 표지 검사가 깨지고 새 근거 번호가 옛 번호와 겹쳤다. 확정된 근거는 인용 여부와 무관하게 전부 옮긴다 — 다음 실행의
    # 판단이 다시 인용할 지식이고, 빠지면 번호가 겹친다. 후보(candidate)는 인용된 것만 옮긴다.
    from .validate import cited_ids
    cited |= {e for j in judgments["items"] for key in JUDGMENT_DIRECTION_FIELDS for line in (j.get(key) or []) for e in cited_ids(line)}
    if prior_paths.evidence.is_file():
        prior_ev = load_json_strict(prior_paths.evidence)
        # 2026-10-14: 회사를 골라 이어받으면 고른 회사의 트리거·판단이 다른 회사 근거를 인용하는 일이 있다(v21 의 Alphabet 트리거가
        # EV-openai-011 을 인용). 인용된 근거는 회사와 무관하게 옮긴다. 옮기지 않으면 교차 참조에서 init 이 멈춘다.
        # 2026-10-15: 확정 근거도 회사와 무관하게 옮긴다. 층 판단은 같은 층 경쟁사와 견주는데(② 순위, ③ 상대), v3.0 시범 실행이
        # 회사 단위 ①②③ 판단을 버리면서 그 판단이 인용하던 Meta 모델 평가·Oracle 클라우드 점유율 근거까지 잃었다.
        items = [e for e in prior_ev.get("items", []) if e.get("evidence_id") in cited or e.get("status") == "confirmed"]
        evidence = {**prior_ev, "run_id": slug, "items": items} if items else None

    hashes = input_hashes(prior_slug)
    approval = validate_approval(load_json_strict(d / "approval.json"), prior_slug) if approval_file_present(d) else None
    assumptions = [
        f"이전 실행 {prior_slug} 의 관측·판단·출처를 그대로 이어받았다"
        f"(observations {hashes['observations'][:12]}…, judgments {hashes['judgments'][:12]}…)."
        f" 이어받은 항목은 이번 실행에서 재검증되지 않았다",
        (f"이번 실행이 새로 조사한 대상은 {', '.join(registry[c]['display_name'] for c in added)} 뿐이다"
         if added else
         # 2026-10-22 규칙 v3.1: 실적 반영 실행(rules.md 2.9).
         f"실적 반영 실행이다. 갱신 회사는 {', '.join(registry[c]['display_name'] for c in updated)} 이고, 가격은 모든 회사를 새로 받는다. "
         "새로 확정한 근거·발동한 트리거가 닿는 (회사, 항목)과 update_scope.extra 에 선언한 항목도 다시 매긴다"
         if updated else "이번 실행은 기업을 더하지 않았고 이전 실행의 입력을 그대로 쓴다"),
        "가격 기준일·재무 기간·정보 컷오프는 분리 기록한다(C-17)",
    ]
    if unit_note:
        assumptions.append(unit_note)
    if shape_note:
        assumptions.append(shape_note)
    if listed_note:
        assumptions.append(listed_note)
    prior_rule_hash = prior_run.get("rule_hash")
    if prior_rule_hash and prior_rule_hash != rules.hash:
        moved = f"규칙이 이어받은 실행 이후 바뀌었다({prior_rule_hash[:12]}… → {rules.hash[:12]}…)"
        # 2026-10-22: diff 가 층·사업 판단도 견준다(compare.compare_runs). 판단 단위가 바뀐 규칙(회사 단위 ①②③ 을 버림)만
        # 모든 기업을 다시 매기므로 diff 를 안내하지 않는다.
        check = ("판단 단위가 바뀌어 모든 기업을 다시 매기고 전체 리뷰를 한다"
                 if unit_note else "기존 기업 점수 불변은 diff 로 확인한다")
        print(f"[경고] {moved} — {check}")
        assumptions.append(f"{moved} — {check}")
    # 2026-10-12 규칙 v2.1 첫 실행: 새 규칙이 받지 않는 새 판단(형식: v2.0 ④⑧ score → v2.1 survival·axes, 판정 재료: ① AI 수익화
    # '예' 의 재료 여섯)이 status new 로 넘어오면 첫 load_context 에서 막혀 판단을 고칠 제안조차 쓸 수 없다. 그 판단만 carried 로
    # 두어 옛 규칙으로 읽게 하고(검증기의 설계 의도: 이어받은 뒤 하나씩 새 판단으로 바꾼다) 정기 실행에 승계가 남으면
    # validate_scorecard 가 막는다. 새 규칙에서도 통과하는 판단에는 손대지 않는다 — 기업 추가 실행의 점수 상태를 움직이지 않는다.
    stale = []
    for j in judgments["items"]:
        if j["status"] == "new" and judgment_rule_conflict(j, rules.payload) is not None:
            j["status"] = "carried"
            j["carried_from"] = f"{prior_slug}:{j['judgment_id']}"
            stale.append(j["judgment_id"])
    if stale:
        assumptions.append(f"규칙 {rules.version} 이 받지 않는 판단 {len(stale)}건({', '.join(stale)})을 carried 로 이어받았다. "
                           "이 실행에서 새 규칙의 형식과 판정 재료로 다시 매겨야 한다")
    if approval is None:
        assumptions.append(f"이전 실행 {prior_slug} 에는 승인 기록이 없다. 승인되지 않은 상태에서 이어받았다")
    else:
        # `draft` 는 뺀다. 이어받는 것은 입력이지 문서가 아니다.
        current = current_hashes(prior_slug)
        differing = [k for k in ("rules", "observations", "judgments", "run", "results")
                     if approval["hashes"].get(k) != current.get(k)]
        if differing:
            assumptions.append(f"이전 실행 {prior_slug} 의 승인이 무효다(달라진 것: {', '.join(differing)}). 그 상태에서 이어받았다")

    note = (f"이전 실행 `{prior_slug}`(as_of {prior_run['as_of']})의 관측 {len(observations['items'])}건·"
            f"판단 {len(judgments['items'])}건·출처 {len(sources.get('items') or [])}건을 이어받았고, "
            f"점수 비교 기준선은 `{baseline_id}` 를 유지한다")
    if evidence or triggers:
        note += (f". 판단·트리거가 인용한 근거 {len((evidence or {}).get('items', []))}건과 "
                 f"트리거 {len((triggers or {}).get('items', []))}건도 옮겼다")
    continued_from = {
        "run_id": prior_slug,
        "as_of": prior_run["as_of"],
        # 옛 해시를 옮기면 `engine.load_context` 가 규칙 파일과의 등호 검사에서 막는다. 현재 규칙에서 다시 센다.
        "rule_hash": prior_rule_hash or rules.hash,
        "hashes": {k: hashes[k] for k in ("run", "observations", "judgments", "sources")},
        "results_hash": load_results(prior_slug)["results_hash"] if results_path(prior_slug).is_file() else None,
        "approval_id": approval["approval_id"] if approval else None,
        "added_companies": list(added),
    }
    if updated:
        continued_from["updated_companies"] = list(updated)
    return _Inputs(observations, judgments, sources, assumptions, note, continued_from, evidence, triggers)


def _check_carried_refs(prior_slug: str, slug: str, inputs: _Inputs, registry: dict[str, dict[str, Any]]) -> None:
    """이어받은 입력의 교차 참조를 쓰기 전에 돌린다(2026-10-01 레인 N, V2-2). 맞지 않으면 아무것도 쓰지 않고 멈춘다 —
    조용히 성공한 뒤 다음 실행의 research·calculate·judge 가 멈추는 일을 없앤다."""
    try:
        source_items = validate_sources(inputs.sources, slug)
        source_ids = {s["source_id"] for s in source_items}
        ev_items = validate_evidence(inputs.evidence, registry, source_ids, slug) if inputs.evidence else None
        if inputs.triggers:
            validate_triggers(inputs.triggers, registry, {e["evidence_id"] for e in ev_items or []}, source_ids, slug)
        validate_cross_refs(inputs.observations["items"], inputs.judgments["items"], ev_items, source_items)
    except SchemaError as exc:
        raise SchemaError(f"init --from-run {prior_slug}: 이어받은 입력의 교차 참조가 맞지 않아 실행을 만들지 않았다 — {exc}. "
                          f"이전 실행의 evidence/evidence.json·triggers.json·sources.json 을 확인한다") from exc


def refreshed_here(run: dict[str, Any]) -> set[str]:
    """이 실행이 판단 전부를 다시 매기는 회사(2026-10-22 규칙 v3.1). 실적 반영 실행은 갱신 회사, 기업 추가 실행은 더한 회사,
    정기 실행과 기준선 실행은 전부다. run.refreshed_at 의 이번 기준일 칸이 이 회사들이다."""
    cont = run.get("continued_from") or {}
    if cont.get("updated_companies"):
        return set(cont["updated_companies"])
    if cont.get("added_companies"):
        return set(cont["added_companies"])
    return set(run["companies"])


def init_run(
    slug: str,
    *,
    as_of: str | None = None,
    title: str | None = None,
    request: str | None = None,
    purpose: str | None = None,
    companies: list[str] | None = None,
    baseline_id: str | None = None,
    rule_version: str | None = None,
    decisions: list[dict[str, Any]] | None = None,
    price_as_of: str | None = None,
    info_cutoff: str | None = None,
    force: bool = False,
    from_run: str | None = None,
    add_companies: list[str] | None = None,
    carry_decisions: bool = True,
    change_type: str | None = None,
    update_companies: list[str] | None = None,
    update_reason: str | None = None,
) -> dict[str, Path]:
    if not slug.startswith("ai-scorecard-"):
        raise SchemaError("scorecard slug 는 `ai-scorecard-` 로 시작해야 한다 (예: ai-scorecard-2026-09-baseline)")
    d = run_dir(slug)
    if d.exists() and not force:
        raise SchemaError(f"실행 디렉터리가 이미 있음: {rel(d)} (--force 로 덮어쓰기)")
    # 2026-10-01 레인 H(F-1): 덮어쓰면 아래에서 approval.json 이 지워진다. 승인 파괴는 사람만 한다.
    # 2026-10-01 레인 N(V2-1): 다른 단계와 같은 함수로 판정한다. init 은 무효 승인도 지우므로 파일 존재만 본다.
    if force:
        protect_approved_run(slug, "--force 로 재생성", any_approval=True)
    registry = load_companies()

    prior_run: dict[str, Any] | None = None
    if from_run is not None:
        if from_run == slug:
            raise SchemaError("자기 자신을 이어받을 수 없다")
        prior_run = _load_prior_run(from_run)
    elif add_companies:
        raise SchemaError("--add-companies 는 --from-run 과 함께 쓴다 — 기준선에서 새로 만들 때는 --companies 로 대상을 정한다")
    # 2026-10-22 규칙 v3.1(rules.md 2.9): 실적 반영 실행은 이전 실행의 기업을 그대로 두고 일부만 갱신한다.
    updated = list(dict.fromkeys(update_companies or []))
    if updated:
        if prior_run is None:
            raise SchemaError("--update-companies 는 --from-run 과 함께 쓴다 — 실적 반영 실행은 이전 실행을 이어받는다")
        if add_companies or companies:
            raise SchemaError("--update-companies 는 --add-companies·--companies 와 함께 쓰지 않는다 — "
                              "실적 반영 실행은 이전 실행의 기업을 그대로 두고 일부만 갱신한다")
        if not (update_reason or "").strip():
            raise SchemaError("--update-reason 이 필요하다 — 어떤 실적을 반영하는지 적는다")
        change_type = change_type or "earnings-update"

    # 기본값은 이전 실행에서 온다. `--rule` 을 안 주면 v1.5 로 떨어져 규칙이 뒷걸음질하는 것을 막는다.
    baseline_id = baseline_id or (prior_run["baseline_id"] if prior_run else "v1.5")
    rule_version = rule_version or (prior_run["rule_version"] if prior_run else "v1.5")
    as_of = as_of or (prior_run["as_of"] if prior_run else None)
    if not as_of:
        raise SchemaError("--as-of 가 필요하다 (--from-run 이면 이전 실행의 기준일을 그대로 쓴다)")
    title = title or (prior_run["title"] if prior_run else None)
    if not title:
        raise SchemaError("--title 이 필요하다")
    request = request or (f"이전 실행 {from_run} 이어받기" if prior_run else None)
    if not request:
        raise SchemaError("--request 가 필요하다")
    purpose = purpose or (prior_run["purpose"] if prior_run else "기준선 승계 재계산과 규칙·자료·판단의 일관성 확인")
    # 2026-10-22: 실적 반영 실행은 가격을 모든 회사에서 새로 받고(D2) 정보 컷오프도 새 기준일을 따른다. 이전 실행 날짜를 물려받지 않는다.
    inherit = prior_run is not None and not updated
    price_as_of = price_as_of or (prior_run.get("price_as_of") if inherit else None)
    info_cutoff = info_cutoff or (prior_run.get("info_cutoff") if inherit else None)
    # 2026-12-15 Anthropic 상장: 레지스트리를 이 실행의 가격 기준일 시점 값(상장 전이면 상장 전 값)으로 읽는다.
    registry = companies_for_run({"as_of": as_of, "price_as_of": price_as_of or as_of})

    rules = load_rules(rule_version)
    scores = base_obs = None
    if prior_run is None:
        scores, base_obs, _triggers = load_baseline(baseline_id)
        selected = list(companies or [c["company_id"] for c in scores["companies"]])
        added: list[str] = []
    else:
        selected = list(companies or prior_run["companies"])
        added = [c for c in (add_companies or []) if c not in selected]
        selected += added
    unknown = [c for c in selected if c not in registry]
    if unknown:
        raise SchemaError(f"알 수 없는 기업 {unknown}")
    from .validate import update_runs_policy
    update_policy = update_runs_policy(rules.payload)
    if updated:
        if update_policy is None:
            raise SchemaError(f"규칙 {rule_version} 에는 실적 반영 실행 정책(policies.rejudge.update_runs)이 없다 — "
                              "v3.1 이상으로 init 한다")
        outside = [c for c in updated if c not in selected]
        if outside:
            raise SchemaError(f"--update-companies 에 이전 실행 {from_run} 의 기업이 아닌 것이 있다: {outside}")
        if as_of <= prior_run["as_of"]:
            raise SchemaError(f"실적 반영 실행의 기준일은 이전 실행 기준일 {prior_run['as_of']} 보다 뒤여야 한다 (--as-of {as_of})")
    if prior_run is not None:
        carried = prior_run["decisions"] if carry_decisions else []
        overridden = {r["id"] for r in (decisions or [])}
        decisions = [r for r in carried if r["id"] not in overridden] + list(decisions or [])
    created = today()
    inputs = (
        _inputs_from_baseline(slug, baseline_id=baseline_id, selected=selected, as_of=as_of, created=created,
                              rules=rules, registry=registry, scores=scores, base_obs=base_obs)
        if prior_run is None else
        _inputs_from_run(from_run, prior_run, slug=slug, selected=selected, added=added, as_of=as_of,
                         baseline_id=baseline_id, rules=rules, registry=registry, updated=updated)
    )
    run = {
        "schema": "scorecard.run/1",
        "run_id": slug,
        "report_type": "ai_scorecard",
        "title": title,
        "as_of": as_of,
        "price_as_of": price_as_of or as_of,
        "info_cutoff": info_cutoff or as_of,
        "rule_version": rule_version,
        "rule_hash": rules.hash,
        "baseline_id": baseline_id,
        "companies": selected,
        "reference_companies": [],
        "decisions": decisions or [],
        "created_at": created,
        "purpose": purpose,
        "assumptions": inputs.assumptions,
    }
    # 2026-10-12(TODO 9): 변경 사유를 넣으면 history.csv 에 그대로 찍힌다. 안 넣으면 지금처럼 빌더가 baseline-recompute 로 적는다.
    if change_type is not None:
        run["change_type"] = change_type
    if inputs.continued_from is not None:
        run["continued_from"] = inputs.continued_from
        _check_carried_refs(from_run, slug, inputs, registry)
    # 2026-10-22 규칙 v3.1(rules.md 2.9): 회사별 마지막 전체 갱신일. 이 실행이 판단 전부를 다시 매기는 회사는 이번 기준일이고
    # (정기 실행은 전부, 기업 추가 실행은 더한 회사, 실적 반영 실행은 갱신 회사), 나머지는 이전 실행 값을 잇는다.
    # 이전 실행에 기록이 없으면(v3.0 이하) 그 실행의 기준일에 전부 다시 매긴 것으로 본다.
    if update_policy is not None:
        here = refreshed_here(run)
        prior_ref = (prior_run or {}).get("refreshed_at") or {}
        run["refreshed_at"] = {c: as_of if c in here else prior_ref.get(c, prior_run["as_of"]) for c in selected}
    if updated:
        run["update_scope"] = {"reason": update_reason.strip(), "extra": []}
    d.mkdir(parents=True, exist_ok=True)
    write_json(d / "run.json", run)
    write_json(d / "observations.json", inputs.observations)
    write_json(d / "judgments.json", inputs.judgments)
    write_json(d / "sources.json", inputs.sources)
    carried_files: dict[str, Path] = {}
    if inputs.evidence is not None:
        carried_files["evidence"] = run_paths(slug).evidence
        write_json(carried_files["evidence"], inputs.evidence)
    if inputs.triggers is not None:
        carried_files["triggers"] = run_paths(slug).triggers
        write_json(carried_files["triggers"], inputs.triggers)
    for stale in ("results.json", "preview.md", "approval.json"):
        if (d / stale).exists():
            (d / stale).unlink()
    plan_text = render_plan(run, rules, registry, request=request, baseline_note=inputs.baseline_note)
    plan_path = run_paths(slug).plan
    plan_path.write_text(plan_text, encoding="utf-8", newline="\n")
    return {"plan": plan_path, "run": d / "run.json", "observations": d / "observations.json", "judgments": d / "judgments.json",
            "sources": d / "sources.json", **carried_files}


# ------------------------------------------------------------------ set-as-of
# 2026-10-15: 기준일 뒤 사건(Anthropic 3분기 투자자 설명회 보도)을 근거로 넣으려면 init --force 로 실행을 다시 만들어야 했고,
# 그러면 진행 중인 판단이 사라졌다. 앞당기면 이미 확정한 근거가 기준일 뒤로 밀려나므로 뒤로만 옮긴다.
_PLAN_BASELINE_RE = re.compile(r"^## 기준선\n\n- (?P<note>.+)$", re.MULTILINE)


def move_as_of(slug: str, as_of: str, *, reason: str) -> dict[str, Any]:
    """분석 기준일을 뒤로 옮긴다. 정보 컷오프가 기준일과 같았으면 함께 옮기고 가격 기준일은 그대로 둔다. plan.md 는 다시 그린다."""
    d = run_dir(slug)
    run = validate_run(load_json_strict(d / "run.json"), slug)
    try:
        date.fromisoformat(as_of)
    except ValueError as exc:
        raise SchemaError(f"--as-of 는 YYYY-MM-DD ({as_of!r})") from exc
    old = run["as_of"]
    if as_of <= old:
        raise SchemaError(f"기준일은 뒤로만 옮긴다(지금 {old}, 요청 {as_of})")
    if not reason.strip():
        raise SchemaError("--reason 이 비었다")
    rules = load_rules(run["rule_version"])
    if run.get("rule_hash") and run["rule_hash"] != rules.hash:
        raise SchemaError("규칙 파일이 실행을 만든 뒤 바뀌었다 — 새 slug 로 init 한다")
    plan_path = run_paths(slug).plan
    plan_fm, plan_body, _, _ = read_markdown(plan_path)
    baseline = _PLAN_BASELINE_RE.search(plan_body)
    if baseline is None:
        raise SchemaError(f"{rel(plan_path)} 에서 기준선 줄을 찾지 못했다")
    protect_approved_run(slug, "기준일 변경")
    moved = {"as_of": [old, as_of]}
    run["as_of"] = as_of
    if run.get("info_cutoff") in (None, old):
        moved["info_cutoff"] = [run.get("info_cutoff"), as_of]
        run["info_cutoff"] = as_of
    # 2026-10-22 규칙 v3.1: 이 실행에서 판단 전부를 다시 매기는 회사의 마지막 전체 갱신일도 새 기준일로 옮긴다.
    if "refreshed_at" in run:
        for cid in sorted(refreshed_here(run)):
            moved[f"refreshed_at.{cid}"] = [run["refreshed_at"][cid], as_of]
            run["refreshed_at"][cid] = as_of
    run["assumptions"].append(f"분석 기준일은 {as_of} 이다({reason.strip()})")
    write_json(d / "run.json", run)
    plan_text = render_plan(run, rules, companies_for_run(run), request=frontmatter_value(plan_fm, "request"),
                            baseline_note=baseline.group("note"))
    plan_path.write_text(plan_text, encoding="utf-8", newline="\n")
    return {"run": d / "run.json", "plan": plan_path, "moved": moved}


# ------------------------------------------------------------------ scope
# 2026-10-22 규칙 v3.1(rules.md 2.9, 결정 D5·D7): 리뷰가 같은 층 경쟁사에도 새 잣대를 대야 한다고 보면 그 (회사, 항목)을
# 이유와 함께 run.update_scope.extra 에 선언한다. 선언한 항목은 검증기가 재판단을 요구하고 diff 가 수정을 허용한다.

def declare_scope_extra(slug: str, items: list[tuple[str, str]], *, reason: str) -> dict[str, Any]:
    """실적 반영 실행의 갱신 범위에 (회사, 항목)을 더한다. 이미 범위인 항목도 이유를 남기려고 선언할 수 있다."""
    if not items:
        raise SchemaError("--add company:F5 형식으로 범위에 넣을 항목을 준다")
    if not reason.strip():
        raise SchemaError("--reason 이 비었다 — 어느 갱신 판단의 잣대가 이 항목에도 닿는지 적는다")
    d = run_dir(slug)
    run = validate_run(load_json_strict(d / "run.json"), slug)
    from .validate import is_update_run
    if not is_update_run(run):
        raise SchemaError(f"{slug} 는 실적 반영 실행이 아니다 — 범위 선언은 init --update-companies 로 만든 실행에만 쓴다")
    protect_approved_run(slug, "갱신 범위 선언(scope --add)")
    rules = load_rules(run["rule_version"])
    qual = set((rules.payload["policies"].get("rejudge") or {}).get("qualitative_factors") or [])
    declared = {(x["company_id"], x["factor"]) for x in run["update_scope"]["extra"]}
    added = []
    for cid, factor in items:
        if cid not in run["companies"]:
            raise SchemaError(f"실행 대상이 아닌 기업 {cid!r}")
        if factor not in qual:
            raise SchemaError(f"{factor} 는 다시 매기는 정성 항목({', '.join(sorted(qual))})이 아니다")
        if (cid, factor) in declared:
            raise SchemaError(f"({cid}, {factor}) 는 이미 선언했다")
        run["update_scope"]["extra"].append({"company_id": cid, "factor": factor, "reason": reason.strip(), "declared_at": today()})
        declared.add((cid, factor))
        added.append((cid, factor))
    validate_run(run, slug)
    write_json(d / "run.json", run)
    return {"run": d / "run.json", "added": added}


# ------------------------------------------------------------------ collect
# 2026-09-30 레인 E. research 앞에서만 돈다. build 는 재수집하지 않는다(D-02).
# 뉴스·공시는 수집 캐시(DATA_ROOT)를 갱신하고 후보 파일만 쓴다 — sources.json 은 선별된 근거가
# research 에서 등록될 때 바뀐다. 가격만 계산 입력이라 여기서 관측과 출처를 바로 등록한다.

# 2026-10-12 규칙 v2.1 2-E: facts 는 SEC companyfacts 에서 현금흐름·법인세 최근 1년 관측을 만든다(prices 처럼 관측·출처를 바로 쓴다).
COLLECT_KINDS = ("news", "filings", "prices", "facts", "market")
CANDIDATE_WINDOW_DAYS = 180


def _cache_items(company_id: str, kind: str) -> list[dict[str, Any]]:
    base = evidence_lib.DATA_ROOT / company_id
    path = base / "news" / "google" / "normalized.json" if kind == "news" else base / "filings" / "index.json"
    return json.loads(path.read_text(encoding="utf-8")).get("items", []) if path.is_file() else []


def candidate_items(company_ids: list[str], *, since: str, until: str) -> list[dict[str, Any]]:
    """수집 캐시에서 창(since ≤ 발행일 ≤ until, C-17) 안의 후보를 고른다. 발행일이 없는 기사는 창을 판정할 수 없어 뺀다.

    시각 필드(first_seen·updated)는 넣지 않는다. 같은 캐시면 같은 목록이다.
    """
    items: list[dict[str, Any]] = []
    for cid in sorted(set(company_ids)):
        for a in _cache_items(cid, "news"):
            day = (a.get("published_at_utc") or "")[:10]
            if day and since <= day <= until:
                items.append({"candidate_id": a["article_id"], "company_id": cid, "kind": "news", "title": a["title"],
                              "url": a["url"], "published_at_utc": a["published_at_utc"], "source": dict(a["source"]),
                              "raw_ref": a["raw_ref"], "content_hash": a["content_hash"], "source_id": a["source_id"]})
        for f in _cache_items(cid, "filings"):
            day = f.get("filed_at") or ""
            if day and since <= day <= until:
                stable = {k: f.get(k) for k in ("accession", "form", "filed_at", "report_period", "primary_document", "items")}
                items_text = f" · Items {', '.join(f['items'])}" if f.get("items") else ""
                # 공시는 제출일만 있다. 시각을 지어내지 않으므로 published_at_utc 는 null 이고 날짜는 filed_at 에 둔다.
                # 2026-10-22 규칙 v3.1: 실적 감지(update_scope)가 8-K 항목 번호와 보고 기간을 실행 폴더 안에서 읽는다.
                items.append({"candidate_id": f["filing_id"], "company_id": cid, "kind": "filing",
                              "title": f"{f['form']} {day}{items_text}", "url": f["primary_doc_url"],
                              "published_at_utc": None, "filed_at": day, "form": f["form"],
                              "items": list(f.get("items") or []), "report_period": f.get("report_period"),
                              "raw_ref": f["raw_ref"], "content_hash": sha256_obj(stable), "source_id": f["source_id"]})
    return sorted(items, key=lambda x: (x["company_id"], x["kind"], x["candidate_id"]))


def filings_fetched_at(company_ids: list[str]) -> dict[str, str]:
    """회사별 공시 목록을 마지막으로 받은 시각(수집 캐시 state.json). 실적 감지가 그 목록이 가격 기준일 뒤의 것인지 본다(2026-10-22)."""
    out: dict[str, str] = {}
    for cid in sorted(set(company_ids)):
        path = evidence_lib.DATA_ROOT / cid / "filings" / "state.json"
        if not path.is_file():
            continue
        runs = [r.get("at") for r in json.loads(path.read_text(encoding="utf-8")).get("runs", []) if r.get("kind") == "filings"]
        if any(runs):
            out[cid] = max(r for r in runs if r)
    return out


def write_candidates(slug: str, *, since: str, until: str, company_ids: list[str]) -> Path:
    payload = {"schema": "scorecard.candidates/1", "run_id": slug, "window": {"since": since, "until": until},
               "filings_fetched_at": filings_fetched_at(company_ids),
               "items": candidate_items(company_ids, since=since, until=until)}
    path = run_paths(slug).candidates
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return path


def _collect_prices(slug: str, run: dict[str, Any], registry: dict[str, dict[str, Any]], selected: list[str], *,
                    from_file: str | None, dry_run: bool, now: str | None) -> list[dict[str, Any]]:
    """가격·시총 관측을 observations.json 에 더하고 SRC-YF-<price_as_of> 를 sources.json 에 등록한다. 덮어쓰지 않는다.

    2026-10-01 레인 J(F-M-2): 회사 하나의 실패가 전체를 막지 않는다. 조회·관측 생성·중복·스키마 검증을 회사 단위로 하고,
    실패한 회사는 `failed` 로 남기고 나머지만 기록한다.
    """
    price_as_of = run.get("price_as_of") or run["as_of"]
    source_id = f"SRC-YF-{price_as_of}"
    quotes = json.loads(Path(from_file).read_text(encoding="utf-8")) if from_file else None
    rows: list[dict[str, Any]] = []
    new_obs: list[dict[str, Any]] = []
    tickers: list[str] = []
    d = run_dir(slug)
    observations = None if dry_run else load_json_strict(d / "observations.json")
    for cid in selected:
        company = registry[cid]
        ticker = company.get("ticker")
        if not company.get("listed") or not ticker:
            rows.append({"company_id": cid, "status": "skipped_unlisted"})
            continue
        if dry_run:
            rows.append({"company_id": cid, "status": "dry_run", "ticker": ticker, "price_as_of": price_as_of})
            continue
        # 2026-10-01 V2-7: 같은 출처로 이미 기록된 회사는 다시 조회하지 않고 실패와 구분되는 상태로 낸다.
        if any(o["company_id"] == cid and o.get("source_id") == source_id for o in observations["items"]):
            rows.append({"company_id": cid, "status": "skipped_existing", "source_id": source_id})
            continue
        try:
            if quotes is not None and ticker not in quotes:
                raise ValueError(f"{from_file} 에 {ticker} 시세가 없다")
            quote = quotes[ticker] if quotes is not None else fetch_quote(ticker, price_as_of)
            obs = price_observations(company, quote, source_id=source_id)
            taken = {(o["company_id"], o["metric"], o["as_of"]) for o in observations["items"]}
            taken_ids = {o["observation_id"] for o in observations["items"]}
            clash = [o["observation_id"] for o in obs
                     if (o["company_id"], o["metric"], o["as_of"]) in taken or o["observation_id"] in taken_ids]
            if clash:
                raise SchemaError(f"같은 (기업, 지표, 기준일) 관측이 이미 있다 — 덮어쓰지 않는다: {clash}")
            # 이 회사의 관측까지 더한 상태로 검증한다. 실패하면 이 회사만 빠진다.
            validate_observations({**observations, "items": [*observations["items"], *obs]}, registry, slug)
        except Exception as exc:  # noqa: BLE001 — 기업 하나의 실패로 나머지를 멈추지 않는다
            rows.append({"company_id": cid, "status": "failed", "error": str(exc)})
            continue
        observations["items"].extend(obs)
        new_obs += obs
        tickers.append(ticker)
        row = {"company_id": cid, "status": "collected", "close_date": obs[0]["as_of"],
               "market_cap": obs[1]["status"], "method": obs[1]["basis"]["method"]}
        if quote.get("skipped_nonfinite_close"):
            row["skipped_nonfinite_close"] = list(quote["skipped_nonfinite_close"])
        rows.append(row)
    if dry_run or not new_obs:
        return rows

    validate_observations(observations, registry, slug)
    src_path = d / "sources.json"
    sources = load_json_strict(src_path) if src_path.is_file() else {"schema": "scorecard.sources/1", "run_id": slug, "items": []}
    _merge_price_source(sources, price_source_entry(price_as_of, tickers=tickers, accessed_at=now or utc_now_iso()))
    validate_sources(sources, slug)
    write_json(d / "observations.json", observations)
    write_json(src_path, sources)
    return rows


def _collect_market(slug: str, run: dict[str, Any], registry: dict[str, dict[str, Any]], *,
                    from_file: str | None, dry_run: bool, now: str | None) -> list[dict[str, Any]]:
    """2026-11-15: 국면 탭 시장 지표의 기준일 값을 `_market` 관측으로 찍는다(점수 밖). 같은 관측 ID 가 있으면 덮어쓰지 않는다.
    `from_file` 은 {주소: 응답 본문} JSON 이고 테스트가 원천을 대신할 때만 쓴다."""
    from .evidence_lib import fetch_bytes, user_agent_for
    from .market_now import snapshot

    price_as_of = run.get("price_as_of") or run["as_of"]
    if dry_run:
        return [{"status": "dry_run", "price_as_of": price_as_of}]
    stamp = now or utc_now_iso()
    if from_file:
        bodies = json.loads(Path(from_file).read_text(encoding="utf-8"))
        get = lambda url: bodies[url].encode("utf-8")  # noqa: E731
    else:
        ua = user_agent_for("web")
        get = lambda url: fetch_bytes(url, user_agent=ua)  # noqa: E731
    snap = snapshot(price_as_of, today=stamp[:10], now=stamp, get=get)
    d = run_dir(slug)
    observations = load_json_strict(d / "observations.json")
    taken = {o["observation_id"] for o in observations["items"]}
    fresh = [o for o in snap["observations"] if o["observation_id"] not in taken]
    rows = list(snap["rows"]) + [{"observation_id": o["observation_id"], "status": "skipped_existing"}
                                 for o in snap["observations"] if o["observation_id"] in taken]
    if not fresh:
        return rows
    observations["items"].extend(fresh)
    validate_observations(observations, registry, slug)
    src_path = d / "sources.json"
    sources = load_json_strict(src_path) if src_path.is_file() else {"schema": "scorecard.sources/1", "run_id": slug, "items": []}
    have = {s["source_id"] for s in sources["items"]}
    used = {o["source_id"] for o in fresh}
    sources["items"].extend(s for s in snap["sources"] if s["source_id"] in used and s["source_id"] not in have)
    validate_sources(sources, slug)
    write_json(d / "observations.json", observations)
    write_json(src_path, sources)
    return rows


def _merge_price_source(sources: dict[str, Any], entry: dict[str, Any]) -> None:
    """SRC-YF 출처를 등록한다. 같은 id 가 이미 있으면 새 티커 주소를 publisher_url 에 덧붙이고 재조회 시각을 note 에 남긴다.

    2026-10-01 V2-7: 부분 실패 뒤 다시 수집한 회사의 관측이 자기 시세 주소가 없는 출처를 가리키던 것을 막는다.
    처음 조회 시각(accessed_at)과 첫 주소(url)는 바꾸지 않는다.
    """
    items = sources.setdefault("items", [])
    for item in items:
        if item["source_id"] != entry["source_id"]:
            continue
        urls = list(item.get("publisher_url") or [item["url"]])
        added = [u for u in (entry.get("publisher_url") or [entry["url"]]) if u not in urls]
        if added:
            item["publisher_url"] = urls + added
            more = f"재조회 {entry['accessed_at']}: " + ", ".join(u.rsplit("/", 1)[-1] for u in added)
            item["note"] = f"{item['note']} · {more}" if item.get("note") else more
        return
    items.append(entry)


def _collect_facts(slug: str, run: dict[str, Any], registry: dict[str, dict[str, Any]], selected: list[str], *,
                   from_file: str | None, dry_run: bool, now: str | None) -> list[dict[str, Any]]:
    """SEC companyfacts 에서 ocf_ttm·capex_ttm·income_tax_ttm 을 복원해 observations.json 에 더한다(2026-10-12 규칙 v2.1 2-E).

    가격 수집과 같이 회사 단위로 실패하고 덮어쓰지 않는다. 같은 (기업, 지표, 기준일, 기간) 관측이 같은 값으로 이미 있으면 건너뛰고,
    값이 다르면 그 회사를 `failed` 로 남긴다(어느 쪽이 맞는지는 사람이 가린다). `from_file` 은 `CIK##########*.json` 파일이 있는 폴더다.
    """
    from .collect_facts import (COMPANYFACTS_URL, MARGIN_QUARTERLY_METRICS, QUARTERLY_METRICS, fact_observations,
                                facts_source_entry, quarterly_observations)
    from .collect_filings import sec_get

    filed_until = run.get("info_cutoff") or run["as_of"]
    # 2026-10-12 규칙 v2.1 2-C-1: 국면 지표 바스켓 회사는 분기 설비투자·금융리스 시계열도 낸다. 규칙에 선언이 없으면 내지 않는다.
    regime = (load_rules(run["rule_version"]).payload.get("policies") or {}).get("regime_indicators") or {}
    capex_spec = regime.get("capex") or {}
    basket = set(capex_spec.get("basket") or [])
    # 2-C-2: 공급자(NVIDIA)는 마진 두 수열의 총마진용 분기 매출총이익·매출을 낸다.
    suppliers = set((regime.get("supplier_support") or {}).get("companies") or [])
    d = run_dir(slug)
    observations = None if dry_run else load_json_strict(d / "observations.json")
    src_path = d / "sources.json"
    sources = None
    rows: list[dict[str, Any]] = []
    for cid in selected:
        company = registry[cid]
        if not company.get("listed") or not company.get("cik"):
            rows.append({"company_id": cid, "status": "skipped_no_cik"})
            continue
        if (company.get("reporting_currency") or "USD") != "USD":
            rows.append({"company_id": cid, "status": "skipped_currency", "currency": company.get("reporting_currency")})
            continue
        url = COMPANYFACTS_URL.format(cik=int(company["cik"]))
        if dry_run:
            rows.append({"company_id": cid, "status": "dry_run", "urls": [url], "filed_until": filed_until})
            continue
        try:
            if from_file:
                hits = sorted(Path(from_file).glob(f"CIK{int(company['cik']):010d}*.json"))
                if not hits:
                    raise ValueError(f"{from_file} 에 CIK{int(company['cik']):010d}*.json 이 없다")
                fetched = {"path": str(hits[0]), "sha256": sha256_file(hits[0]), "fetched_at": now or utc_now_iso()}
            else:
                fetched = sec_get(url, now=now)
                # 주소가 늘 같아 캐시가 옛 이력을 돌려준다. 정보 기준일 전에 받은 캐시는 기준일까지의 공시를 다 담지 못한다.
                if fetched["cached"] and fetched["fetched_at"][:10] < filed_until:
                    fetched = sec_get(url, now=now, refresh=True)
            doc = json.loads(Path(fetched["path"]).read_text(encoding="utf-8"))
            entry = facts_source_entry(company, fetched, filed_until=filed_until, from_file=bool(from_file))
            obs, results = fact_observations(company, doc, source_id=entry["source_id"],
                                             observed_at=fetched["fetched_at"][:10], filed_until=filed_until)
            for group, metrics in ((basket, QUARTERLY_METRICS), (suppliers, MARGIN_QUARTERLY_METRICS)):
                if cid not in group:
                    continue
                q_obs, q_results = quarterly_observations(company, doc, source_id=entry["source_id"],
                                                          observed_at=fetched["fetched_at"][:10], filed_until=filed_until,
                                                          keep=capex_spec["quarters_kept"], metrics=metrics)
                obs, results = obs + q_obs, results + q_results
            keyed = {(o["company_id"], o["metric"], o["as_of"], (o.get("period") or {}).get("start"),
                      (o.get("period") or {}).get("end")): o for o in observations["items"]}
            taken_ids = {o["observation_id"] for o in observations["items"]}
            fresh, existing = [], []
            for o in obs:
                prev = keyed.get((o["company_id"], o["metric"], o["as_of"], o["period"]["start"], o["period"]["end"]))
                if prev is not None and prev["value"] == o["value"]:
                    existing.append(o["metric"])
                    continue
                if prev is not None:
                    raise SchemaError(f"{o['metric']} {o['as_of']} 관측이 다른 값({prev['observation_id']} {prev['value']} ≠ {o['value']})으로 "
                                      "이미 있다 — 덮어쓰지 않는다")
                if o["observation_id"] in taken_ids:
                    raise SchemaError(f"observation_id {o['observation_id']} 가 이미 있다 — 덮어쓰지 않는다")
                fresh.append(o)
            validate_observations({**observations, "items": [*observations["items"], *fresh]}, registry, slug)
        except Exception as exc:  # noqa: BLE001 — 기업 하나의 실패로 나머지를 멈추지 않는다
            rows.append({"company_id": cid, "status": "failed", "error": str(exc)})
            continue
        # 만든 관측이 하나도 없으면(직전 연간 값이 없는 신규 상장 등) 이미 있어 건너뛴 것과 구분한다
        status = "collected" if fresh else ("skipped_existing" if existing else "nothing_collected")
        row: dict[str, Any] = {"company_id": cid, "status": status,
                               "added": list(dict.fromkeys(o["metric"] for o in fresh)), "existing": list(dict.fromkeys(existing)),
                               "missing": [f"{r['metric']}({r['reason']})" for r in results if r["status"] != "collected"]}
        rows.append(row)
        if not fresh:
            continue
        observations["items"].extend(fresh)
        if sources is None:
            sources = load_json_strict(src_path) if src_path.is_file() else {"schema": "scorecard.sources/1", "run_id": slug, "items": []}
        upsert_sources(sources, [entry])
    if dry_run or sources is None:
        return rows
    validate_observations(observations, registry, slug)
    validate_sources(sources, slug)
    write_json(d / "observations.json", observations)
    write_json(src_path, sources)
    return rows


def collect(
    slug: str,
    *,
    companies: list[str] | None = None,
    kinds: tuple[str, ...] | list[str] = COLLECT_KINDS,
    since: str | None = None,
    forms: list[str] | None = None,
    locale: str = "en-US",
    from_file: str | None = None,
    dry_run: bool = False,
    now: str | None = None,
) -> dict[str, Any]:
    """근거 후보를 모은다. `now` 는 테스트가 수집 시각을 고정할 때만 준다."""
    run = validate_run(load_json_strict(run_dir(slug) / "run.json"), slug)
    registry = companies_for_run(run)
    selected = list(companies or run["companies"])
    outside = [c for c in selected if c not in run["companies"]]
    if outside:
        raise SchemaError(f"run.companies 에 없는 기업 {outside}")
    kinds = tuple(kinds)
    unknown = [k for k in kinds if k not in COLLECT_KINDS]
    if unknown or not kinds:
        raise SchemaError(f"--kind 는 {list(COLLECT_KINDS)} 중에서 고른다 ({list(kinds)})")
    if from_file is not None and len(kinds) != 1:
        raise SchemaError("--from-file 은 --kind 하나와 함께 쓴다(파일 형식이 종류마다 다르다)")
    until = run.get("info_cutoff") or run["as_of"]
    try:
        since = since or (date.fromisoformat(run["as_of"]) - timedelta(days=CANDIDATE_WINDOW_DAYS)).isoformat()
        date.fromisoformat(since)
    except ValueError as exc:
        raise SchemaError(f"--since 는 YYYY-MM-DD ({since!r})") from exc
    if since > until:
        raise SchemaError(f"후보 창이 비어 있다: since {since} > info_cutoff {until}")
    if "prices" in kinds and not dry_run:   # 가격·재무 사실만 관측·출처(승인 해시 대상)를 바로 쓴다
        protect_approved_run(slug, "가격 수집(collect --kind prices)")
    if "facts" in kinds and not dry_run:
        protect_approved_run(slug, "재무 사실 수집(collect --kind facts)")
    if "market" in kinds and not dry_run:
        protect_approved_run(slug, "시장 지표 수집(collect --kind market)")

    summary: dict[str, Any] = {"run_id": slug, "window": {"since": since, "until": until}, "dry_run": dry_run,
                               "news": [], "filings": [], "prices": [], "facts": [], "market": []}
    for cid in selected if "news" in kinds else []:
        try:
            res = collect_company_news(registry[cid], from_file=from_file, dry_run=dry_run, now=now, locale=locale)
            status = "dry_run" if dry_run else ("skipped_rate_limit" if res["skipped_rate_limit"] and not res["fetched"] else "collected")
            summary["news"].append({"company_id": cid, "status": status, "urls": res["urls"]})
        except Exception as exc:  # noqa: BLE001
            summary["news"].append({"company_id": cid, "status": "failed", "error": str(exc)})
    # 2026-10-01 레인 J(F-M-1): 공시를 모을 때만 SEC_UA 를 읽는다. 영문이 아니면 요청 전에 회사별 failed 로 남긴다.
    sec_ua, sec_ua_error = "", None
    if "filings" in kinds:
        try:
            sec_ua = evidence_lib.sec_user_agent()
        except RuntimeError as exc:
            sec_ua_error = str(exc)
    for cid in selected if "filings" in kinds else []:
        company = registry[cid]
        if not company.get("cik"):
            summary["filings"].append({"company_id": cid, "status": "skipped_no_cik"})
            continue
        if from_file is None and not dry_run and sec_ua_error:
            summary["filings"].append({"company_id": cid, "status": "failed", "error": sec_ua_error})
            continue
        if from_file is None and not dry_run and not sec_ua:
            # 전체를 실패시키지 않는다. 나머지 종류와 기업은 계속 돈다.
            summary["filings"].append({"company_id": cid, "status": "skipped_no_user_agent"})
            continue
        try:
            res = collect_company_filings(company, from_file=from_file, dry_run=dry_run, since=since,
                                          forms=set(forms) if forms else DEFAULT_FORMS, now=now)
            summary["filings"].append({"company_id": cid, "status": "dry_run" if dry_run else "collected", "urls": res["urls"]})
        except Exception as exc:  # noqa: BLE001
            summary["filings"].append({"company_id": cid, "status": "failed", "error": str(exc)})
    if not dry_run:
        summary["candidates"] = write_candidates(slug, since=since, until=until, company_ids=run["companies"])
    if "prices" in kinds:
        summary["prices"] = _collect_prices(slug, run, registry, selected, from_file=from_file, dry_run=dry_run, now=now)
    if "facts" in kinds:
        summary["facts"] = _collect_facts(slug, run, registry, selected, from_file=from_file, dry_run=dry_run, now=now)
    if "market" in kinds:
        summary["market"] = _collect_market(slug, run, registry, from_file=from_file, dry_run=dry_run, now=now)
    return summary


# ------------------------------------------------------------------ research

def _candidate_source_entry(candidate: dict[str, Any]) -> dict[str, Any]:
    """선별된 후보 하나의 sources.json 항목. 원문 해시는 캐시에 남은 raw 파일에서 센다(없으면 null)."""
    raw_ref = candidate["raw_ref"]
    raw = evidence_lib.DATA_ROOT / raw_ref.split("/", 1)[1] if raw_ref.startswith("data/") else evidence_lib.DATA_ROOT / raw_ref
    kind = "news" if candidate["kind"] == "news" else "filings"
    key = "article_id" if kind == "news" else "filing_id"
    cached = next((x for x in _cache_items(candidate["company_id"], kind) if x.get(key) == candidate["candidate_id"]), {})
    item: dict[str, Any] = {"source_id": candidate["source_id"], "title": candidate["title"], "url": candidate["url"],
                            "company_id": candidate["company_id"], "raw_ref": raw_ref}
    if kind == "news":
        item.update(publisher=candidate["source"].get("name") or "Google News",
                    publisher_url=candidate["source"].get("url") or None,
                    published_at_utc=candidate["published_at_utc"],
                    note="Google News RSS 후보에서 선별. url 은 Google 리다이렉트 링크다")
    else:
        item.update(publisher="SEC EDGAR", note=f"{candidate['form']} 제출일 {candidate['filed_at']}")
    return source_entry(item, kind="news" if kind == "news" else "filing",
                        raw_sha256=sha256_file(raw) if raw.is_file() else None,
                        accessed_at=cached.get("first_seen_utc") or utc_now_iso())


# 2026-10-01 사실·출처 리뷰(Q05 fail): 새 출처의 conflict_of_interest 가 모두 비어 있었다. 등록할 때 채운다.
# 선별·판정자가 Claude(Anthropic 모델)라 Anthropic 과 이해관계가 있는 기업의 근거에는 그 사실을 적는다. 관계는 규칙 문서
# ⑤ 판정표(별표 G)가 적은 것만 쓴다 — Alphabet·Amazon·Microsoft 는 Anthropic 지분 투자, OpenAI 는 직접 경쟁사다(긴장 #4·#11).
# 2026-10-01 사실·출처 재리뷰: NVIDIA(2025-11 Anthropic 투자 발표)와 SpaceX·xAI(Anthropic ⑧ 판단이 적은 경쟁사이자 컴퓨트
# 공급자)가 빠져 있었다. 어느 기업 피드로 들어왔든 기사 제목이 Anthropic·Claude 를 다루면 그것도 표기한다.
ANTHROPIC_RELATION = {"anthropic": "당사자", "openai": "직접 경쟁사", "alphabet": "Anthropic 투자자",
                      "amazon": "Anthropic 투자자", "microsoft": "Anthropic 투자자",
                      "nvidia": "Anthropic 투자자(2025-11 발표)", "spacex-xai": "Anthropic 경쟁사(xAI)이자 컴퓨트 공급자"}
ANTHROPIC_TITLE_RE = re.compile(r"\b(Anthropic|Claude)\b", re.I)


def source_conflict_of_interest(company_id: str, channels: set[str] | frozenset[str] = frozenset(),
                                title: str | None = None) -> str | None:
    """새로 등록하는 출처의 이해상충 문장. 해당이 없으면 None."""
    parts = []
    if "company_statement" in channels:
        parts.append("발행사(또는 거래 상대) 자체 발표 — 이해당사자")
    rel = ANTHROPIC_RELATION.get(company_id)
    if rel:
        parts.append(f"선별·판정자 Claude 는 Anthropic 모델이고 이 기업은 {rel}다 (긴장 #4·#11)")
    elif title and ANTHROPIC_TITLE_RE.search(title):
        parts.append("선별·판정자 Claude 는 Anthropic 모델이고 이 기사는 Anthropic 을 다룬다 (긴장 #4·#11)")
    return " · ".join(parts) or None


def register_evidence_sources(slug: str) -> list[str]:
    """evidence.json 과 triggers.json 이 인용한 후보의 출처를 sources.json 에 **추가만** 한다. 기존 id 는 건드리지 않는다.

    후보 파일에 없는 source_id 는 등록하지 않는다 — 그대로 두면 이어지는 엄격 검증이 장부에 없다고 막는다.
    2026-10-01 사실·출처 리뷰: 근거로 고르지 않은 후보를 트리거가 관측 출처로 가리킬 수 있게 트리거의 source_ids 도 등록한다.
    """
    paths = run_paths(slug)
    evidence = load_json_strict(paths.evidence).get("items", []) if paths.evidence.is_file() else []
    triggers = load_json_strict(paths.triggers).get("items", []) if paths.triggers.is_file() else []
    if not evidence and not triggers:
        return []
    channels: dict[str, set[str]] = {}
    for e in evidence:
        if e.get("source_id"):
            channels.setdefault(e["source_id"], set()).add(e.get("channel") or "")
    cited = sorted(set(channels) | {sid for t in triggers for sid in (t.get("source_ids") or [])})
    src_path = run_dir(slug) / "sources.json"
    sources = load_json_strict(src_path) if src_path.is_file() else {"schema": "scorecard.sources/1", "run_id": slug, "items": []}
    have = {s["source_id"] for s in sources.get("items", [])}
    need = [sid for sid in cited if sid not in have]
    if not need:
        return []
    candidates = load_json_strict(paths.candidates).get("items", []) if paths.candidates.is_file() else []
    by_sid = {c["source_id"]: c for c in candidates}
    entries = []
    for sid in need:
        if sid not in by_sid:
            continue
        entry = _candidate_source_entry(by_sid[sid])
        entry["conflict_of_interest"] = source_conflict_of_interest(by_sid[sid]["company_id"], frozenset(channels.get(sid, set())),
                                                                    title=by_sid[sid].get("title"))
        entries.append(entry)
    if not entries:
        return []
    upsert_sources(sources, entries)
    validate_sources(sources, slug)
    write_json(src_path, sources)
    return [e["source_id"] for e in entries]


def _evidence_source_urls(slug: str) -> dict[str, str | None]:
    """근거의 source_id → URL. 장부(sources.json)에 있으면 그 값, 아직 등록 전이면 후보 파일의 URL."""
    paths = run_paths(slug)
    urls: dict[str, str | None] = {}
    if paths.candidates.is_file():
        urls.update({c["source_id"]: c.get("url") for c in load_json_strict(paths.candidates).get("items", [])})
    src_path = run_dir(slug) / "sources.json"
    if src_path.is_file():
        urls.update({s["source_id"]: s.get("url") for s in load_json_strict(src_path).get("items", [])})
    return urls


def resolve_source_urls(slug: str, *, resolve: Any = None, pause: float = 0.5) -> dict[str, Any]:
    """2026-10-12 사용자 지시: 근거가 인용한 출처 중 Google News 중계 주소를 원문 URL 로 바꾼다. 옛 주소는 `relay_url` 에 남긴다.
    먼저 근거의 출처를 장부에 등록한다(register_evidence_sources). 풀지 못한 출처는 그대로 두고 실패 목록으로 돌려준다 —
    research 가 중계 주소로 남은 확정 근거를 막으므로, 실패한 것은 원문을 직접 찾아 고친다."""
    from .collect_news import is_google_relay_url, resolve_google_news_url
    resolve = resolve or resolve_google_news_url
    protect_approved_run(slug, "출처 주소 풀기(resolve-urls)")
    register_evidence_sources(slug)
    paths = run_paths(slug)
    evidence = load_json_strict(paths.evidence).get("items", []) if paths.evidence.is_file() else []
    cited = {e["source_id"] for e in evidence}
    src_path = run_dir(slug) / "sources.json"
    if not src_path.is_file():
        return {"resolved": [], "failed": []}
    sources = load_json_strict(src_path)
    resolved, failed = [], []
    targets = [s for s in sources.get("items", []) if s["source_id"] in cited and is_google_relay_url(s.get("url"))]
    for i, s in enumerate(targets):
        if i and pause:
            time.sleep(pause)
        try:
            original = resolve(s["url"])
        except Exception as exc:  # noqa: BLE001 — 출처 하나가 실패해도 나머지는 푼다
            failed.append({"source_id": s["source_id"], "reason": f"{type(exc).__name__}: {exc}"})
            continue
        s["relay_url"] = s["url"]
        s["url"] = original
        if s.get("note") == "Google News RSS 후보에서 선별. url 은 Google 리다이렉트 링크다":
            s["note"] = "Google News RSS 후보에서 선별. url 은 중계 주소(relay_url)를 푼 원문 주소다"
        resolved.append({"source_id": s["source_id"], "url": original})
    if resolved:
        validate_sources(sources, slug)
        write_json(src_path, sources)
    return {"resolved": resolved, "failed": failed}


# 2026-10-01 이전 트리거 처리. 10월 시험 실행이 트리거를 새로 뽑으면서 기준선 트리거 39건을 하나도 처리하지 않았고
# 어디서도 막히지 않았다. 트리거 목록을 새로 쓰는 실행(triggers.json)은 이전 트리거마다 carry 로 확인 결과를 남긴다.
TRIGGER_CARRY_MIN_RULE = (1, 8)


def _rule_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", version))


def previous_triggers(run: dict[str, Any]) -> list[dict[str, Any]]:
    """이 실행이 처리해야 하는 이전 트리거. 이어받은 실행에 triggers.json 이 있으면 그중 관찰 중(watching)인 것과,
    그 실행이 처리하지 않고 넘긴 더 이전 트리거(재귀)다. triggers.json 이 없으면 기준선 트리거 전부다.
    항목은 {ref, title, company_id, deadline}."""
    prev = (run.get("continued_from") or {}).get("run_id")
    if prev and run_paths(prev).triggers.is_file():
        items = load_json_strict(run_paths(prev).triggers)["items"]
        out = [{"ref": f"{prev}:{t['trigger_id']}", "title": t["observation"], "company_id": t["company_id"],
                "deadline": t["deadline"]} for t in items if t["status"] == "watching"]
        # 2026-10-02 10월 시험 실행은 이 장치 전에 만들어져 기준선 트리거 39건을 처리하지 않았다. 그 실행을 이어받으면
        # 39건이 다시 빠지므로, 직전 실행이 carry 로 처리하지 않은 더 이전 트리거는 계속 남긴다.
        handled = {t["carry"]["ref"] for t in items if "carry" in t}
        prev_run = load_json_strict(run_dir(prev) / "run.json")
        # 2026-10-15: init 은 트리거를 번호 그대로 복사한다. 직전 실행이 research 를 거치지 않았어도 같은 번호의 복사본이 있으면
        # 그 복사본을 처리하는 것이 더 이전 원본을 처리하는 것이다(v3.0 시범 실행 둘이 이어지며 v21 트리거가 두 번 넘어왔다).
        earlier = (prev_run.get("continued_from") or {}).get("run_id")
        if earlier:
            handled |= {f"{earlier}:{t['trigger_id']}" for t in items}
        # 회사를 골라 이어받은 실행은 고른 회사의 트리거만 처리한다. 기준선 트리거는 회사가 없어 그대로 남긴다.
        # 2026-10-22 규칙 v3.1: 실적 반영 실행은 갱신 회사의 트리거만 확인을 요구한다. 나머지 회사의 트리거는 번호 그대로 넘어가
        # 그 회사가 갱신될 때 확인한다(기한이 지난 관찰 트리거는 trigger_overdue 가 회사와 무관하게 막는다).
        companies = set((run.get("continued_from") or {}).get("updated_companies") or run["companies"])
        return [p for p in out + [p for p in previous_triggers(prev_run) if p["ref"] not in handled]
                if p["company_id"] is None or p["company_id"] in companies]
    _scores, _obs, legacy = load_baseline(run["baseline_id"])
    return [{"ref": f"baseline/{run['baseline_id']}:{t['trigger_id']}", "title": t["title"], "company_id": None,
             "deadline": None} for t in legacy]


def trigger_carry_applies(ctx: RunContext) -> bool:
    return ctx.triggers is not None and _rule_tuple(ctx.rules.version) >= TRIGGER_CARRY_MIN_RULE


def trigger_carry_gaps(ctx: RunContext) -> list[dict[str, Any]]:
    """처리되지 않은 이전 트리거. 이번 실행 생성일 이후에 확인(carry.checked_at)한 항목이 하나도 가리키지 않으면 빠진 것이다.
    이전 파일을 복사만 한 항목은 확인일이 옛 날짜이거나 carry 가 없어서 걸린다."""
    if not trigger_carry_applies(ctx):
        return []
    since = ctx.run["created_at"][:10]
    done = {t["carry"]["ref"] for t in ctx.triggers if "carry" in t and t["carry"]["checked_at"] >= since}
    return [p for p in previous_triggers(ctx.run) if p["ref"] not in done]


def trigger_overdue(ctx: RunContext) -> list[dict[str, Any]]:
    """기준일이 기한을 넘겼는데 계속 관찰(watching)로 남은 트리거. 발동·만료·철회로 결론을 내거나, 기한을 늦춘다면 note 에 이유를 적는다."""
    if not trigger_carry_applies(ctx):
        return []
    return [t for t in ctx.triggers if t["status"] == "watching" and t["deadline"] < ctx.run["as_of"]]


def research(slug: str, *, register: bool = True) -> Path:
    paths = run_paths(slug)
    _require_file(paths.plan, "plan")
    protect_approved_run(slug, "research 재생성")
    if register:
        register_evidence_sources(slug)
    ctx = load_context(slug)
    # 2026-10-08 규칙 v2.0(rules.md 2.9): 정기 실행은 정성 판단 전부를 다시 매긴 뒤에 research 로 간다. 검사는 계약 검증과 같은
    # 함수(validate.rejudge_findings)다. calculate 는 막지 않는다 — 이어받은 판단은 needs_judgment 로 미완료가 된다.
    from .validate import is_regular_run, is_update_run, rejudge_findings
    # 2026-10-22 규칙 v3.1(rules.md 2.9): 실적 반영 실행은 범위를 정하는 갱신 회사부터 맞아야 한다. 가격 기준일까지 실적을 낸
    # 회사나 판단 나이 상한을 넘긴 회사가 빠졌으면 재판단 검사보다 먼저 멈춘다 — 범위가 틀리면 재판단 목록도 틀린다.
    if is_update_run(ctx.run):
        from .update_scope import blocking_findings
        blocked = blocking_findings(ctx)
        if blocked:
            raise SchemaError(f"실적 반영 실행의 갱신 회사가 모자란다(rules.md 2.9) — {len(blocked)}건: " + "; ".join(blocked[:10])
                              + (f" 외 {len(blocked) - 10}건" if len(blocked) > 10 else "")
                              + ". 빠진 회사를 갱신 회사로 넣어 실행을 다시 만들거나(init --force --update-companies), 공시 목록을 다시 받는다")
    findings = rejudge_findings(ctx)
    if findings:
        ids = list(dict.fromkeys(jid for jid, _why in findings))
        shown = ", ".join(ids[:30]) + (f" 외 {len(ids) - 30}건" if len(ids) > 30 else "")
        head = ("정기 실행은 정성 판단 전부를 다시 매긴다(rules.md 2.9)" if is_regular_run(ctx.run)
                else "실적 반영 실행은 갱신 범위의 정성 판단을 다시 매긴다(rules.md 2.9)" if is_update_run(ctx.run)
                else "기업 추가 실행은 더한 기업의 정성 판단을 새로 매긴다(rules.md 2.9)")
        raise SchemaError(f"{head} — 다시 매기지 않은 판단 {len(ids)}건: {shown}. 첫 사유: {findings[0][1]}. "
                          "판정 입력을 고치거나(judge·propose), 값을 그대로 두고 다시 읽었으면 --reconfirm EV-… 로 재확인한다")
    # 2026-10-12 사용자 지시: 원문을 읽지 않은 확정 근거(제목뿐·중계 주소)와 '제목만' 사유는 이어받은 것도 여기서 멈춘다.
    from .validate import unread_evidence_findings
    unread = unread_evidence_findings(ctx)
    if unread:
        shown = "; ".join(unread[:10]) + (f" 외 {len(unread) - 10}건" if len(unread) > 10 else "")
        raise SchemaError(f"원문을 읽지 않은 근거·판단 {len(unread)}건: {shown}. "
                          f"`scorecard_cli.py resolve-urls {slug}` 로 원문 주소를 붙이고, 원문을 열어 발췌·인용 위치를 채운다")
    gaps = trigger_carry_gaps(ctx)
    if gaps:
        shown = "; ".join(f"{g['ref']} {g['title']}" for g in gaps[:10])
        more = f" 외 {len(gaps) - 10}건" if len(gaps) > 10 else ""
        raise SchemaError(
            f"이전 트리거 {len(gaps)}건을 처리하지 않았다: {shown}{more}. triggers.json 에서 각각을 가리키는 항목에 "
            f"carry {{ref, checked_at(이번 실행 생성일 {ctx.run['created_at'][:10]} 이후), finding}} 을 적고 "
            f"상태(watching·fired·expired·withdrawn)로 결론을 낸다. 여러 기업에 걸치면 기업별 항목으로 나눠도 된다")
    overdue = trigger_overdue(ctx)
    if overdue:
        shown = "; ".join(f"{t['trigger_id']}(기한 {t['deadline']}) {t['observation']}" for t in overdue[:10])
        raise SchemaError(
            f"기준일 {ctx.run['as_of']} 에 기한이 지났는데 계속 관찰(watching)인 트리거 {len(overdue)}건: {shown}. "
            f"발동(fired)·만료(expired)·철회(withdrawn)로 결론을 내거나, 기한을 늦추면 note 에 이유를 적는다")
    _scores, _obs, legacy_triggers = load_baseline(ctx.run["baseline_id"])
    previous = previous_triggers(ctx.run) if trigger_carry_applies(ctx) else None
    text = render_research(ctx, hashes=ctx.hashes, legacy_triggers=legacy_triggers, previous_triggers=previous)
    path = paths.research
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


# ------------------------------------------------------------------ calculate

def calculate(slug: str) -> tuple[Path, Path, dict[str, Any]]:
    paths = run_paths(slug)
    _require_file(paths.plan, "plan")
    _require_file(paths.research, "research")
    was_valid = protect_approved_run(slug, "재계산(calculate)")
    ctx = load_context(slug)
    results = compute(ctx)
    path = write_results(slug, results)
    scores, _obs, _trig = load_baseline(ctx.run["baseline_id"])
    preview_path = paths.preview
    preview_path.write_text(render_preview(ctx, results, scores), encoding="utf-8", newline="\n")
    if approval_file_present(run_dir(slug)):
        stale_approval = run_dir(slug) / "approval.json"
        approval = load_json_strict(stale_approval)
        approved_results = (approval.get("hashes") or {}).get("results")
        if approved_results != results["results_hash"]:
            # 2026-10-01 레인 N(V2-1): 지운 사실을 출력하고 revocations.jsonl 에 남긴다. 원인은 revoked_by·note 로 가린다.
            reason = ("유효했던 승인을 재계산 결과가 바꿔 지웠다" if was_valid
                      else "무효 승인 정리: 승인 뒤 입력이 바뀐 실행을 재계산해 결과가 달라졌다")
            _append_revocation(slug, approval, by="calculate",
                               note=f"{reason}(승인 results {str(approved_results)[:16]}… → 지금 {results['results_hash'][:16]}…)")
            stale_approval.unlink()
            print(f"[알림] 재계산 결과 해시가 승인과 달라 approval.json 을 지웠다({reason}). "
                  f"기록: {rel(run_dir(slug) / 'revocations.jsonl')}. 다시 리뷰한 뒤 사람이 승인 페이지에서 승인한다")
    return path, preview_path, results


# ------------------------------------------------------------------ draft

def draft(slug: str) -> Path:
    paths = run_paths(slug)
    _require_file(paths.plan, "plan")
    _require_file(paths.research, "research")
    _require_file(results_path(slug), "results.json (calculate 먼저)")
    # 2026-10-20 사용자 결정: 초안은 입력·결과의 렌더링이라 다시 만들어도 확인이 유지된다(approval_mismatches). 막지 않는다.
    ctx = load_context(slug)
    results = load_results(slug)
    if results["input_hashes"] != ctx.hashes:
        raise SchemaError("입력(run/observations/judgments/rules)이 results.json 계산 이후 바뀜 — calculate 를 다시 실행")
    scores, _obs, triggers = load_baseline(ctx.run["baseline_id"])
    text = render_draft(ctx, results, scores, triggers)
    path = paths.draft
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


# ------------------------------------------------------------------ review template

def review_template(slug: str, *, force: bool = False) -> Path:
    paths = run_paths(slug)
    draft_path = paths.draft
    _require_file(draft_path, "draft")
    path = paths.review
    if path.exists() and not force:
        raise SchemaError(f"리뷰 파일이 이미 있음: {rel(path)} (--force 로 템플릿 재생성)")
    if force:
        protect_approved_run(slug, "리뷰 템플릿 재생성(review-template --force)")
    ctx = load_context(slug)
    results = load_results(slug)
    text = render_review_template(ctx, results, draft_hash=sha256_file(draft_path))
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


# ------------------------------------------------------------------ 세션 판정·실행 잠금
# 2026-09-30 레인 F. 에이전트 터미널에만 있고 사람이 여는 일반 Orca 셸에는 없는 것을 두 셸의 환경변수를
# 직접 비교해 골랐다(validation/lane-F-approval/REPORT.md 의 표). `ORCA_*` 는 사람 셸에도 있어서 넣지 않는다.
# 2026-10-01 레인 J: Muse 세션 표지 `MUSE_TOOL_USE_ID`(도구 호출 때만 생기는 값, validation/lane-M-live-collection/REPORT.md §4).
# `MUSE_RELEASE_INFO` 는 사람 셸과 비교하지 못해 넣지 않는다.
AGENT_ENV_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "ORCA_AGENT_LAUNCH_TOKEN", "AI_AGENT", "MUSE_TOOL_USE_ID")
# 잠금을 검사하고 쓰는 단계. approve·revoke·build 는 사람 행위라 잠금을 요구하지도 쓰지도 않는다.
# 빌드가 성공하면 잠금을 지운다(render_html.build_scorecard, 2026-10-02).
LOCK_STAGES = ("init", "set-as-of", "collect", "research", "calculate", "draft", "review-template", "confirm", "judge", "scope")


def agent_session_markers(env: Mapping[str, str] | None = None) -> list[str]:
    """지금 프로세스가 에이전트 세션이면 그 근거가 된 변수 이름들. 빈 목록이면 사람 세션이다. **판정은 여기 한 곳이다.**"""
    env = os.environ if env is None else env
    return [key for key in AGENT_ENV_MARKERS if (env.get(key) or "").strip()]


def refuse_agent_session(action: str, *, allow_agent_session: bool = False) -> None:
    """승인·취소는 사람 행위다. 에이전트 세션이면 거부한다. 2026-10-01 레인 H(F-2): CLI 가 아니라 stage 함수 본체에서
    부른다 — import 로 함수를 직접 부르는 호출자도 같은 판정을 거친다. `allow_agent_session` 은 테스트 전용이고 CLI 는 노출하지 않는다."""
    markers = agent_session_markers()
    if markers and not allow_agent_session:
        raise SchemaError(f"에이전트 세션({', '.join(markers)})에서는 {action}할 수 없다. "
                          "사람이 `node server.js --approvals` 승인 페이지에서 한다")


def protect_approved_run(slug: str, action: str, *, any_approval: bool = False) -> bool:
    """승인된 실행의 입력·산출물을 바꾸는 단계 앞에서 부른다. 2026-10-01 레인 N(V2-1): 승인 파괴는 사람만 한다.

    유효한 승인이 있으면 에이전트 세션은 거부하고 사람 세션은 경고를 낸 뒤 진행한다. 무효 승인은 막지 않는다 — 사람이 승인
    페이지에서 판단을 고친 뒤 에이전트가 research → calculate → draft → review 를 다시 돌리는 흐름이다. 유효성을 판정하지
    못하면 에이전트는 거부한다. `any_approval` 은 `init --force` 처럼 무효 승인까지 지우는 단계가 쓴다(파일 존재만 본다).
    세션 판정은 `agent_session_markers` 한 곳이고, 돌려주는 값은 유효한(any_approval 이면 있던) 승인을 지나쳤는지다."""
    d = run_dir(slug)
    if any_approval:
        if not (d / "approval.json").is_file():
            return False
        state = "승인된"
    else:
        if not approval_file_present(d):
            return False
        try:
            if not approval_is_valid(slug, load_json_strict(d / "approval.json")):
                return False
            state = "승인이 유효한"
        except SchemaError as exc:
            state = f"승인 유효성을 판정할 수 없는({exc})"
    markers = agent_session_markers()
    if markers:
        raise SchemaError(f"에이전트 세션({', '.join(markers)})에서는 {state} 실행 {rel(d)} 에서 {action}할 수 없다. "
                          "승인 기록이 지워진다(또는 무효가 된다) — 새 slug 로 init(--from-run) 하거나 사람이 한다")
    print(f"[경고] {state} 실행 {rel(d)} 에서 {action}한다. 승인 기록이 지워지거나 무효가 된다 — 다시 리뷰한 뒤 사람이 승인 페이지에서 승인한다")
    return True


def protect_baseline_consumers(baseline_id: str) -> list[str]:
    """기준선을 다시 이관하기 전에 부른다. 2026-10-01 레인 N(V2-1). 기준선은 승인 해시 밖의 재빌드 입력이라 바꿔도 승인이
    유효한 채 남고 재빌드 리포트만 달라진다. 그 기준선을 쓰는 유효 승인 실행이 있으면 에이전트 세션은 거부하고 사람 세션은
    경고한다. 세션 판정은 `agent_session_markers` 한 곳이다. 돌려주는 값은 그 실행들이다."""
    out_dir = run_dir("_").parent
    consumers = []
    for d in sorted(p for p in out_dir.iterdir() if p.is_dir()) if out_dir.is_dir() else []:
        if not approval_file_present(d) or not (d / "run.json").is_file():
            continue
        try:
            uses = load_json_strict(d / "run.json").get("baseline_id") == baseline_id
            valid = uses and approval_is_valid(d.name, load_json_strict(d / "approval.json"))
        except SchemaError:
            valid = uses = True   # 판정하지 못하면 소비하는 유효 승인으로 본다
        if uses and valid:
            consumers.append(d.name)
    if not consumers:
        return []
    markers = agent_session_markers()
    if markers:
        raise SchemaError(f"에이전트 세션({', '.join(markers)})에서는 기준선 {baseline_id} 를 다시 이관할 수 없다. "
                          f"이 기준선을 쓰는 승인 실행 {consumers} 의 재빌드 리포트가 승인 없이 바뀐다 — 사람이 한다")
    print(f"[경고] 기준선 {baseline_id} 를 쓰는 승인 실행 {consumers} 가 있다. 승인 해시는 기준선을 담지 않아 승인이 유효한 채 "
          "재빌드 리포트가 바뀔 수 있다 — 바뀐 기준선을 git 으로 확인한다")
    return consumers


def lock_owner(env: Mapping[str, str] | None = None) -> str:
    """잠금 소유자: `SCORECARD_AGENT`, 없으면 `ORCA_TERMINAL_HANDLE`, 없으면 OS 사용자명. 훅(guard.lock_owner)도 같은 규칙이다."""
    env = os.environ if env is None else env
    for key in ("SCORECARD_AGENT", "ORCA_TERMINAL_HANDLE"):
        value = (env.get(key) or "").strip()
        if value:
            return value
    return getpass.getuser()


def lock_path(slug: str) -> Path:
    return run_dir(slug) / ".lock"


def read_lock(slug: str) -> dict[str, Any] | None:
    """잠금이 없으면 None. 읽을 수 없는 잠금은 소유자를 모르는 잠금으로 본다(누구의 것도 아니므로 인수해야 한다)."""
    path = lock_path(slug)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"owner": ""}
    return data if isinstance(data, dict) else {"owner": ""}


def claim_lock(slug: str, stage: str, *, take_lock: bool = False, env: Mapping[str, str] | None = None,
               write: bool = True) -> Path | None:
    """단계 앞에서 부른다. 다른 소유자의 잠금이면 거부하고 `take_lock` 이면 인수한다.

    단계가 끝나도 잠금은 남긴다 — 한 에이전트가 실행을 끝까지 맡는다. 실행 폴더가 없으면 쓰지 않는다
    (그 단계가 스스로 선행 산출물 오류를 낸다). `write=False` 는 `init` 처럼 폴더를 만들기 전에 검사만 할 때 쓴다.
    """
    if stage not in LOCK_STAGES:
        raise SchemaError(f"잠금 대상 단계가 아니다: {stage}")
    me = lock_owner(env)
    held = read_lock(slug)
    if held is not None and held.get("owner") != me and not take_lock:
        raise SchemaError(f"{rel(lock_path(slug))}: 다른 소유자({held.get('owner') or '알 수 없음'}, "
                          f"{held.get('stage') or '?'} 단계, {held.get('started_utc') or '?'})가 이 실행을 맡고 있다 — 인수하려면 --take-lock")
    if not write or not run_dir(slug).is_dir():
        return None
    started = held.get("started_utc") if held is not None and held.get("owner") == me else None
    path = lock_path(slug)
    path.write_text(json.dumps({"owner": me, "started_utc": started or utc_now_iso(), "stage": stage}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    return path


# ------------------------------------------------------------------ approve

def current_hashes(slug: str) -> dict[str, str]:
    ctx_hashes = input_hashes(slug)
    run = load_json_strict(run_dir(slug) / "run.json")
    rules = load_rules(run["rule_version"])
    draft_path = run_paths(slug).draft
    out = {
        "rules": rules.hash,
        "observations": ctx_hashes["observations"],
        "judgments": ctx_hashes["judgments"],
        "run": ctx_hashes["run"],
        "results": load_results(slug)["results_hash"] if results_path(slug).is_file() else "",
        "draft": sha256_file(draft_path) if draft_path.is_file() else "",
        # 2026-09-30 레인 E: 출처 장부도 승인 대상이다. 근거·트리거는 파일이 있을 때만 키가 생긴다.
        "sources": ctx_hashes["sources"],
    }
    for key in ("evidence", "triggers"):
        if key in ctx_hashes:
            out[key] = ctx_hashes[key]
    return out


def approval_mismatches(approved: dict[str, str], current: dict[str, str]) -> list[str]:
    """승인 해시와 현재 해시가 어긋나는 키. 빈 목록이면 승인이 유효하다. **대조 규칙은 여기 한 곳이다.**

    2026-09-30 레인 E. 승인에 있는 키만 현재와 대조한다 — 기존 두 실행의 승인은 6키이고 sources 를
    담지 않으므로, sources 는 승인에 있을 때만 본다. 다만 근거·트리거 파일이 지금 있는데 승인에 그 키가
    없으면 승인 뒤에 근거가 생긴 것이므로 무효다. 새 승인(`approve`)은 `current_hashes` 전체를 담는다.
    """
    differing = {k for k, v in approved.items() if current.get(k) != v}
    differing |= {k for k in APPROVAL_REQUIRED_HASHES if k not in approved}
    differing |= {k for k in ("evidence", "triggers") if k in current and k not in approved}
    # 2026-10-20 사용자 결정("내용 변경 없으면 그냥 하라"): 초안은 해시가 매겨진 입력·결과의 렌더링이다. 다른 해시가 모두
    # 같고 초안만 다르면 렌더러가 바뀐 것뿐이라 확인을 유지한다. 초안 키가 확인 기록에 아예 없으면 여전히 무효다.
    if differing == {"draft"} and "draft" in approved:
        return []
    return sorted(differing)


def approval_is_valid(slug: str, approval: Any, current: dict[str, str] | None = None) -> bool:
    """승인 기록이 형식(approval_id 재계산 포함)을 지키고 해시가 지금과 같은가. 2026-10-01 레인 N(V2-3): 해시만 대조하면
    손으로 쓴 승인(임의 approval_id)도 유효로 보였다. 빌드(`validate_approval`)와 같은 기준으로 본다."""
    try:
        validate_approval(approval, slug)
    except SchemaError:
        return False
    return not approval_mismatches(approval["hashes"], current if current is not None else current_hashes(slug))


def approve(slug: str, *, approved_by: str, note: str | None = None, via: str = "terminal",
            allow_agent_session: bool = False) -> Path:
    from validate_report_contract import validate_contract

    refuse_agent_session("승인", allow_agent_session=allow_agent_session)
    # 승인자는 사람의 식별자다. 빈 값이나 자동 생성 이름으로 승인 기록을 만들지 않는다 (D-02).
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise SchemaError("승인자(--by)는 비어 있지 않은 문자열이어야 한다. 임의의 승인자를 만들지 말고 실제 사용자 식별자를 쓴다")
    approved_by = approved_by.strip()
    if via not in APPROVAL_VIA:
        raise SchemaError(f"승인 경로(--via)는 {list(APPROVAL_VIA)} 중 하나 ({via!r})")

    result = validate_contract(slug, require_html=False, check_html_if_present=False)
    if not result.ok:
        raise SchemaError("확인 전 계약 검증 실패: " + "; ".join(result.errors[:5]))
    hashes = current_hashes(slug)
    approval_id = approval_id_for(slug, hashes)
    payload = {
        "schema": "scorecard.approval/1",
        "run_id": slug,
        "approval_id": approval_id,
        "approved_by": approved_by,
        "approved_at": today(),
        "hashes": hashes,
        "note": note,
        # 2026-09-30 레인 F: 승인 페이지(browser)인지 터미널인지. 기존 두 실행의 승인에는 없는 선택 키다.
        "approved_via": via,
    }
    path = run_dir(slug) / "approval.json"
    write_json(path, payload)
    return path


# ------------------------------------------------------------------ revoke

def revoke(slug: str, *, by: str, note: str, allow_agent_session: bool = False) -> Path:
    """승인을 취소한다. `approval.json` 을 지우고 `revocations.jsonl` 에 한 줄을 더한다(지우기 전 승인의 id·해시를 남긴다)."""
    refuse_agent_session("승인 취소", allow_agent_session=allow_agent_session)
    if not isinstance(by, str) or not by.strip():
        raise SchemaError("취소자(--by)는 비어 있지 않은 문자열이어야 한다")
    if not isinstance(note, str) or not note.strip():
        raise SchemaError("취소 사유(--note)는 비어 있으면 안 된다")
    path = run_dir(slug) / "approval.json"
    if not approval_file_present(path.parent):
        raise SchemaError(f"취소할 승인이 없다: {rel(path)}")
    approval = validate_approval(load_json_strict(path), slug)
    log = _append_revocation(slug, approval, by=by.strip(), note=note.strip())
    path.unlink()
    return log


def _append_revocation(slug: str, approval: dict[str, Any], *, by: str, note: str) -> Path:
    """`revocations.jsonl` 에 한 줄을 더한다. 사람의 취소(`revoke`)와 재계산의 승인 삭제(`calculate`)가 같은 형식을 쓴다."""
    entry = {"revoked_by": by, "revoked_at": utc_now_iso(), "note": note,
             "approval_id": approval.get("approval_id"), "hashes": approval.get("hashes")}
    log = run_dir(slug) / "revocations.jsonl"
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return log


# ------------------------------------------------------------------ confirm
# 2026-09-30 레인 F. 근거 확정은 승인이 아니다. 확정하면 evidence 해시가 바뀌어 research 부터 다시 밟고 사람이 다시 승인한다.
EVIDENCE_ID_RE = re.compile(r"^EV-[a-z0-9-]+-\d{3}$")


def confirm(slug: str, *, evidence_ids: list[str] | tuple[str, ...] = (), reject_ids: list[str] | tuple[str, ...] = (),
            reviewer: str | None = None, reviewed_at: str | None = None,
            revert_ids: list[str] | tuple[str, ...] = ()) -> dict[str, Any]:
    """근거를 확정(`status: confirmed`·`reviewer`·`reviewed_at`)하거나 거부(항목 삭제)한다. 쓴 뒤 실행 전체를 다시 검증하고,
    검증이 실패하면 원래 파일로 되돌린다(거부한 근거를 트리거·판단이 인용하면 여기서 멈춘다).
    2026-10-01 사용자 요청: `revert_ids` 는 확정을 번복해 후보로 되돌린다. 새 판단이 인용 중이면 교차 검증이 막는다."""
    ids, rejects, reverts = list(evidence_ids), list(reject_ids), list(revert_ids)
    bad = [e for e in ids + rejects + reverts if not isinstance(e, str) or not EVIDENCE_ID_RE.match(e)]
    if bad:
        raise SchemaError(f"근거 ID 형식이 아니다(EV-<기업>-NNN): {bad}")
    if not ids and not rejects and not reverts:
        raise SchemaError("확정(--evidence)·거부(--reject)·번복(--revert)할 근거 ID 가 필요하다")
    both = sorted((set(ids) & set(rejects)) | (set(ids) & set(reverts)) | (set(rejects) & set(reverts)))
    if both:
        raise SchemaError(f"같은 근거를 확정하면서 거부하거나 번복할 수 없다: {both}")
    path = run_paths(slug).evidence
    if not path.is_file():
        raise SchemaError(f"근거 파일이 없다: {rel(path)}")
    original = path.read_bytes()
    payload = load_json_strict(path)
    have = {e["evidence_id"] for e in payload["items"]}
    unknown = [e for e in ids + rejects + reverts if e not in have]
    if unknown:
        raise SchemaError(f"evidence.json 에 없는 근거 ID: {unknown}")
    not_confirmed = sorted(e["evidence_id"] for e in payload["items"] if e["evidence_id"] in reverts and e.get("status") != "confirmed")
    if not_confirmed:
        raise SchemaError(f"확정된 근거만 번복할 수 있다: {not_confirmed}")
    protect_approved_run(slug, "근거 확정·거부(confirm)")
    # 2026-10-12 사용자 지시: 원문을 읽지 않은 근거(발췌가 제목뿐, 출처가 Google News 중계 주소)는 확정하지 않는다.
    # 10월 재실행에 이전 실행에서 그렇게 확정된 근거 29건이 이어져 판단이 "제목만 확인"으로 미확인 처리했다.
    # 규칙 v2.0 이상만 본다(research 검사와 같다). v1.x 실행은 그때 계약대로 고정한다.
    from .validate import BODY_CHECK_MIN_RULE, unread_evidence_violation
    run = load_json_strict(run_dir(slug) / "run.json")
    unread: list[str] = []
    if _rule_tuple(run["rule_version"]) >= BODY_CHECK_MIN_RULE:
        urls = _evidence_source_urls(slug)
        unread = [f"{e['evidence_id']}: {why}" for e in payload["items"] if e["evidence_id"] in ids and e.get("status") != "confirmed"
                  for why in [unread_evidence_violation(e, urls.get(e["source_id"]))] if why]
    if unread:
        raise SchemaError(f"원문을 읽지 않은 근거는 확정하지 않는다: {'; '.join(unread)}")
    reviewer = (reviewer or "").strip() or (os.environ.get("SCORECARD_AGENT") or "").strip() or getpass.getuser()
    reviewed_at = reviewed_at or utc_now_iso()[:10]   # UTC 날짜
    confirmed, already = [], []
    for item in payload["items"]:
        if item["evidence_id"] not in ids:
            continue
        if item.get("status") == "confirmed":
            already.append(item["evidence_id"])
            continue
        item.update(status="confirmed", reviewer=reviewer, reviewed_at=reviewed_at)
        confirmed.append(item["evidence_id"])
    for item in payload["items"]:
        if item["evidence_id"] in reverts:
            item["status"] = "candidate"
            item.pop("reviewer", None)
            item.pop("reviewed_at", None)
    payload["items"] = [e for e in payload["items"] if e["evidence_id"] not in rejects]
    write_json(path, payload)
    try:
        load_context(slug)
    except BaseException:   # 2026-10-01 V2-10: 형식 오류가 아닌 예외에서도 검증 안 된 파일을 남기지 않는다
        path.write_bytes(original)
        raise
    return {"confirmed": confirmed, "already_confirmed": already, "rejected": rejects, "reverted": reverts, "reviewer": reviewer,
            "reviewed_at": reviewed_at, "evidence_hash": sha256_file(path)}


# ------------------------------------------------------------------ judge
# 2026-10-01 레인 J(사용자 결정). 사람이 승인 페이지에서 정성 판단 **입력**을 고친다. results.json 의 점수를 덮어쓰지 않는다 —
# 재계산이 수정을 지우고 입력과 점수가 갈라진다. 고치면 judgments 해시가 바뀌어 research → calculate → draft → review 를 다시 거친 뒤
# 사람이 승인한다. 승인이 아니므로 에이전트도 부를 수 있고, reviewer 는 받은 이름(`by`)이다.

def _check_judgment_changes(factor: str, changes: Mapping[str, Any], rules: Any = None) -> str:
    """판단 수정·제안이 받는 값의 형식 검사. 돌려주는 값은 판정 종류(edit kind)다. 2026-10-01 제안 흐름과 함께 쓰려고 뽑았다.

    2026-10-06: 근거 문장만 바꾸는 수정은 `evidence_only` 다. 판정 종류·점수·판정 재료·상태를 건드리지 않으므로 ②·⑥ 을
    포함한 모든 항목에 허용한다(근거를 완결된 현재 상태 문장으로 다시 쓰는 일, AGENTS.md 「금지·주의」).

    2026-10-07: 근거는 판정(evidence)·올릴 근거(evidence_up)·내릴 근거(evidence_down) 세 칸이다. 세 칸만 바꾸는 수정도
    `evidence_only` 다. 방향 칸은 빈 목록(없음)을 허용한다.

    2026-10-08 규칙 v2.0: edit kind 는 실행 규칙(`rules`, payload 또는 RuleSet)에서 정한다(`judgment_edit_kind`). ① lockin,
    ② paths, ⑦ matrix 로 고치고, 이어받은 score 판단은 판정 재료를 다 주면 그 kind 로 바뀐다. 규칙을 주지 않으면 옛 표를 쓴다.

    2026-10-08 재확인: `reconfirmed: {"evidence_ids": [...]}` 를 받는다. 그것만 있으면 `reconfirm` 을 돌려주고 모든 항목에
    허용한다(값은 그대로 두고 새 판단으로 기록). 판정 재료·근거 문장과 함께 줄 수도 있고, 그때는 나머지 키로 kind 를 정한다."""
    text_keys = {"evidence", *JUDGMENT_DIRECTION_FIELDS, "counter_evidence"}
    if isinstance(changes, Mapping):
        _check_evidence_texts(changes)
        # 2026-10-07: counter_evidence 는 세 칸으로 옮긴 뒤 비우는 것만 받는다(규칙 v1.9 이상은 비어 있어야 한다).
        if "counter_evidence" in changes and changes["counter_evidence"] != []:
            raise SchemaError("counter_evidence 는 비우는 것([])만 받는다 — 반대 방향 사실은 --up·--down 칸에 쓴다")
        if RECONFIRM_KEY in changes:
            reconfirm_evidence_ids(changes[RECONFIRM_KEY], f"{factor} 재확인(--reconfirm)")
            if factor not in FACTOR_IDS:
                raise SchemaError(f"{factor} 는 판단 항목이 아니라 재확인하지 않는다")
            changes = {k: v for k, v in changes.items() if k != RECONFIRM_KEY}
            if not changes:
                return "reconfirm"
    if isinstance(changes, Mapping) and changes and set(changes) <= text_keys and factor in FACTOR_IDS:
        return "evidence_only"
    kind = judgment_edit_kind(rules, factor)
    if kind is None:
        editable = sorted(f for f in FACTOR_IDS if judgment_edit_kind(rules, f) is not None)
        raise SchemaError(f"{factor} 판단은 승인 페이지에서 고치지 않는다(대상 {editable})")
    if not isinstance(changes, Mapping) or not changes:
        raise SchemaError("고칠 값이 없다(--set key=value, --evidence 또는 --reconfirm)")
    # 2026-10-08: 선택 상자로 못 그리는 재료(③ 성장률 두 개)는 CLI 로만 받는다. 형식은 스키마가 본다.
    cli_only = set(JUDGMENT_CLI_ONLY_INPUTS.get(kind, ()))
    allowed = ({"score"} if kind == "score" else set(JUDGMENT_INPUT_CHOICES[kind]) | cli_only) | text_keys
    unknown = sorted(set(changes) - allowed)
    if "score" in unknown:
        raise SchemaError(f"{factor} 의 점수는 규칙이 판정 재료에서 계산한다 — 점수 칸은 고치지 않는다. 고칠 수 있는 것: {sorted(allowed)}")
    if unknown:
        raise SchemaError(f"{factor}({kind}) 에서 고칠 수 없는 키 {unknown}. 고칠 수 있는 것: {sorted(allowed)}")
    # 2026-10-01 V2-10: 허용값은 모두 문자열·정수다. 중첩 값이 스키마의 `in` 비교까지 가서 추적 출력으로 끝나지 않게 먼저 거른다.
    bad_type = sorted(k for k, v in changes.items() if k not in text_keys and k not in cli_only
                      and (isinstance(v, bool) or not isinstance(v, (str, int))))
    if bad_type:
        raise SchemaError(f"{factor} 의 값은 문자열이나 정수여야 한다: {bad_type}")
    # 2026-10-12 규칙 v2.1: CLI 로만 받는 재료가 숫자 목록 하나에서 여러 모양으로 늘었다(① AI 수익화 재료). 모양별로 거른다.
    shape_ok = {
        "number_list": lambda v: isinstance(v, list) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "string": lambda v: isinstance(v, str) and bool(v.strip()),
        "string_list": lambda v: isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v),
        # 2026-10-12 규칙 v2.1 ④·⑧: 보유표·축 재료는 중첩 object 다. 안의 값 범위는 스키마가 본다.
        "object": lambda v: isinstance(v, dict),
        "number_or_unknown": lambda v: v == "unknown" or (isinstance(v, (int, float)) and not isinstance(v, bool)),
        # 2026-12-23 규칙 v3.2 ②: 1년 배수를 모르면 칸을 비운다. null 은 그 칸을 지우라는 뜻이고 저장되지 않는다.
        "number_or_null": lambda v: v is None or (isinstance(v, (int, float)) and not isinstance(v, bool)),
        # 2026-10-13: ④ 주 레이어는 판매 칸이 없으면 null 이다(허용 조건은 스키마가 본다).
        "string_or_null": lambda v: v is None or (isinstance(v, str) and bool(v.strip())),
        # 2026-10-14 규칙 v3.0: 매출 줄·구성 사업·규격·관계·전선은 object 목록, ④ AI 무관 이익률은 숫자나 unknown·not_applicable.
        "object_list": lambda v: isinstance(v, list) and all(isinstance(x, dict) for x in v),
        "number_or_string": lambda v: (isinstance(v, str) and bool(v.strip())) or (isinstance(v, (int, float)) and not isinstance(v, bool)),
    }
    shape_hint = {"number_list": "숫자 목록(예: [0.42, 0.55])", "number": "숫자", "string": "비어 있지 않은 문자열",
                  "string_list": "문자열 목록(예: [\"EV-acme-001\"])", "object": "JSON object",
                  "number_or_unknown": "숫자나 \"unknown\"", "number_or_null": "숫자나 null(비움)", "string_or_null": "비어 있지 않은 문자열이나 null",
                  "object_list": "JSON object 목록", "number_or_string": "숫자나 비어 있지 않은 문자열"}
    bad_shape = sorted((k, JUDGMENT_CLI_ONLY_TYPES[k]) for k in cli_only if k in changes
                       and not shape_ok[JUDGMENT_CLI_ONLY_TYPES[k]](changes[k]))
    if bad_shape:
        raise SchemaError(f"{factor} 의 값 모양이 틀렸다: " + ", ".join(f"{k} 는 {shape_hint[t]}" for k, t in bad_shape))
    return kind


def _check_evidence_texts(changes: Mapping[str, Any]) -> None:
    """판정 칸은 비어 있지 않은 문장 목록, 올릴·내릴 칸은 문장 목록(빈 목록은 '없음')이어야 한다."""
    if "evidence" in changes and not (isinstance(changes["evidence"], list) and changes["evidence"]
                                      and all(isinstance(e, str) and e.strip() for e in changes["evidence"])):
        raise SchemaError("evidence(판정 칸)는 비어 있지 않은 문장 목록이어야 한다")
    for key in JUDGMENT_DIRECTION_FIELDS:
        if key in changes and not (isinstance(changes[key], list)
                                   and all(isinstance(e, str) and e.strip() for e in changes[key])):
            raise SchemaError(f"{key} 는 문장 목록이어야 한다(빈 목록은 '없음')")


def _unit_label(company_id: str, factor: str, layer: str | None = None, business: str | None = None) -> str:
    return " ".join(x for x in (company_id, factor, layer, business) if x)


def _index_judgment(items: list[dict[str, Any]], company_id: str, factor: str, layer: str | None = None,
                    business: str | None = None) -> int | None:
    """판단 키(회사·항목·층·사업)가 같은 판단의 위치. 2026-10-14 규칙 v3.0: 층·사업 판단은 한 (회사, 항목)에 여럿이다."""
    key = (company_id, factor, layer, business)
    return next((i for i, j in enumerate(items) if judgment_key(j) == key), None)


def revise_judgment(slug: str, *, company_id: str, factor: str, changes: Mapping[str, Any], reason: str, by: str,
                    revised_at: str | None = None, cite_evidence_ids: list[str] | None = None,
                    layer: str | None = None, business: str | None = None) -> dict[str, Any]:
    """`judgments.json` 의 (기업, factor) 판단 하나를 고친다. 이전 값은 그 항목의 `revision_history` 에 남긴다.

    2026-10-14 규칙 v3.0: `layer`·`business` 를 주면 그 층·사업 판단을 고치고, 없으면 새로 만든다(이전 값 없음,
    `previous: None`, 수정 이력 없이). 회사 단위 판단은 지금처럼 있는 것만 고친다.

    F1·F4·F8 은 `score`·`evidence`, F3·F5·F7·F9 는 판정 재료(inputs 키)·`evidence` 만 받는다. 그 factor 들의 점수 칸은
    규칙이 계산하므로 받지 않는다. 형식은 쓰기 전에 스키마로 검증하고, 실행 전체 검증(교차 참조)이 실패하면 원래 파일로 되돌린다.
    `cite_evidence_ids` 는 판단의 `evidence_ids` 에 더할 근거다(2026-10-01 제안 반영). 새 판단이라 확정 근거만 받는다.

    2026-10-08 재확인(rules.md 2.9): `changes` 에 `reconfirmed: {"evidence_ids": [...]}` 가 있으면 값이 그대로여도 거부하지
    않고 판단의 `reconfirmed` 에 `{at, by, evidence_ids}` 를 덧붙이며 새 판단(status new·검토자·검토일)으로 기록한다.
    근거는 확정 근거여야 한다(쓴 뒤 교차 참조가 막으면 되돌린다).
    """
    if not isinstance(by, str) or not by.strip():
        raise SchemaError("수정자(--by)는 비어 있지 않은 문자열이어야 한다")
    if not isinstance(reason, str) or not reason.strip():
        raise SchemaError("수정 사유(--reason)는 비어 있으면 안 된다")
    # 2026-10-08 규칙 v2.0: 무엇으로 고치는지(edit kind)는 실행 규칙이 정한다.
    run = validate_run(load_json_strict(run_dir(slug) / "run.json"), slug)
    rules = load_rules(run["rule_version"])
    kind = _check_judgment_changes(factor, changes, rules)
    # 2026-10-12 사용자 지시: '제목만 확인' 은 미확인 사유가 아니다. 원문을 열고, 유료 기사라 막혔으면 그 사실을 적는다.
    from .validate import BODY_CHECK_MIN_RULE, title_only_reason_lines
    if _rule_tuple(run["rule_version"]) >= BODY_CHECK_MIN_RULE and isinstance(changes, Mapping):
        bad = title_only_reason_lines(changes)
        if bad:
            raise SchemaError(f"'제목만' 을 사유로 쓴 문장은 받지 않는다 — 원문을 열어 확인하고, 유료 기사라 막혔으면 그 사실을 적는다: {bad[0][:60]}")
    reconfirm = reconfirm_evidence_ids(changes[RECONFIRM_KEY]) if RECONFIRM_KEY in changes else None
    changes = {k: v for k, v in changes.items() if k != RECONFIRM_KEY}

    protect_approved_run(slug, "판단 수정(judge)")
    path = run_dir(slug) / "judgments.json"
    original = path.read_bytes()
    payload = load_json_strict(path)
    label = _unit_label(company_id, factor, layer, business)
    idx = _index_judgment(payload["items"], company_id, factor, layer, business)
    created = idx is None
    if created:
        if layer is None and business is None:
            raise SchemaError(f"judgments.json 에 {company_id} {factor} 판단이 없다")
        if kind in ("evidence_only", "reconfirm"):
            raise SchemaError(f"{label} 판단이 아직 없어 근거만 바꾸거나 재확인할 수 없다 — 판정 재료와 근거 문장을 함께 준다")
        unit = {"layer": layer} if layer is not None else {"business": business}
        payload["items"].append({"judgment_id": ".".join((company_id, factor, layer or business)), "company_id": company_id,
                                 "factor": factor, **unit, "kind": kind, "score": None, "inputs": {}, "evidence": [],
                                 "reviewer": by.strip(), "reviewed_at": "", "status": "new"})
        idx = len(payload["items"]) - 1
    item = payload["items"][idx]
    previous = {k: copy.deepcopy(item.get(k)) for k in JUDGMENT_REVISION_FIELDS}
    # 2026-10-07: 방향 칸이 있던 판단은 그 값도 이력에 남긴다(번복이 되돌린다). 없던 판단의 이력은 7키 그대로다.
    previous.update({k: copy.deepcopy(item[k]) for k in JUDGMENT_DIRECTION_FIELDS if k in item})
    if "counter_evidence" in changes and item.get("counter_evidence"):
        previous["counter_evidence"] = copy.deepcopy(item["counter_evidence"])   # 비우기 전 내용은 이력에 남긴다
    if RECONFIRM_KEY in item:
        previous[RECONFIRM_KEY] = copy.deepcopy(item[RECONFIRM_KEY])   # 2026-10-08: 번복이 재확인 목록도 되돌린다
    new = dict(item)
    if kind in ("evidence_only", "reconfirm"):
        # 2026-10-06: 근거 문장만 바꾼다. 판정 종류·점수·판정 재료·상태·검토자는 그대로라 승계 판단은 승계로 남는다
        # (승계 판단 예외·승계 점수 계산이 바뀌지 않는다). 바꾼 사실은 revision_history 에 남는다.
        pass
    elif kind == "score":
        if "score" in changes:
            new["score"] = changes["score"]
    else:
        # F7 승계 항목 둘은 kind 가 score 다. 판정 재료를 고치면 matrix 로 바뀌고 점수는 규칙이 계산한다(키가 다 있어야 한다).
        # 2026-10-08 규칙 v2.0: ① score → lockin, ② score → paths 도 같은 길이다. 옛 inputs 를 비우고 changes 로 채운다.
        inputs = dict(item["inputs"]) if item["kind"] == kind else {}
        inputs.update({k: v for k, v in changes.items() if k not in ("evidence", *JUDGMENT_DIRECTION_FIELDS, "counter_evidence")})
        for k in [k for k, v in inputs.items() if v is None and JUDGMENT_CLI_ONLY_TYPES.get(k) == "number_or_null"]:
            del inputs[k]
        new.update(kind=kind, score=None, inputs=inputs)
    for key in ("evidence", *JUDGMENT_DIRECTION_FIELDS, "counter_evidence"):
        if key in changes:
            new[key] = [e.strip() for e in changes[key]]
    if cite_evidence_ids:
        new["evidence_ids"] = sorted({*(item.get("evidence_ids") or []), *cite_evidence_ids})
    # 2026-10-08: 재확인은 값이 그대로인 것이 정상이다. 재확인이 없을 때만 '바뀐 값이 없다' 로 거부한다.
    if reconfirm is None and all(new.get(k) == item.get(k) for k in ("kind", "score", "inputs", "evidence", *JUDGMENT_DIRECTION_FIELDS, "counter_evidence")):
        raise SchemaError(f"{label}: 바뀐 값이 없다(값을 그대로 두고 다시 읽었으면 --reconfirm 으로 재확인한다)")
    # 2026-10-07 사용자 지시: 규칙 v1.9 이상 실행은 근거를 세 칸으로 쓰는 시점에 막는다(검증기와 같은 기준).
    from .validate import THREE_WAY_MIN_RULE, _rule_at_least, three_way_item_violations
    if _rule_at_least(run["rule_version"], THREE_WAY_MIN_RULE):
        bad = three_way_item_violations(new)
        if bad:
            raise SchemaError(f"{label}: 근거 세 칸 형식 위반 — " + "; ".join(bad)
                              + " (판정은 --evidence, 올릴 근거는 --up, 내릴 근거는 --down. 기준은 guide.md 5.6)")
    # 2026-10-07 사용자 지시: 올릴·내릴 근거의 줄마다 원문 근거 표지를 쓰는 시점에 막는다(검증기와 같은 기준).
    from .validate import CITATION_MIN_RULE, citation_item_violations
    if _rule_at_least(run["rule_version"], CITATION_MIN_RULE):
        ev_path, src_path = run_paths(slug).evidence, run_dir(slug) / "sources.json"
        evidence = {e["evidence_id"]: e for e in (load_json_strict(ev_path)["items"] if ev_path.is_file() else [])}
        urls = {s["source_id"]: s.get("url") for s in (load_json_strict(src_path)["items"] if src_path.is_file() else [])}
        bad = citation_item_violations(new, evidence, urls)
        if bad:
            raise SchemaError(f"{label}: 올릴·내릴 근거가 원문 근거와 이어지지 않는다 — " + "; ".join(bad[:5])
                              + (f" 외 {len(bad) - 5}건" if len(bad) > 5 else "")
                              + " (줄 끝에 [EV-…] 를 달고, 그 근거는 확정·URL·본문 발췌·locator 를 갖춘다. 기준은 guide.md 5.7)")
    revised_at = revised_at or utc_now_iso()[:10]   # UTC 날짜
    if kind != "evidence_only" or reconfirm is not None:
        new.update(status="new", reviewer=by.strip(), reviewed_at=revised_at)
    if reconfirm is not None:
        new[RECONFIRM_KEY] = [*copy.deepcopy(item.get(RECONFIRM_KEY) or []),
                              {"at": revised_at, "by": by.strip(), "evidence_ids": reconfirm}]
    # 2026-10-01 V2-11: --by 는 확인할 수 없는 이름이다. 누가 고쳤는지 가리도록 세션 종류를 함께 남긴다.
    # 2026-10-14: 새로 만든 층·사업 판단은 이전 값이 없어 이력을 남기지 않는다. 만든 경위는 제안 기록과 커밋에 있다.
    session = "agent" if agent_session_markers() else "human"
    if created:
        previous = None
    else:
        new["revision_history"] = [*item.get("revision_history", []),
                                   {"revised_at": revised_at, "revised_by": by.strip(), "reason": reason.strip(), "previous": previous,
                                    "session": session}]
    payload["items"][idx] = new

    validate_judgments(payload, _run_companies(slug), rules.payload, slug)   # 쓰기 전에 형식 검증
    write_json(path, payload)
    try:
        load_context(slug)
    except BaseException:   # 2026-10-01 V2-10: 형식 오류가 아닌 예외에서도 검증 안 된 파일을 남기지 않는다
        path.write_bytes(original)
        raise
    return {"judgment_id": new["judgment_id"], "company_id": company_id, "factor": factor, "kind": new["kind"],
            **{k: v for k, v in (("layer", layer), ("business", business)) if v is not None},
            "created": created, "previous": previous,
            "current": {k: new.get(k) for k in (*JUDGMENT_REVISION_FIELDS, *JUDGMENT_DIRECTION_FIELDS, RECONFIRM_KEY) if k in new},
            "judgments_hash": sha256_file(path)}


# ------------------------------------------------------------------ proposals
# 2026-10-01 사용자 요청. research 뒤 에이전트가 바꾸고 싶은 판단을 제안으로 써 두면 사람이 승인 페이지에서 반영·거부만 한다.
# 제안을 쓰는 것은 에이전트도 한다. 반영·거부는 사람 행위라 에이전트 세션이면 거부한다. 거부는 사유가 필수다.

def _judgment_snapshot(j: Mapping[str, Any]) -> dict[str, Any]:
    snap = {"kind": j["kind"], "score": j.get("score"), "inputs": copy.deepcopy(j.get("inputs") or {}),
            "evidence": list(j.get("evidence") or [])}
    # 2026-10-07: 방향 칸이 있는 판단만 스냅숏에도 싣는다. 없던 판단의 옛 스냅숏(4키)과 비교가 그대로 맞는다.
    snap.update({k: list(j[k]) for k in JUDGMENT_DIRECTION_FIELDS if k in j})
    # 2026-10-08: 재확인 기록이 있는 판단만 싣는다. 재확인은 값을 바꾸지 않으므로 이것이 없으면 제안의 '그사이 바뀜'·번복의
    # '또 바뀜' 판정이 재확인을 놓친다. 재확인이 없던 판단의 옛 스냅숏과 비교는 그대로 맞는다.
    if RECONFIRM_KEY in j:
        snap[RECONFIRM_KEY] = copy.deepcopy(j[RECONFIRM_KEY])
    return snap


def _run_companies(slug: str) -> dict[str, dict[str, Any]]:
    """그 실행의 가격 기준일 시점 레지스트리(상장 전 실행은 상장 전 값). 2026-12-15 Anthropic 상장."""
    return companies_for_run(validate_run(load_json_strict(run_dir(slug) / "run.json"), slug))


def _run_rules(slug: str) -> Any:
    """실행의 규칙(RuleSet). 2026-10-08: 제안·수정의 edit kind 를 규칙 기준으로 가리려고 둔다."""
    return load_rules(validate_run(load_json_strict(run_dir(slug) / "run.json"), slug)["rule_version"])


def _load_proposals(slug: str) -> dict[str, Any]:
    paths = run_paths(slug)
    if not paths.proposals.is_file():
        return {"schema": "scorecard.proposals/1", "run_id": slug, "items": []}
    payload = load_json_strict(paths.proposals)
    ev_ids = {e["evidence_id"] for e in load_json_strict(paths.evidence).get("items", [])} if paths.evidence.is_file() else set()
    validate_proposals(payload, _run_companies(slug), ev_ids, slug, rules=_run_rules(slug))
    return payload


def _find_judgment(slug: str, company_id: str, factor: str, layer: str | None = None, business: str | None = None,
                   *, missing_ok: bool = False) -> dict[str, Any] | None:
    """판단 키로 찾는다. `missing_ok` 이면 아직 없는 층·사업 판단에 None 을 돌려준다(2026-10-14, 새로 만드는 제안)."""
    items = load_json_strict(run_dir(slug) / "judgments.json")["items"]
    idx = _index_judgment(items, company_id, factor, layer, business)
    if idx is None:
        if missing_ok and (layer is not None or business is not None):
            return None
        raise SchemaError(f"judgments.json 에 {_unit_label(company_id, factor, layer, business)} 판단이 없다")
    return items[idx]


def _snapshot_or_none(j: Mapping[str, Any] | None) -> dict[str, Any] | None:
    return _judgment_snapshot(j) if j is not None else None


def _unit_keys(item: Mapping[str, Any]) -> dict[str, str]:
    return {k: item[k] for k in ("layer", "business") if item.get(k) is not None}


def _summary_snapshot(slug: str, company_id: str) -> dict[str, Any]:
    """기업 요약을 제안의 before·after 와 같은 모양으로 본다(요약 문장은 evidence 칸 하나)."""
    payload = load_json_strict(run_dir(slug) / "judgments.json")
    cur = next((s for s in payload.get("company_summaries") or [] if s["company_id"] == company_id), None)
    return {"kind": "summary", "score": None, "inputs": {}, "evidence": [cur["text"]] if cur else []}


def set_company_summary(slug: str, *, company_id: str, text: str | None, reason: str, by: str) -> str | None:
    """2026-10-06 사용자 지시: 카드의 한 줄 요약(판단 파일 최상위 company_summaries)을 쓴다. 제안 반영·번복만 부른다.
    `text` 가 None 이면 그 기업 요약을 지운다(번복). 이전 문장을 돌려준다. 판단 수정과 같은 방식으로 쓰기 전 검증하고 실패하면 되돌린다."""
    if not isinstance(by, str) or not by.strip():
        raise SchemaError("수정자(--by)는 비어 있지 않은 문자열이어야 한다")
    protect_approved_run(slug, "기업 요약 수정")
    path = run_dir(slug) / "judgments.json"
    original = path.read_bytes()
    payload = load_json_strict(path)
    summaries = list(payload.get("company_summaries") or [])
    idx = next((i for i, s in enumerate(summaries) if s["company_id"] == company_id), None)
    previous = summaries[idx]["text"] if idx is not None else None
    revised_at = utc_now_iso()[:10]
    if text is None:
        if idx is not None:
            summaries.pop(idx)
    else:
        history = list(summaries[idx].get("revision_history") or []) if idx is not None else []
        if previous is not None:
            history.append({"revised_at": revised_at, "revised_by": by.strip(), "reason": reason.strip(), "previous": previous,
                            "session": "agent" if agent_session_markers() else "human"})
        entry = {"company_id": company_id, "text": text.strip(), "reviewer": by.strip(), "reviewed_at": revised_at}
        if history:
            entry["revision_history"] = history
        if idx is None:
            summaries.append(entry)
        else:
            summaries[idx] = entry
    payload["company_summaries"] = summaries
    run = validate_run(load_json_strict(run_dir(slug) / "run.json"), slug)
    validate_judgments(payload, companies_for_run(run), load_rules(run["rule_version"]).payload, slug)
    write_json(path, payload)
    try:
        load_context(slug)
    except BaseException:
        path.write_bytes(original)
        raise
    return previous


def add_proposal(slug: str, *, company_id: str, factor: str, changes: Mapping[str, Any] | None = None,
                 evidence_after: list[str] | None = None, reason: str, evidence_ids: list[str] | tuple[str, ...] = (),
                 by: str | None = None, proposed_at: str | None = None,
                 evidence_up_after: list[str] | None = None, evidence_down_after: list[str] | None = None,
                 layer: str | None = None, business: str | None = None) -> dict[str, Any]:
    """판단 변경 제안 하나를 proposals.json 에 더한다. 지금 판단 값(before)을 함께 적어 두어, 반영 시점에 판단이 그사이
    바뀌었는지 가린다. 같은 (기업, factor) 에 결정 전 제안이 이미 있으면 거부한다.

    2026-10-07: `evidence_up_after`·`evidence_down_after` 는 올릴·내릴 근거 칸의 반영 뒤 문장이다. None 이면 그 칸을 바꾸지
    않고, 빈 목록이면 '없음'으로 바꾼다.

    2026-10-14 규칙 v3.0: `layer`·`business` 는 층·사업 판단을 가리킨다. 그 판단이 아직 없으면 before 가 null 이고,
    반영하면 판단을 새로 만든다. 결정 전 제안의 중복은 판단 키(회사·항목·층·사업)로 가린다."""
    changes = dict(changes or {})
    if evidence_after is not None:
        evidence_after = [s.strip() for s in evidence_after]
    directions = {k: [s.strip() for s in v] for k, v in (("evidence_up", evidence_up_after), ("evidence_down", evidence_down_after))
                  if v is not None}
    rules = _run_rules(slug)
    if factor == SUMMARY_FACTOR:
        # 2026-10-06: 기업 한 줄 요약 제안. 판정 재료 없이 요약 문장 하나만 받는다.
        if changes or directions or not evidence_after or len(evidence_after) != 1 or not evidence_after[0]:
            raise SchemaError("기업 요약 제안은 --set 없이 --evidence 로 요약 문장 하나만 준다")
    else:
        _check_judgment_changes(factor, {**changes, **({"evidence": evidence_after} if evidence_after is not None else {}),
                                         **directions}, rules)
    if not isinstance(reason, str) or not reason.strip():
        raise SchemaError("제안 사유(--reason)는 비어 있으면 안 된다")
    if factor == SUMMARY_FACTOR:
        if company_id not in load_companies():
            raise SchemaError(f"알 수 없는 company_id {company_id!r}")
        before = _summary_snapshot(slug, company_id)
    else:
        before = _snapshot_or_none(_find_judgment(slug, company_id, factor, layer, business, missing_ok=True))
    payload = _load_proposals(slug)
    key = (company_id, factor, layer, business)
    if any(p["status"] == "pending" and (p["company_id"], p["factor"], p.get("layer"), p.get("business")) == key for p in payload["items"]):
        raise SchemaError(f"{_unit_label(*key)} 에 결정 전 제안이 이미 있다 — 그 제안을 먼저 반영하거나 거부한다")
    nums = [int(p["proposal_id"][4:]) for p in payload["items"]]
    item = {
        "proposal_id": f"PRP-{(max(nums) + 1 if nums else 1):03d}",
        "company_id": company_id,
        "factor": factor,
        **{k: v for k, v in (("layer", layer), ("business", business)) if v is not None},
        "changes": changes,
        "evidence_after": evidence_after,
        "reason": reason.strip(),
        "evidence_ids": sorted(set(evidence_ids)),
        "before": before,
        "proposed_by": (by or "").strip() or (os.environ.get("SCORECARD_AGENT") or "").strip() or getpass.getuser(),
        "proposed_at": proposed_at or utc_now_iso()[:10],
        "status": "pending",
    }
    item.update({f"{k}_after": v for k, v in directions.items()})
    payload["items"].append(item)
    ev_ids = {e["evidence_id"] for e in load_json_strict(run_paths(slug).evidence).get("items", [])} if run_paths(slug).evidence.is_file() else set()
    validate_proposals(payload, _run_companies(slug), ev_ids, slug, rules=rules)
    write_json(run_paths(slug).proposals, payload)
    return item


def decide_proposal(slug: str, proposal_id: str, *, accept: bool, by: str | None = None, note: str | None = None,
                    allow_agent_session: bool = False) -> dict[str, Any]:
    """제안을 반영하거나 거부한다. 에이전트도 한다(2026-10-07 사용자 지시: 사람은 최종 승인만 한다).
    반영은 revise_judgment 로 판단을 고치고 인용 근거를 판단의 evidence_ids 에 더한다. 거부는 사유가 필수다.
    `allow_agent_session` 은 호출부 호환으로 받기만 한다."""
    # 2026-10-07 사용자 지시("나는 최종승인만 할거다"): 제안 반영·거부를 에이전트에 맡긴다. 승인·승인 취소의 거부는 그대로다.
    # refuse_agent_session("판단 변경 제안 반영·거부", allow_agent_session=allow_agent_session)
    payload = _load_proposals(slug)
    item = next((p for p in payload["items"] if p["proposal_id"] == proposal_id), None)
    if item is None:
        raise SchemaError(f"proposals.json 에 {proposal_id} 가 없다")
    if item["status"] != "pending":
        raise SchemaError(f"{proposal_id} 는 이미 결정됐다({item['status']})")
    by = (by or "").strip() or getpass.getuser()
    note = (note or "").strip() or None
    decided_at = utc_now_iso()[:10]
    out: dict[str, Any] = {"proposal_id": proposal_id, "accepted": accept}
    if not accept:
        if not note:
            raise SchemaError("거부 사유(--note)를 적어야 한다. 다음 실행에서 같은 제안이 올라올 때 참고한다")
        item.update(status="rejected", decided_by=by, decided_at=decided_at, decision_note=note)
    elif item["factor"] == SUMMARY_FACTOR:
        if _summary_snapshot(slug, item["company_id"]) != item["before"]:
            raise SchemaError(f"{proposal_id} 를 쓴 뒤 {item['company_id']} 기업 요약이 바뀌었다 — "
                              "이 제안은 거부하고 지금 요약을 기준으로 다시 제안받는다")
        reason = f"제안 {proposal_id} 반영: {item['reason']}" + (f" (메모: {note})" if note else "")
        previous = set_company_summary(slug, company_id=item["company_id"], text=item["evidence_after"][0], reason=reason, by=by)
        item["applied"] = {"previous": {"text": previous}, "after": _summary_snapshot(slug, item["company_id"])}
        item.update(status="accepted", decided_by=by, decided_at=decided_at, decision_note=note)
    else:
        units = _unit_keys(item)
        label = _unit_label(item["company_id"], item["factor"], *units.values())
        current = _find_judgment(slug, item["company_id"], item["factor"], **units, missing_ok=True)
        if _snapshot_or_none(current) != item["before"]:
            raise SchemaError(f"{proposal_id} 를 쓴 뒤 {label} 판단이 바뀌었다 — "
                              "이 제안은 거부하고 지금 판단을 기준으로 다시 제안받는다")
        changes = dict(item["changes"])
        if item["evidence_after"] is not None:
            changes["evidence"] = list(item["evidence_after"])
        for key in PROPOSAL_DIRECTION_AFTER:
            if item.get(key) is not None:
                changes[key[: -len("_after")]] = list(item[key])
        reason = f"제안 {proposal_id} 반영: {item['reason']}" + (f" (메모: {note})" if note else "")
        out["judgment"] = revise_judgment(slug, company_id=item["company_id"], factor=item["factor"], changes=changes,
                                          reason=reason, by=by, cite_evidence_ids=list(item["evidence_ids"]), **units)
        after = _find_judgment(slug, item["company_id"], item["factor"], **units)
        # 번복(undo_proposal)이 판단을 반영 전으로 되돌릴 때 쓴다. evidence_ids 가 없던 판단은 null 로 둔다.
        # 2026-10-14: 반영이 새로 만든 층·사업 판단은 previous 가 null 이고, 번복은 그 판단을 지운다.
        previous = (None if current is None
                    else {**copy.deepcopy(out["judgment"]["previous"]), "evidence_ids": current.get("evidence_ids")})
        item["applied"] = {"previous": previous, "after": _judgment_snapshot(after)}
        item.update(status="accepted", decided_by=by, decided_at=decided_at, decision_note=note)
    write_json(run_paths(slug).proposals, payload)
    out["proposal"] = item
    return out


def undo_proposal(slug: str, proposal_id: str, *, by: str | None = None, allow_agent_session: bool = False) -> dict[str, Any]:
    """결정을 번복해 제안을 결정 전으로 되돌린다(2026-10-01 사용자 요청). 에이전트도 한다(2026-10-07).
    거부의 번복은 결정 기록만 지운다. 반영의 번복은 판단을 반영 전 값(applied.previous)으로 되돌리고 수정 이력에 '번복' 을
    남긴다. 반영 뒤 판단이 또 바뀌었으면(applied.after 와 다르면) 번복을 거부한다."""
    # 2026-10-07 사용자 지시: 제안 결정을 에이전트에 맡겼으므로 번복도 맡긴다.
    # refuse_agent_session("판단 변경 제안 번복", allow_agent_session=allow_agent_session)
    payload = _load_proposals(slug)
    item = next((p for p in payload["items"] if p["proposal_id"] == proposal_id), None)
    if item is None:
        raise SchemaError(f"proposals.json 에 {proposal_id} 가 없다")
    if item["status"] == "pending":
        raise SchemaError(f"{proposal_id} 는 결정 전이라 번복할 것이 없다")
    by = (by or "").strip() or getpass.getuser()
    was = item["status"]
    if was == "accepted" and item["factor"] == SUMMARY_FACTOR:
        applied = item.get("applied") or {}
        if _summary_snapshot(slug, item["company_id"]) != applied.get("after"):
            raise SchemaError(f"{proposal_id} 를 반영한 뒤 {item['company_id']} 기업 요약이 또 바뀌었다 — 번복하지 않는다")
        set_company_summary(slug, company_id=item["company_id"], text=(applied.get("previous") or {}).get("text"),
                            reason=f"제안 {proposal_id} 번복", by=by)
    elif was == "accepted":
        applied = item.get("applied")
        if not applied:
            raise SchemaError(f"{proposal_id} 에 반영 전 값이 남아 있지 않아 되돌릴 수 없다 — 전체 판단 표에서 직접 고친다")
        path = run_dir(slug) / "judgments.json"
        original = path.read_bytes()
        jpayload = load_json_strict(path)
        units = _unit_keys(item)
        idx = _index_judgment(jpayload["items"], item["company_id"], item["factor"], **units)
        cur = jpayload["items"][idx] if idx is not None else None
        if cur is None or _judgment_snapshot(cur) != applied["after"]:
            raise SchemaError(f"{proposal_id} 를 반영한 뒤 {_unit_label(item['company_id'], item['factor'], *units.values())} "
                              "판단이 또 바뀌었다 — 번복하지 않는다. 전체 판단 표에서 직접 고친다")
        protect_approved_run(slug, "판단 변경 제안 번복")
        prev = applied["previous"]
        if prev is None:
            # 2026-10-14: 반영이 새로 만든 층·사업 판단이다. 번복은 그 판단을 지워 반영 전 파일로 돌아간다.
            jpayload["items"].pop(idx)
        else:
            new = dict(cur)
            for k in JUDGMENT_REVISION_FIELDS:
                new[k] = copy.deepcopy(prev[k])
            # 2026-10-07: 방향 칸은 반영 전에 있었으면 되돌리고, 없었으면 지운다(옛 applied.previous 는 7키라 지운다).
            # 2026-10-08: 재확인 목록도 같은 규칙이다.
            for k in (*JUDGMENT_DIRECTION_FIELDS, RECONFIRM_KEY):
                if k in prev:
                    new[k] = copy.deepcopy(prev[k])
                else:
                    new.pop(k, None)
            if prev.get("evidence_ids") is None:
                new.pop("evidence_ids", None)
            else:
                new["evidence_ids"] = list(prev["evidence_ids"])
            undone_from = {k: copy.deepcopy(cur.get(k)) for k in JUDGMENT_REVISION_FIELDS}
            undone_from.update({k: copy.deepcopy(cur[k]) for k in (*JUDGMENT_DIRECTION_FIELDS, RECONFIRM_KEY) if k in cur})
            new["revision_history"] = [*cur.get("revision_history", []),
                                       {"revised_at": utc_now_iso()[:10], "revised_by": by, "reason": f"제안 {proposal_id} 번복",
                                        "previous": undone_from,
                                        "session": "agent" if agent_session_markers() else "human"}]
            jpayload["items"][idx] = new
        run = validate_run(load_json_strict(run_dir(slug) / "run.json"), slug)
        validate_judgments(jpayload, companies_for_run(run), load_rules(run["rule_version"]).payload, slug)
        write_json(path, jpayload)
        try:
            load_context(slug)
        except BaseException:
            path.write_bytes(original)
            raise
    item["status"] = "pending"
    for k in ("decided_by", "decided_at", "decision_note", "applied"):
        item.pop(k, None)
    write_json(run_paths(slug).proposals, payload)
    return {"proposal_id": proposal_id, "undone": was}


def _pairs(d: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    return [{"key": k, "value": v} for k, v in (d or {}).items()]


def _summary_proposals(slug: str, registry: dict[str, dict[str, Any]], rules: Any = None) -> list[dict[str, Any]]:
    """승인 페이지의 제안 절. 기업·판정 재료 이름을 키로 쓰지 않는다(요약 계약은 키 구조를 비교한다).
    2026-10-08: edit_kind 는 실행 규칙 기준이다(`judgment_edit_kind`)."""
    payload = _load_proposals(slug)
    rules = rules if rules is not None else _run_rules(slug)
    if not payload["items"]:
        return []
    judgments = {judgment_key(j): j for j in load_json_strict(run_dir(slug) / "judgments.json")["items"]}
    out = []
    for p in payload["items"]:
        before = p["before"]
        if p["factor"] == SUMMARY_FACTOR:
            current = _summary_snapshot(slug, p["company_id"])
        else:
            j = judgments.get((p["company_id"], p["factor"], p.get("layer"), p.get("business")))
            current = _judgment_snapshot(j) if j is not None else None
        # 2026-10-14: 아직 없는 층·사업 판단을 만드는 제안은 이전 값이 없다(빈 칸으로 보인다).
        shown = before or {"kind": None, "score": None, "inputs": {}, "evidence": []}
        out.append({
            "proposal_id": p["proposal_id"],
            "company_id": p["company_id"],
            "display_name": (registry.get(p["company_id"]) or {}).get("display_name") or p["company_id"],
            "factor": p["factor"],
            "unit": p.get("layer") or p.get("business"),
            "edit_kind": ("summary" if p["factor"] == SUMMARY_FACTOR
                          else "evidence_only" if not p["changes"] else judgment_edit_kind(rules, p["factor"])),
            "changes": _pairs(p["changes"]),
            "evidence_after": p["evidence_after"],
            # 2026-10-07: 올릴·내릴 근거 칸. null 이면 그 칸을 바꾸지 않는 제안이다.
            "evidence_up_after": p.get("evidence_up_after"),
            "evidence_down_after": p.get("evidence_down_after"),
            "reason": p["reason"],
            "evidence_ids": list(p["evidence_ids"]),
            "before": {"kind": shown["kind"], "score": shown["score"], "inputs": _pairs(shown["inputs"]),
                       "evidence": list(shown["evidence"]),
                       "evidence_up": list(shown.get("evidence_up") or []),
                       "evidence_down": list(shown.get("evidence_down") or [])},
            # 결정 전 제안인데 그사이 판단이 바뀌었으면(없어졌거나, 없던 판단이 생겼으면) 반영할 수 없다
            "stale": p["status"] == "pending" and current != before,
            "proposed_by": p["proposed_by"],
            "proposed_at": p["proposed_at"],
            "status": p["status"],
            "decided_by": p.get("decided_by"),
            "decided_at": p.get("decided_at"),
            "decision_note": p.get("decision_note"),
        })
    return out


# ------------------------------------------------------------------ summary
# 2026-09-30 레인 F. 승인 페이지(server/approvals.js)가 읽는다. 키 구조는 tests/node/fixtures/summary.sample.json 그대로다.

def _pending_text(p: dict[str, Any]) -> str:
    return f"{p['factor']}: {p['status']}" + (f" ({p['decision_id']})" if p.get("decision_id") else "")


def _summary_companies(results: dict[str, Any] | None, baseline: dict[str, Any]) -> list[dict[str, Any]]:
    base = {b["company_id"]: b for b in baseline.get("companies", [])}
    out = []
    for c in (results or {}).get("companies", []):
        b = base.get(c["company_id"])
        changed = []
        for f in FACTOR_IDS:
            old = (b or {}).get("scores", {}).get(f)
            new = c["factors"][f]["score"]
            if b and old is not None and new is not None and old != new:
                changed.append({"factor": f, "from": old, "to": new})
        out.append({
            "company_id": c["company_id"],
            "display_name": c["display_name"],
            "baseline": {"total": (b or {}).get("total"), "rank": (b or {}).get("rank_raw")},
            "current": {"total": c["total"], "rank": c["rank"]},
            "changed_factors": changed,
            "carried_factors": list(c["carried_factors"]),
            "pending": [_pending_text(p) for p in c["pending"]],
        })
    return out


def _part_field(part: Path, label: str) -> str | None:
    if not part.is_file():
        return None
    m = re.search(rf"^{label}:\s*(.+?)\s*$", part.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def _summary_review(paths: Any) -> dict[str, Any] | None:
    """`review.md` 의 frontmatter·검토 영역 표·체크리스트. 영역 칸이 비었거나 pending 이면 `review-parts/<영역>.md` 를 읽는다."""
    if not paths.review.is_file():
        return None
    from .validate import _section, _table_rows

    fm, body, _raw, _text = read_markdown(paths.review)
    rows = {cells[0]: cells for cells in _table_rows(_section(body, "검토 영역")) if len(cells) >= 4}
    areas = []
    for key, label, _scope in REVIEW_AREAS:
        cells = rows.get(label)
        reviewer = cells[2] if cells and cells[2] else None
        result = cells[3] if cells and cells[3] and cells[3] != "pending" else None
        part = paths.review_parts / f"{key}.md"
        areas.append({"area": key,
                      "reviewer": reviewer or _part_field(part, "검토자"),
                      "result": result or _part_field(part, "결과") or (cells[3] if cells else None)})
    fails = sum(1 for cells in _table_rows(_section(body, "체크리스트")) if len(cells) >= 3 and cells[2] == "fail")
    return {"status": fm.get("status"), "areas": areas, "checklist_fail": fails}


def _summary_judgments(slug: str, rules: Any) -> list[dict[str, Any]]:
    """2026-10-01 레인 J. 기업×factor 판단 입력. inputs 는 키 구조가 판정 종류마다 달라 `{key, value}` 목록으로 낸다."""
    path = run_dir(slug) / "judgments.json"
    if not path.is_file():
        return []
    from .engine import companies_for_run
    registry = companies_for_run(validate_run(load_json_strict(run_dir(slug) / "run.json"), slug))
    out = []
    for j in load_json_strict(path).get("items", []):
        out.append({
            "company_id": j["company_id"],
            "display_name": (registry.get(j["company_id"]) or {}).get("display_name") or j["company_id"],
            "factor": j["factor"],
            # 2026-10-14 규칙 v3.0: 층·사업 판단의 층 id·사업 id. 회사 단위 판단은 null 이다.
            "unit": j.get("layer") or j.get("business"),
            "kind": j["kind"],
            "score": j["score"],
            "score_range": list(rules.payload["factors"][j["factor"]]["range"]),
            "inputs": [{"key": k, "value": v} for k, v in j["inputs"].items()],
            "evidence": list(j["evidence"]),
            # 2026-10-07: 근거 세 칸. three_way 가 false 면 옛 형식(판정 칸 하나)이라 승인 페이지가 한 덩어리로 그린다.
            "evidence_up": list(j.get("evidence_up") or []),
            "evidence_down": list(j.get("evidence_down") or []),
            "three_way": all(k in j for k in JUDGMENT_DIRECTION_FIELDS),
            "status": j["status"],
            "reviewer": j["reviewer"],
            "reviewed_at": j["reviewed_at"],
            # 2026-10-08 규칙 v2.0: 규칙 기준 edit kind(① lockin·② paths·⑦ matrix). 승인 페이지가 입력란을 고른다.
            "edit_kind": judgment_edit_kind(rules, j["factor"]),
            "revisions": len(j.get("revision_history") or []),
            # 2026-10-01 V2-11: 마지막 수정이 에이전트 세션이었는지. 이력이 없거나 기록 전 수정이면 null.
            "last_revision_session": ((j.get("revision_history") or [{}])[-1]).get("session"),
        })
    return sorted(out, key=lambda x: (x["factor"], x["company_id"], x["unit"] or ""))


def _approval_readiness(slug: str) -> dict[str, Any]:
    """승인 버튼을 누르기 전에 승인과 같은 계약 검증을 돌려 막힌 이유를 돌려준다(2026-10-01 사용자 요청: 승인할 수 없는 상태에서
    승인을 눌러 실패 메시지만 받는 일을 없앤다). 검증 자체가 예외를 내도 페이지는 그리고, 그 예외를 이유로 싣는다."""
    from validate_report_contract import validate_contract

    try:
        result = validate_contract(slug, require_html=False, check_html_if_present=False)
    except Exception as exc:  # noqa: BLE001 — 요약은 어떤 경우에도 그려야 한다
        return {"ready": False, "blockers": [f"승인 전 검증을 돌리지 못했다: {exc}"]}
    return {"ready": bool(result.ok), "blockers": list(result.errors)}


def summary(slug: str) -> dict[str, Any]:
    """승인 페이지가 한 화면에 싣는 요약. 값은 status·render_md 가 이미 쓰는 데이터를 다시 읽는다. 없는 파일은 0·빈 목록·null 이다."""
    paths = run_paths(slug)
    run = validate_run(load_json_strict(paths.run_dir / "run.json"), slug)
    results = load_results(slug) if results_path(slug).is_file() else None
    baseline, _obs, _legacy = load_baseline(run["baseline_id"])
    src_path = paths.run_dir / "sources.json"
    urls = {s["source_id"]: s.get("url") for s in (load_json_strict(src_path).get("items", []) if src_path.is_file() else [])}
    candidates = load_json_strict(paths.candidates).get("items", []) if paths.candidates.is_file() else []
    evidence = load_json_strict(paths.evidence).get("items", []) if paths.evidence.is_file() else []
    triggers = load_json_strict(paths.triggers).get("items", []) if paths.triggers.is_file() else []
    from .engine import companies_for_run
    registry = companies_for_run(run)
    rules = load_rules(run["rule_version"])
    hashes = current_hashes(slug)
    if approval_file_present(paths.run_dir):
        approval = load_json_strict(paths.run_dir / "approval.json")
        approval_out = {"exists": True, "valid": approval_is_valid(slug, approval, hashes),
                        "approved_by": approval.get("approved_by"), "approved_at": approval.get("approved_at")}
    else:
        approval_out = {"exists": False, "valid": False, "approved_by": None, "approved_at": None}
    return {
        "run_id": slug,
        "as_of": run["as_of"],
        "rule_version": run["rule_version"],
        "companies": _summary_companies(results, baseline),
        "review": _summary_review(paths),
        "evidence": {
            "candidates": len(candidates),
            "selected": len(evidence),
            "confirmed": sum(1 for e in evidence if e.get("status") == "confirmed"),
            "items": [{"evidence_id": e["evidence_id"], "company_id": e["company_id"], "factors": list(e["factors"]),
                       "kind": e["kind"], "title": e["title"], "url": urls.get(e["source_id"]),
                       "published_at_utc": e["published_at_utc"], "excerpt": e["excerpt"],
                       "status": e.get("status", "candidate"),
                       # 2026-10-01 사용자 요청(가독성): 사람이 확정 여부를 가를 판단 재료를 함께 싣는다
                       "relevance": e["relevance"], "channel": e["channel"], "conditional_impact": e["conditional_impact"],
                       "horizon": e["horizon"], "counter_evidence": list(e["counter_evidence"]),
                       "unverified": list(e["unverified"])} for e in evidence],
        },
        "triggers": [{"trigger_id": t["trigger_id"], "company_id": t["company_id"], "factors": list(t["factors"]),
                      "observation": t["observation"], "condition": t["condition"], "deadline": t["deadline"],
                      "status": t["status"], "recheck_what": t["recheck"]["what"]} for t in triggers],
        # 2026-10-01 사용자 요청(가독성): 화면이 company_id 대신 표시명을 쓴다
        "company_names": [{"company_id": cid, "display_name": (registry.get(cid) or {}).get("display_name") or cid}
                          for cid in run["companies"]],
        "pending_rule_decisions": list((results or {}).get("pending_rule_decisions", [])),
        "judgments": _summary_judgments(slug, rules),
        "proposals": _summary_proposals(slug, registry, rules),
        # 2026-10-12 규칙 v2.1: ④ survival·⑧ axes 는 선택 상자가 없다(CLI 로만 고친다). 빈 표는 싣지 않는다.
        "judgment_choices": copy.deepcopy({k: v for k, v in JUDGMENT_INPUT_CHOICES.items() if v}),
        # 2026-10-08 규칙 v2.0: 항목 이름은 규칙이 정한다(① 이 '락인과 가격결정력' 으로 바뀌었다). 승인 페이지가 읽는다.
        "factor_labels": {fid: rules.payload["factors"][fid]["label"] for fid in FACTOR_IDS},
        "hashes": hashes,
        "approval": approval_out,
        "approval_ready": _approval_readiness(slug),
    }


# ------------------------------------------------------------------ status

def status(slug: str) -> dict[str, Any]:
    paths = run_paths(slug)
    d = paths.run_dir
    out: dict[str, Any] = {"slug": slug}
    out["plan"] = paths.plan.is_file()
    out["run_inputs"] = all((d / name).is_file() for name in ("run.json", "observations.json", "judgments.json"))
    out["research"] = paths.research.is_file()
    out["results"] = results_path(slug).is_file()
    out["draft"] = paths.draft.is_file()
    out["review"] = paths.review.is_file()
    if out["review"]:
        fm, _body, _raw, _text = read_markdown(paths.review)
        out["review_status"] = fm.get("status")
    out["approval"] = approval_file_present(d)
    if out["approval"] and out["results"] and out["draft"]:
        approval = load_json_strict(d / "approval.json")
        out["approval_valid"] = approval_is_valid(slug, approval)
    out["html"] = paths.html.is_file()
    if out["results"]:
        results = load_results(slug)
        out["pending_rule_decisions"] = results["pending_rule_decisions"]
        out["scored"] = results["population"]["scored"]
        out["incomplete"] = [i["company_id"] for i in results["population"]["incomplete"]]
    return out


def _require_file(path: Path, label: str) -> None:
    if not path.is_file():
        raise SchemaError(f"선행 산출물 없음: {label} ({rel(path)})")
