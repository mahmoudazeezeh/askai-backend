import logging
import unittest

from backend.main import install_log_redaction
from backend.providers.base import ProviderError, redact


class RedactionTests(unittest.TestCase):
    def test_patterns(self):
        for s in ("Incorrect API key provided: sk-proj-****abcd.", "key=AIzaSyA1234567890abcdefgh",
                  "AQ.Ab8RN6IWSUBfmFtFwZrfT", "gsk_abcdefghijklmnop1234", "Bearer askai_abcdefghijkl12345"):
            self.assertIn("[REDACTED]", redact(s), s)
        self.assertEqual(redact("task-manager risk-free desk-top"), "task-manager risk-free desk-top")

    def test_provider_error_redacted(self):
        e = ProviderError("auth", "openai gpt: Incorrect API key provided: sk-proj-ZDil****tUkA")
        self.assertNotIn("ZDil", str(e))

    def test_log_filter_redacts_exact_secret(self):
        secret = "MySuperSecretAdminToken123"
        rec = []

        class H(logging.Handler):
            def emit(self, r):
                rec.append(self.format(r))
        h = H()
        root = logging.getLogger()
        root.addHandler(h)
        try:
            install_log_redaction([secret])
            logging.getLogger("askai.x").warning("token %s used", secret)
        finally:
            root.removeHandler(h)
        self.assertTrue(rec and secret not in rec[-1] and "[REDACTED]" in rec[-1])


if __name__ == "__main__":
    unittest.main()
