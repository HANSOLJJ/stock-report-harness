# 회사별 요약 명령(brief): 현재 내용을 빠뜨리지 않고, 이력은 싣지 않으며, 입력을 바꾸지 않고, 다른 버전의 규칙 절은 거부하는지 잠근다
from __future__ import annotations

import hashlib
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import scorecard_cli  # noqa: E402
from scorecard import brief, engine  # noqa: E402
from scorecard.schema import SchemaError, load_json_strict  # noqa: E402

RUN = "ai-scorecard-2026-12-q3"


@unittest.skipUnless((ROOT / "output" / RUN / "judgments.json").is_file(), f"{RUN} 실행이 없다")
class BriefTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        d = engine.run_dir(RUN)
        cls.judgments = load_json_strict(d / "judgments.json")["items"]
        cls.evidence = {e["evidence_id"]: e for e in load_json_strict(d / "evidence" / "evidence.json")["items"]}
        cls.before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in d.rglob("*.json")}
        cls.text = brief.render(RUN, ["microsoft"], factors=["F4", "F5"])

    def test_every_current_sentence_and_input_is_there_but_no_history(self):
        mine = [j for j in self.judgments if j["company_id"] == "microsoft" and j["factor"] in ("F4", "F5")]
        self.assertEqual(len(mine), 2)
        for j in mine:
            for key in ("evidence", "evidence_up", "evidence_down"):
                for line in j[key]:
                    self.assertIn(line, self.text)
            self.assertIn(brief._compact(j["inputs"]), self.text)
        self.assertNotIn("revision_history", self.text)
        self.assertNotIn("microsoft.F7", self.text)
        self.assertLess(len(self.text), len(brief._compact(mine)) / 2)

    def test_new_evidence_has_excerpt_and_old_has_title_only(self):
        created = "2026-12-15"
        rows = [e for e in self.evidence.values() if f"- {e['evidence_id']} (" in self.text]
        new = [e for e in rows if e["reviewed_at"] >= created]
        old = [e for e in rows if e["reviewed_at"] < created]
        self.assertTrue(new and old)
        for e in new:
            self.assertIn(" ".join(e["excerpt"].split()), self.text)
        self.assertNotIn(f"발췌: {' '.join(old[0]['excerpt'].split())}", self.text)
        self.assertIn(f"발췌: {' '.join(old[0]['excerpt'].split())}", brief.render(RUN, ["microsoft"], factors=["F4", "F5"], excerpts=True))

    def test_reading_changes_nothing(self):
        d = engine.run_dir(RUN)
        self.assertEqual(self.before, {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in d.rglob("*.json")})

    def test_evidence_without_a_publish_date_is_listed(self):
        # 2026-12-23: 게시일이 빈 이어받은 공시 근거(EV-amazon-001 등)를 인용한 판단에서 멈췄다
        undated = [e for e in self.evidence.values() if not e["published_at_utc"]]
        self.assertTrue(undated)
        text = brief.render(RUN, sorted({e["company_id"] for e in undated}))
        self.assertIn("게시일 없음", text)

    def test_companies_side_by_side_and_bad_names(self):
        text = brief.render(RUN, ["microsoft", "amazon"], factors=["F7"])
        self.assertLess(text.index("(microsoft)"), text.index("(amazon)"))
        with self.assertRaisesRegex(SchemaError, "없는 기업: intel"):
            brief.render(RUN, ["microsoft", "intel"])
        with self.assertRaisesRegex(SchemaError, "F1~F9: F10"):
            brief.render(RUN, ["microsoft"], factors=["F10"])

    def test_cli_prints_the_same_text(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = scorecard_cli.main(["brief", RUN, "--company", "microsoft", "--factor", "f4,f5"])
        self.assertEqual((code, out.getvalue()), (0, self.text))


class RuleSectionTest(unittest.TestCase):
    DOC = ("# 규칙\n- **규칙 버전 v9.1.**\n### ② 앞 절\n앞\n### ③ 가운데 절 (0\\~20)\n본문\n#### 작은 제목\n이어짐\n### ④ 뒤 절\n뒤\n## 5. 합산\n")

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        doc = Path(tmp.name) / "rules.md"
        doc.write_text(self.DOC, encoding="utf-8")
        patch = mock.patch.object(brief, "RULES_DOC", doc)
        patch.start()
        self.addCleanup(patch.stop)

    def test_one_section_with_its_subsections(self):
        self.assertEqual(brief.rule_section("F3", "v9.1"), "### ③ 가운데 절 (0\\~20)\n본문\n#### 작은 제목\n이어짐")
        self.assertEqual(brief.rule_section("F4", "v9.1"), "### ④ 뒤 절\n뒤")

    def test_other_version_is_refused(self):
        with self.assertRaisesRegex(SchemaError, "rules.md 는 규칙 v9.1 을 적는다"):
            brief.rule_section("F3", "v9.2")


if __name__ == "__main__":
    unittest.main()
