# 이미 확정된 근거의 발췌·제목·메모를 조각 단위로 고치고 저장된 원문과 대조한다
"""
사용: edit_evidence.py <파일> [<파일>…] [--check]

파일은 목록이다. 항목 하나가 근거 하나다.
  {"evidence_id": "EV-…", "replace": [["지금 발췌의 일부", "새 글자"]], "add": ["끝에 이어 붙일 원문 문장"],
   "title": "새 제목(필요할 때만)", "locator": "새 위치(필요할 때만)", "note": "새 메모(필요할 때만)", "relevance": "새 의미 설명(필요할 때만)", "unsaved": "원문이 저장돼 있지 않은 이유"}
이어 붙인 문장은 ' … ' 로 나눈다. 발췌는 600자를 넘지 못하고, 저장된 원문에 없는 글자가 있으면 멈춘다(unsaved 를 적은 항목은 알리기만 한다).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SCORECARD_DATA_ROOT", "E:/sourcecode/01_side_project/stock-report-harness/data")
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from scorecard import engine, source_check  # noqa: E402
from scorecard.schema import load_json_strict, validate_evidence, write_json  # noqa: E402

SLUG = "ai-scorecard-2026-12-regular"
RUN = ROOT / "output" / SLUG
LOCK = Path(__file__).resolve().parent / ".write-lock"
KEYS = {"evidence_id", "replace", "add", "title", "locator", "note", "relevance", "unsaved"}


def run(files: list[Path], check: bool) -> int:
    path = RUN / "evidence" / "evidence.json"
    payload = load_json_strict(path)
    src = {s["source_id"]: s for s in load_json_strict(RUN / "sources.json")["items"]}
    evs = {e["evidence_id"]: e for e in payload["items"]}
    originals = source_check.Originals()
    problems, done = [], 0
    for f in files:
        for r in json.loads(f.read_text(encoding="utf-8")):
            eid = r.get("evidence_id")
            if set(r) - KEYS or eid not in evs:
                problems.append(f"{f.name}: {eid} 가 없거나 모르는 칸 {sorted(set(r) - KEYS)}")
                continue
            e, text, bad = evs[eid], evs[eid]["excerpt"], False
            for old, new in r.get("replace", []):
                if text.count(old) != 1:
                    problems.append(f"{eid}: 바꿀 글자가 {text.count(old)}번 나온다 — {old[:60]!r}")
                    bad = True
                    break
                text = text.replace(old, new)
            for piece in r.get("add", []):
                if piece not in text:
                    text = f"{text.rstrip()} … {piece}"
            if bad:
                continue
            title = r.get("title") or e["title"]
            if len(text) > 600:
                problems.append(f"{eid}: 발췌가 {len(text)}자다(600자까지)")
            if text.strip() == title.strip():
                problems.append(f"{eid}: 발췌가 제목과 같다")
            if text != e["excerpt"]:
                verdict, missing = source_check.excerpt_check(text, (src.get(e["source_id"]) or {}).get("url"), originals)
                if verdict != source_check.MATCH:
                    line = f"{eid}: {verdict}" + (f" / 못 찾은 조각: {missing[:140]}" if missing else "")
                    if r.get("unsaved"):
                        print("[알림]", line, "/", r["unsaved"])
                    else:
                        problems.append(line)
            e.update({"excerpt": text, "title": title} | {k: r[k] for k in ("locator", "note", "relevance") if r.get(k)})
            done += 1
            if check:
                print(f"{eid} ({len(text)}자) {text}")
    try:
        validate_evidence(payload, engine.load_companies(), set(src), SLUG)
    except Exception as exc:  # noqa: BLE001 — 검사 결과를 그대로 보여 준다
        problems.append(f"스키마: {exc}")
    for p in problems:
        print("[오류]", p)
    print("고칠 근거", done, "오류", len(problems))
    if problems:
        return 1
    if not check:
        write_json(path, payload)
        print("썼다")
    return 0


def main() -> int:
    check = "--check" in sys.argv
    files = [Path(a) for a in sys.argv[1:] if a != "--check"]
    started = time.time()
    while not check:
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):
            if time.time() - started > 600:
                print("다른 세션의 쓰기가 10분 넘게 끝나지 않는다")
                return 1
            time.sleep(0.3)
    try:
        return run(files, check)
    finally:
        if not check:
            LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
