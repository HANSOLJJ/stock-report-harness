# SEC EDGAR submissions 수집기(SEC_UA 필수, 조회 사이 대기)
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from . import evidence_lib
from .evidence_lib import (
    fetch_bytes,
    load_state,
    merge_items,
    save_state,
    sha256_bytes,
    source_id_for_filing,
    utc_now_iso,
)

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
DEFAULT_FORMS = {"8-K", "10-Q", "10-K", "20-F", "6-K"}
ARCHIVE_BASE = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession_nodash}/{primary_document}"


def require_user_agent() -> str:
    sec_ua = evidence_lib.sec_user_agent()
    if not sec_ua:
        raise RuntimeError("SEC_UA 가 필요하다 — 저장소 루트 .env 에 `SEC_UA=이름 이메일` 을 적거나 환경변수로 설정한다")
    return sec_ua


# 2026-10-02 리뷰어가 공시 본문을 대조하려고 SEC 요청을 직접 만들다 User-Agent 에 SEC_UA 대신 다른 값을 넣었다.
# 에이전트는 값을 몰라도 되게, SEC 주소 하나를 받아 SEC_UA 로 요청하고 data/_sec/docs/ 에 저장하는 길을 하나 둔다.
SEC_HOSTS = {"www.sec.gov", "sec.gov", "data.sec.gov", "efts.sec.gov"}
# 2026-12-23: 공시가 아닌 원문(기사·회사 발표)의 본문을 두는 곳. 본문이 없으면 발췌를 코드로 대조할 수 없다(source_check).
WEB_DIR = "_web"
PAGE_USER_AGENT = "page-archiver/0.1"   # 연락처·프로젝트 이름을 넣지 않고, 브라우저인 척하지도 않는다


def sec_get(url: str, *, fetch: Callable[..., bytes] = fetch_bytes, now: str | None = None,
            refresh: bool = False) -> dict[str, Any]:
    """SEC 문서 하나를 SEC_UA 로 받아 캐시한다. 같은 주소는 다시 요청하지 않는다. 결과에 SEC_UA 값은 넣지 않는다.

    `refresh` 는 캐시가 있어도 다시 받는다. companyfacts 처럼 주소가 같은데 내용이 계속 늘어나는 문서용이다(2026-10-12).
    다시 받은 파일은 받은 시각을 이름에 넣어 따로 두고 옛 파일은 지우지 않는다 — 옛 출처의 sha256 을 대조할 원본이다.
    """
    host = (urlparse(url).hostname or "").lower()
    if urlparse(url).scheme != "https" or host not in SEC_HOSTS:
        raise ValueError(f"SEC 주소(https, {sorted(SEC_HOSTS)})만 받는다: {url}")
    def get() -> bytes:
        user_agent = require_user_agent()
        time.sleep(evidence_lib.SEC_SLEEP_S)   # SEC 는 초당 10회까지 허용한다. 명령을 연달아 불러도 초당 1회로 둔다
        return fetch(url, user_agent=user_agent)

    return _cached_doc(url, evidence_lib.DATA_ROOT / "_sec" / "docs", get, now=now, refresh=refresh)


def page_get(url: str, *, from_file: str | Path | None = None, fetch: Callable[..., bytes] = fetch_bytes, now: str | None = None,
             refresh: bool = False) -> dict[str, Any]:
    """공시가 아닌 원문 하나의 본문을 data/_web/docs/ 에 저장한다. 브라우저로 읽은 글은 `from_file` 로 넣는다(주소는 원문 주소)."""
    from .collect_news import GOOGLE_RELAY_RE, browser_first

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"http(s) 주소만 받는다: {url}")
    if parsed.hostname.lower() in SEC_HOSTS:
        raise ValueError(f"SEC 문서는 sec-get 으로 받는다: {url}")
    if GOOGLE_RELAY_RE.match(url):
        raise ValueError(f"Google News 중계 주소다. resolve-urls --url 로 원문 주소를 먼저 얻는다: {url}")
    if from_file is None and browser_first(url):
        raise ValueError(f"스크립트를 막는 매체다. 앱 안 브라우저로 열어 본문을 파일로 저장한 뒤 --from-file 로 넣는다: {url}")
    get = (lambda: Path(from_file).read_bytes()) if from_file is not None else (lambda: fetch(url, user_agent=PAGE_USER_AGENT))
    return _cached_doc(url.split("#")[0], evidence_lib.DATA_ROOT / WEB_DIR / "docs", get, now=now, refresh=refresh)


