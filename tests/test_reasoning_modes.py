"""Regression coverage for automatic Athena reasoning routing."""
import unittest
from athena.v2_context import reasoning_level


class ReasoningModeTests(unittest.TestCase):
    def test_reflex(self):
        for prompt in ("hi Athena!", "Thank you", "What is 2 + 2?", "Define entropy", "What does CPU mean?"):
            with self.subTest(prompt=prompt):
                self.assertEqual(reasoning_level("auto", prompt), "quick")

    def test_cognition(self):
        for prompt in ("What should I make for dinner?", "What does my professor mean?", "What is the latest news?", "Can you explain that again?"):
            with self.subTest(prompt=prompt):
                self.assertEqual(reasoning_level("auto", prompt), "cognition")

    def test_ascendant(self):
        for prompt in ("Debug this Python function", "Prove this theorem", "Research local scholarships", "Create a PowerPoint", "x" * 1201):
            with self.subTest(prompt=prompt[:40]):
                self.assertEqual(reasoning_level("auto", prompt), "deep")
        self.assertEqual(reasoning_level("auto", "hi", complex_context=True), "deep")

    def test_manual_overrides_and_legacy(self):
        for mode in ("quick", "cognition", "deep"):
            self.assertEqual(reasoning_level(mode, "hi", complex_context=True), mode)
        self.assertEqual(reasoning_level("normal", "hi"), "quick")
        self.assertEqual(reasoning_level(None, "hi"), "quick")
        self.assertEqual(reasoning_level("invalid", "hi"), "quick")


if __name__ == "__main__":
    unittest.main()
