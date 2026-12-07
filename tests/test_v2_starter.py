import tempfile, unittest, time, zipfile
from pathlib import Path
from athena.v2_runtime import GameGuard, Resources, EchoQueue
from athena.v2_studio import create_artifact

class StarterTests(unittest.TestCase):
    def test_gaming(self):
        g=GameGuard(); r=Resources(gaming=True,free_vram_gb=16)
        self.assertTrue(g.decide('light',r).allowed)
        self.assertFalse(g.decide('normal',r).allowed)
    def test_call_and_unknown(self):
        g=GameGuard(); self.assertFalse(g.decide('fast',Resources(voice_call=True,free_vram_gb=16)).allowed)
        self.assertFalse(g.decide('fast',Resources()).allowed)
    def test_idle(self):
        self.assertTrue(GameGuard().decide('normal',Resources(free_vram_gb=12)).allowed)
    def test_queue(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'queue.sqlite'; q=EchoQueue(p); heavy=q.add({'task':'draft'},'normal'); light=q.add({'task':'remind'},'light')
            j=q.claim(GameGuard(),Resources(gaming=True)); self.assertEqual(j['id'],light)
            self.assertIsNone(q.claim(GameGuard(),Resources(free_vram_gb=16)))
            q.finish(light,{'ok':True}); q=EchoQueue(p)
            self.assertEqual(q.claim(GameGuard(),Resources(free_vram_gb=16))['id'],heavy)
    def test_expired(self):
        with tempfile.TemporaryDirectory() as d:
            q=EchoQueue(Path(d)/'q'); q.add({},'light'); q.claim(GameGuard(),Resources(),.001); time.sleep(.02)
            self.assertIsNone(q.claim(GameGuard(),Resources())); self.assertEqual(q.list()[0]['status'],'review')
    def test_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            for ext in ('docx','pptx','xlsx','pdf'):
                p=create_artifact(d,'test.'+ext,{'title':'Athena','sections':[{'heading':'Test','text':'Hello'}],'slides':[{'title':'Test','points':['Hello']}],'rows':[['=1+1',2]]})
                self.assertTrue(p.stat().st_size>100)
                if ext!='pdf': self.assertTrue(zipfile.is_zipfile(p))
                else: self.assertTrue(p.read_bytes().startswith(b'%PDF'))
                with self.assertRaises(FileExistsError): create_artifact(d,p.name,{})
            from openpyxl import load_workbook
            self.assertEqual(load_workbook(Path(d)/'test.xlsx').active['A1'].data_type,'s')
    def test_path(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): create_artifact(d,'../test.pdf',{})

if __name__=='__main__': unittest.main()
