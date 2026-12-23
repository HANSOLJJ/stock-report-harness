# 저장한 원문(공시·기사)을 글자로 바꿔 낱말 앞뒤만 보여 준다
"""사용: text.py <원문 주소 또는 파일> [정규식] [앞뒤 글자 수=400] [최대 건수=12] · 정규식이 없으면 앞 6000자"""
from __future__ import annotations

import html
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("SCORECARD_DATA_ROOT", "E:/sourcecode/01_side_project/stock-report-harness/data")
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from scorecard import source_check  # noqa: E402

target = sys.argv[1]
path = source_check.Originals().find(target) if target.startswith("http") else Path(target)
if path is None:
    raise SystemExit(f"저장된 원문이 없다. sc.py page-get(기사) 또는 sec-get(공시)으로 먼저 받는다: {target}")
raw = path.read_bytes().decode("utf-8", "replace")
body = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
body = re.sub(r"(?i)</(p|div|tr|h\d|li)>|<br\s*/?>", "\n", body)
body = html.unescape(re.sub(r"<[^>]+>", " ", body))
body = re.sub(r"[ \t\xa0]+", " ", body)
body = re.sub(r"\s*\n\s*", "\n", body)
if len(sys.argv) < 3:
    print(f"[전체 {len(body)}자 가운데 앞부분]\n{body[:6000]}")
    raise SystemExit
span = int(sys.argv[3]) if len(sys.argv) > 3 else 400
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 12
end = -1
shown = 0
for m in re.finditer(sys.argv[2], body, re.I):
    if m.start() < end:
        continue
    if shown == limit:
        print("… 더 있다")
        break
    end = m.end() + span
    shown += 1
    print(f"--- {m.start()}\n{body[max(0, m.start() - span):end]}")
if not shown:
    print(f"찾지 못했다(본문 {len(body)}자)")
