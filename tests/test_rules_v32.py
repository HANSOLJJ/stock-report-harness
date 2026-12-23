# 규칙 v3.2 — 여섯 계산(① C 칸, ② 채택 배수, ③ 고성장 하한, ④ 힘 × 몫, ⑥ 신규 상장, ⑨ FCF ÷ 매출)과 묶음 순위·미확인 폭을 잠그고 v3.1 결과가 그대로인지 본다
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from scorecard.aggregate import rank_companies  # noqa: E402
from scorecard.calc_f6 import compute_f6  # noqa: E402
from scorecard.calc_f9 import compute_f9  # noqa: E402
from scorecard.calc_layers import _f2_layer, _f3_layer, compute_f1_business, compute_f4_holdings  # noqa: E402
from scorecard.engine import compute, load_context  # noqa: E402
from scorecard.inputs import JudgmentLookup, ObsLookup  # noqa: E402
from scorecard.rules import load_rules  # noqa: E402
from scorecard.schema import SchemaError, validate_rules  # noqa: E402
from tests.test_calc_layers import AMAZON, RUN, business, comp, cp, holdings, judgment as f4_judgment, line, unit  # noqa: E402
from tests.test_rules_v30_calc import company, judgment, obs, run  # noqa: E402

V31 = load_rules("v3.1")
V32 = load_rules("v3.2")
RUN_ID = "ai-scorecard-2026-12-q3"


class RuleFileTest(unittest.TestCase):
    def test_only_the_declared_keys_differ_from_v31(self):
        a, b = V31.payload, V32.payload
        self.assertEqual(sorted(k for k in b if a.get(k) != b[k]), ["decisions", "factors", "note", "policies", "rule_version", "scoring"])
        self.assertEqual(sorted(k for k in b["factors"] if a["factors"][k] != b["factors"][k]), ["F1", "F2", "F3", "F4"])
        self.assertEqual(sorted(k for k in b["policies"] if a["policies"][k] != b["policies"][k]), ["f6", "f9"])
        tracks = b["policies"]["f6"]["tracks"]
        self.assertEqual([k for k in tracks if a["policies"]["f6"]["tracks"][k] != tracks[k]], ["listed_newly"])
        before = {d["id"]: d for d in a["decisions"]}
        self.assertEqual(sorted(d["id"] for d in b["decisions"] if before[d["id"]] != d), ["C-06", "C-24", "C-25"])
        # 사용자가 정한 값은 그대로다(2026-10-14 미확인 40%, 2026-10-19 정수 반올림)
        for key in ("unknown_share", "score_decimals", "moat_candidate_threshold", "moat_weak_threshold"):
            self.assertEqual(a["scoring"][key], b["scoring"][key], key)

    def reject(self, mutate, needle: str) -> None:
        p = copy.deepcopy(V32.payload)
        mutate(p)
        with self.assertRaises(SchemaError) as cm:
            validate_rules(p)
        self.assertIn(needle, str(cm.exception))

    def test_schema_rejects_bad_values(self):
        F, f9 = "factors", lambda p: p["policies"]["f9"]
        cases = (
            (lambda p: p[F]["F2"]["adoption"].update(max=4), "adoption"),
            (lambda p: p[F]["F2"]["adoption"].update(applies_to=["shipped"]), "applies_to"),
            (lambda p: p[F]["F3"]["acceleration"]["fast_growth"].update(floor=4), "fast_growth.floor"),   # 단계 c 상한 3 을 넘는다
            (lambda p: p[F]["F3"]["acceleration"]["fast_growth"].update(min_multiple=1), "min_multiple"),
            (lambda p: p[F]["F3"]["acceleration"]["fast_growth"].update(basis="monthly"), "fast_growth.basis"),
            (lambda p: p[F]["F4"]["field_strength"].update(share_full_at=0), "share_full_at"),
            (lambda p: f9(p).pop("g2_fcf_margin_curve"), "게이트 2"),
            (lambda p: f9(p).update(g2_fcf_negative=-8), "게이트 2"),
            (lambda p: f9(p)["g2_fcf_margin_curve"].update(anchors=[[0.1, 0], [0, -4]]), "g2_fcf_margin_curve"),
            (lambda p: p["scoring"]["meaningless_gap"].update(points=0), "meaningless_gap"),
            (lambda p: p["scoring"]["unknown_range"].update(shares=[0.5, 1]), "unknown_range"),
        )
        for mutate, needle in cases:
            with self.subTest(needle=needle):
                self.reject(mutate, needle)


