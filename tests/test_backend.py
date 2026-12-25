import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from backend.main import App, make_handler
from backend.providers import Router
from backend.providers.base import ChatResult, Provider, ProviderError
from backend.settings import Settings


class FakeProvider(Provider):
    script: dict = {}
    calls: list = []

    def chat(self, model, system, messages, *, max_tokens, temperature=0.2):
        FakeProvider.calls.append((self.name, model))
        outcome = FakeProvider.script.get((self.name, model), "ok")
        if outcome != "ok":
            raise ProviderError(outcome, f"{model} failed: {outcome}")
        return ChatResult(f"answer from {model}", self.name, model, 10, 20)


def fake_router(chain, keys=None):
    r = Router(keys or {"gemini": "k", "groq": "k"}, chain, sleep=lambda s: None)
    r._providers = {}

    def prov(name):
        p = FakeProvider("k")
        p.name = name
        return p
    r.provider = prov
    return r


class RouterTests(unittest.TestCase):
    def setUp(self):
        FakeProvider.calls = []
        FakeProvider.script = {}

    def test_fallback_and_retry(self):
        FakeProvider.script = {("gemini", "a"): "unavailable", ("gemini", "b"): "quota"}
        r = fake_router("gemini:a,gemini:b,groq:c")
        res = r.chat("s", [{"role": "user", "content": "q"}], max_tokens=10)
        self.assertEqual(res.model, "c")
        self.assertEqual(FakeProvider.calls, [("gemini", "a"), ("gemini", "a"), ("gemini", "b"), ("groq", "c")])

    def test_auth_skips_whole_provider(self):
        FakeProvider.script = {("gemini", "a"): "auth"}
        r = fake_router("gemini:a,gemini:b,groq:c")
        self.assertEqual(r.chat("s", [], max_tokens=1).model, "c")
        self.assertNotIn(("gemini", "b"), FakeProvider.calls)

    def test_all_fail_reports_quota(self):
        FakeProvider.script = {("gemini", "a"): "quota", ("groq", "c"): "unavailable"}
        with self.assertRaises(ProviderError) as cm:
            fake_router("gemini:a,groq:c").chat("s", [], max_tokens=1)
        self.assertEqual(cm.exception.kind, "quota")

    def test_unconfigured_provider_skipped(self):
        r = fake_router("openai:x,groq:c")
        self.assertEqual(r.candidates(), [("groq", "c")])


