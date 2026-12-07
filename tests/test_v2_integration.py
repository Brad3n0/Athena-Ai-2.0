import tempfile
import unittest
from pathlib import Path
from athena.v2_runtime import GameGuard, Resources, EchoQueue
from athena.v2_service import local_backend, make_spec, JobRequest

class IntegrationTests(unittest.TestCase):
    def test_guard(self):
        guard=GameGuard()
        self.assertTrue(guard.decide("light", Resources(gaming=True)).allowed)
        self.assertFalse(guard.decide("render", Resources(gaming=True)).allowed)
        self.assertTrue(guard.decide("render", Resources()).allowed)
        self.assertFalse(guard.decide("normal", Resources(voice_call=True,free_vram_gb=16)).allowed)
        self.assertFalse(guard.decide("normal", Resources()).allowed)

    def test_local_backend(self):
        self.assertEqual(local_backend("http://127.0.0.1:11434/"),"http://127.0.0.1:11434")
        for bad in ("https://example.org","http://localhost@remote.example","http://127.0.0.1:11434/api"):
            with self.assertRaises(ValueError): local_backend(bad)

    def test_spec(self):
        self.assertEqual(make_spec("T","A,B\n1,2","xlsx")["rows"],[["A","B"],["1","2"]])
        self.assertEqual(make_spec("T","Slide 1\n- First\n\nSlide 2\n- Second","pptx")["slides"][1]["title"],"Slide 2")
        self.assertEqual(make_spec("T","# Header\nBody","docx")["sections"][0]["heading"],"Header")

    def test_cancel_defer(self):
        with tempfile.TemporaryDirectory() as tmp:
            q=EchoQueue(Path(tmp)/"queue.db")
            ident=q.add({},"render")
            self.assertIsNone(q.claim(GameGuard(), Resources(gaming=True)))
            self.assertEqual(q.claim(GameGuard(), Resources())["id"],ident)
            q.defer(ident,60)
            self.assertIsNone(q.claim(GameGuard(), Resources()))
            self.assertTrue(q.cancel(ident))
            self.assertFalse(q.cancel(ident))

    def test_request_limits(self):
        with self.assertRaises(ValueError): JobRequest(kind="shell",title="T",text="test")
        with self.assertRaises(ValueError): JobRequest(kind="reminder",title="T",text="test",delay_minutes=-1)
