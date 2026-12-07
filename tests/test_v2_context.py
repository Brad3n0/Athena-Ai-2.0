import unittest
from athena.v2_context import is_greeting, is_context_error, can_retry_context

class ContextTests(unittest.TestCase):
    def test_greetings(self):
        for text in ("yo", "hey athena", "Hello!", "Hi, Athena", "good morning"):
            self.assertTrue(is_greeting(text), text)
        for text in ("hey open discord", "hello world program", "hi remind me tomorrow", "", None):
            self.assertFalse(is_greeting(text), text)

    def test_retry_is_bounded(self):
        err = "request exceeds context size"
        self.assertTrue(can_retry_context(err, 0, False, "", []))
        self.assertFalse(can_retry_context(err, 1, False, "", []))
        self.assertFalse(can_retry_context(err, 0, True, "", []))
        self.assertFalse(can_retry_context(err, 0, False, "partial", []))
        self.assertFalse(can_retry_context(err, 0, False, "", [{"name": "tool"}]))
        self.assertFalse(can_retry_context("connection refused", 0, False, "", []))

    def test_context_messages(self):
        self.assertTrue(is_context_error("maximum context length is 8192"))
        self.assertFalse(is_context_error("GPU allocation failed"))

if __name__ == "__main__":
    unittest.main()
