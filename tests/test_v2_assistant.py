import unittest
from athena.v2_assistant import enabled,instructions

class AssistantPolicyTests(unittest.TestCase):
    def test_only_assistant(self):
        self.assertTrue(enabled("assistant",{}))
        self.assertTrue(enabled("assistant",{"persona":"assistant"}))
        self.assertFalse(enabled("assistant",{"persona":"companion"}))
        self.assertFalse(enabled("assistant",{"persona":"custom"}))
        self.assertFalse(enabled("voice",{"persona":"assistant"}))
        self.assertFalse(enabled("code",{"persona":"assistant"}))
    def test_prompt(self):
        self.assertIn("never invent links",instructions({}))
        self.assertIn("preserve what they liked",instructions({}))