class F1SubstituteTest(unittest.TestCase):
    def test_ships_unmeasured_sits_between_narrow_and_gap_remains(self):
        def c_points(value, rules):
            b = business("all", [comp("전체", "user_platform", ["online_stores", "third_party"]), comp("AWS", "cloud", ["aws"], "work")],
                         substitutes="gap_remains")
            b["inputs"]["substitutes"] = value
            return compute_f1_business(AMAZON, JudgmentLookup([f4_judgment(holdings()), b]), rules, RUN)["calc"]["businesses"]["all"]["C"]
        self.assertEqual([c_points(v, V32) for v in ("narrow", "ships_unmeasured", "unknown", "gap_remains", "no_substitute")], [0, 0.4, 0.8, 1, 2])
        self.assertNotIn("ships_unmeasured", V31.payload["factors"]["F1"]["parts"]["C"]["levels"])


class F2AdoptionTest(unittest.TestCase):
    def adaptation(self, rules, value="doubled", **inputs) -> tuple:
        _score, detail, _pending, warnings = _f2_layer(unit("F2", "layer_paths", "cloud", {"adaptation": value, "standards": [], **inputs}),
                                                       "cloud", rules, RUN["as_of"])
        return detail["adaptation"], detail["unknown_parts"], warnings

    def test_curve_points(self):
        for multiple, want in ((0, 3), (0.5, 3), (1, 3), (1.4142135, 3.5), (2, 4), (2.8284271, 4.5), (4, 5), (19.56, 5)):
            with self.subTest(multiple=multiple):
                self.assertAlmostEqual(self.adaptation(V32, adoption_multiple=multiple)[0], want, places=5)

    def test_no_cliff_at_two_times(self):
        below, above = (self.adaptation(V32, v, adoption_multiple=m)[0] for v, m in (("adopted", 1.99), ("doubled", 2.0)))
        self.assertLess(above - below, 0.01)
        self.assertEqual((self.adaptation(V31, "adopted", adoption_multiple=1.99)[0], self.adaptation(V31, adoption_multiple=2.0)[0]), (4, 5))

    def test_known_indicator_without_a_multiple(self):
        points, unknown, warnings = self.adaptation(V32, "adopted")
        self.assertAlmostEqual(points, 3.8)
        self.assertEqual(unknown, ["adoption_multiple"])
        self.assertIn("1년 배수 미확인", " ".join(warnings))

    def test_beta_none_unknown_stay_on_the_table(self):
        self.assertEqual([self.adaptation(V32, v)[0] for v in ("beta", "none", "unknown")], [2, 0, 2])


class F3FastGrowthTest(unittest.TestCase):
    def acc(self, rules, *, basis="yoy_quarter", **kw) -> tuple:
        inputs = cp(**kw)
        inputs["acceleration"]["basis"] = basis if kw.get("prior", 1.0) is not None else "none"
        _s, detail, _p, _w = _f3_layer(unit("F3", "layer_cp", "cloud", inputs), rules, RUN["as_of"])
        return detail["acceleration"], detail.get("fast_growth_floor_applied", False)

    def test_fast_grower_is_not_below_steady(self):
        self.assertEqual(self.acc(V32, prior=14.68, current=12.27), (3, True))
        self.assertEqual(self.acc(V31, prior=14.68, current=12.27), (0, False))

    def test_floor_edges(self):
        self.assertEqual(self.acc(V32, prior=3.0, current=2.0), (3, True), "정확히 2배면 든다")
        self.assertEqual(self.acc(V32, prior=3.0, current=1.99), (0, False))
        self.assertEqual(self.acc(V32, prior=2.0, current=3.0), (6, False), "빨라지는 회사의 점수는 그대로")

    def test_other_basis_and_delay_get_no_floor(self):
        self.assertEqual(self.acc(V32, basis="consecutive_equal", prior=3.0, current=2.5), (0, False))
        self.assertEqual(self.acc(V32, prior=3.0, current=2.5, delayed="yes")[0], 0, "출시 지연은 감속이다")
        self.assertEqual(self.acc(V32, prior=None, current=None)[0], 2.4, "자료 없음은 그대로 40%")


