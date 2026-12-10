"""Focused regression tests for the latency and native microphone fixes."""
import unittest
from athena import v2_context, v2_policy, commands, wake

class LatencyTests(unittest.TestCase):
    def test_standalone_only(self):
        for text in ("hey Athena", "what is 2 + 2?", "calculate -4.5 * 2"):
            self.assertTrue(v2_context.standalone_reflex(text))
        for text in ("what about it?", "thank you", "define this", "what is my balance?"):
            self.assertFalse(v2_context.standalone_reflex(text))

    def test_recall_only_relevant(self):
        memories=[{"text":"Dog named Rex"},{"text":"Car is a Nissan Altima"},{"text":"Likes pasta"}]
        self.assertEqual(v2_policy.recall(memories,"What is my dog's name?"),memories[:1])
        self.assertEqual(v2_policy.recall(memories,"What is quantum physics?"),[])
        self.assertEqual(v2_policy.recall(memories,"What do you remember about me?"),memories)
        self.assertEqual(v2_policy.recall(memories,"dog",limit=0),[])

    def test_direct_commands(self):
        self.assertEqual(commands.match("Open Discord"),[("open_app",{"name":"discord"})])
        self.assertEqual(commands.match("Open Steam"),[("open_app",{"name":"steam"})])
        url="https://example.com/CaseSensitive?q=AbC"
        self.assertEqual(commands.match("open "+url),[("open_website",{"site":url})])

    def test_mic_channel_selection(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Voice add-on not installed")
        stereo=np.array([[0,.01],[0,-.05],[0,.03]],dtype=np.float32)
        np.testing.assert_array_equal(wake.strongest_channel(stereo),stereo[:,1])
        np.testing.assert_array_equal(wake.strongest_channel(np.zeros((3,2),dtype=np.float32)),np.zeros(3,dtype=np.float32))

    def test_native_format(self):
        class FakeSD:
            @staticmethod
            def query_devices(device,kind):
                return {"max_input_channels":2,"default_samplerate":48000}
            @staticmethod
            def check_input_settings(**kw):
                if kw["samplerate"]!=48000:raise ValueError("Unsupported")
        self.assertEqual(wake.input_config_channels(FakeSD,"2"),(2,48000,2))

if __name__=="__main__":
    unittest.main()
