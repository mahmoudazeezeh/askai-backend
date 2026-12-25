import os
import tempfile
import unittest
from pathlib import Path

from backend import prompts
from backend.authentication import AuthError, Authenticator
from backend.db import Database


class OpenEnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.tmp.name, "t.db"))
        self.auth = Authenticator(self.db, "ADMIN")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_code_required_when_closed(self):
        with self.assertRaises(AuthError):
            self.auth.enroll("", "pc", "", "1.2.3.4")

    def test_no_code_when_open_each_device_own_token(self):
        self.auth.open_enrollment = True
        c1, t1 = self.auth.enroll("", "pc1", "", "1.2.3.4")
        c2, t2 = self.auth.enroll("", "pc2", "", "1.2.3.4")
        self.assertNotEqual((c1, t1), (c2, t2))
        self.assertEqual(self.auth.authenticate("Bearer " + t1, "1.2.3.4").id, c1)

    def test_open_enrollment_throttled_per_ip(self):
        self.auth.open_enrollment = True
        self.auth.max_enroll_per_ip_hour = 3
        for _ in range(3):
            self.auth.enroll("", "pc", "", "5.5.5.5")
        with self.assertRaises(AuthError) as cm:
            self.auth.enroll("", "pc", "", "5.5.5.5")
        self.assertEqual(cm.exception.status, 429)
        self.auth.enroll("", "pc", "", "6.6.6.6")      # other address still fine

    def test_wrong_code_still_rejected_when_open(self):
        self.auth.open_enrollment = True
        with self.assertRaises(AuthError):
            self.auth.enroll("ENR-wrong", "pc", "", "1.2.3.4")


class StyleTests(unittest.TestCase):
    def test_style_examples_in_prompt(self):
        # the old style_examples folder is still used when no lab reference exists
        sp = prompts.STYLE
        self.assertIn("STUDENT CODING STYLE", sp)
        self.assertGreaterEqual(sp.count("STYLE EXAMPLE"), 5)
        self.assertIn("mov dx,offset msg", sp)
        self.assertNotIn("MAIN PROC", sp)

    def test_lab_reference_replaces_style_examples(self):
        self.assertTrue(prompts.LAB_REFERENCE, "backend/reference/LAB_REFERENCE.md missing")
        ask = prompts.system_prompt("dos", "ASK")
        self.assertIn("STUDENT CODING STYLE (from the course LAB REFERENCE", ask)
        self.assertNotIn("STYLE EXAMPLE", ask)
        self.assertNotIn("<<<LAB_REFERENCE", ask)          # short modes stay small
        for mode in ("SOLVE", "GENERATE", "DRAW", "FIX"):
            sp = prompts.system_prompt("dos", mode)
            self.assertIn("<<<LAB_REFERENCE", sp)
            self.assertIn("Task 25", sp)
            self.assertIn("mov ah, 4ch", sp)

    def test_style_folder_is_editable(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "STYLE.md").write_text("- rule one\n", encoding="utf-8")
            Path(d, "A.ASM").write_text("dosseg\nend main\n")
            s = prompts.load_style(Path(d))
            self.assertIn("- rule one", s)
            self.assertIn("STYLE EXAMPLE 1 (A.ASM)", s)


if __name__ == "__main__":
    unittest.main()