class F4FieldStrengthTest(unittest.TestCase):
    def strength(self, rules, non_ai: float, margin=0.4, source="segment") -> dict:
        h = holdings(non_ai_margin=margin, non_ai_margin_source=source)
        h["revenue_lines"] = [line("ads", "user_platform", non_ai), line("aws", "cloud", 100 - non_ai, "no")]
        return compute_f4_holdings(AMAZON, JudgmentLookup([f4_judgment(h)]), rules)["calc"]

    def test_scaled_by_non_ai_share(self):
        for non_ai, want in ((8, 0.4), (40, 2), (80, 4), (100, 4)):
            with self.subTest(non_ai=non_ai):
                self.assertAlmostEqual(self.strength(V32, non_ai)["field_strength"], want)
        self.assertEqual(self.strength(V31, 8)["field_strength"], 4)

    def test_same_scale_for_segment_and_company_margin(self):
        self.assertEqual(self.strength(V32, 40)["field_strength"], self.strength(V32, 40, source="company")["field_strength"])

    def test_no_non_ai_business_is_still_zero(self):
        self.assertEqual(self.strength(V32, 0, margin="not_applicable", source="not_applicable")["field_strength"], 0)


class F6NewlyListedTest(unittest.TestCase):
    def f6(self, rules, *, ni_basis="ttm", net_income=-50.0) -> dict:
        items = [obs("market_cap", 1000.0), obs("net_cash", 0.0),
                 obs("net_income_ttm", net_income, basis={"ownership_scope": "parent_attributable", "period_basis": ni_basis}),
                 obs("revenue_ttm", 30.0, basis={"period_basis": "quarterly_yoy"}),
                 obs("revenue_ttm_prior", 20.0, basis={"period_basis": "quarterly_yoy"}),
                 obs("revenue_ttm_full", 100.0, basis={"period_basis": "ttm"})]
        return compute_f6(company(), ObsLookup(items), JudgmentLookup([]), rules, run(rules.version))

    def test_loss_is_seen_like_other_listed_companies(self):
        r = self.f6(V32)
        self.assertEqual((r["calc"]["track"], sorted(r["calc"]["parameters"]), r["calc"]["parameters"]["P1"]["score"]), ("listed_newly", ["P1", "P2"], -12))
        self.assertTrue(r["calc"]["parameters_not_in_track"]["P3"]["absorbed"])
        self.assertEqual(sorted(self.f6(V31)["calc"]["parameters"]), ["P2", "P3"])

    def test_profit_uses_quarterly_growth(self):
        p1 = self.f6(V32, net_income=50.0)["calc"]["parameters"]["P1"]   # PER 20 ÷ 성장 50% = 0.4 → 0
        self.assertEqual((p1["value"], p1["score"]), (0.4, 0))

    def test_quarterly_income_is_refused(self):
        for basis in ("quarterly_yoy", None):
            with self.subTest(basis=basis):
                r = self.f6(V32, ni_basis=basis)
                self.assertEqual((r["status"], r["score"]), ("pending_data", None))
                self.assertIn("최근 1년(ttm) 순이익만", r["pending"]["message"])


