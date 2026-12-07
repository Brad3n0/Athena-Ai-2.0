import tempfile
import unittest
from pathlib import Path
from athena.v2_adaptive import classify,Transition
from athena.v2_storage import fits,reserve,model_cap,directory_bytes,GIB,snapshot

class AdaptiveTests(unittest.TestCase):
    def test_priority(self):
        self.assertEqual(classify("WINWORD.EXE",10,True,True),"gaming")
        self.assertEqual(classify("WINWORD.EXE",10,False,True),"quiet")
        self.assertEqual(classify("WINWORD.EXE",10),"productivity")
        self.assertEqual(classify("Code.exe",10),"developer")
        self.assertEqual(classify("chrome.exe",400),"autonomous")
    def test_hysteresis(self):
        t=Transition()
        self.assertEqual(t.update("gaming",0),"gaming")
        self.assertEqual(t.update("assistant",1),"gaming")
        self.assertEqual(t.update("assistant",15),"gaming")
        self.assertEqual(t.update("assistant",16),"assistant")
    def test_reserve(self):
        self.assertFalse(fits(21*GIB,2*GIB,20))
        self.assertTrue(fits(22*GIB,2*GIB,20))
        self.assertEqual(reserve({}),20)
        self.assertEqual(model_cap({}),35)
    def test_scan(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            (p/"brain").mkdir()
            (p/"brain"/"test").write_bytes(b"123")
            self.assertEqual(directory_bytes(p/"brain"),3)
            self.assertEqual(len(snapshot(p,p,{},True)["volumes"]),2)
