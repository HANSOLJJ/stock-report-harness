# 재무 세션이 쓴 관측 조각(work/observations/*.json)을 검사하고 실행의 관측·출처 파일에 합친다
"""사용: merge_observations.py [--write] · 조각 모양 {"sources": [...], "observations": [...], "notes": [...]}"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from scorecard import engine  # noqa: E402
from scorecard.schema import load_json_strict, validate_observations, validate_sources, write_json  # noqa: E402

SLUG = "ai-scorecard-2026-12-regular"
RUN = ROOT / "output" / SLUG
companies = engine.load_companies()
sources = load_json_strict(RUN / "sources.json")
observations = load_json_strict(RUN / "observations.json")
src = {s["source_id"] for s in sources["items"]}
obs = {o["observation_id"] for o in observations["items"]}
problems, added = [], {"출처": 0, "관측": 0}
for f in sorted((Path(__file__).resolve().parent / "observations").glob("*.json")):
    part = json.loads(f.read_text(encoding="utf-8"))
    for s in part.get("sources", []):
        if s["source_id"] not in src:
            src.add(s["source_id"])
            sources["items"].append(s)
            added["출처"] += 1
    for o in part.get("observations", []):
        if o["observation_id"] in obs:
            continue
        if o["source_id"] not in src:
            problems.append(f"{o['observation_id']}: 출처 {o['source_id']} 가 없다")
        obs.add(o["observation_id"])
        observations["items"].append(o)
        added["관측"] += 1
try:
    validate_sources(sources, SLUG)
    validate_observations(observations, companies, SLUG)
except Exception as exc:  # noqa: BLE001 — 검사 결과를 그대로 보여 준다
    problems.append(f"스키마: {exc}")
print("더할 것:", added)
for p in problems:
    print("[오류]", p)
if problems:
    raise SystemExit(1)
if "--write" in sys.argv:
    write_json(RUN / "sources.json", sources)
    write_json(RUN / "observations.json", observations)
    print("썼다")