class F9FcfMarginTest(unittest.TestCase):
    def f9(self, fcf, *extra: dict, rules=V32, revenue=100e9, fcf_basis="ttm", rev_basis="ttm", trend="unknown") -> dict:
        gi = {"fcf_trend": trend, "bep_retreat": "no", "buffer_erosion": "no", "direction_A": "unknown", "direction_B": "unknown",
              "coverage_comparable": "yes"}
        items = [obs("operating_margin_ttm", 0.1), obs("fcf_ttm", fcf, basis={"period_basis": fcf_basis}), obs("cash", 1e15),
                 obs("contracted_revenue", 10e9), obs("offbalance_B", 10e9)]
        if revenue is not None:
            items.append(obs("revenue_ttm", revenue, basis={"period_basis": rev_basis}))
        return compute_f9(company(), ObsLookup([*items, *extra]), JudgmentLookup([judgment("F9", "gate_inputs", gi)]), rules, run(rules.version))

    def test_curve_points_through_the_gate(self):
        for fcf, want in ((30e9, 0), (10e9, 0), (5e9, -2), (0.0, -4), (-10e9, -6), (-20e9, -8), (-60e9, -8)):
            with self.subTest(fcf=fcf):
                r = self.f9(fcf)
                self.assertEqual((r["status"], r["score"]), ("ok", want))
                gates = [p["gate"] for p in r["calc"]["path"]]
                self.assertEqual("G3" in gates, fcf < 0, "적자일 때만 게이트 3·4 로 간다")

    def test_trend_judgment_does_not_move_the_score(self):
        self.assertEqual({self.f9(5e9, trend=t)["score"] for t in ("stable", "deteriorating", "unknown")}, {-2})
        self.assertEqual([self.f9(5e9, trend=t, rules=V31)["score"] for t in ("stable", "deteriorating", "unknown")], [0, -4, None])

    def test_twelve_month_revenue_is_read_first(self):
        full = obs("revenue_ttm_full", 400e9, basis={"period_basis": "ttm"})
        r = self.f9(-40e9, full, revenue=100e9, rev_basis="quarterly_yoy")   # −40 ÷ 400 = −10% → −6
        self.assertEqual(r["score"], -6)
        self.assertIn("acme.revenue_ttm_full.t", r["observation_ids"])

    def test_missing_or_mismatched_revenue_is_pending_not_zero(self):
        for kw, needle in (({"revenue": None}, "매출 관측이 없다"), ({"revenue": 0.0}, "0 이하"), ({"rev_basis": "quarterly_yoy"}, "다르다")):
            with self.subTest(needle=needle):
                r = self.f9(5e9, **kw)
                self.assertEqual((r["status"], r["score"]), ("pending_data", None))
                self.assertIn(needle, r["pending"]["message"])


class RankGroupTest(unittest.TestCase):
    def rank(self, totals: list, gap) -> list[dict]:
        rows = [{"company_id": f"c{i}", "display_name": f"c{i}", "moat": 0, "trap": 0, "total": t, "complete": True, "reference": False,
                 "pending": [], "rank": None} for i, t in enumerate(totals)]
        return rank_companies(rows, meaningless_gap=gap)["ranking"]

    def test_group_breaks_only_at_a_real_gap(self):
        rows = self.rank([44, 41, 36, 26, 25, 24, 20], 4)
        self.assertEqual([r["rank_group"] for r in rows], [1, 1, 2, 3, 3, 3, 4], "차이 3 은 묶고 정확히 4 는 가른다")
        self.assertEqual([r["rank"] for r in rows], [1, 2, 3, 4, 5, 6, 7], "순위는 그대로다")

    def test_rules_without_the_gap_carry_no_group(self):
        self.assertNotIn("rank_group", self.rank([44, 41], None)[0])


class WholeRunTest(unittest.TestCase):
    """확인된 12월 실행의 입력에 v3.2 를 메모리에서만 댄다. 저장된 결과는 v3.1 로 그대로 재현된다(test_approved_runs_recompute)."""

    @classmethod
    def setUpClass(cls):
        cls.ctx = load_context(RUN_ID)
        cls.old = compute(cls.ctx)
        ctx = copy.copy(cls.ctx)
        ctx.rules = V32
        cls.before = copy.deepcopy(V32.payload)
        cls.new = compute(ctx)

    def test_every_company_still_has_a_score(self):
        self.assertEqual(self.new["population"]["incomplete"], [])

    def test_unknown_range_brackets_the_total_and_leaves_the_rules_alone(self):
        for c in self.new["companies"]:
            with self.subTest(company=c["company_id"]):
                self.assertLessEqual(c["unknown_range"]["low"], c["total"])
                self.assertGreaterEqual(c["unknown_range"]["high"], c["total"])
        self.assertTrue(any(c["unknown_range"]["high"] - c["unknown_range"]["low"] > 10 for c in self.new["companies"]))
        self.assertEqual(V32.payload, self.before)

    def test_v31_results_carry_no_new_keys(self):
        self.assertFalse(any("unknown_range" in c or "rank_group" in c for c in self.old["companies"]))
        self.assertFalse(any("rank_group" in r for r in self.old["ranking"]))


if __name__ == "__main__":
    unittest.main()
