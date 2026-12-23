# 여러 세션이 함께 쓰는 채점 명령 실행기(원문 캐시 경로를 맞추고, 파일을 고치는 명령은 한 번에 하나만 돌린다)
"""
사용: uv run --frozen python -X utf8 .agents/plans/regular-2026-12/work/sc.py <scorecard_cli 인자…>

- 원문 캐시는 원본 체크아웃의 data/ 를 쓴다(이 워크트리에는 data/ 가 없다).
- page-get·sec-get·propose·proposal·confirm·collect·research·calculate·draft 는 잠금을 잡고 차례로 돈다.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
LOCK = Path(__file__).resolve().parent / ".write-lock"
WRITES = {"page-get", "sec-get", "propose", "proposal", "confirm", "collect", "research", "calculate", "draft",
          "review-template", "resolve-urls", "judge"}
STALE_S = 900


def main() -> int:
    args = sys.argv[1:]
    env = dict(os.environ, SCORECARD_DATA_ROOT="E:/sourcecode/01_side_project/stock-report-harness/data",
               SCORECARD_AGENT="claude-regular-2026-12", PYTHONUTF8="1")
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "scripts" / "scorecard_cli.py"), *args]
    locked = bool(args) and args[0] in WRITES and "--url" not in args and "--help" not in args
    waited = time.time()
    while locked:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {args[0]}".encode())
            os.close(fd)
            break
        except (FileExistsError, PermissionError):
            try:
                if time.time() - LOCK.stat().st_mtime > STALE_S:
                    LOCK.unlink(missing_ok=True)   # 죽은 프로세스가 남긴 잠금
            except OSError:
                pass
            if time.time() - waited > 600:
                print("다른 세션의 쓰기가 10분 넘게 끝나지 않는다", file=sys.stderr)
                return 1
            time.sleep(0.3)
    try:
        return subprocess.run(cmd, cwd=ROOT, env=env).returncode
    finally:
        if locked:
            LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
