import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from athena import v2_jarvis, v2_service
from athena.v2_studio import create_artifact


class JarvisTests(unittest.IsolatedAsyncioTestCase):
    async def test_queue_is_not_completed_file(self):
        ident = "a" * 32
        submit = AsyncMock(return_value=ident)
        job = {"status":"queued","payload":json.dumps({"kind":"studio","title":"Test","format":"pptx"}),"result":None}
        svc = SimpleNamespace(submit=submit,queue=SimpleNamespace(get=lambda key:job),
                              job_view=lambda j:{"result":None,"reason":"Waiting"})
        with patch.object(v2_service, "current", return_value=svc):
            out = await v2_jarvis.queue_document(
                {"title": "Test", "content": "Body", "format": "pptx", "theme": "dark"}, {})
        self.assertEqual(out["status"], "queued")
        self.assertNotIn("download", out)
        self.assertEqual(submit.call_args.args[0].theme, "dark")

    def test_download_requires_done_document(self):
        ident = "a" * 32
        job = {"status": "queued", "payload": json.dumps({"kind": "studio", "title": "Test"}),
               "result": json.dumps({"format": "docx", "file": ident + ".docx"})}
        with tempfile.TemporaryDirectory() as folder:
            svc = v2_service.Service.__new__(v2_service.Service)
            svc.root = Path(folder)
            svc.queue = SimpleNamespace(get=lambda key:job,counts=lambda:{})
            svc.active = None
            svc.guard = v2_service.GameGuard()
            svc.resources = v2_service.Resources()
            job.update(id=ident,due=0,tier="render")
            with patch.object(v2_service, "current", return_value=svc):
                self.assertNotIn("download", v2_jarvis.studio_status({"job_id": ident}))
                job["status"] = "done"
                self.assertNotIn("download", v2_jarvis.studio_status({"job_id": ident}))
                fake=svc.root / (ident+".docx")
                fake.write_bytes(b"test")
                self.assertNotIn("download",v2_jarvis.studio_status({"job_id":ident}))
                fake.unlink()
                create_artifact(svc.root,ident+".docx",{"title":"Test","sections":[{"text":"Actual document"}]})
                self.assertEqual(v2_jarvis.studio_status({"job_id": ident})["download"], "/api/v2/files/" + ident)
                self.assertIn("error", v2_jarvis.studio_status({"job_id": "../test"}))

    async def test_paused_tick_skips_new_work(self):
        with patch.object(v2_service.store, "get_settings", return_value={"custom_v2_pause_background": True}):
            await v2_service.Service.tick(SimpleNamespace())

    def test_theme_validation(self):
        with self.assertRaises(ValueError):
            v2_service.JobRequest(kind="studio", title="T", text="Body", format="pptx", theme="invalid")

    def test_presentation_theme(self):
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        with tempfile.TemporaryDirectory() as folder:
            path = create_artifact(Path(folder), "Test.pptx", {
                "title": "Title", "theme": "navy_gold",
                "slides": [{"title": "Topic", "points": ["One", "Two"]}]
            })
            deck = Presentation(path)
            self.assertEqual(len(deck.slides), 2)
            self.assertEqual(deck.slides[1].background.fill.fore_color.rgb, RGBColor(12, 23, 42))
            self.assertEqual(deck.slides[1].shapes.title.text, "Topic")
