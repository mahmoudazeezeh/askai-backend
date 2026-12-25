import unittest

from backend import code_only as co

PROG = """DOSSEG
.MODEL SMALL
.STACK 100H
.DATA
MSG DB 'A;B "x"$'   ; message
Q   DB "it's;ok$"
.CODE
MAIN PROC
    MOV AX, @DATA      ; init
    MOV DS, AX
; full-line comment
    MOV AH, 4CH
    INT 21H
MAIN ENDP
END MAIN
"""


class CodeOnlyTests(unittest.TestCase):
    def test_strip_comment_respects_strings(self):
        self.assertEqual(co.strip_comment("MSG DB 'A;B'  ; c"), "MSG DB 'A;B'")
        self.assertEqual(co.strip_comment('Q DB "it\'s;ok$" ;x'), 'Q DB "it\'s;ok$"')
        self.assertEqual(co.strip_comment("; only"), "")
        self.assertEqual(co.strip_comment("MOV AL,';'"), "MOV AL,';'")

    def test_clean_code_removes_all_comments(self):
        out = co.clean_code(PROG)
        self.assertIn("MSG DB 'A;B \"x\"$'", out)
        self.assertIn('Q   DB "it\'s;ok$"', out)
        for ln in out.splitlines():
            self.assertNotIn("; ", ln.replace("'A;B", "").replace("s;ok", ""))
        self.assertNotIn("init", out)
        self.assertNotIn("full-line", out)
        self.assertTrue(out.rstrip().endswith("END MAIN"))

    def test_comment_block(self):
        out = co.clean_code("COMMENT *\nignore me\n*\nDOSSEG\nEND MAIN\n")
        self.assertNotIn("ignore", out)

    def test_generate_strips_fences_and_prose(self):
        ans = "Here is the program:\n```asm\n" + PROG + "```\nThis program prints A.\n"
        r = co.postprocess(ans, strict=True)
        self.assertEqual(r["kind"], "code")
        self.assertNotIn("```", r["text"])
        self.assertNotIn("Here is", r["text"])
        self.assertNotIn("prints A", r["text"])
        self.assertTrue(r["text"].startswith("DOSSEG"))

    def test_bare_code_with_trailing_prose(self):
        r = co.postprocess(PROG + "\nThat's all.\n", strict=True)
        self.assertEqual(r["kind"], "code")
        self.assertTrue(r["text"].rstrip().endswith("END MAIN"))

    def test_clarify(self):
        r = co.postprocess("CLARIFY: Should the numbers be signed or unsigned?")
        self.assertEqual(r, {"kind": "clarify", "text": "Should the numbers be signed or unsigned?"})
        self.assertEqual(co.postprocess("**CLARIFY:** How many numbers?")["kind"], "clarify")

    def test_explanations_are_not_cut_in_mixed_modes(self):
        expl = ("MOV copies data.\n\nExample:\n```asm\n" + PROG + "```\n\nIt does not change flags.\n")
        r = co.postprocess(expl, strict=False)
        self.assertEqual(r["kind"], "text")
        self.assertEqual(r["text"], expl)

    def test_mixed_mode_code_only_answer(self):
        self.assertEqual(co.postprocess(PROG, strict=False)["kind"], "code")
        self.assertEqual(co.postprocess("```asm\n" + PROG + "```", strict=False)["kind"], "code")

    def test_generate_without_code_stays_text(self):
        r = co.postprocess("I cannot do that.", strict=True)
        self.assertEqual(r["kind"], "text")


if __name__ == "__main__":
    unittest.main()


class SplitNumberTests(unittest.TestCase):
    def test_space_inside_hex_number_is_removed(self):
        from backend.code_only import fix_split_numbers
        self.assertEqual(fix_split_numbers("mov ah, 0f h"), "mov ah, 0fh")
        self.assertEqual(fix_split_numbers("mov ax, 0C02 h"), "mov ax, 0C02h")
        self.assertEqual(fix_split_numbers('msg db "1 h", 10, 13, "$"'), 'msg db "1 h", 10, 13, "$"')
        self.assertEqual(fix_split_numbers("mov cx, 10"), "mov cx, 10")
        self.assertEqual(fix_split_numbers("mov ah, 4ch"), "mov ah, 4ch")
