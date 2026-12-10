import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from athena import v2_service
from athena.v2_runtime import EchoQueue, GameGuard, Resources

class StudioExports(unittest.IsolatedAsyncioTestCase):
    async def test_immediate_real_files_during_protection(self):
        from docx import Document
        from pptx import Presentation
        from openpyxl import load_workbook
        from pypdf import PdfReader
        with tempfile.TemporaryDirectory() as folder:
            s = v2_service.Service.__new__(v2_service.Service)
            s.root = Path(folder)
            s.queue = EchoQueue(s.root / "jobs.db")
            s.guard = GameGuard()
            s.active = None
            s.resources = Resources(gaming=True,voice_call=True)
            cases = {"docx":"# Causes\nSlavery and secession", "pptx":"Causes\n- Slavery\n\nAftermath\n- Reconstruction", "xlsx":"Topic,Year\nWar,1861", "pdf":"# History\nCivil War"}
            with patch.object(v2_service.v2_storage,"free_bytes",return_value=100*1024**3):
                for fmt, content in cases.items():
                    ident = await s.submit(v2_service.JobRequest(kind="studio",title="American Civil War",text=content,format=fmt))
                    job = s.job_view(s.queue.get(ident))
                    self.assertEqual(job["status"],"done")
                    self.assertTrue(job["download"])
                    path = Path(job["file_path"])
                    self.assertGreater(path.stat().st_size,0)
                    if fmt=="docx": self.assertIn("Slavery", " ".join(p.text for p in Document(path).paragraphs))
                    elif fmt=="pptx": self.assertEqual(len(Presentation(path).slides),3)
                    elif fmt=="xlsx": self.assertEqual(load_workbook(path).active["A2"].value,"War")
                    else: self.assertIn("Civil War",PdfReader(path).pages[0].extract_text())
                    self.assertFalse(await s.run_document(ident))
                    path.unlink()
                    self.assertNotIn("download",s.job_view(s.queue.get(ident)))

    async def test_scheduled_and_low_disk(self):
        with tempfile.TemporaryDirectory() as folder:
            s=v2_service.Service.__new__(v2_service.Service)
            s.root=Path(folder)
            s.queue=EchoQueue(s.root/"jobs.db")
            s.guard=GameGuard()
            s.active=None
            s.resources=Resources(gaming=True)
            with patch.object(v2_service.v2_storage,"free_bytes",return_value=0):
                future=await s.submit(v2_service.JobRequest(kind="studio",title="Later",text="Body",format="docx",delay_minutes=5))
                self.assertFalse(await s.run_document(future))
                now=await s.submit(v2_service.JobRequest(kind="studio",title="Now",text="Body",format="docx"))
                self.assertEqual(s.queue.get(now)["status"],"review")
