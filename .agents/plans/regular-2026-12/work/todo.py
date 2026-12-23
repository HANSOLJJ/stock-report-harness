# 회사 하나의 조사 거리(관찰 중인 트리거, 대체재 미확인 사업, 배수가 빈 층, 미확인 문장)를 모아 보여 준다
"""사용: todo.py <company> [--open] · --open 은 판정 칸의 '미확인' 문장까지"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RUN = Path(__file__).resolve().parents[4] / "output/ai-scorecard-2026-12-regular"
cid = sys.argv[1]
j = [x for x in json.loads((RUN / "judgments.json").read_text(encoding="utf-8"))["items"] if x["company_id"] == cid]
t = [x for x in json.loads((RUN / "triggers.json").read_text(encoding="utf-8"))["items"] if x["company_id"] == cid]
e = [x["evidence_id"] for x in json.loads((RUN / "evidence/evidence.json").read_text(encoding="utf-8"))["items"] if x["company_id"] == cid]
print(f"# {cid} · 다음 근거 번호 EV-{cid}-{max(int(x[-3:]) for x in e) + 1:03d}")
print("\n## 관찰 중인 트리거(하나도 빠짐없이 확인)")
for x in t:
    if x["status"] == "watching":
        print(f"- {x['trigger_id']} {','.join(x['factors'])} 기한 {x['deadline']}\n  관찰: {x['observation']}\n  조건: {x['condition']}\n  다시 볼 것: {x['recheck']['what']}")
print("\n## ① 대체재(C)가 미확인인 사업")
for x in j:
    if x["factor"] == "F1" and x["inputs"].get("substitutes") == "unknown":
        lines = [s for s in x["evidence"] if "대체" in s]
        print(f"- {x['business']} ({', '.join(c['name'] for c in x['inputs']['components'])})")
        for s in lines[:3]:
            print("  지금 문장:", s)
print("\n## ② 채택 지표는 있는데 1년 배수가 빈 층")
for x in j:
    if x["factor"] == "F2" and x["inputs"].get("adaptation") in ("adopted", "doubled") and x["inputs"].get("adoption_multiple") is None:
        print(f"- {x['layer']}")
        for s in [s for s in x["evidence"] if "채택" in s or "배수" in s or "1년" in s][:4]:
            print("  지금 문장:", s)
print("\n## ②의 패러다임 적응이 미확인인 층:", [x["layer"] for x in j if x["factor"] == "F2" and x["inputs"].get("adaptation") == "unknown"])
if "--open" in sys.argv:
    print("\n## 판정 칸의 미확인 문장")
    for x in j:
        for s in x["evidence"]:
            if "미확인" in s or "확인하지 못" in s:
                print(f"- {x['judgment_id']}: {s[:420]}")
