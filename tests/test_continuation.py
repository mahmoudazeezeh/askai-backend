import os
import tempfile
import unittest

from backend import code_only as co
from backend.authentication import Client
from backend.main import App
from backend.providers.base import ChatResult
from backend.settings import Settings

LONG = "dosseg\n.model small\n.data\n.code\nmain:\nmov ax,@data\nmov ds,ax\n" + \
       "".join(f"mov dl,{i % 10 + 48}\nmov ah,2\nint 21h\n" for i in range(150)) + \
       "mov ah,4ch\nint 21h\nend main\n"


class ScriptedRouter:
    """Returns the given replies in order; records the requests."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.chain = "gemini:x"

    def chat(self, system, messages, *, max_tokens, prefer=None, temperature=0.2):
        self.calls.append(messages)
        text, truncated = self.replies.pop(0)
        return ChatResult(text, "gemini", "x", 1, 1, truncated)

    def configured(self):
        return {"gemini": True}

    def candidates(self, prefer=None):
        return [("gemini", "x")]


CLIENT = Client("c1", "t", False, False, None, None, None)


class ContinuationTests(unittest.TestCase):
    def app(self, replies):
        self.tmp = tempfile.TemporaryDirectory()
        s = Settings(db_path=os.path.join(self.tmp.name, "t.db"), self_check_modes="")
        a = App(s, router=ScriptedRouter(replies))
        self.addCleanup(lambda: (a.db.close(), self.tmp.cleanup()))
        return a

    def test_long_program_cut_three_times_is_joined_exactly(self):
        p1, p2, p3 = LONG[:500], LONG[500:1100], LONG[1100:]
        a = self.app([(p1, True), (p2, True), (p3, False)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "long"})
        self.assertEqual(r["answer"].strip(), LONG.strip())
        self.assertTrue(r["complete"])
        self.assertEqual(r["continued"], 2)
        self.assertEqual(r["kind"], "code")

    def test_reopened_fence_removed(self):
        p1 = "```asm\n" + LONG[:400]
        p2 = "```asm\n" + LONG[400:]          # model re-opens the fence
        a = self.app([(p1, True), (p2 + "```\n", False)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "long"})
        self.assertEqual(r["answer"].strip(), LONG.strip())

    def test_restarted_cut_line_replaced(self):
        cut = LONG.index("mov dl,53") + 4                  # stops inside "mov dl,53"
        p1, p2 = LONG[:cut], LONG[cut - 4:]                 # model restarts that line
        a = self.app([(p1, True), (p2, False)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "long"})
        self.assertEqual(r["answer"].strip(), LONG.strip())

    def test_split_exactly_at_line_end_keeps_newline(self):
        cut = LONG.index("\n", 300)                         # first part ends "...int 21h"
        a = self.app([(LONG[:cut], True), (LONG[cut:], False)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "long"})
        self.assertEqual(r["answer"].strip(), LONG.strip())

    def test_program_without_end_is_continued_even_if_not_flagged(self):
        a = self.app([(LONG[:300], False), (LONG[300:], False)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "x"})
        self.assertTrue(r["answer"].rstrip().endswith("end main"))
        self.assertTrue(r["complete"])

    def test_never_finishes_reported_incomplete_but_code_shown(self):
        a = self.app([(LONG[:300], True)] + [(LONG[300 + i * 10:310 + i * 10], True) for i in range(6)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "x"})
        self.assertFalse(r["complete"])
        self.assertEqual(r["kind"], "code")
        self.assertTrue(r["answer"].startswith("dosseg"))

    def test_explanation_cut_is_continued(self):
        a = self.app([("MOV copies data from", True), (" source to destination.", False)])
        r = a.ask(CLIENT, {"mode": "ASK", "question": "what is mov"})
        self.assertEqual(r["answer"], "MOV copies data from source to destination.")
        self.assertTrue(r["complete"])

    def test_complete_answer_single_call(self):
        a = self.app([(LONG, False)])
        r = a.ask(CLIENT, {"mode": "GENERATE", "question": "x"})
        self.assertEqual(len(a.router.calls), 1)
        self.assertTrue(r["complete"])

    def test_helpers(self):
        self.assertTrue(co.is_unfinished_program("dosseg\n.model small\nmov ax,1"))
        self.assertFalse(co.is_unfinished_program(LONG))
        self.assertFalse(co.is_unfinished_program("CLARIFY: which numbers?"))
        self.assertFalse(co.is_unfinished_program("MOV copies data."))


if __name__ == "__main__":
    unittest.main()
