# 지금 입력으로 회사 점수를 메모리에서 계산해 보여 준다(파일을 쓰지 않는다)
"""사용: score.py <company>[,<company>] [F1,F2…] [--path] · --path 는 층·사업별 계산 과정까지"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from scorecard import engine  # noqa: E402

SLUG = "ai-scorecard-2026-12-regular"
args = [a for a in sys.argv[1:] if a != "--path"]
want = args[0].split(",") if args else []
factors = set(args[1].split(",")) if len(args) > 1 else None
now = {c["company_id"]: c for c in engine.compute(engine.load_context(SLUG))["companies"]}
old = {c["company_id"]: c for c in json.loads((ROOT / "output/ai-scorecard-2026-12-q3/results.json").read_text(encoding="utf-8"))["companies"]}


def factor_map(c):
    f = c["factors"]
    return f if isinstance(f, dict) else {x["factor"]: x for x in f}


for cid in want or now:
    c = now[cid]
    print(f"# {cid} 합계 {c['total']} (과점 {c['moat']} / 함정 {c['trap']}) 미확인 폭 {json.dumps(c.get('unknown_range'), ensure_ascii=False)}")
    for k, v in sorted(factor_map(c).items()):
        if factors and k not in factors:
            continue
        before = factor_map(old[cid]).get(k, {}).get("score") if cid in old else None
        line = f"- {k} {v['score']} (12-15 확인본의 옛 산식 값 {before}) {v['status']}"
        if v.get("pending"):
            line += f" 대기: {json.dumps(v['pending'], ensure_ascii=False)[:300]}"
        print(line)
        for w in v.get("warnings") or []:
            print("   경고:", w[:260])
        if "--path" in sys.argv:
            print("   ", json.dumps(v.get("calc"), ensure_ascii=False)[:3500])
