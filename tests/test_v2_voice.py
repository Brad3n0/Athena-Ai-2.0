import unittest
from athena.v2_voice import wake_allowed, quiet_alerts, strict_address

class VoicePolicyTests(unittest.TestCase):
    def test_wake(self):
        self.assertFalse(wake_allowed({}, True))
        self.assertTrue(wake_allowed({}, False))
        self.assertTrue(wake_allowed({"custom_v2_wake_protected": True}, True))
    def test_alerts(self):
        self.assertTrue(quiet_alerts({}, True))
        self.assertFalse(quiet_alerts({}, False))
        self.assertFalse(quiet_alerts({"custom_v2_quiet_voice": False}, True))
    def test_address(self):
        self.assertTrue(strict_address("Hey Athena, what time is it?"))
        self.assertTrue(strict_address("Okay Athena."))
        self.assertFalse(strict_address("I was talking about Athena"))
        self.assertFalse(strict_address("Athena"))


    def test_background_wake_requires_explicit_phrase(self):
        from athena.wake import match
        self.assertEqual(match("Hey Athena"), "")
        self.assertEqual(match("Hey Athena, what time is it?"), "what time is it")
        self.assertEqual(match("HEY ATENA!"), "")
        for text in ("Athena", "What is the weather?", "I was talking about Athena",
                     "I said Hey Athena yesterday", "Okay Athena"):
            self.assertIsNone(match(text))
