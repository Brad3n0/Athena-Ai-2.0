import unittest
from unittest.mock import patch
import io
import wave

from athena import tts

class OfflineVoiceTests(unittest.TestCase):
    def test_presets(self):
        for name in ("athena_velvet", "athena_whisper"):
            self.assertIn(name, tts.VOICES)
            self.assertAlmostEqual(sum(weight for _, weight in tts.PRESETS[name]), 1.0)
            self.assertLess(tts.DELIVERY[name][0], 1.0)

    def test_local_wav_and_pacing(self):
        import numpy as np
        class FakeEngine:
            def get_voice_style(self, name):
                return np.ones((1, 256), dtype=np.float32)
            def create(self, text, voice, speed, lang):
                self.speed = speed
                self.lang = lang
                return np.full(2400, .2, dtype=np.float32), 24000
        engine = FakeEngine()
        with patch.object(tts, "_get_engine", return_value=engine):
            for name in ("athena_velvet", "athena_whisper"):
                audio = tts.synthesize("Hello", name, 1.0, "en")
                self.assertAlmostEqual(engine.speed, tts.DELIVERY[name][0])
                self.assertEqual(engine.lang, "en-us")
                with wave.open(io.BytesIO(audio), "rb") as wav:
                    self.assertEqual(wav.getframerate(), 24000)
                    self.assertEqual(wav.getnchannels(), 1)
                    data = np.frombuffer(wav.readframes(2400), dtype="<i2")
                    self.assertEqual(data[0], 0)
                    self.assertEqual(data[-1], 0)
                    self.assertGreater(int(data.max()), 0)
