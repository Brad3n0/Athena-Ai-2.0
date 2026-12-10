import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from athena import v2_native_mic as native

class NativeCaptureTests(unittest.TestCase):
    def run_capture(self, amplitude, available=True):
        class Stream:
            def __init__(self, **kw):self.cb=kw["callback"]
            def __enter__(self):
                self.cb(np.full((800,1),amplitude,dtype=np.float32),800,None,None)
                return self
            def __exit__(self,*args):pass
        sd=SimpleNamespace(InputStream=Stream,query_devices=lambda *a:{"name":"Test headset"})
        with patch.dict(sys.modules,{"sounddevice":sd}),patch.object(native.wake,"input_config_channels",return_value=(1,16000,1)),patch.object(native.wake,"paused",return_value=False),patch.object(native.wake,"set_paused") as paused,patch.object(native.time,"sleep"),patch.object(native.speech,"available",return_value=available),patch.object(native.speech,"transcribe_full",return_value={"text":"Hello Athena"}) as stt:
            result=native.capture("1",seconds=.01)
            self.assertEqual(paused.call_args_list[0].args,(True,))
            self.assertEqual(paused.call_args_list[-1].args,(False,))
            return result,stt.call_count
    def test_native_audio_reaches_whisper(self):
        result,count=self.run_capture(.02)
        self.assertEqual(result["text"],"Hello Athena")
        self.assertEqual(result["device"],"Test headset")
        self.assertEqual(count,1)
    def test_silent_input_is_not_transcribed(self):
        result,count=self.run_capture(0)
        self.assertIn("no usable signal",result["error"])
        self.assertEqual(count,0)
    def test_missing_recognition_is_distinguished_from_mic_failure(self):
        result,count=self.run_capture(.02,False)
        self.assertIn("recognition is missing",result["error"])
        self.assertEqual(count,0)
