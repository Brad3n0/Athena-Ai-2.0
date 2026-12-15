import unittest
import numpy as np
from athena.wake_keyword import WakeCapture


class FakeDetector:
    def __init__(self, trigger=3):
        self.trigger = trigger
        self.frames = 0

    def reset(self):
        self.frames = 0

    def feed(self, chunk, rate):
        self.frames += 1
        return self.frames == self.trigger


class KeywordCaptureTests(unittest.TestCase):
    def test_ambient_does_not_return_audio(self):
        capture = WakeCapture(FakeDetector(trigger=9999))
        for _ in range(200):
            self.assertIsNone(capture.feed(np.ones(480, dtype=np.float32)*.02, 16000))
        self.assertEqual(len(capture.history), 100)

    def test_trigger_preserves_inline_speech_and_resets(self):
        detector = FakeDetector()
        capture = WakeCapture(detector)
        speech = np.ones(480, dtype=np.float32)*.03
        quiet = np.zeros(480, dtype=np.float32)
        for _ in range(13):
            self.assertIsNone(capture.feed(speech, 16000))
        for _ in range(14):
            self.assertIsNone(capture.feed(quiet, 16000))
        result = capture.feed(quiet, 16000)
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 28*480)
        self.assertEqual(np.count_nonzero(result), 13*480)
        self.assertIsNone(capture.captured)
        self.assertEqual(detector.frames, 0)

    def test_continuous_noise_does_not_hold_wake_forever(self):
        capture = WakeCapture(FakeDetector(trigger=1))
        speech = np.ones(480, dtype=np.float32)*.03
        self.assertIsNone(capture.feed(speech, 16000))
        for _ in range(149):
            self.assertIsNone(capture.feed(speech, 16000))
        self.assertIsNotNone(capture.feed(speech, 16000))

    def test_pause_reset_discards_pending_audio(self):
        capture = WakeCapture(FakeDetector(trigger=1))
        self.assertIsNone(capture.feed(np.ones(480, dtype=np.float32), 16000))
        self.assertIsNotNone(capture.captured)
        capture.reset()
        self.assertIsNone(capture.captured)
        self.assertEqual(len(capture.history), 0)


if __name__ == "__main__":
    unittest.main()
