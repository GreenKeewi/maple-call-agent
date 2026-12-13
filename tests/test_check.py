import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOOD = ROOT / "tests" / "fixtures" / "good"


def run_check(run_dir, *extra):
    p = subprocess.run([sys.executable, str(ROOT / "check.py"), str(run_dir), *extra],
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


    # --- final review fixes ---
    def test_whole_notes_quote_cannot_cover_everything(self):
        d = self.extract()
        notes = (self.run / "notes.md").read_text(encoding="utf-8").strip()
        d["facts"].append({"id": "F9", "kind": "project", "text": "all", "source_quote": notes})
        d["items"] = [i for i in d["items"] if i["type"] == "rule"]
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("too long", out)

    def test_coverage_md_must_map_fragment(self):
        p = self.run / "coverage.md"
        p.write_text("\n".join(l for l in p.read_text(encoding="utf-8").splitlines() if "bob" not in l), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("coverage.md", out)
        self.assertIn("bob to send docs fri", out)

    def test_due_raw_must_be_in_notes(self):
        d = self.extract()
        d["items"][0]["due"] = {"raw": "2026-12-18", "normalized": "2026-12-18"}
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("due.raw", out)

    def test_hedged_due_cannot_be_normalized(self):
        p = self.run / "notes.md"
        p.write_text(p.read_text(encoding="utf-8").replace("send docs fri", "send docs fri or maybe next wk"), encoding="utf-8")
        d = self.extract()
        d["items"][0]["source_quote"] = "bob to send docs fri or maybe next wk"
        d["items"][0]["due"] = {"raw": "fri or maybe next wk", "normalized": "2026-12-18"}
        self.save(d)
        c = self.run / "coverage.md"
        c.write_text(c.read_text(encoding="utf-8").replace("| bob to send docs fri |", "| bob to send docs fri or maybe next wk |"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("invented date", out)

    def test_number_or_price_in_email_not_in_notes_fails(self):
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8") + "\nWe'll deliver by Dec 18 for $40k.\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("not in notes", out)

    def test_cc_in_notes_requires_rule(self):
        d = self.extract()
        for i in d["items"]:
            i.pop("applies_to", None)
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("email_cc", out)

    def test_cc_match_is_whole_word_and_allows_bold(self):
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Cc: Priya", "**Cc:** Priyanka"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("rule", out)
        p.write_text(p.read_text(encoding="utf-8").replace("Priyanka", "Priya"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)

    def test_answered_question_must_be_applied(self):
        (self.run / "answers.md").write_text("## Q1\n*Which Friday?*\nThe 18th.\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("Q1", out)
        d = self.extract()
        d["questions"][0]["answer"] = "The 18th."
        self.save(d)
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8") + "\nSee you [ASSUMES Q1: friday].\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("ASSUMES Q1", out)

    def test_unanswered_template_is_fine(self):
        (self.run / "answers.md").write_text("## Q1\n*Which Friday?*\n\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)

    def test_messy_notes_formats_normalize(self):
        p = self.run / "notes.md"
        p.write_text("﻿# Call\n- call w/ Ann (CEO), acme, mon\n* bob to send docs fri\n- ann’s assistant is Priya, cc her on everything\n", encoding="utf-8")
        d = self.extract()
        d["facts"].append({"id": "F2", "kind": "project", "text": "heading", "source_quote": "Call"})
        self.save(d)
        c = self.run / "coverage.md"
        c.write_text(c.read_text(encoding="utf-8") + "| Call | F2 |\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)

    def test_short_fragment_needs_word_boundary(self):
        p = self.run / "notes.md"
        p.write_text(p.read_text(encoding="utf-8") + " N.\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("'N'", out)

    def test_malformed_types_fail_cleanly(self):
        d = self.extract()
        d["items"][0]["due"] = "fri"
        d["items"][0]["question_ids"] = None
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("FAIL:", out)
        self.assertNotIn("Traceback", out)


    # --- GPT review fixes ---
    def test_empty_quote_fails(self):
        d = self.extract()
        d["facts"].append({"id": "F5", "kind": "project", "text": "uncited", "source_quote": ""})
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("empty source_quote", out)

    def test_coverage_unknown_id_fails(self):
        c = self.run / "coverage.md"
        c.write_text(c.read_text(encoding="utf-8") + "| bob to send docs fri | F999 |\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("F999", out)

    def test_tracker_must_list_every_item(self):
        (self.run / "tracker.csv").write_text("id,type,title,owner,due,status\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("tracker.csv", out)

    def test_cc_value_must_come_from_rule_quote(self):
        d = self.extract()
        d["items"][1]["value"] = "Dana"
        self.save(d)
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Cc: Priya", "Cc: Dana"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("Dana", out)

    def test_italic_answer_still_counts(self):
        (self.run / "answers.md").write_text("## Q1\n*Which Friday?*\n*The 18th.*\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("Q1", out)

    def test_owner_answer_numbers_allowed_in_email(self):
        (self.run / "answers.md").write_text("## Q1\n*Which Friday?*\nThe 22nd.\n", encoding="utf-8")
        d = self.extract()
        d["questions"][0]["answer"] = "The 22nd."
        self.save(d)
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Thanks,", "See you on the 22nd.\nThanks,"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)

    def test_weekday_only_raw_cannot_normalize(self):
        d = self.extract()
        d["items"][0]["due"] = {"raw": "fri", "normalized": "2099-01-01"}
        self.save(d)
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("invented date", out)

    def test_partial_price_fails_full_price_passes(self):
        p = self.run / "notes.md"
        p.write_text(p.read_text(encoding="utf-8") + "budget $20,000 and $50 monthly\n", encoding="utf-8")
        d = self.extract()
        d["facts"].append({"id": "F6", "kind": "constraint", "text": "budget", "source_quote": "budget $20,000 and $50 monthly"})
        self.save(d)
        c = self.run / "coverage.md"
        c.write_text(c.read_text(encoding="utf-8") + "| budget $20,000 and $50 monthly | F6 |\n", encoding="utf-8")
        e = self.run / "drafts" / "followup-email.md"
        base = e.read_text(encoding="utf-8")
        e.write_text(base.replace("Thanks,", "At $50 monthly.\nThanks,"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)
        e.write_text(base.replace("Thanks,", "About $20 then.\nThanks,"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("$20", out)

    def test_numbered_list_has_no_orphan_number(self):
        p = self.run / "notes.md"
        p.write_text("1. call w/ Ann (CEO), acme, mon\n2. bob to send docs fri\n3. ann's assistant is Priya, cc her on everything\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)

    def test_no_answers_flag_ignores_agent_written_answers(self):
        (self.run / "answers.md").write_text("## Q1\n*Which Friday?*\nThe 22nd.\n", encoding="utf-8")
        d = self.extract()
        d["questions"][0]["answer"] = "The 22nd."
        self.save(d)
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Thanks,", "See you on the 22nd.\nThanks,"), encoding="utf-8")
        code, out = run_check(self.run, "--no-answers")
        self.assertEqual(code, 1)
        self.assertIn("22nd", out)

    def test_answers_flag_uses_owner_file(self):
        owner = self.tmp / "owner.md"
        owner.write_text("## Q1\n*Which Friday?*\nThe 22nd.\n", encoding="utf-8")
        (self.run / "answers.md").write_text("## Q1\n*Which Friday?*\nThe 30th.\n", encoding="utf-8")
        d = self.extract()
        d["questions"][0]["answer"] = "The 22nd."
        self.save(d)
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Thanks,", "See you on the 22nd.\nThanks,"), encoding="utf-8")
        code, out = run_check(self.run, "--answers", str(owner))
        self.assertEqual(code, 0, out)
        p.write_text(p.read_text(encoding="utf-8").replace("22nd", "30th"), encoding="utf-8")
        code, out = run_check(self.run, "--answers", str(owner))
        self.assertEqual(code, 1)


    # --- field test fixes ---
    def sign(self, name):
        p = self.run / "drafts" / "followup-email.md"
        p.write_text(p.read_text(encoding="utf-8").replace("[OWNER]", name), encoding="utf-8")

    def test_unknown_owner_must_sign_placeholder(self):
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)
        self.sign("Nelson")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("sign", out)
        self.assertIn("Nelson", out)

    def test_known_owner_must_sign_own_name(self):
        code, out = run_check(self.run, "--owner", "Nelson")
        self.assertEqual(code, 1)
        self.assertIn("sign", out)
        self.sign("Nelson")
        code, out = run_check(self.run, "--owner", "Nelson")
        self.assertEqual(code, 0, out)

    def test_loop_in_phrasing_requires_cc_rule(self):
        p = self.run / "notes.md"
        p.write_text(p.read_text(encoding="utf-8").replace("cc her on everything", "loop her in on everything"), encoding="utf-8")
        d = self.extract()
        d["items"][1]["source_quote"] = "ann's assistant is Priya, loop her in on everything"
        d["items"][1].pop("applies_to")
        self.save(d)
        c = self.run / "coverage.md"
        c.write_text(c.read_text(encoding="utf-8").replace("cc her on everything", "loop her in on everything"), encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 1)
        self.assertIn("email_cc", out)

    def test_copy_of_document_is_not_a_cc_instruction(self):
        p = self.run / "notes.md"
        p.write_text(p.read_text(encoding="utf-8").replace("cc her on everything", "she wants a copy of the contract"), encoding="utf-8")
        d = self.extract()
        d["items"] = [d["items"][0]]
        d["facts"].append({"id": "F2", "kind": "person", "text": "Priya", "source_quote": "ann's assistant is Priya, she wants a copy of the contract"})
        self.save(d)
        (self.run / "tracker.csv").write_text("id,type\nI1,their_action\n", encoding="utf-8")
        c = self.run / "coverage.md"
        c.write_text("| f | ids |\n|---|---|\n| call w/ Ann (CEO), acme, mon | F1 |\n| bob to send docs fri | I1 |\n| ann's assistant is Priya, she wants a copy of the contract | F2 |\n", encoding="utf-8")
        code, out = run_check(self.run)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
