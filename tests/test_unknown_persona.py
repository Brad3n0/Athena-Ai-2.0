import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from athena import unknown_persona

class UnknownPersonaTests(unittest.TestCase):
    def test_setup_and_unlock(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(unknown_persona, "_path", return_value=Path(folder)/"pin.json"), patch.object(unknown_persona, "_failures", 0), patch.object(unknown_persona, "_retry_at", 0):
            self.assertFalse(unknown_persona.configured())
            with self.assertRaises(ValueError):
                unknown_persona.unlock("1234", "4321")
            unknown_persona.unlock("1234", "1234")
            self.assertTrue(unknown_persona.configured())
            self.assertNotIn('"pin"', unknown_persona._path().read_text())
            with self.assertRaises(PermissionError):
                unknown_persona.unlock("4321")
            unknown_persona.unlock("1234")

    def test_throttle(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(unknown_persona, "_path", return_value=Path(folder)/"pin.json"), patch.object(unknown_persona, "_failures", 0), patch.object(unknown_persona, "_retry_at", 0):
            unknown_persona.unlock("1234", "1234")
            for _ in range(5):
                with self.assertRaises(PermissionError):
                    unknown_persona.unlock("4321")
            with self.assertRaisesRegex(PermissionError, "Try again"):
                unknown_persona.unlock("1234")
