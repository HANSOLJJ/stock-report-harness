# 변경 미리보기의 '이전 실행 대비' 표가 변동 원인(판단 수정·트랙 변경·관측)과 순위만 움직인 기업을 바르게 보이는지 잠근다
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from scorecard import engine  # noqa: E402
from scorecard import render_common as rc  # noqa: E402
from scorecard.render_common import score_change_causes  # noqa: E402
from scorecard.render_md import render_preview  # noqa: E402

FACTORS = [f"F{i}" for i in range(1, 10)]


def company(cid: str, scores: dict[str, int], total: int, rank: int, f6_track: str = "listed_ttm") -> dict:
    factors = {f: {"score": scores.get(f, 0), "calc": {}} for f in FACTORS}
    factors["F6"]["calc"] = {"track": f6_track}
    return {"company_id": cid, "display_name": cid.upper(), "factors": factors, "total": total, "rank": rank,
            "carried_factors": [], "pending": []}


def judgment(cid: str, factor: str, inputs: dict, previous_inputs: dict, revised_at: str = "2026-10-06") -> dict:
    return {"company_id": cid, "factor": factor, "inputs": inputs, "score": None,
            "revision_history": [{"revised_at": revised_at, "previous": {"inputs": previous_inputs, "score": None}}]}


class PreviewCauseTest(unittest.TestCase):
    def render(self, prev: list[dict], now: list[dict], judgments: list[dict], *, round_score=lambda v: v,
               prev_judgments: list[dict] | None = None) -> str:
        ctx = SimpleNamespace(slug="ai-scorecard-t", judgments=judgments,
                              rules=SimpleNamespace(decision=lambda d: {}, round_score=round_score),
                              run={"baseline_id": "v1.5", "created_at": "2026-10-06",
                                   "continued_from": {"run_id": "ai-scorecard-prev"}})
        with tempfile.TemporaryDirectory() as tmp:
            if prev_judgments is not None:
                (Path(tmp) / "judgments.json").write_text(json.dumps({"items": prev_judgments}), encoding="utf-8")
            with mock.patch.object(engine, "load_results", return_value={"companies": prev}),                     mock.patch.object(engine, "run_dir", return_value=Path(tmp)):
                return render_preview(ctx, {"companies": now, "pending_rule_decisions": []}, None)

    def test_evidence_only_revision_is_not_judgment_change(self):
        """근거 문장만 바꾼 수정(판정 재료 그대로)은 판단 수정이 아니라 관측 변화로 분류한다."""
        same = {"fcf_trend": "unknown"}
        text = self.render([company("baba", {"F9": -3}, 7, 10)], [company("baba", {"F9": -4}, 6, 11)],
                           [judgment("baba", "F9", same, dict(same))])
        self.assertIn("⑨", text)
        self.assertIn("📊 관측(가격·재무)", text)
        self.assertNotIn("✍️ 판단 수정", text)

    def test_material_revision_is_judgment_change(self):
        text = self.render([company("baba", {"F9": -3}, 7, 10)], [company("baba", {"F9": -4}, 6, 11)],
                           [judgment("baba", "F9", {"fcf_trend": "declining"}, {"fcf_trend": "unknown"})])
        self.assertIn("✍️ 판단 수정", text)

    def test_track_change_names_rule(self):
        text = self.render([company("tsmc", {"F6": -5}, 8, 8, "listed_annual")],
                           [company("tsmc", {"F6": -2}, 11, 5, "listed_ttm")], [])
        self.assertIn("📐 규칙(트랙 listed_annual→listed_ttm)·📊 관측", text)

    def test_rank_only_move_is_listed(self):
        text = self.render([company("pltr", {}, 6, 11)], [company("pltr", {}, 6, 10)], [])
        self.assertIn("PLTR", text)
        self.assertIn("factor 같음(순위만 이동)", text)

    def test_no_change_says_so(self):
        """이전 실행을 이어받아 바뀐 점수가 없으면 '기준선 이관 재계산' 이 아니라 바뀐 점수가 없다고 적는다."""
        text = self.render([company("goog", {"F1": 12}, 43, 1)], [company("goog", {"F1": 12}, 43, 1)], [])
        self.assertIn("- 이전 실행 대비 바뀐 점수가 없다.", text)
        self.assertNotIn("기준선 이관 재계산", text)

    def test_rounding_only_change_is_rounding(self):
        """2026-10-19 pilot9 출력 리뷰(N1): 정수 반올림만으로 바뀐 칸을 판단·규칙·관측으로 갈라 적었다."""
        text = self.render([company("goog", {"F1": 11.93, "F6": -6.48, "F4": 19.93}, 42, 1)],
                           [company("goog", {"F1": 12, "F6": -6, "F4": 20}, 43, 1)], [],
                           round_score=lambda v: int(round(v)))
        self.assertEqual(text.count("🔢 반올림 자릿수"), 5, text)   # 칸 셋 + 요약 한 번 + 뜻풀이 한 번
        self.assertNotIn("📐 규칙", text)
        self.assertNotIn("📊 관측", text)
        # 반올림으로 설명되지 않는 변화는 반올림이 아니다
        text = self.render([company("goog", {"F1": 11.93}, 42, 1)], [company("goog", {"F1": 13}, 43, 1)], [],
                           round_score=lambda v: int(round(v)))
        self.assertNotIn("🔢", text)

    def test_revision_in_prior_run_on_same_day_is_not_this_runs_change(self):
        """수정 시각이 일 단위라 같은 날 앞선 실행에서 고친 판단도 이번 실행의 수정으로 셌다. 이전 실행의 판단과 견준다."""
        same = {"fcf_trend": "declining"}
        j = judgment("baba", "F9", same, {"fcf_trend": "unknown"}, revised_at="2026-10-06")
        prior = [{"company_id": "baba", "factor": "F9", "inputs": dict(same), "score": None}]
        text = self.render([company("baba", {"F9": -3}, 7, 10)], [company("baba", {"F9": -4}, 6, 11)], [j], prev_judgments=prior)
        self.assertNotIn("✍️ 판단 수정", text)
        changed = [{"company_id": "baba", "factor": "F9", "inputs": {"fcf_trend": "unknown"}, "score": None}]
        text = self.render([company("baba", {"F9": -3}, 7, 10)], [company("baba", {"F9": -4}, 6, 11)], [j], prev_judgments=changed)
        self.assertIn("✍️ 판단 수정", text)


