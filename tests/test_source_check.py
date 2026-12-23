# 발췌·숫자 대조(check)와 본문 저장(page-get): 걸려야 하는 것이 걸리고, 못 본 것을 맞다고 하지 않는지 잠근다(네트워크 금지)
from __future__ import annotations

import copy
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["SCORECARD_DOTENV"] = ""

import scorecard_cli  # noqa: E402
from scorecard import evidence_lib, source_check  # noqa: E402
from scorecard.collect_filings import PAGE_USER_AGENT, page_get  # noqa: E402
from scorecard.inputs import ObsLookup  # noqa: E402

URL = "https://example.com/news/q3-results"
PAGE = b"""<html><head><style>.x{width:31.6%}</style><script>var t="hidden 999";</script></head><body><h1>Q3 results</h1>
<p>Net revenue in 2025 increased by <b>31.6%</b> from 2024, the company&#8217;s best year.</p>
<table><tr><td>Azure</td><td>$ 22,384</td><td>$ 24,129</td></tr></table><p>Quarter ended December 27, 2025.</p></body></html>"""


class DataRoot(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, evidence_lib, "DATA_ROOT", evidence_lib.DATA_ROOT)
        evidence_lib.DATA_ROOT = Path(tmp.name)
        self.calls: list[tuple[str, str]] = []

    def fetch(self, url: str, *, user_agent: str, **kw: object) -> bytes:
        self.calls.append((url, user_agent))
        return PAGE


