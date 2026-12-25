import tempfile
import unittest
from pathlib import Path
from unittest import mock

from windows_bridge import main as bm
from windows_bridge.communication import PathMapper, Request
from windows_bridge.config import ClientConfig
from windows_bridge.tasm_check import CheckResult

BAD = "DOSSEG\n.MODEL SMALL\n.CODE\nMAIN PROC\n MOV DS, @DATA\nMAIN ENDP\nEND MAIN\n"
GOOD = "DOSSEG\n.MODEL SMALL\n.CODE\nMAIN PROC\n MOV AX, @DATA\n MOV DS, AX\nMAIN ENDP\nEND MAIN\n"
WRONG = GOOD.replace("MOV DS, AX", "MOV DS, AX\n MOV DL, 'X'")   # assembles, prints wrong
INPUT = GOOD.replace("MOV DS, AX", "MOV DS, AX\n MOV AH, 1")     # waits for keyboard


def fake_check(dosbox, tasm, code):
    if "MOV DS, @DATA" in code:
        return CheckResult(False, False, False,
                           "**Error** chk.asm(5) Illegal use of segment register\nError messages:    1", "")
    if "MOV AH, 1" in code:
        return CheckResult(True, True, False, "Error messages:    None", "", note="waits")
    return CheckResult(True, True, True, "Error messages:    None", "X" if "'X'" in code else "OK")


def backend(*replies):
    """Fake BackendClient whose ask() returns the given replies in order."""
    client = mock.MagicMock()
    client.return_value.ask.side_effect = list(replies)
    return client


CORRECT = {"kind": "text", "answer": "CORRECT"}


class CodeAnswerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        cfg = ClientConfig(tasm_dir=str(self.root), dosbox_exe="x", backend_url="http://127.0.0.1:1")
        self.b = bm.Bridge(cfg)
        self.req = Request("00000001", "S1", "E:\\ASKAI\\", "GENERATE", "E:\\", "", "", "print OK")
        self.mapper = PathMapper(self.root, "E:\\ASKAI\\")

    def tearDown(self):
        self.tmp.cleanup()

    def run_code(self, code, client):
        with mock.patch.object(bm, "check_code", fake_check), mock.patch.object(bm, "BackendClient", client):
            return self.b._code_answer(self.req, code, {"provider": "p", "model": "m"}, self.mapper, {})

    def test_tasm_errors_trigger_one_repair(self):
        client = backend({"kind": "code", "answer": GOOD}, CORRECT)
        ok, text, rec = self.run_code(BAD, client)
        self.assertIn("MOV AX, @DATA", text)
        self.assertIn("TASM/TLINK check: OK (auto-fixed)", text)
        self.assertIn("Run check: output OK", text)
        sent = client.return_value.ask.call_args_list[0][0][0]
        self.assertIn("Illegal use of segment register", sent["question"])
        self.assertEqual((self.root / "FILE.ASM").read_text(encoding="cp437").strip(), GOOD.strip())

    def test_good_code_only_code_shown(self):
        ok, text, rec = self.run_code(GOOD, backend(CORRECT))
        body, _, status = text.partition("-" * 60)
        self.assertEqual(body.strip().replace("\r\n", "\n"), GOOD.strip())
        self.assertIn("Saved: E:\\FILE.ASM", status)
        self.assertIn("Run check: output OK", status)

    def test_wrong_output_is_corrected_using_real_output(self):
        client = backend({"kind": "code", "answer": GOOD}, CORRECT)
        ok, text, rec = self.run_code(WRONG, client)
        judge_q = client.return_value.ask.call_args_list[0][0][0]["question"]
        self.assertIn("<<<OUTPUT\nX\nOUTPUT>>>", judge_q)
        self.assertNotIn("'X'", text)
        self.assertIn("(auto-fixed)", text)
        self.assertIn("Run check: output OK", text)

    def test_incorrect_is_not_taken_as_correct(self):
        ok, text, rec = self.run_code(WRONG, backend({"kind": "text", "answer": "INCORRECT, it prints X"}))
        self.assertNotIn("Run check: output OK", text)

    def test_never_confirmed_reports_it(self):
        still_wrong = {"kind": "code", "answer": WRONG}
        client = backend(still_wrong, still_wrong, still_wrong)
        ok, text, rec = self.run_code(WRONG, client)
        self.assertIn("Run check: output NOT confirmed", text)
        self.assertLessEqual(client.return_value.ask.call_count, 3)

    def test_input_program_not_judged(self):
        client = backend()
        ok, text, rec = self.run_code(INPUT, client)
        client.return_value.ask.assert_not_called()
        self.assertIn("needs keyboard input", text)

    def test_repair_still_failing_reports_failure(self):
        client = backend({"kind": "code", "answer": BAD})
        ok, text, rec = self.run_code(BAD, client)
        self.assertIn("TASM check FAILED", text)
        self.assertEqual(client.return_value.ask.call_count, 1)


if __name__ == "__main__":
    unittest.main()


class JumpsFixTests(unittest.TestCase):
    def test_add_jumps_directive(self):
        from windows_bridge.communication import add_jumps_directive
        src = "dosseg\n.model small\n.code\nmain:\nend main\n"
        out = add_jumps_directive(src)
        self.assertEqual(out.split("\n")[:3], ["dosseg", ".model small", "jumps"])
        self.assertEqual(add_jumps_directive(out), out)
        self.assertIn("JUMPS", add_jumps_directive("DOSSEG\n.MODEL SMALL\nEND MAIN\n"))

    def test_bridge_fixes_jump_range_without_ai(self):
        long_code = "dosseg\n.model small\n.code\nmain:\n je far_away\nend main\n"

        def check(dosbox, tasm, code):
            if "jumps" not in code:
                return CheckResult(False, False, False,
                                   "**Error** chk.asm(5) Relative jump out of range by 0025h bytes", "")
            return CheckResult(True, True, False, "Error messages:    None", "", note="input")
        with tempfile.TemporaryDirectory() as d:
            b = bm.Bridge(ClientConfig(tasm_dir=d, dosbox_exe="x", backend_url="http://127.0.0.1:1"))
            req = Request("00000001", "S", "E:\ASKAI\\", "GENERATE", "E:\\", "", "", "menu")
            client = mock.MagicMock()
            with mock.patch.object(bm, "check_code", check), mock.patch.object(bm, "BackendClient", client):
                ok, text, rec = b._code_answer(req, long_code, {}, PathMapper(d, "E:\ASKAI\\"), {})
            client.return_value.ask.assert_not_called()          # fixed locally, no AI call
            self.assertIn("jumps", text)
            self.assertIn("TASM/TLINK check: OK (auto-fixed)", text)