class BackendHTTPTests(unittest.TestCase):
    def setUp(self):
        FakeProvider.calls = []
        FakeProvider.script = {}
        self.tmp = tempfile.TemporaryDirectory()
        s = Settings(db_path=os.path.join(self.tmp.name, "t.db"), admin_token="ADMIN",
                     limit_per_minute=3, limit_per_day=5, max_request_bytes=20_000,
                     self_check_modes="REGS")
        self.app = App(s, router=fake_router("gemini:m1"))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app))
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.app.db.close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, token=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.url + path, data=data, method=method)
        if token:
            req.add_header("Authorization", "Bearer " + token)
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def enroll(self):
        code = self.app.auth.create_enroll_code("test", max_uses=2)
        st, r = self.call("POST", "/v1/enroll", {"code": code, "device_name": "pc1"})
        self.assertEqual(st, 200)
        return code, r["token"]

    def test_health_public_no_secrets(self):
        st, r = self.call("GET", "/v1/health")
        self.assertEqual(st, 200)
        self.assertNotIn("k", json.dumps(r["providers"]).replace("gemini", "").replace("groq", "")
                         .replace("openrouter", "").replace("openai", "").replace("true", "")
                         .replace("false", ""))

    def test_unauthorized(self):
        self.assertEqual(self.call("POST", "/v1/ask", {"question": "x"})[0], 401)
        self.assertEqual(self.call("POST", "/v1/ask", {"question": "x"}, token="askai_wrong")[0], 401)
        self.assertEqual(self.call("GET", "/v1/admin/usage", token="nope")[0], 403)

    def test_enroll_code_limits(self):
        code, _ = self.enroll()
        self.assertEqual(self.call("POST", "/v1/enroll", {"code": code, "device_name": "pc2"})[0], 200)
        st, r = self.call("POST", "/v1/enroll", {"code": code, "device_name": "pc3"})
        self.assertEqual(st, 403)
        self.assertEqual(self.call("POST", "/v1/enroll", {"code": "ENR-bad"})[0], 403)

    def test_each_device_gets_own_token(self):
        code = self.app.auth.create_enroll_code("x", 5)
        t1 = self.call("POST", "/v1/enroll", {"code": code})[1]["token"]
        t2 = self.call("POST", "/v1/enroll", {"code": code})[1]["token"]
        self.assertNotEqual(t1, t2)

    def test_ask_and_minute_limit(self):
        _, tok = self.enroll()
        for _ in range(3):
            st, r = self.call("POST", "/v1/ask", {"mode": "ASK", "question": "what is MOV"}, token=tok)
            self.assertEqual(st, 200)
            self.assertEqual(r["answer"], "answer from m1")
        st, r = self.call("POST", "/v1/ask", {"mode": "ASK", "question": "again"}, token=tok)
        self.assertEqual(st, 429)
        self.assertEqual(r["error"]["kind"], "limit")

    def test_daily_limit(self):
        _, tok = self.enroll()
        cid = self.app.db.one("SELECT id FROM clients")["id"]
        for _ in range(5):
            self.app.usage.record(cid, mode="ASK", status="ok")
        st, r = self.call("POST", "/v1/ask", {"question": "x"}, token=tok)
        self.assertEqual(st, 429)
        self.assertIn("Daily limit", r["error"]["message"])

    def test_disabled_client(self):
        _, tok = self.enroll()
        self.app.db.execute("UPDATE clients SET disabled=1")
        self.assertEqual(self.call("POST", "/v1/ask", {"question": "x"}, token=tok)[0], 403)

    def test_request_too_large(self):
        _, tok = self.enroll()
        st, r = self.call("POST", "/v1/ask", raw=b'{"question":"' + b"A" * 30000 + b'"}', token=tok)
        self.assertEqual(st, 413)

    def test_bad_input(self):
        _, tok = self.enroll()
        self.assertEqual(self.call("POST", "/v1/ask", {"mode": "HACK", "question": "x"}, token=tok)[0], 400)
        self.assertEqual(self.call("POST", "/v1/ask", {"question": ""}, token=tok)[0], 400)
        self.assertEqual(self.call("POST", "/v1/ask", raw=b"not json", token=tok)[0], 400)

    def test_provider_quota_error_message(self):
        _, tok = self.enroll()
        FakeProvider.script = {("gemini", "m1"): "quota"}
        st, r = self.call("POST", "/v1/ask", {"question": "x"}, token=tok)
        self.assertEqual(st, 503)
        self.assertEqual(r["error"]["kind"], "provider_quota")
        # failed provider calls are not charged to the student
        self.assertEqual(self.app.usage.count_today(self.app.db.one("SELECT id FROM clients")["id"]), 0)

    def test_self_check_mode_calls_twice(self):
        _, tok = self.enroll()
        st, r = self.call("POST", "/v1/ask", {"mode": "REGS", "question": "MOV AL,1"}, token=tok)
        self.assertEqual(st, 200)
        self.assertTrue(r["self_checked"])
        self.assertEqual(len(FakeProvider.calls), 2)

    def test_model_preference_requires_permission(self):
        _, tok = self.enroll()
        self.app.router.keys["groq"] = "k"
        self.call("POST", "/v1/ask", {"question": "x", "prefer": {"provider": "groq", "model": "z"}}, token=tok)
        self.assertEqual(FakeProvider.calls[-1], ("gemini", "m1"))
        self.app.db.execute("UPDATE clients SET can_select_model=1")
        self.call("POST", "/v1/ask", {"question": "y", "prefer": {"provider": "groq", "model": "z"}}, token=tok)
        self.assertEqual(FakeProvider.calls[-1], ("groq", "z"))

    def test_brute_force_block(self):
        self.app.auth.max_failed = 3
        for _ in range(3):
            self.call("GET", "/v1/me", token="askai_bad")
        _, tok = self.enroll() if False else (None, None)
        st, r = self.call("GET", "/v1/me", token="askai_bad")
        self.assertEqual(st, 429)

    def test_admin_chain(self):
        st, r = self.call("POST", "/v1/admin/chain", {"chain": "groq:llama"}, token="ADMIN")
        self.assertEqual(st, 200)
        self.assertEqual(self.app.router.chain, "groq:llama")


if __name__ == "__main__":
    unittest.main()
