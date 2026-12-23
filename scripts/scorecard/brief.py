# 한 회사(와 항목)의 판단·점수·관측·근거·트리거·규칙 절만 추려 한 번에 읽을 글로 내는 요약기
"""2026-12-23. 판단·리뷰 세션이 수 MB 짜리 judgments·observations·evidence JSON 을 여러 번 뒤지느라 토큰을 썼다. 이 요약은 읽기만 하고
입력·점수를 바꾸지 않는다. 판단 문장과 숫자는 줄이지 않고 그대로 옮긴다. 발췌는 이번 실행에서 확정한 근거만 싣고 옛 근거는 제목 한 줄로
적는다(`excerpts=True` 면 전부). 수정 이력은 싣지 않고, 이번 실행 전에 들어와 인용되지 않은 근거는 건수만 적는다."""
from __future__ import annotations

import json
import re
from typing import Any

from . import engine
from .inputs import ObsLookup
from .schema import FACTOR_IDS, SchemaError, judgment_evidence_ids

RULES_DOC = engine.ROOT / "docs" / "scorecard" / "rules.md"
DIRECTIONS = (("evidence", "판정"), ("evidence_up", "올릴 근거"), ("evidence_down", "내릴 근거"))


def _compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def rule_section(factor: str, version: str) -> str:
    """rules.md 3·4절에서 항목 하나의 절. 문서의 규칙 버전이 실행과 다르면 다른 규칙으로 판단하게 되므로 내지 않는다."""
    text = RULES_DOC.read_text(encoding="utf-8")
    m = re.search(r"\bv\d+\.\d+\b", text)
    if not m or m.group(0) != version:
        raise SchemaError(f"rules.md 는 규칙 {m.group(0) if m else '버전 없음'} 을 적는다. 이 실행의 규칙은 {version} 이다")
    mark = "①②③④⑤⑥⑦⑧⑨"[int(factor[1]) - 1]
    m = re.search(rf"(?ms)^### {mark} .*?(?=^#{{2,3}} |\Z)", text)
    if not m:
        raise SchemaError(f"rules.md 에 {mark} 절이 없다")
    return m.group(0).rstrip()


def _judgment_lines(j: dict[str, Any]) -> list[str]:
    unit = j.get("layer") or j.get("business")
    out = [f"### 판단 {j['judgment_id']}" + (f" ({unit})" if unit else "") + f" — {j['status']}, 검토 {j['reviewed_at']}",
           f"입력: {_compact(j['inputs'])}"]
    if j.get("score") is not None:
        out.append(f"점수 입력: {j['score']}")
    for key, label in DIRECTIONS:
        if j.get(key):
            out += [f"{label}:", *(f"- {line}" for line in j[key])]
    if j.get("counter_evidence"):
        out += ["반대 근거:", *(f"- {line}" for line in j["counter_evidence"])]
    if j.get("reconfirmed"):
        out.append(f"마지막 재확인: {_compact(j['reconfirmed'][-1])}")
    return out


def _obs_line(o: dict[str, Any]) -> str:
    basis = o.get("basis") or {}
    period = o.get("period") or {}
    when = f"{period['start']}~{period['end']}" if period.get("start") and period.get("end") else o["as_of"]
    more = [f"{k}={basis[k]}" for k in ("period_basis", "currency", "formula", "location") if isinstance(basis.get(k), str)]
    return f"- {o['metric']} = {_compact(o['value'])} {o['unit']} | {when} | {o['status']} | {o['source_id']} | {o['observation_id']}" + (
        f" | {', '.join(more)}" if more else "")


def render(slug: str, company_ids: list[str], *, factors: list[str] | None = None, with_rules: bool = False, excerpts: bool = False) -> str:
    """회사를 여럿 주면 같은 항목을 나란히 읽을 수 있게 이어 붙인다. 규칙 절은 맨 앞에 한 번만 싣는다."""
    ctx = engine.load_context(slug)
    unknown = [c for c in company_ids if c not in ctx.run["companies"]]
    if unknown:
        raise SchemaError(f"{slug} 에 없는 기업: {', '.join(unknown)} — {', '.join(ctx.run['companies'])}")
    bad = [f for f in factors or [] if f not in FACTOR_IDS]
    if bad:
        raise SchemaError(f"항목은 F1~F9: {', '.join(bad)}")
    results = engine.load_results(slug) if engine.results_path(slug).is_file() else None
    rules = [rule_section(f, ctx.run["rule_version"]) for f in factors or FACTOR_IDS] if with_rules else []
    return "\n\n".join([*rules, *(_company(ctx, results, cid, factors, excerpts) for cid in company_ids)]) + "\n"


