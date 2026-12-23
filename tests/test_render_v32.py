# 규칙 v3.2 화면 표시(묶음·미확인 폭 표, 새 계산의 산식 줄과 방법 절)를 잠그고 v3.1 실행에는 나오지 않는지 본다
from __future__ import annotations

import copy
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from report_contract_lib import read_markdown  # noqa: E402
from scorecard import render_common as rc  # noqa: E402
from scorecard.engine import compute, load_context, run_dir  # noqa: E402
from scorecard.render_html import load_availability, render_document, render_kpis  # noqa: E402
from scorecard.render_md import render_draft  # noqa: E402
from scorecard.rules import load_rules  # noqa: E402
from scorecard.schema import load_json_strict  # noqa: E402
from scorecard.stages import load_baseline  # noqa: E402

V32 = load_rules("v3.2")
RUN_ID = "ai-scorecard-2026-12-q3"
# v3.2 에서만 나와야 하는 문구. v3.1 실행의 초안과 HTML 에 하나라도 있으면 확인된 산출물이 바뀐 것이다.
ONLY_V32 = ("순위 묶음과 미확인 폭", "같은 묶음", "몫 배수", "현금 FCF 흑자(매출의", "현금 FCF 마이너스(매출의", "고성장", "현금 비율이 0% 이상이면",
            "1년 사이 몇 배가 됐는지", "자료가 없을 때 C 는")


