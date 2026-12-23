# 판단 세션이 쓴 판단 파일을 제안으로 올리고 바로 반영한다(문장은 줄 단위로 고칠 수 있다)
"""
사용: apply_judgments.py <파일> [<파일>…] [--check]

파일 하나가 판단 하나다. 모양은 JUDGE-INSTRUCTIONS.md 의 「판단 파일」. --check 는 바뀐 문장만 보여 주고 쓰지 않는다.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
os.environ.setdefault("SCORECARD_DATA_ROOT", "E:/sourcecode/01_side_project/stock-report-harness/data")
os.environ["SCORECARD_AGENT"] = "claude-regular-2026-12"
from scorecard import stages  # noqa: E402
from scorecard.paths import run_paths  # noqa: E402
from scorecard.schema import load_json_strict, write_json  # noqa: E402

SLUG = "ai-scorecard-2026-12-regular"
BY = "claude 판단 세션(2026년 12월 정기)"
LOCK = Path(__file__).resolve().parent / ".write-lock"
PANELS = {"judgment": "evidence", "up": "evidence_up", "down": "evidence_down"}


def edit(current: list[str], spec, name: str) -> list[str]:
    """줄 고치기. 목록이면 그 목록이 칸 전체다. 객체면 replace·drop 은 첫머리 글자로 줄을 찾고 add 는 끝에 붙인다."""
    if spec is None:
        return list(current)
    if isinstance(spec, list):
        return list(spec)
    out = list(current)

    def find(head: str) -> int:
        hits = [i for i, s in enumerate(out) if s.startswith(head)]
        if len(hits) != 1:
            raise ValueError(f"{name}: 첫머리가 {head!r} 인 줄이 {len(hits)}개다. 한 줄만 가리키게 더 길게 적는다")
        return hits[0]

    for head, new in spec.get("replace", []):
        out[find(head)] = new
    for head in spec.get("drop", []):
        out.pop(find(head))
    out[:0] = spec.get("first", [])
    return out + list(spec.get("add", []))


def one(path: Path, check: bool) -> None:
    s = json.loads(path.read_text(encoding="utf-8"))
    bad = set(s) - {"company", "factor", "layer", "business", "changes", *PANELS, "cite", "reconfirm", "reason"}
    if bad:
        raise ValueError(f"모르는 칸 {sorted(bad)}")
    unit = {k: s[k] for k in ("layer", "business") if s.get(k)}
    cur = stages._find_judgment(SLUG, s["company"], s["factor"], **unit, missing_ok=True) or {}
    panels = {field: edit(cur.get(field) or [], s.get(key), key) for key, field in PANELS.items()}
    changes = {k: v for k, v in (s.get("changes") or {}).items() if (cur.get("inputs") or {}).get(k, "\0") != v}
    if s.get("reconfirm"):
        changes["reconfirmed"] = {"evidence_ids": list(s["reconfirm"])}
    if check:
        for key, field in PANELS.items():
            print(f"[{key}]", *[("  " if x in (cur.get(field) or []) else "* ") + x[:200] for x in panels[field]], sep="\n")
        print("바꿀 입력:", json.dumps(changes, ensure_ascii=False)[:800])
        return
    changed = {field: v for field, v in panels.items() if v != (cur.get(field) or [])}
    out = stages.add_proposal(SLUG, company_id=s["company"], factor=s["factor"], changes=changes,
                              evidence_after=changed.get("evidence"), evidence_up_after=changed.get("evidence_up"),
                              evidence_down_after=changed.get("evidence_down"), reason=s["reason"],
                              evidence_ids=list(s.get("cite") or []), by=BY, **unit)
    try:
        stages.decide_proposal(SLUG, out["proposal_id"], accept=True, by=BY)
    except Exception:
        file = run_paths(SLUG).proposals   # 방금 이 과정이 만든 결정 전 제안만 걷어 낸다
        payload = load_json_strict(file)
        payload["items"] = [p for p in payload["items"] if p["proposal_id"] != out["proposal_id"]]
        write_json(file, payload)
        raise
    print(f"반영 {out['proposal_id']} {s['company']} {s['factor']} {' '.join(unit.values())}")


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
    failed = 0
    try:
        for f in files:
            try:
                one(f, check)
            except Exception as exc:  # noqa: BLE001 — 파일마다 결과를 보여 주고 다음 파일로 간다
                failed += 1
                print(f"[실패] {f.name}: {exc}")
    finally:
        if not check:
            LOCK.unlink(missing_ok=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