def _company(ctx: Any, results: dict[str, Any] | None, company_id: str, factors: list[str] | None, excerpts: bool) -> str:
    from .validate import cited_ids

    wanted = list(factors or FACTOR_IDS)
    company = next((c for c in (results or {}).get("companies", []) if c["company_id"] == company_id), None)
    stale = company is not None and any(results["input_hashes"].get(k) != ctx.hashes.get(k) for k in ("observations", "judgments"))
    sources = {s["source_id"]: s for s in ctx.sources.get("items", [])}
    evidence = {e["evidence_id"]: e for e in ctx.evidence or []}
    obs_by_id = {o["observation_id"]: o for o in ctx.observations}
    lookup = ObsLookup(ctx.observations)
    created = (ctx.run.get("created_at") or "")[:10]

    out = [f"# {ctx.companies[company_id]['display_name']} ({company_id}) — {ctx.slug}",
           f"기준일 {ctx.run['as_of']} · 가격 {ctx.run.get('price_as_of')} · 규칙 {ctx.run['rule_version']}"
           + (f" · 총점 {company['total']} ({company.get('rank')}위)" if company else " · 계산 전")]
    if stale:
        out.append("주의: 아래 점수는 지금 입력으로 계산한 것이 아니다. calculate 를 다시 돌려야 한다")
    shown: set[str] = set()
    for f in wanted:
        out += ["", f"## {f} {ctx.rules.payload['factors'][f]['label']}"]
        res = company["factors"][f] if company else None
        if res:
            out.append(f"점수 {res['score']} ({res['status']}, {res['basis']})")
            out += [f"- 경고: {w}" for w in res["warnings"]]
            if res.get("pending"):
                out.append(f"- 대기: {_compact(res['pending'])}")
        cited: set[str] = set()
        for j in (x for x in ctx.judgments if x["company_id"] == company_id and x["factor"] == f):
            out += _judgment_lines(j)
            cited |= judgment_evidence_ids(j) | {e for k, _ in DIRECTIONS for line in j.get(k) or [] for e in cited_ids(line)}
        ids = (res or {}).get("observation_ids") or []
        if ids:
            out += ["### 계산에 쓴 관측", *(_obs_line(obs_by_id[i]) for i in ids if i in obs_by_id)]
        touching = {e["evidence_id"] for e in evidence.values() if e["company_id"] == company_id and f in e["factors"]}
        fresh = {i for i in touching | cited if i in evidence and created and (evidence[i].get("reviewed_at") or "") >= created}
        rows = [evidence[i] for i in sorted(cited | fresh) if i in evidence]
        if rows:
            out.append("### 근거")
        for e in rows:
            tag = "인용" if e["evidence_id"] in cited else "이번 실행에서 확정, 아직 인용 안 함"
            published = (e["published_at_utc"] or "게시일 없음")[:10]   # 2026-12-23: 게시일이 빈 이어받은 공시 근거가 있다
            if e["evidence_id"] in shown:
                out.append(f"- {e['evidence_id']} ({tag}) 위에 적었다")
                continue
            shown.add(e["evidence_id"])
            if not (excerpts or e["evidence_id"] in fresh or e["status"] != "confirmed"):
                out.append(f"- {e['evidence_id']} ({tag}, {published}) {e['title']}")
                continue
            out += [f"- {e['evidence_id']} ({tag}, {e['status']}, {published}) {e['title']}",
                    f"  발췌: {' '.join(e['excerpt'].split())}",
                    f"  위치: {e.get('locator')} | {(sources.get(e['source_id']) or {}).get('url')}"]
        rest = len(touching - cited - fresh)
        if rest:
            out.append(f"- 이 밖에 이번 실행 전에 들어온 인용되지 않은 근거 {rest}건은 싣지 않았다")
        trg = [t for t in ctx.triggers or [] if t["company_id"] == company_id and f in t["factors"] and t["status"] in ("watching", "fired")]
        if trg:
            out += ["### 트리거", *(f"- {t['trigger_id']} ({t['status']}, 기한 {t['deadline']}) {t['condition']} → {t['recheck']['what']}" for t in trg)]
    if not factors:
        used = {o for x in (company or {"factors": {}})["factors"].values() for o in x["observation_ids"]}
        metrics = sorted({o["metric"] for o in ctx.observations if o["company_id"] == company_id})
        latest = [lookup.get(company_id, m) for m in metrics]
        others = [o for o in latest if o and o["observation_id"] not in used and o["value"] is not None]
        out += ["", "## 그 밖의 관측 (지표마다 계산이 고르는 값 하나)", *(_obs_line(o) for o in others)]
    return "\n".join(out)