class V32RenderTest(unittest.TestCase):
    """확인된 12월 실행의 입력에 v3.2 를 메모리에서만 대어 그린다."""

    @classmethod
    def setUpClass(cls):
        cls.ctx = load_context(RUN_ID)
        cls.new_ctx = copy.copy(cls.ctx)
        cls.new_ctx.rules = V32
        cls.new = compute(cls.new_ctx)
        cls.baseline, _obs, cls.triggers = load_baseline(cls.ctx.run["baseline_id"])
        cls.old_draft, cls.old_html = cls.render(cls.ctx, compute(cls.ctx))
        cls.draft, cls.html = cls.render(cls.new_ctx, cls.new)

    @classmethod
    def render(cls, ctx, results) -> tuple[str, str]:
        folder = run_dir(RUN_ID)
        html = render_document(ctx, results, cls.baseline, cls.triggers, read_markdown(folder / "review.md")[0],
                               load_json_strict(folder / "approval.json"), load_availability(RUN_ID))
        return render_draft(ctx, results, cls.baseline, cls.triggers), html

    def card(self, name: str) -> str:
        """초안에서 한 회사의 상세 절만 잘라 낸다."""
        return re.search(rf"^### {re.escape(name)} — \d+위.*?(?=^###? )", self.draft, re.M | re.S).group(0)

    def test_v31_output_has_none_of_the_new_text(self):
        for text in ONLY_V32:
            with self.subTest(text=text):
                self.assertIn(text, self.draft + self.html)
                self.assertNotIn(text, self.old_draft)
                self.assertNotIn(text, self.old_html)

    def test_v32_output_has_no_internal_names(self):
        for text in ("margin_positive", "margin_negative", "채택 지표의 1년 배수 미확인", "의 곡선 값", "unknown_share"):
            with self.subTest(text=text):
                self.assertNotIn(text, self.draft)
                self.assertNotIn(text, self.html)

    def test_rank_group_table_in_draft_and_html(self):
        spans = {c["company_id"]: c["unknown_range"] for c in self.new["companies"]}
        self.assertIn("### 순위 묶음과 미확인 폭\n\n| 기업 | 묶음 | 조정총점 | 미확인 폭 |", self.draft)
        table = self.html[self.html.index("<h3>순위 묶음과 미확인 폭</h3>"):]
        table = table[:table.index("</table>")]
        for r in self.new["ranking"]:
            span = spans[r["company_id"]]
            cells = [str(r["rank_group"]), str(r["total"]), f"{span['low']} ~ {span['high']}"]
            with self.subTest(company=r["company_id"]):
                self.assertIn(f"| {r['display_name']} | " + " | ".join(cells) + " |", self.draft)
                self.assertIn("".join(f'<td class="mono">{x}</td>' for x in cells), table)
        self.assertIn("총점 차이가 4점 미만이면 한 묶음이다.", self.draft)
        # 좁은 화면용 여백은 표가 있는 실행의 HTML 에만 붙는다
        self.assertIn(".rgroup .figures td{padding-left:6px", self.html)
        self.assertNotIn("rgroup", self.old_html)
        # 순위(#) 열은 리포트에 다시 넣지 않는다(2026-10-13 사용자 지시)
        self.assertEqual(re.findall(r"<th [^>]*>([^<]*)", table), ["기업", "묶음", "조정총점", "미확인 폭"])

    def test_rank_group_view_reads_the_rule_and_the_results(self):
        results = {"ranking": [{"company_id": "a", "display_name": "A", "total": 9, "rank": 1, "rank_group": 1},
                               {"company_id": "b", "display_name": "B", "total": 2, "rank": 2, "rank_group": 2}],
                   "companies": [{"company_id": "a", "unknown_range": {"low": 5, "high": 12}}, {"company_id": "b"}]}
        # 폭이 없는 회사는 0 이 아니라 없음으로 보인다
        self.assertEqual(rc.rank_group_view(V32, results)["rows"], [["A", "1", "9", "5 ~ 12"], ["B", "2", "2", "—"]])
        self.assertEqual(rc.same_group_text(V32, results), "")
        results["ranking"][1]["rank_group"] = 1
        self.assertEqual(rc.same_group_text(V32, results), " · 4점 미만이라 같은 묶음")
        for r in results["ranking"]:
            del r["rank_group"]
        self.assertIsNone(rc.rank_group_view(V32, results))
        self.assertEqual(rc.same_group_text(V32, results), "")

    def test_kpi_marks_a_lead_inside_one_group(self):
        self.assertIn("2위와 2점 차 · 4점 미만이라 같은 묶음</div>", render_kpis(self.new, V32))
        apart = copy.deepcopy(self.new)
        for r in apart["ranking"][1:]:
            r["rank_group"] += 1
        self.assertIn("2위와 2점 차</div>", render_kpis(apart, V32))

    def test_cash_gate_shows_the_margin_that_made_the_score(self):
        self.assertIn("본업 통과 → 현금 FCF 흑자(매출의 4.2%) |", self.card("Alphabet / Google"))
        self.assertIn("본업 통과 → 현금 FCF 마이너스(매출의 -55.5%) → 런웨이 1.02년", self.card("Oracle"))
        self.assertIn("현금(최근 1년 잉여현금흐름 ÷ 매출 -20% 이하 -8, 0% -4, 10% 이상 0)", self.draft)

    def test_field_strength_shows_margin_and_share(self):
        self.assertIn("그 분야의 힘 1.79(이익률 점수 4 × 몫 배수 0.45, 회사 전체 이익률로 대신)", self.card("TSMC"))
        self.assertIn("그 분야의 힘 3.97(이익률 점수 3.97 × 몫 배수 1)", self.card("Alphabet / Google"))
        self.assertIn("몫 배수는 AI 무관 매출 몫 ÷ 80%(최고 1)이다.", self.draft)

    def test_unknown_adoption_multiple_is_marked_only_where_it_happens(self):
        tsmc, apple = self.card("TSMC"), self.card("Apple")
        self.assertIn(r"| 반도체 제조 | 100% | 8 | 3.8\* | 0 | 11.8 |", tsmc)
        self.assertIn("패러다임 적응의 3.8* 은 예외다.", tsmc)
        self.assertIn("반도체 제조: 채택 지표는 있으나 1년 사이 몇 배가 됐는지 확인하지 못했다.", tsmc)
        self.assertNotIn("은 예외다", apple)
        self.assertIn("(1배 이하 3, 2배 4, 4배 이상 5)", apple)

    def test_fast_growth_floor_is_marked_only_where_it_happens(self):
        nvidia, apple = self.card("NVIDIA"), self.card("Apple")
        self.assertIn("| 최저 3(고성장) |", nvidia)
        self.assertIn("이번 분기의 지표가 1년 전 같은 분기의 2.1배라 가속도를 3 아래로 내리지 않았다.", nvidia)
        self.assertNotIn("최저 3(고성장)", apple)

    def test_shipping_substitute_value_is_explained_only_where_it_is_used(self):
        ctx = copy.copy(self.new_ctx)
        ctx.judgments = copy.deepcopy(ctx.judgments)
        changed = next(j for j in ctx.judgments if j["judgment_id"] == "tsmc.F1.iot")
        changed["inputs"]["substitutes"] = "ships_unmeasured"
        factors = {c["company_id"]: c["factors"] for c in compute(ctx)["companies"]}
        needle = "C 의 0.4 는 대체재가 출하되는 것은 확인했으나 성능·품질 격차를 잰 자료가 없을 때의 값이다."
        self.assertIn(needle, rc._f1_parts(V32, factors["tsmc"])["after"])
        self.assertNotIn(needle, rc._f1_parts(V32, factors["apple"])["after"])

    def test_listed_tracks_without_revenue_growth(self):
        self.assertEqual(rc.listed_f6_parameters(self.ctx.rules), {"P1", "P2", "P3"})
        self.assertEqual(rc.listed_f6_parameters(V32), {"P1", "P2"})
        self.assertIn("EV/매출(시총에서 순현금을 뺀 값 ÷ 매출) · 매출 성장**을", self.old_draft)
        self.assertIn("EV/매출(시총에서 순현금을 뺀 값 ÷ 매출)**을", self.draft)
        for old in ("매출 성장률 곡선은", "신규 상장 트랙은 PER 을 재지 않는다"):
            with self.subTest(old=old):
                self.assertIn(old, self.old_draft)
                self.assertNotIn(old, self.draft)

    def test_glossary_follows_the_rule(self):
        for old in ("흑자 전환 후퇴 여부, 현금흐름 추세", "fcf_trend", "격차 개월·채택 배수·표준 지원 시점은 근거로"):
            with self.subTest(old=old):
                self.assertIn(old, self.old_html)
                self.assertNotIn(old, self.html)
        self.assertIn("채택 배수는 적응 점수를 정하며", self.html)
        self.assertIn("AI 무관 부문 이익률과 그 매출 몫으로", self.html)


if __name__ == "__main__":
    unittest.main()
