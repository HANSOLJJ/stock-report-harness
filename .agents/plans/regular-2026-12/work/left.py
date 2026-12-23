# 이번 정기 실행에서 아직 다시 매기지 않은 판단을 회사·항목별로 세어 보여 주는 도우미
import collections
import json

SINCE = "2026-12-23"
doc = json.load(open("output/ai-scorecard-2026-12-regular/judgments.json", encoding="utf-8"))
items = doc["items"] if isinstance(doc, dict) else doc
left = collections.defaultdict(lambda: collections.defaultdict(list))
for j in items:
    dates = [j.get("reviewed_at") or ""] + [r.get("at") or "" for r in j.get("reconfirmed") or []]
    if max(dates)[:10] < SINCE:
        parts = j["judgment_id"].split(".")
        left[parts[0]][parts[1]].append(".".join(parts[2:]) or "(전체)")
for company, factors in sorted(left.items()):
    print(company, sum(map(len, factors.values())), dict(factors))
print("남은 판단", sum(len(v) for f in left.values() for v in f.values()), "/", len(items))
