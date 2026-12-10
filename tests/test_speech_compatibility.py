import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from athena import speech


class SpeechCompatibilityTests(unittest.TestCase):
    def test_retries_removed_pyav_keyword(self):
        model=Mock()
        model.transcribe.side_effect=[TypeError("open() got an unexpected keyword argument 'metadata_errors'"),([SimpleNamespace(text="Hello Athena")], SimpleNamespace(language="en"))]
        samples=object()
        with patch.object(speech,"_get_model",return_value=model),patch.object(speech,"decode_compatible",return_value=samples) as decode:
            self.assertEqual(speech.transcribe_full("recording.webm")["text"],"Hello Athena")
            decode.assert_called_once_with("recording.webm")
            self.assertIs(model.transcribe.call_args.args[0],samples)

    def test_unrelated_error_is_not_retried(self):
        model=Mock()
        model.transcribe.side_effect=TypeError("another error")
        with patch.object(speech,"_get_model",return_value=model),patch.object(speech,"decode_compatible") as decode:
            with self.assertRaisesRegex(TypeError,"another error"):
                speech.transcribe_full("recording.webm")
            decode.assert_not_called()

    def test_normal_path(self):
        model=Mock()
        model.transcribe.return_value=([SimpleNamespace(text="Works")],SimpleNamespace(language="en"))
        with patch.object(speech,"_get_model",return_value=model),patch.object(speech,"decode_compatible") as decode:
            self.assertEqual(speech.transcribe_full("recording.webm")["text"],"Works")
            decode.assert_not_called()

    def test_decode_real_wav(self):
        import tempfile, wave, struct
        from pathlib import Path
        try:
            import av
            import numpy as np
        except ImportError:
            self.skipTest("Voice dependencies not installed")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.wav"
            with wave.open(str(p),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000)
                w.writeframes(struct.pack("<800h",*([500]*800)))
            samples=speech.decode_compatible(str(p))
            self.assertEqual(samples.dtype,np.float32)
            self.assertEqual(len(samples),1600)
            self.assertGreater(float(np.max(np.abs(samples))),0)
