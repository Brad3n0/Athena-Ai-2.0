import tempfile
import time
import unittest
from pathlib import Path
from athena.v2_runtime import EchoQueue, GameGuard, Resources

class EchoProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"echo.db"
        self.q=EchoQueue(self.path)
        self.guard=GameGuard()
        self.now=time.time()
    def profile(self, tier="light"):
        return self.q.create_profile({"kind":"draft","title":"Study","text":"Plan"},tier,60,self.now,"context")
    def test_persistence_and_no_overlap(self):
        ident=self.profile()
        self.assertEqual(self.q.schedule_profiles(self.now),1)
        q=EchoQueue(self.path)
        self.assertEqual(q.profiles()[0]["id"],ident)
        self.assertEqual(q.schedule_profiles(self.now+7200),0)
        job=q.claim(self.guard,Resources())
        self.assertEqual(job["payload"]["echo_memory"],"context")
        q.finish(job["id"],{"message":"prior"})
        self.assertEqual(q.schedule_profiles(self.now+7200),1)
        self.assertEqual(q.schedule_profiles(self.now+14400),0)
    def test_pause(self):
        ident=self.profile()
        self.q.schedule_profiles(self.now)
        self.q.configure_profile(ident,"pause")
        self.assertIsNone(self.q.claim(self.guard,Resources()))
        self.assertEqual(self.q.schedule_profiles(self.now+7200),0)
        self.q.configure_profile(ident,"run_now")
        self.assertEqual(self.q.schedule_profiles(time.time()+1),1)
    def test_failure_pauses_and_resume(self):
        ident=self.profile()
        self.q.schedule_profiles(self.now)
        j=self.q.claim(self.guard,Resources())
        self.q.finish(j["id"],{"message":"failed"},False)
        self.q.schedule_profiles(self.now+7200)
        self.assertFalse(self.q.profiles()[0]["enabled"])
        self.q.configure_profile(ident,"run_now")
        self.assertEqual(self.q.schedule_profiles(time.time()+1),1)
    def test_protected(self):
        self.profile("normal")
        self.q.schedule_profiles(self.now)
        self.assertIsNone(self.q.claim(self.guard,Resources(gaming=True,free_vram_gb=16)))
        self.assertIsNotNone(self.q.claim(self.guard,Resources(free_vram_gb=16)))
    def test_edit_delete(self):
        ident=self.profile()
        self.q.configure_profile(ident,"memory","new context")
        self.assertEqual(self.q.profiles()[0]["memory"],"new context")
        self.q.configure_profile(ident,"delete")
        self.assertEqual(self.q.profiles(),[])
