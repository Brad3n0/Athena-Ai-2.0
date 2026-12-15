import unittest
from athena.voice_endpoint import SpeechEndpoint


class SpeechEndpointTests(unittest.TestCase):
    def test_clear_silence_finishes_in_under_one_second(self):
        gate = SpeechEndpoint(16000)
        self.assertFalse(gate.frame(.04, 800))
        for _ in range(13):
            self.assertFalse(gate.frame(0, 800))
        self.assertTrue(gate.frame(0, 800))

    def test_faint_background_tail_finishes_at_three_seconds(self):
        gate = SpeechEndpoint(16000)
        gate.frame(.05, 800)
        for _ in range(59):
            self.assertFalse(gate.frame(.002, 800))
        self.assertTrue(gate.frame(.002, 800))

    def test_real_speech_resets_the_pause(self):
        gate = SpeechEndpoint(16000)
        gate.frame(.04, 800)
        for _ in range(40):
            self.assertFalse(gate.frame(.002, 800))
        self.assertFalse(gate.frame(.03, 800))
        for _ in range(40):
            self.assertFalse(gate.frame(.002, 800))

    def test_no_speech_does_not_trigger(self):
        gate = SpeechEndpoint(16000)
        for _ in range(100):
            self.assertFalse(gate.frame(0, 800))
        self.assertFalse(gate.spoke)
