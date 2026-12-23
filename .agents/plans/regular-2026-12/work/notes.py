# 근거 조각의 메모와 새 근거 목록을 회사별 읽을거리(work/notes/<회사>.md)로 묶는다
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {"alphabet": "alphabet|google|알파벳|구글", "apple": "apple|애플", "tsmc": "tsmc", "spacex-xai": "spacex|xai|grok|cursor", "anthropic": "anthropic|claude",
         "amazon": "amazon|aws|아마존", "microsoft": "microsoft|azure|copilot|마이크로소프트", "meta": "meta(?!l)|메타", "nvidia": "nvidia|엔비디아", "oracle": "oracle|오라클",
         "tesla": "tesla|테슬라", "palantir": "palantir|팔란티어", "alibaba": "alibaba|qwen|알리바바", "openai": "openai|chatgpt"}
parts = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((HERE / "evidence").glob("*.json"))}
out = HERE / "notes"
out.mkdir(exist_ok=True)
for cid, pattern in NAMES.items():
    rx = re.compile(pattern, re.I)
    lines = [f"# {cid} 메모", "", "## 이 회사의 새 근거"]
    other, notes, trig = [], [], []
    for name, p in parts.items():
        for e in p.get("evidence", []):
            row = f"- {e['evidence_id']} ({','.join(e['factors'])}, {e['published_at_utc'][:10]}, {e['channel']}) {e['title']}"
            if e["company_id"] == cid:
                lines.append(row)
            elif rx.search(e["title"] + e["relevance"] + (e["conditional_impact"] or "")):
                other.append(row)
        own = any(e["company_id"] == cid for e in p.get("evidence", []))
        for n in p.get("notes", []):
            head = n.split(":", 1)[0].split(".")[0].strip().strip("[]")
            if head == cid or (head not in NAMES and own) or rx.search(n):
                notes.append(f"- ({name}) {n}")
        for t in p.get("triggers", []):
            if t["status"] != "watching" and any(e.startswith(f"EV-{cid}-") for e in t.get("evidence_ids", [])):
                trig.append(f"- {t['trigger_id']} {t['status']}: {t['finding']}")
    lines += ["", "## 다른 회사 조사에서 나온, 이 회사에 닿는 근거", *(other or ["- 없음"]), "", "## 결론이 난 트리거", *(trig or ["- 없음"]),
              "", "## 조사 세션의 메모", *(notes or ["- 없음"]), ""]
    (out / f"{cid}.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(cid, len("\n".join(lines)))