class PageGetTest(DataRoot):
    def test_saves_once_and_sends_no_contact(self):
        os.environ["SEC_UA"] = "Test User test@example.com"
        self.addCleanup(os.environ.pop, "SEC_UA", None)
        first = page_get(URL + "#part", fetch=self.fetch, now="2026-12-23T00:00:00Z")
        self.assertEqual((first["cached"], page_get(URL, fetch=self.fetch)["cached"]), (False, True))
        self.assertEqual(self.calls, [(URL + "#part", PAGE_USER_AGENT)])
        self.assertNotIn("@", PAGE_USER_AGENT)
        self.assertNotIn("Mozilla", PAGE_USER_AGENT)
        self.assertEqual(Path(first["path"]).read_bytes(), PAGE)

    def test_browser_text_goes_in_from_a_file(self):
        saved = evidence_lib.DATA_ROOT / "read.txt"
        saved.write_text("본문 Net revenue 31.6%", encoding="utf-8")
        url = "https://www.reuters.com/technology/some-story"
        with self.assertRaisesRegex(ValueError, "--from-file"):
            page_get(url, fetch=self.fetch)
        page_get(url, from_file=saved, fetch=self.fetch)
        self.assertEqual(self.calls, [])
        self.assertEqual(source_check.excerpt_check("Net revenue 31.6%", url, source_check.Originals())[0], source_check.MATCH)

    def test_cli_takes_many_and_keeps_going_after_a_failure(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(page_get.__kwdefaults__, fetch=self.fetch), redirect_stdout(out), redirect_stderr(err):
            code = scorecard_cli.main(["page-get", URL, "https://www.sec.gov/Archives/a.htm", "https://example.com/two"])
        self.assertEqual(code, 1)
        self.assertEqual([u for u, _ in self.calls], [URL, "https://example.com/two"])
        self.assertIn("sec-get", err.getvalue())
        originals = source_check.Originals()
        self.assertTrue(originals.find(URL) and originals.find("https://example.com/two"))

    def test_refuses_sec_relay_and_empty(self):
        for url, why in (("https://www.sec.gov/Archives/a.htm", "sec-get"), ("https://news.google.com/rss/articles/CBMiabc", "중계 주소"),
                         ("ftp://example.com/a", "http")):
            with self.assertRaisesRegex(ValueError, why):
                page_get(url, fetch=self.fetch)
        with self.assertRaisesRegex(ValueError, "빈 본문"):
            page_get(URL, fetch=lambda *a, **k: b"")
        self.assertEqual(self.calls, [])


class ExcerptTest(DataRoot):
    def setUp(self) -> None:
        super().setUp()
        page_get(URL, fetch=self.fetch)
        self.originals = source_check.Originals()

    def verdict(self, excerpt: str, url: str | None = URL) -> tuple[str, str | None]:
        return source_check.excerpt_check(excerpt, url, self.originals)

    def test_same_words_match_through_markup(self):
        for text in ("Net revenue in 2025 increased by 31.6% from 2024, the company's best year.", "Azure $22,384 $24,129",
                     "Net revenue in 2025 … Quarter ended December 27,2025"):
            self.assertEqual(self.verdict(text), (source_check.MATCH, None), text)

    def test_changed_number_word_or_boundary_is_caught(self):
        for text in ("Net revenue in 2025 increased by 3.16% from 2024", "Net revenue in 2025 increased by 316% from 2024",
                     "Azure $22,834 $24,129", "Azure 2,238,424,129", "Gross revenue in 2025", "hidden 999"):
            self.assertEqual(self.verdict(text)[0], source_check.MISMATCH, text)

    def test_one_wrong_piece_is_named(self):
        self.assertEqual(self.verdict("Net revenue in 2025 increased by 31.6% … Azure $99,999 $24,129"),
                         (source_check.PARTIAL, "Azure $99,999 $24,129"))

    def test_what_was_not_read_is_never_a_match(self):
        self.assertEqual(self.verdict("Net revenue", "https://example.com/other")[0], source_check.NO_FILE)
        self.assertEqual(self.verdict("Net revenue", None)[0], source_check.NO_URL)
        self.assertEqual(self.verdict("…")[0], source_check.MISMATCH)
        page_get("https://example.com/a.pdf", fetch=lambda *a, **k: b"%PDF-1.7 Net revenue")
        self.originals = source_check.Originals()
        self.assertEqual(self.verdict("Net revenue", "https://example.com/a.pdf")[0], source_check.UNREADABLE)


def obs(value: float, basis: dict, metric: str = "revenue_ttm") -> dict:
    return {"observation_id": f"x.{metric}", "company_id": "x", "metric": metric, "value": value, "status": "verified",
            "as_of": "2026-09-30", "basis": basis}


class NumberTest(unittest.TestCase):
    TTM = [{"role": "curr_ytd", "val": 300}, {"role": "prior_fy", "val": 350}, {"role": "prior_ytd", "val": 250}]

    def ok(self, o: dict) -> list[tuple[str, bool]]:
        return [(name, good) for name, good, _ in source_check.number_checks(o)]

    def test_ttm_sum_follows_every_part(self):
        self.assertEqual(self.ok(obs(400, {"components": self.TTM})), [("산식 재료의 합", True)])
        for i in range(3):
            parts = copy.deepcopy(self.TTM)
            parts[i]["val"] += 10
            self.assertEqual(self.ok(obs(400, {"components": parts})), [("산식 재료의 합", False)], i)

    def test_unknown_role_or_missing_value_is_not_counted(self):
        self.assertEqual(self.ok(obs(400, {"components": [*self.TTM, {"role": "adjustment", "val": 0}]})), [])
        self.assertEqual(self.ok(obs(400, {"components": [{"role": "fy", "val": None}]})), [])
        self.assertEqual(self.ok(obs(400, {"components": [{"name": "현금", "value": 400}]})), [])

    def test_unit_scale_must_be_declared(self):
        basis = {"components": [{"role": "fy", "val": 4}], "original_value": 4000, "original_currency": "TWD"}
        self.assertEqual(self.ok(obs(400, basis)), [("산식 재료의 합", False)])
        self.assertEqual(self.ok(obs(400, {**basis, "unit": "NT$ thousand"})), [("산식 재료의 합", True)])

    def test_exchange_rate(self):
        basis = {"original_value": 3137.0, "original_currency": "TWD", "fx_rate": 31.37, "fx_quote": "TWD per USD"}
        self.assertEqual(self.ok(obs(100, basis)), [("환율 환산", True)])
        self.assertEqual(self.ok(obs(101, basis)), [("환율 환산", False)])
        self.assertEqual(self.ok(obs(100, {**basis, "fx_quote": "USD per TWD"})), [])

    def test_free_cash_flow_needs_the_same_date(self):
        rows = [obs(60, {}, "fcf_ttm"), obs(100, {}, "ocf_ttm"), obs(40, {}, "capex_ttm")]
        self.assertTrue(source_check.fcf_check(ObsLookup(rows), "x")[1])
        rows[0]["value"] = 61
        self.assertFalse(source_check.fcf_check(ObsLookup(rows), "x")[1])
        rows[2]["as_of"] = "2026-06-30"
        self.assertIsNone(source_check.fcf_check(ObsLookup(rows), "x"))


class CheckRunTest(DataRoot):
    def test_scope_grouping_and_text(self):
        page_get(URL, fetch=self.fetch)

        def ev(n: int, sid: str, excerpt: str, day: str = "2026-12-20", status: str = "confirmed") -> dict:
            return {"evidence_id": f"EV-x-{n:03d}", "company_id": "x", "source_id": sid, "excerpt": excerpt, "reviewed_at": day,
                    "status": status, "locator": "본문"}
        ctx = SimpleNamespace(
            run={"created_at": "2026-12-15", "companies": ["x"]},
            sources={"items": [{"source_id": "A", "url": URL}, {"source_id": "B", "url": "https://example.com/none"},
                               {"source_id": "C", "url": "https://www.sec.gov/Archives/none.htm"}]},
            evidence=[ev(1, "A", "Azure $22,384"), ev(2, "A", "Azure $1"), ev(3, "B", "a"), ev(4, "B", "b"), ev(5, "C", "c"),
                      ev(6, "A", "없는 문장", "2026-12-01"), ev(7, "A", "없는 문장", status="candidate")],
            observations=[obs(400, {"components": NumberTest.TTM}), {**obs(1, {"components": NumberTest.TTM}), "as_of": "2026-12-20"}])
        with mock.patch.object(source_check.engine, "load_context", return_value=ctx):
            data = source_check.check("run")
            everything = source_check.check("run", everything=True)
            none = source_check.check("run", company_ids=["y"])
        self.assertEqual([e["verdict"] for e in data["excerpts"]], ["일치", "불일치", *["저장된 원문 없음"] * 3])
        self.assertEqual([n["ok"] for n in data["numbers"]], [False])
        self.assertEqual((len(everything["excerpts"]), len(everything["numbers"])), (6, 2))
        self.assertEqual((none["excerpts"], none["numbers"]), ([], []))
        text = source_check.render_text(data)
        self.assertIn("EV-x-002 불일치", text)
        self.assertNotIn("EV-x-001", text)
        self.assertIn("page-get https://example.com/none | EV-x-003, EV-x-004", text)
        self.assertIn("sec-get https://www.sec.gov/Archives/none.htm | EV-x-005", text)
        json.dumps(data, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
