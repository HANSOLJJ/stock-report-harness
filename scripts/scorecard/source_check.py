# 근거 발췌가 저장된 원문에 있는지, 관측값이 산식 재료와 맞는지 코드로 대조해 사람·에이전트가 볼 것만 남기는 점검기
"""2026-12-23. 사실·출처 리뷰와 재무 계산 리뷰가 손으로 하던 글자·산수 대조를 옮긴 것이다. 읽기만 하고 아무것도 막지 않는다.

'일치'는 발췌한 글자가 그 문서에 있다는 뜻일 뿐이다. 그 발췌가 판단 문장을 받치는지, 인용 위치(locator)가 맞는지는 리뷰어가 본다.
발췌를 견줄 때 부호·괄호·통화 기호는 빠지므로 음수 표기도 리뷰어가 본다. '확인 필요'는 틀렸다는 판정이 아니다."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Mapping

from . import engine, evidence_lib
from .collect_filings import SEC_HOSTS, WEB_DIR
from .inputs import ObsLookup

MATCH, PARTIAL, MISMATCH, NO_FILE, UNREADABLE, NO_URL = "일치", "일부만 일치", "불일치", "저장된 원문 없음", "글자를 뽑지 못하는 형식", "주소 없음"
SPLIT_RE = re.compile(r"\.\.\.|…|\[[^\]]*\]|\s[/|]\s|;\s|\n")
TOLERANCE = 0.001
ROLE_SIGN = {**dict.fromkeys(("fy", "fy_current", "prior_fy", "curr_ytd", "plus_current_ytd", "ytd", "quarter", "plus_current_year_quarter"), 1),
             **dict.fromkeys(("prior_ytd", "minus_prior_ytd", "earlier_ytd", "minus_prior_year_same_quarter"), -1)}
SCALES = ((1e3, "thousand"), (1e6, "million"))


def normalize(text: str) -> str:
    """글자와 숫자만 남긴다. 숫자의 소수점과 숫자 사이 경계는 지킨다(31.6 과 3.16, '12 34' 와 '1,234' 를 같다고 하지 않는다)."""
    s = html.unescape(text).casefold()
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = re.sub(r"(?<=\d)\.(?=\d)", "\x01", s)
    s = re.sub(r"(?<=\d)[^\w\x01]+(?=\d)", "\x02", s)
    return re.sub(r"[^\w\x01\x02]|_", "", s)


class Originals:
    """주소로 저장된 원문을 찾는다. 출처의 sha256 은 공시 목록 파일을 가리키는 것이 많아 쓰지 않는다."""

    def __init__(self) -> None:
        self._index: dict[str, Path] = {}
        self._text: dict[Path, str | None] = {}
        for name in ("_sec", WEB_DIR):
            docs = evidence_lib.DATA_ROOT / name / "docs"
            path = docs / "index.json"
            if path.is_file():
                self._index |= {url: docs / row["file"] for url, row in json.loads(path.read_text(encoding="utf-8")).items()}

    def find(self, url: str) -> Path | None:
        path = self._index.get(url.split("#")[0])
        return path if path and path.is_file() else None

    def text(self, path: Path) -> str | None:
        """대조용 글자. PDF 처럼 글자를 그대로 읽을 수 없으면 None."""
        if path not in self._text:
            raw = path.read_bytes()
            if raw[:5] == b"%PDF-" or b"\x00" in raw[:1024]:
                self._text[path] = None
            else:
                body = re.sub(r"(?is)<(script|style)\b.*?</\1>|<[^>]+>", " ", raw.decode("utf-8", "replace"))
                self._text[path] = normalize(body)
        return self._text[path]


def excerpt_check(excerpt: str, url: str | None, originals: Originals) -> tuple[str, str | None]:
    """(판정, 원문에서 못 찾은 첫 조각)."""
    if not url:
        return NO_URL, None
    path = originals.find(url)
    if path is None:
        return NO_FILE, None
    body = originals.text(path)
    if body is None:
        return UNREADABLE, None
    parts = [p for p in SPLIT_RE.split(excerpt) if normalize(p)]
    missing = [p.strip() for p in parts if normalize(p) not in body]
    if not parts or len(missing) == len(parts):
        return MISMATCH, missing[0] if missing else excerpt
    return (PARTIAL, missing[0]) if missing else (MATCH, None)


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(1e-9, abs(b) * TOLERANCE)


def _declared_scale(basis: Mapping[str, Any]) -> float:
    text = " ".join(str(v) for k, v in basis.items() if k.startswith("unit")).lower()
    return next((s for s, word in SCALES if word in text), 1.0)


def _component_sum(o: Mapping[str, Any]) -> float | None:
    """산식 재료의 합. 역할이나 부호를 코드가 모르면 None(추측해서 더하지 않는다)."""
    comps = (o.get("basis") or {}).get("components")
    if not isinstance(comps, list) or not comps or not all(isinstance(c, dict) for c in comps):
        return None
    total = 0.0
    for c in comps:
        value = c.get("val", c.get("value"))
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return None
        role = str(c.get("role") or "")
        flip = -1 if role.startswith("capex_") and o["metric"] == "fcf_ttm" else 1
        sign = ROLE_SIGN.get(re.sub(r"^(ocf|capex)_", "", role))
        if sign is None and str(c.get("sign") or "") in ("+", "-", "−"):
            sign = 1 if c["sign"] == "+" else -1
        if sign is None:
            return None
        total += flip * sign * value
    return total


def number_checks(o: Mapping[str, Any]) -> list[tuple[str, bool, str]]:
    """관측 하나에서 코드가 다시 셀 수 있는 것. (검사 이름, 맞는가, 설명)."""
    value, basis = o.get("value"), o.get("basis") or {}
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return []
    out = []
    original = basis.get("original_value")
    original = original if isinstance(original, (int, float)) and not isinstance(original, bool) else None
    total = _component_sum(o)
    if total is not None:
        want, scaled = original if original is not None else value, total * _declared_scale(basis)
        out.append(("산식 재료의 합", _close(scaled, want) or _close(total, want), f"재료 합 {scaled:,.6g} · 적힌 값 {want:,.6g}"))
    rate, currency = basis.get("fx_rate"), basis.get("original_currency")
    if original is not None and isinstance(rate, (int, float)) and rate and str(basis.get("fx_quote") or "").startswith(f"{currency} per USD"):
        out.append(("환율 환산", _close(original / rate, value), f"{original:,.6g} {currency} ÷ {rate} = {original / rate:,.6g} · 적힌 값 {value:,.6g}"))
    return out


def fcf_check(lookup: ObsLookup, company_id: str) -> tuple[str, bool, str] | None:
    """계산이 고르는 잉여현금흐름이 같은 기준일의 영업현금흐름 − 설비투자인가. 기준일이 다르면 견주지 않는다."""
    vals = {m: lookup.number(company_id, m) for m in ("fcf_ttm", "ocf_ttm", "capex_ttm")}
    if any(v is None for v, _ in vals.values()) or len({o["as_of"] for _, o in vals.values()}) != 1:
        return None
    fcf, ocf, capex = (vals[m][0] for m in ("fcf_ttm", "ocf_ttm", "capex_ttm"))
    return "잉여현금흐름 = 영업현금흐름 − 설비투자", _close(ocf - abs(capex), fcf), f"{ocf:,.6g} − {abs(capex):,.6g} = {ocf - abs(capex):,.6g} · 적힌 값 {fcf:,.6g}"


def check(slug: str, *, company_ids: list[str] | None = None, everything: bool = False) -> dict[str, Any]:
    """이번 실행에서 확정한 근거와 더한 관측을 대조한다. `everything` 이면 이어받은 것까지 본다."""
    ctx = engine.load_context(slug)
    created = (ctx.run.get("created_at") or "")[:10]
    sources = {s["source_id"]: s for s in ctx.sources.get("items", [])}
    originals = Originals()

    def mine(cid: str) -> bool:
        return not company_ids or cid in company_ids

    evidence = [e for e in ctx.evidence or [] if e.get("status") == "confirmed" and mine(e["company_id"])
                and (everything or (e.get("reviewed_at") or "") >= created)]
    excerpts = []
    for e in evidence:
        url = (sources.get(e["source_id"]) or {}).get("url")
        verdict, missing = excerpt_check(e["excerpt"], url, originals)
        excerpts.append({"evidence_id": e["evidence_id"], "verdict": verdict, "missing": missing, "locator": e.get("locator"), "url": url,
                         "sec": any(f"//{h}/" in (url or "") for h in SEC_HOSTS)})
    observations = [o for o in ctx.observations if mine(o["company_id"]) and (everything or (o.get("observed_at") or o["as_of"]) >= created)]
    numbers = [{"observation_id": o["observation_id"], "check": name, "ok": ok, "detail": detail}
               for o in observations for name, ok, detail in number_checks(o)]
    lookup = ObsLookup(ctx.observations)
    for cid in ctx.run["companies"]:
        row = fcf_check(lookup, cid) if mine(cid) else None
        if row:
            numbers.append({"observation_id": f"{cid} fcf_ttm", "check": row[0], "ok": row[1], "detail": row[2]})
    counted = {n["observation_id"] for n in numbers}
    return {"slug": slug, "scope": "전부" if everything else f"{created} 이후", "excerpts": excerpts, "numbers": numbers,
            "not_recomputed": [o["observation_id"] for o in observations if isinstance(o.get("value"), (int, float)) and o["observation_id"] not in counted]}


def render_text(data: dict[str, Any], *, limit: int = 60) -> str:
    ex, num = data["excerpts"], data["numbers"]
    by: dict[str, int] = {}
    for e in ex:
        by[e["verdict"]] = by.get(e["verdict"], 0) + 1
    bad = [n for n in num if not n["ok"]]
    out = [f"대조 범위: {data['scope']} (근거 {len(ex)}건, 다시 센 숫자 {len(num)}건)",
           "발췌: " + (" · ".join(f"{k} {v}" for k, v in sorted(by.items(), key=lambda kv: -kv[1])) or "대상 없음"),
           f"숫자: 맞음 {len(num) - len(bad)} · 확인 필요 {len(bad)} · 코드가 다시 셀 재료가 없음 {len(data['not_recomputed'])}"]
    todo = [f"- {e['evidence_id']} {e['verdict']}: 못 찾은 조각 「{(e['missing'] or '')[:100]}」 | {e['locator']} | {e['url']}"
            for e in ex if e["verdict"] in (MISMATCH, PARTIAL)]
    todo += [f"- {n['observation_id']} {n['check']}: {n['detail']}" for n in bad]
    if todo:
        out += ["", "## 어긋난 것", *todo[:limit]]
        if len(todo) > limit:
            out.append(f"- 이 밖에 {len(todo) - limit}건. --json 으로 전부 본다")
    # 원문이 없어 못 견준 것은 주소마다 한 줄로 묶는다. 한 번 저장하면 그 주소의 근거가 모두 대조된다.
    groups: dict[tuple[str, str], list[str]] = {}
    for e in ex:
        if e["verdict"] in (NO_FILE, UNREADABLE, NO_URL):
            command = "sec-get" if e["sec"] else "page-get"
            groups.setdefault((command if e["verdict"] == NO_FILE else e["verdict"], e["url"] or "-"), []).append(e["evidence_id"])
    if groups:
        out += ["", "## 원문이 없어 대조하지 못한 것 (앞의 명령으로 저장한 뒤 다시 돌린다)",
                *(f"- {how} {url} | {', '.join(ids)}" for (how, url), ids in sorted(groups.items())[:limit])]
        if len(groups) > limit:
            out.append(f"- 이 밖에 주소 {len(groups) - limit}곳. --json 으로 전부 본다")
    return "\n".join(out) + "\n"
