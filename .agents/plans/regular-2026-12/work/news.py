# 수집한 뉴스·공시 후보를 회사와 낱말로 골라 날짜·제목·후보 번호만 보여 준다
"""사용: news.py <company>[,<company>] [낱말|낱말…(정규식)] · 주소가 필요하면 --url <번호>[,<번호>]"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
items = json.loads((ROOT / "output/ai-scorecard-2026-12-regular/evidence/candidates.json").read_text(encoding="utf-8"))["items"]
if sys.argv[1] == "--url":
    for n in sys.argv[2].split(","):
        i = items[int(n)]
        print(n, i["source_id"], i.get("published_at_utc") or i.get("filed_at"), i["title"], (i.get("source") or {}).get("name"), i["url"], sep="\n  ")
    raise SystemExit
companies = set(sys.argv[1].split(","))
pattern = re.compile(sys.argv[2], re.I) if len(sys.argv) > 2 else None
seen: set[str] = set()
for n, i in sorted(enumerate(items), key=lambda x: x[1].get("published_at_utc") or x[1].get("filed_at") or ""):
    if i["company_id"] not in companies or (pattern and not pattern.search(i["title"])):
        continue
    key = re.sub(r"\W+", "", i["title"].rsplit(" - ", 1)[0].lower())[:70]
    if key in seen:
        continue
    seen.add(key)
    print(n, (i.get("published_at_utc") or i.get("filed_at"))[:10], i["title"][:170])
