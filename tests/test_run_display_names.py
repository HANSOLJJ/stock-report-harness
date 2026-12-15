# 실행별 표시 이름(run.json display_names, 2026-10-12 사용자 지시): 덮어쓰기·검증·키가 없는 실행의 불변을 잠근다
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from scorecard import engine  # noqa: E402
from scorecard.schema import SchemaError, validate_run  # noqa: E402

RUN = json.loads((ROOT / "output" / "ai-scorecard-2026-10-rejudge" / "run.json").read_text(encoding="utf-8"))


class CompaniesForRunTest(unittest.TestCase):
    def test_override_changes_only_that_name(self):
        run = {**RUN, "display_names": {"spacex-xai": "SpaceX"}}
        got = engine.companies_for_run(run)
        base = engine.load_companies()
        self.assertEqual(got["spacex-xai"]["display_name"], "SpaceX")
        self.assertEqual({k: v for k, v in got["spacex-xai"].items() if k != "display_name"},
                         {k: v for k, v in base["spacex-xai"].items() if k != "display_name"})
        self.assertEqual(got["nvidia"], base["nvidia"])
        self.assertEqual(base["spacex-xai"]["display_name"], "SpaceX + xAI", "공유 목록은 바뀌지 않는다")

    def test_runs_without_the_key_are_unchanged(self):
        # 상장 이력이 있는 회사(Anthropic, 2026-11-20 상장)는 상장 뒤 날짜의 실행에서만 지금 값과 같다.
        after_listing = {**RUN, "as_of": "2026-12-15", "price_as_of": "2026-12-14"}
        self.assertEqual(engine.companies_for_run(after_listing), engine.load_companies())

    def test_unknown_company_is_refused(self):
        with self.assertRaisesRegex(SchemaError, "알 수 없는 기업"):
            engine.companies_for_run({**RUN, "display_names": {"no-such": "X"}})


class ListingHistoryTest(unittest.TestCase):
    """2026-12-15 Anthropic 상장: 가격 기준일이 상장일보다 앞선 실행은 상장 전 값으로 읽는다(확인된 옛 실행의 재현)."""

    def test_run_before_listing_reads_pre_listing_values(self):
        got = engine.companies_for_run(RUN)   # rejudge, 가격 기준일 2026-10 초
        now = engine.load_companies()["anthropic"]
        self.assertFalse(got["anthropic"]["listed"])
        self.assertIsNone(got["anthropic"]["ticker"])
        self.assertEqual(got["anthropic"]["share_basis"], "private")
        self.assertEqual(got["anthropic"]["scope"], now["before_listing"]["scope"])
        self.assertEqual(got["nvidia"], engine.load_companies()["nvidia"], "상장 이력이 없는 회사는 그대로다")

    def test_boundary_is_the_listing_date(self):
        on = engine.companies_for_run({**RUN, "as_of": "2026-11-20", "price_as_of": "2026-11-20"})
        before = engine.companies_for_run({**RUN, "as_of": "2026-11-20", "price_as_of": "2026-11-19"})
        self.assertTrue(on["anthropic"]["listed"])
        self.assertEqual(on["anthropic"]["ticker"], "ANT")
        self.assertFalse(before["anthropic"]["listed"], "가격 기준일이 상장 전날이면 상장 전 값")

    def test_schema_requires_both_keys_and_consistent_values(self):
        from scorecard.schema import validate_companies
        payload = json.loads((ROOT / "scorecard" / "companies.json").read_text(encoding="utf-8"))
        idx = next(i for i, c in enumerate(payload["companies"]) if c["company_id"] == "anthropic")
        cases = [
            (lambda c: c.pop("before_listing"), "함께 둔다"),
            (lambda c: c.__setitem__("listed", False), "지금 값 listed 는 true"),
            (lambda c: c["before_listing"].__setitem__("listed", True), "before_listing.listed 는 false"),
            (lambda c: c["before_listing"].pop("scope"), "키는"),
            (lambda c: c.__setitem__("listed_since", "2026/11/20"), "listed_since"),
        ]
        for mutate, message in cases:
            bad = copy.deepcopy(payload)
            mutate(bad["companies"][idx])
            with self.subTest(message=message), self.assertRaisesRegex(SchemaError, message):
                validate_companies(bad)
        validate_companies(payload)   # 지금 레지스트리는 통과한다


class StructuralRouteByObservationDateTest(unittest.TestCase):
    """상장 전 날짜의 '비상장이라 공시 의무 없음' 관측은 상장 뒤 실행에서도 유효하고, 상장 뒤 날짜면 막힌다."""

    def check(self, as_of):
        from scorecard.rules import load_rules
        from scorecard.schema import validate_observations
        item = {"observation_id": "anthropic.cash.t", "company_id": "anthropic", "metric": "cash", "value": None,
                "unit": "USD", "as_of": as_of, "kind": "actual", "source_id": "SRC-X", "status": "not_disclosed",
                "missing_type": "not_disclosed_confirmed", "basis": {}}
        payload = {"schema": "scorecard.observations/1", "run_id": "x", "items": [item]}
        validate_observations(payload, engine.load_companies(), missing_policy=load_rules("v3.1").payload["policies"]["missing_types"])

    def test_before_listing_passes(self):
        self.check("2026-10-27")

    def test_after_listing_is_refused(self):
        with self.assertRaisesRegex(SchemaError, "listed=True"):
            self.check("2026-11-20")


class DropListedF6Test(unittest.TestCase):
    """이전 실행을 이어받을 때 상장한 회사의 비상장 ⑥ 수동 판단만 옮기지 않는다."""

    def test_only_listed_f6_score_is_dropped(self):
        from scorecard import stages
        registry = {"anthropic": {"listed": True}, "openai": {"listed": False}}
        items = [{"judgment_id": "anthropic.F6", "company_id": "anthropic", "factor": "F6", "kind": "score"},
                 {"judgment_id": "openai.F6", "company_id": "openai", "factor": "F6", "kind": "score"},
                 {"judgment_id": "anthropic.F5", "company_id": "anthropic", "factor": "F5", "kind": "alliance"}]
        payload = {"items": copy.deepcopy(items)}
        note = stages._drop_listed_f6_judgments(payload, registry)
        self.assertEqual([j["judgment_id"] for j in payload["items"]], ["openai.F6", "anthropic.F5"])
        self.assertIn("anthropic.F6", note)
        payload = {"items": copy.deepcopy(items[1:])}
        self.assertIsNone(stages._drop_listed_f6_judgments(payload, registry), "빠진 것이 없으면 문장도 없다")


class ValidateRunTest(unittest.TestCase):
    def test_shape_and_scope(self):
        ok = copy.deepcopy(RUN)
        ok["display_names"] = {"spacex-xai": "SpaceX"}
        self.assertIs(validate_run(ok), ok)
        for bad, pattern in (({"spacex-xai": ""}, "비어 있지 않은"), ({"spacex-xai": 3}, "비어 있지 않은"), (["SpaceX"], "비어 있지 않은"),
                             ({"no-such": "X"}, "실행 대상이 아닌")):
            run = copy.deepcopy(RUN)
            run["display_names"] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(SchemaError, pattern):
                validate_run(run)


if __name__ == "__main__":
    unittest.main()
