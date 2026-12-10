import unittest
from athena import reply_guard as guard

OLD = ("I remember the earlier conversation very clearly. You were asking about the same "
       "project, and I answered with a long explanation that should not be copied into a new response.")
HISTORY = [{"role":"user","content":"What did we talk about?"},{"role":"assistant","content":OLD},{"role":"user","content":"How is your day?"}]

class ReplyGuardTests(unittest.TestCase):
    def test_repeated_reply_and_fresh_answer(self):
        previous = guard.candidates(HISTORY, "How is your day?")
        self.assertTrue(guard.repeated(OLD, previous))
        self.assertTrue(guard.repeated(OLD.replace("clearly", "well"), previous))
        self.assertFalse(guard.repeated("Today is a new day.", previous))
        self.assertTrue(guard.hold_prefix(OLD[:50], previous))
        self.assertFalse(guard.hold_prefix("A different answer", previous))

    def test_intentional_repetition_allowed(self):
        self.assertEqual(guard.candidates(HISTORY, "Repeat that"), [])
        self.assertEqual(guard.candidates(HISTORY, "What did we talk about?"), [])

    def test_retry_preserves_user_messages(self):
        previous = guard.candidates(HISTORY, "How is your day?")
        result = guard.retry_messages([{"role":"system","content":"identity"}, *HISTORY], previous)
        self.assertEqual([m for m in result if m["role"]=="user"], [m for m in HISTORY if m["role"]=="user"])
        self.assertEqual(result[-1], HISTORY[-1])
        self.assertNotIn(OLD, [m["content"] for m in result])
        self.assertEqual(HISTORY[1]["content"], OLD)
    
    def test_code_and_short_acknowledgments_not_blocked(self):
        history = [HISTORY[0], {"role":"assistant","content":"\x60\x60\x60python\n" + OLD + "\n\x60\x60\x60"}, HISTORY[-1]]
        self.assertEqual(guard.candidates(history, HISTORY[-1]["content"]), [])
        self.assertFalse(guard.repeated("Okay.", [guard.normalized(OLD)]))
