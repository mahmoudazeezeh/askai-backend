"""Drawing (askdraw) and fix (depask) modes sent by the DOS shell."""
import os
import tempfile
import unittest

from backend import prompts
from backend.main import App
from backend.providers.base import ChatResult
from backend.settings import Settings

PROGRAM = ("dosseg\n.model small\n.stack 100\n.data\n.code\nmain:\nmov ax, @data\n"
           "mov ds, ax\nmov ah, 4ch\nint 21h\nend main\n")


class MarkerTests(unittest.TestCase):
    def test_marker_on_own_line(self):
        self.assertEqual(prompts.split_marker("GENERATE", "#DRAW\r\nhline 240 160..360 green"),
                         ("DRAW", "hline 240 160..360 green"))

    def test_marker_with_text_on_same_line(self):
        self.assertEqual(prompts.split_marker("GENERATE", "#fix lab3 should print sum"),
                         ("FIX", "lab3 should print sum"))

    def test_no_marker_or_other_mode(self):
        self.assertEqual(prompts.split_marker("GENERATE", "write a program"),
                         ("GENERATE", "write a program"))
        self.assertEqual(prompts.split_marker("SOLVE", "#DRAW x"), ("SOLVE", "#DRAW x"))
        self.assertEqual(prompts.split_marker("GENERATE", "#DRAWING x"),
                         ("GENERATE", "#DRAWING x"))

    def test_draw_prompt_has_screen_rules(self):
        msg = prompts.build_user_message("DRAW", "rect 150,150 450,250 red fill", [])
        self.assertIn("rect 150,150 450,250 red fill", msg)
        self.assertIn("mode 12h", msg)
        self.assertIn("320+x", msg)

    def test_fix_prompt_numbers_source(self):
        msg = prompts.build_user_message(
            "FIX", "should print 5", [{"role": "source", "name": "A.ASM", "content": "mov ax,1"}])
        self.assertIn("  1| mov ax,1", msg)
        self.assertIn("Student's extra question/notes: should print 5", msg)


class RecordingRouter:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []
        self.chain = ""

    def chat(self, system, messages, *, max_tokens, prefer=None):
        self.calls.append((system, messages))
        return ChatResult(self.answer, "openrouter", "openrouter/free", 5, 5)


class Client:
    id = "c1"
    can_select_model = False
    limit_per_minute = limit_per_day = limit_per_month = None


class AppModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.settings = Settings(db_path=os.path.join(self.tmp, "t.sqlite3"))

    def ask(self, mode, question, answer, files=None):
        router = RecordingRouter(answer)
        app = App(self.settings, router=router)
        app.limiter.check_and_reserve = lambda c: _Limits()
        res = app.ask(Client(), {"mode": mode, "channel": "dos", "question": question,
                                 "files": files or []})
        return res, router

    def test_draw_marker_uses_draw_mode_and_reference(self):
        res, router = self.ask("GENERATE", "#DRAW\nhline 240 160..360 green",
                               "```asm\n" + PROGRAM + "```")
        system, messages = router.calls[0]
        self.assertIn("<<<LAB_REFERENCE", system)
        self.assertIn("DRAWING DESCRIPTION:\nhline 240 160..360 green", messages[-1]["content"])
        self.assertEqual(res["kind"], "code")
        self.assertNotIn("```", res["answer"])

    def test_fix_marker_strips_comments(self):
        res, router = self.ask("GENERATE", "#FIX\nFix the bugs in A.ASM",
                               PROGRAM.replace("int 21h", "int 21h ; exit"),
                               files=[{"role": "source", "name": "A.ASM", "content": "mov ax,1"}])
        self.assertIn("Find and fix every error", router.calls[0][1][-1]["content"])
        self.assertEqual(res["kind"], "code")
        self.assertNotIn(";", res["answer"])


def judge_question(task, program, output=""):
    return ("Check an 8086 program against its task using its REAL output.\n\n"
            f"TASK:\n{task}\n\nPROGRAM:\n{program}\n\n"
            "This exact program was assembled with TASM, linked with TLINK and run in DOS "
            f"with no keyboard input. It printed:\n<<<OUTPUT\n{output}\nOUTPUT>>>\n")


class JudgeShortcutTests(unittest.TestCase):
    GRAPHICS = PROGRAM.replace("mov ah, 4ch", "mov ax, 0C02h\nint 10h\nmov ah, 4ch")

    def test_drawing_and_fix_tasks_are_not_judged(self):
        self.assertTrue(prompts.judge_shortcut(judge_question("#DRAW\nrect 1,1 9,9 red", PROGRAM)))
        self.assertTrue(prompts.judge_shortcut(judge_question("#FIX\nFix the bugs in A.ASM", PROGRAM)))

    def test_graphics_program_is_not_judged(self):
        self.assertTrue(prompts.judge_shortcut(judge_question("draw a dot", self.GRAPHICS)))

    def test_text_program_is_still_judged(self):
        self.assertIsNone(prompts.judge_shortcut(judge_question("print hello", PROGRAM, "hello")))
        self.assertIsNone(prompts.judge_shortcut("what does mov ax, 0C02h do?"))

    def test_app_answers_without_provider(self):
        router = RecordingRouter("CORRECT")
        app = App(Settings(db_path=os.path.join(tempfile.mkdtemp(), "t.sqlite3")), router=router)
        res = app.ask(Client(), {"mode": "ASK", "channel": "dos",
                                 "question": judge_question("#DRAW\naxes white", self.GRAPHICS)})
        self.assertEqual(router.calls, [])
        self.assertEqual(res["kind"], "text")
        self.assertNotIn("CORRECT", res["answer"].upper())   # bridge must not claim "output OK"


class _Limits:
    def as_dict(self):
        return {"used_today": 0, "used_month": 0, "left_today": 10, "left_month": 10}


if __name__ == "__main__":
    unittest.main()
