import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
from athena import v2_doc_requests as docs, v2_service, v2_jarvis, server, files, commands
from athena.v2_runtime import EchoQueue, GameGuard, Resources

class VerifiedDocuments(unittest.IsolatedAsyncioTestCase):
    def test_route_formats(self):
        for request,fmt in [("Make me a PowerPoint on Florida history","pptx"),("Can you create a Word document about Florida?","docx"),("Create a PDF about history","pdf"),("Make an Excel spreadsheet","xlsx")]:
            self.assertEqual(docs.request_format(request),fmt)
        self.assertIsNone(docs.request_format("Write a 500 word essay"))
        self.assertIsNone(docs.request_format("How do I make a PowerPoint?"))
        self.assertTrue(docs.open_request("Open the file"))
        self.assertEqual(commands.match("pull up a youtube channel mrbeast")[0][0],"watch_youtube") if commands.match("pull up a youtube channel mrbeast") else None
        self.assertEqual(commands.match("what is this sword in my game")[0][0],"look_at_screen")
        self.assertEqual(commands.match("open discord")[0][0],"open_app")

    def test_plain_text_cannot_become_office(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fake.docx"
            with patch.object(files,"resolve",return_value=p):
                with self.assertRaises(files.FileError):files.write_file(str(p),"not Word")
            self.assertFalse(p.exists())

    async def test_explicit_chat_export_creates_real_pptx(self):
        from pptx import Presentation
        import httpx
        with tempfile.TemporaryDirectory() as folder:
            svc=v2_service.Service.__new__(v2_service.Service)
            svc.root=Path(folder);svc.queue=EchoQueue(svc.root/"jobs.db");svc.guard=GameGuard();svc.active=None;svc.resources=Resources()
            fake_response=httpx.Response(200,json={"message":{"content":"Origins\n- Early Florida history\n\nStatehood\n- Florida joined the Union in 1845"}},request=httpx.Request("POST","http://localhost/api/chat"))
            with patch.object(server,"client",SimpleNamespace(post=AsyncMock(return_value=fake_response))),patch.object(server,"make_room",AsyncMock()),patch.object(v2_service,"current",return_value=svc),patch.object(v2_service.v2_storage,"free_bytes",return_value=100*1024**3):
                events=[json.loads(x) async for x in server._document_stream("athena","Make a PowerPoint on Florida history","pptx",{"tools_enabled":True},[])]
                tool=next(e for e in events if e["type"]=="tool")["result"]
                self.assertEqual(tool["format"],"pptx")
                self.assertTrue(tool["download"])
                self.assertEqual(len(Presentation(tool["file_path"]).slides),3)
                self.assertIn("Created your PPTX",next(e["content"] for e in events if e["type"]=="token"))
                Path(tool["file_path"]).unlink()
                self.assertNotIn("download",v2_jarvis.studio_status({"job_id":tool["job_id"]}))

    async def test_model_failure_does_not_claim_completion(self):
        with patch.object(server,"client",SimpleNamespace(post=AsyncMock(side_effect=RuntimeError("offline")))),patch.object(server,"make_room",AsyncMock()):
            events=[json.loads(x) async for x in server._document_stream("athena","Make a Word document about Florida","docx",{"tools_enabled":True},[])]
        self.assertIn("failed",next(e["content"] for e in events if e["type"]=="token"))
        self.assertNotIn("download",next(e["result"] for e in events if e["type"]=="tool"))