class RuleChangeCauseTest(unittest.TestCase):
    """규칙이 바뀐 실행에서 ⑥·⑨ 의 원인을 이번 자료를 이전 규칙으로 다시 계산한 값으로 가른다."""

    def causes(self, *, old: int, new: int, under_old_rule: int, layered_v32: bool = True) -> dict:
        scoring = {"unknown_range": {"shares": [0, 1]}} if layered_v32 else {}
        ctx = SimpleNamespace(judgments=[], observations=[], companies={"goog": {"company_id": "goog"}}, run={},
                              rules=SimpleNamespace(version="v3.2", payload={"scoring": scoring}, round_score=lambda v: v))
        with mock.patch.object(engine, "load_rules", return_value="이전 규칙"), \
                mock.patch.object(engine, "compute_f9", return_value={"score": under_old_rule}) as compute:
            out = score_change_causes(ctx, {"companies": [company("goog", {"F9": new}, 46, 1)]},
                                      {"rule_version": "v3.1", "companies": [company("goog", {"F9": old}, 44, 1)]})
        self.assertEqual(compute.called, layered_v32)
        return out

    def test_same_score_under_old_rule_is_rule_change(self):
        self.assertEqual(self.causes(old=-4, new=-2, under_old_rule=-4), {("goog", "F9"): "📐 규칙"})

    def test_new_score_under_old_rule_is_observation(self):
        self.assertEqual(self.causes(old=-4, new=-2, under_old_rule=-2), {("goog", "F9"): "📊 관측(가격·재무)"})

    def test_neither_is_both(self):
        self.assertEqual(self.causes(old=-4, new=-2, under_old_rule=-3), {("goog", "F9"): "📐 규칙·📊 관측"})

    def test_note_names_both_rules_only_when_a_rule_moved_a_score(self):
        ctx = SimpleNamespace(rules=SimpleNamespace(version="v3.2", payload={"scoring": {"unknown_range": {}}}))
        self.assertIn("이전 실행은 규칙 v3.1, 이번 실행은 규칙 v3.2", rc.rule_change_note(ctx, {"rule_version": "v3.1"}, ["📐 규칙"]))
        self.assertEqual(rc.rule_change_note(ctx, {"rule_version": "v3.1"}, ["📊 관측(가격·재무)"]), "")
        self.assertEqual(rc.rule_change_note(ctx, {"rule_version": "v3.2"}, ["📐 규칙"]), "")

    def test_older_rules_keep_their_wording(self):
        self.assertEqual(self.causes(old=-4, new=-2, under_old_rule=-4, layered_v32=False), {("goog", "F9"): "📊 관측(가격·재무)"})


class CurrentValuesOnlyTest(unittest.TestCase):
    """원자료 표에 지금 계산과 맞지 않는 값(2026-09-02 원본 표기, 상장 전 투자 가격 배수)을 싣지 않는다."""

    NOTE = {"value": "총 약정 $707B"}
    PS = {"value": 27.47, "basis": {"formula": "post_money_valuation ÷ 최근 1년 매출"}}

    def obs(self, **items):
        return SimpleNamespace(get=lambda _cid, metric: items.get(metric),
                               number=lambda _cid, metric: ((items.get(metric) or {}).get("value"), items.get(metric)))

    def rules(self, on: bool):
        return SimpleNamespace(payload={"scoring": {"unknown_range": {}} if on else {}})

    def test_old_offbalance_note_is_dropped(self):
        obs = self.obs(offbalance_note=self.NOTE)
        self.assertEqual(rc.offbalance_cell(obs, "goog", self.rules(True)), "—")
        self.assertEqual(rc.offbalance_cell(obs, "goog", self.rules(False)), "총 약정 $707B")
        self.assertEqual(rc.offbalance_cell(obs, "goog"), "총 약정 $707B")

    def test_private_price_multiple_is_dropped_for_listed(self):
        obs = self.obs(ps_ratio=self.PS)
        self.assertIsNone(rc.listed_ps(SimpleNamespace(rules=self.rules(True)), obs, "ant"))
        self.assertEqual(rc.listed_ps(SimpleNamespace(rules=self.rules(False)), obs, "ant"), 27.47)
        plain = self.obs(ps_ratio={"value": 9.3, "basis": None})
        self.assertEqual(rc.listed_ps(SimpleNamespace(rules=self.rules(True)), plain, "goog"), 9.3)


if __name__ == "__main__":
    unittest.main()
