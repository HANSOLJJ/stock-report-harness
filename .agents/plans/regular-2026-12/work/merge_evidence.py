# 근거 세션이 회사마다 쓴 조각(work/evidence/<이름>.json)을 실행의 출처·근거·트리거 파일에 합친다
"""
사용: uv run --frozen python -X utf8 .agents/plans/regular-2026-12/work/merge_evidence.py [--check 조각이름] [--write]

--check <이름> 은 그 조각 하나만 검사한다(근거 세션이 스스로 돌린다. 아무것도 쓰지 않는다).
--write 는 조각을 모두 검사한 뒤 세 파일에 합친다. 이미 합친 근거·출처는 건너뛰고, 트리거는 조각 내용으로 다시 쓴다.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SCORECARD_DATA_ROOT", "E:/sourcecode/01_side_project/stock-report-harness/data")
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from scorecard import engine, source_check  # noqa: E402
from scorecard.schema import (load_json_strict, validate_evidence, validate_sources, validate_triggers,  # noqa: E402
                              write_json)

SLUG = "ai-scorecard-2026-12-regular"
PREV = "ai-scorecard-2026-12-q3"
TODAY = "2026-12-23"
RUN = ROOT / "output" / SLUG
PARTS = Path(__file__).resolve().parent / "evidence"
RECHECK_KEYS = {"trigger_id", "status", "finding", "deadline", "note", "observation", "condition", "recheck", "factors",
                "evidence_ids", "source_ids"}


def main() -> int:
    args = sys.argv[1:]
    write = "--write" in args
    only = args[args.index("--check") + 1] if "--check" in args else None
    companies = engine.load_companies()
    sources = load_json_strict(RUN / "sources.json")
    evidence = load_json_strict(RUN / "evidence" / "evidence.json")
    triggers = load_json_strict(RUN / "triggers.json")
    prev = {t["trigger_id"]: t for t in load_json_strict(ROOT / "output" / PREV / "triggers.json")["items"]}
    originals = source_check.Originals()
    src = {s["source_id"]: s for s in sources["items"]}
    evs = {e["evidence_id"]: e for e in evidence["items"]}
    trg = {t["trigger_id"]: t for t in triggers["items"]}
    problems: list[str] = []
    warnings: list[str] = []
    counts = {"출처": 0, "근거": 0, "이전 트리거": 0, "새 트리거": 0}
    next_trg = max(int(t[4:]) for t in [*trg, *prev]) + 1
    files = sorted(PARTS.glob("*.json"))
    if only:
        files = [PARTS / f"{only}.json"]
    for f in files:
        part = json.loads(f.read_text(encoding="utf-8"))
        extra = set(part) - {"sources", "evidence", "triggers", "new_triggers", "notes"}
        if extra:
            problems.append(f"{f.name}: 모르는 칸 {sorted(extra)}")
        for s in part.get("sources", []):
            if s["source_id"] in src:
                if (src[s["source_id"]].get("url") or "") != (s.get("url") or ""):
                    problems.append(f"{f.name}: 출처 {s['source_id']} 가 이미 있고 주소가 다르다")
                continue
            if "news.google.com" in (s.get("url") or ""):
                problems.append(f"{f.name}: {s['source_id']} 가 Google News 중계 주소다")
            src[s["source_id"]] = s
            sources["items"].append(s)
            counts["출처"] += 1
        for e in part.get("evidence", []):
            eid = e["evidence_id"]
            if eid in evs:
                if evs[eid]["title"] != e["title"]:
                    problems.append(f"{f.name}: 근거 {eid} 가 이미 있고 제목이 다르다")
                continue
            if not e.get("locator"):
                problems.append(f"{f.name}: {eid} 에 locator 가 없다")
            if e["excerpt"].strip() == e["title"].strip():
                problems.append(f"{f.name}: {eid} 발췌가 제목과 같다")
            if e["published_at_utc"][:10] > TODAY:
                problems.append(f"{f.name}: {eid} 게시일이 정보 컷오프 뒤다")
            verdict, missing = source_check.excerpt_check(e["excerpt"], (src.get(e["source_id"]) or {}).get("url"), originals)
            if verdict != source_check.MATCH:
                warnings.append(f"{eid}: {verdict}" + (f" / 못 찾은 조각: {missing[:120]}" if missing else ""))
            evs[eid] = e
            evidence["items"].append(e)
            counts["근거"] += 1
        for r in part.get("triggers", []):
            tid = r["trigger_id"]
            bad = set(r) - RECHECK_KEYS
            if bad or tid not in trg or tid not in prev:
                problems.append(f"{f.name}: 트리거 {tid} 칸 오류 {sorted(bad)} 또는 이전 실행에 없는 번호")
                continue
            t = trg[tid]
            for k in ("deadline", "note", "observation", "condition", "recheck", "factors"):
                if r.get(k):
                    t[k] = r[k]
            t["status"] = r["status"]
            for k in ("evidence_ids", "source_ids"):
                t[k] = list(dict.fromkeys([*t[k], *r.get(k, [])]))
            t["carry"] = {"ref": f"{PREV}:{tid}", "checked_at": TODAY, "finding": r["finding"]}
            counts["이전 트리거"] += 1
        for n in part.get("new_triggers", []):
            same = next((t for t in trg.values() if t["company_id"] == n["company_id"] and t["condition"] == n["condition"]), None)
            if same:
                continue
            item = {"trigger_id": f"TRG-{next_trg:03d}", **{k: v for k, v in n.items() if k != "trigger_id"}}
            next_trg += 1
            trg[item["trigger_id"]] = item
            triggers["items"].append(item)
            counts["새 트리거"] += 1
    try:
        validate_sources(sources, SLUG)
        validate_evidence(evidence, companies, set(src), SLUG)
        validate_triggers(triggers, companies, set(evs), set(src), SLUG)
    except Exception as exc:  # noqa: BLE001 — 검사 결과를 그대로 보여 준다
        problems.append(f"스키마: {exc}")
    left = [t for t, p in prev.items() if p["status"] == "watching"
            and (trg.get(t, {}).get("carry") or {}).get("checked_at", "") < TODAY]
    print("합칠 것:", counts, "| 아직 확인하지 않은 이전 트리거", len(left), "" if only else left)
    for w in warnings:
        print("[원문 대조]", w)
    for p in problems:
        print("[오류]", p)
    if problems:
        return 1
    if write:
        write_json(RUN / "sources.json", sources)
        write_json(RUN / "evidence" / "evidence.json", evidence)
        write_json(RUN / "triggers.json", triggers)
        print("썼다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