def _cached_doc(url: str, docs: Path, get: Callable[[], bytes], *, now: str | None, refresh: bool) -> dict[str, Any]:
    """주소 하나의 본문을 `docs` 에 저장하고 index.json 에 적는다. 이미 있으면 다시 받지 않는다."""
    index_path = docs / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.is_file() else {}
    hit = index.get(url)
    if hit and (docs / hit["file"]).is_file() and not refresh:
        return {"url": url, "path": str(docs / hit["file"]), "sha256": hit["sha256"], "bytes": hit["bytes"],
                "fetched_at": hit["fetched_at"], "cached": True}
    body = get()
    if not body:
        raise ValueError(f"빈 본문: {url}")
    fetched_at = now or utc_now_iso()
    name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(urlparse(url).path).name)[-80:] or "index.html"
    stamp = f"-{re.sub(r'[^0-9]', '', fetched_at)[:14]}" if hit else ""
    file = f"{hashlib.sha256(url.encode('utf-8')).hexdigest()[:16]}{stamp}-{name}"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / file).write_bytes(body)
    entry = {"file": file, "sha256": sha256_bytes(body), "bytes": len(body), "fetched_at": fetched_at}
    index[url] = entry
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return {"url": url, "path": str(docs / file), "sha256": entry["sha256"], "bytes": entry["bytes"],
            "fetched_at": entry["fetched_at"], "cached": False}


def parse_submissions(
    payload: dict[str, Any], *, forms: set[str] = DEFAULT_FORMS, since: str | None = None
) -> list[dict[str, Any]]:
    """filings.recent 병렬 배열을 행으로 묶고 form·since로 거른다."""
    recent = (payload.get("filings") or {}).get("recent") or {}
    keys = ("accessionNumber", "filingDate", "reportDate", "form", "primaryDocument", "items")
    cols = [recent.get(k) or [] for k in keys]
    rows: list[dict[str, Any]] = []
    for values in zip(*cols):
        row = dict(zip(keys, values))
        if row["form"] not in forms:
            continue
        if since is not None and (row.get("filingDate") or "") < since:
            continue
        rows.append(row)
    return rows


def normalize_filing(row: dict[str, Any], *, company_id: str, cik: int, raw_ref: str) -> dict[str, Any]:
    accession = row.get("accessionNumber", "")
    accession_nodash = accession.replace("-", "")
    primary_document = row.get("primaryDocument", "")
    items_raw = (row.get("items") or "").strip()
    return {
        "filing_id": "edgar:" + accession_nodash,
        "company_id": company_id,
        "cik": cik,
        "form": row.get("form", ""),
        "filed_at": row.get("filingDate", ""),
        "report_period": row.get("reportDate") or None,
        "accession": accession,
        "primary_document": primary_document,
        "primary_doc_url": ARCHIVE_BASE.format(
            cik=cik, accession_nodash=accession_nodash, primary_document=primary_document),
        "items": [part.strip() for part in items_raw.split(",") if part.strip()],
        "first_seen_utc": utc_now_iso(),
        "raw_ref": raw_ref,
        "source_id": source_id_for_filing(accession_nodash),
    }


def collect_company_filings(
    company: dict[str, Any],
    *,
    fetch: Callable[..., bytes] = fetch_bytes,
    from_file: str | Path | None = None,
    dry_run: bool = False,
    since: str | None = None,
    forms: set[str] = DEFAULT_FORMS,
    sleep: Callable[[float], None] = time.sleep,
    now: str | None = None,
) -> dict[str, Any]:
    company_id = company["company_id"]
    cik = company.get("cik")
    if not cik:
        return {"company_id": company_id, "skipped_no_cik": True}
    cik = int(cik)
    url = SUBMISSIONS_URL.format(cik=cik)
    fetched_at = now or utc_now_iso()
    if dry_run:
        return {"company_id": company_id, "dry_run": True, "cik": cik, "urls": [url]}
    base = evidence_lib.DATA_ROOT / company_id / "filings"
    state_path = base / "state.json"
    state = load_state(state_path)

    if from_file is not None:
        raw = Path(from_file).read_bytes()
    else:
        sleep(evidence_lib.SEC_SLEEP_S)
        raw = fetch(url, user_agent=require_user_agent())
    raw_name = f"CIK{cik:010d}-{sha256_bytes(raw)[:8]}.json"
    raw_path = base / "raw" / raw_name
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(raw)
    raw_ref = f"data/{company_id}/filings/raw/{raw_name}"

    payload = json.loads(raw.decode("utf-8"))
    rows = parse_submissions(payload, forms=forms, since=since)
    filings = [normalize_filing(row, company_id=company_id, cik=cik, raw_ref=raw_ref) for row in rows]
    index_path = base / "index.json"
    existing: list[dict[str, Any]] = []
    if index_path.is_file():
        existing = json.loads(index_path.read_text(encoding="utf-8")).get("items", [])
    merged = merge_items(existing, filings, "filing_id", now=fetched_at)
    index_path.write_text(json.dumps({"items": merged}, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
    state.setdefault("runs", []).append(
        {"at": fetched_at, "kind": "filings", "cik": cik, "filings": len(filings)})
    save_state(state_path, state)
    return {"company_id": company_id, "cik": cik, "urls": [url],
            "raw_files": [str(raw_path)], "filings": len(filings),
            "index_path": str(index_path), "state_path": str(state_path)}
