import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOOD = ROOT / "tests" / "fixtures" / "good"


def run_check(run_dir):
    p = subprocess.run([sys.executable, str(ROOT / "check.py"), str(run_dir)],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.run = self.tmp / "run"
        shutil.copytree(GOOD, self.run)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def extract(self):
        return json.loads((self.run / "extract.json").read_text(encoding="utf-8"))

    def save(self, data):
        (self.run / "extract.json").write_text(json.dumps(data), encoding="utf-8")

    def test_good_fixture_passes(self):
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)

    def test_uncovered_fragment_fails(self):
        d = self.extract()
        d["items"] = [i for i in d["items"] if "Priya" not in i["source_quote"]]
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("uncovered", out)
        self.assertIn("cc her on everything", out)

    def test_rule_not_applied_fails(self):
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Cc: Priya", "Cc:"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("rule", out)

    def test_invented_date_flagged(self):
        d = self.extract()
        d["items"][0]["due"] = {"raw": "soon", "normalized": "2026-12-18"}
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("invented date", out)

    def test_bad_type_fails(self):
        d = self.extract()
        d["items"][0]["type"] = "todo"
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("type", out)

    def test_fabricated_quote_fails(self):
        d = self.extract()
        d["items"][0]["source_quote"] = "bob to send docs fri and a contract"
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("not in notes", out)

    def test_draft_banner_missing_fails(self):
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("DRAFT - NOT SENT\n", ""), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("DRAFT - NOT SENT", out)

    def test_unknown_question_ref_fails(self):
        d = self.extract()
        d["items"][0]["question_ids"] = ["Q9"]
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("Q9", out)

    def test_missing_file_fails(self):
        (self.run / "coverage.md").unlink()
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("coverage.md", out)


if __name__ == "__main__":
    unittest.main()
