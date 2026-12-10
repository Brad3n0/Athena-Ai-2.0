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
        self.assertEqual(commands.match("pull up a youtube channel mrbeast")[0][0],"watch_youtube")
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
            with patch.object(server,"client",SimpleNamespace(post=AsyncMock(return_value=fake_response)),create=True),patch.object(server,"make_room",AsyncMock()),patch.object(v2_service,"current",return_value=svc),patch.object(v2_service.v2_storage,"free_bytes",return_value=100*1024**3):
                events=[json.loads(x) async for x in server._document_stream("athena","Make a PowerPoint on Florida history","pptx",{"tools_enabled":True},[])]
                tool=next(e for e in events if e["type"]=="tool")["result"]
                self.assertEqual(tool["format"],"pptx")
                self.assertTrue(tool["download"])
                self.assertEqual(len(Presentation(tool["file_path"]).slides),3)
                self.assertIn("Created your PPTX",next(e["content"] for e in events if e["type"]=="token"))
                Path(tool["file_path"]).unlink()
                self.assertNotIn("download",v2_jarvis.studio_status({"job_id":tool["job_id"]}))

    async def test_model_failure_does_not_claim_completion(self):
        with patch.object(server,"client",SimpleNamespace(post=AsyncMock(side_effect=RuntimeError("offline"))),create=True),patch.object(server,"make_room",AsyncMock()):
            events=[json.loads(x) async for x in server._document_stream("athena","Make a Word document about Florida","docx",{"tools_enabled":True},[])]
        self.assertIn("failed",next(e["content"] for e in events if e["type"]=="token"))
        self.assertNotIn("download",next(e["result"] for e in events if e["type"]=="tool"))

    def test_natural_requests_and_downloads(self):
        self.assertEqual(docs.request_format("Give me a PowerPoint on the Civil War"),"pptx")
        self.assertEqual(docs.request_format("Put together a slide deck about Florida"),"pptx")
        self.assertTrue(docs.wants_downloads("just put it under the downloads folder"))
        self.assertTrue(docs.wants_downloads("make it downloadable and put it under the download folder"))
        self.assertFalse(docs.wants_downloads("explain the download folder"))
        self.assertTrue(any(getattr(route,"path",None)=="/api/v2/files/{job_id}/save-downloads" and "POST" in (getattr(route,"methods",None) or set()) for route in server.app.routes))
        self.assertTrue(docs.confirmation("yeah make it"))
        self.assertEqual(docs.previous_document_request([{"role":"user","content":"Make me a PowerPoint on Florida"},{"role":"user","content":"yeah make it"}]),("Make me a PowerPoint on Florida","pptx"))

    def test_save_verified_download_no_overwrite(self):
        from athena.v2_studio import create_artifact
        from pptx import Presentation
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); folder=root/"Downloads"
            source=create_artifact(root,"source.pptx",{"title":"History","slides":[{"title":"Test","points":["Point"]}]})
            status={"download":"/api/v2/files/test","file_path":str(source),"format":"pptx","title":"History"}
            with patch.object(v2_jarvis,"studio_status",return_value=status),patch.object(v2_jarvis,"downloads_directory",return_value=folder),patch.object(v2_jarvis.store,"get_settings",return_value={"files_enabled":True}):
                one=Path(v2_jarvis.save_to_downloads("test")["saved_to"])
                two=Path(v2_jarvis.save_to_downloads("test")["saved_to"])
                self.assertNotEqual(one,two)
                self.assertEqual(len(Presentation(one).slides),2)
                self.assertEqual(one.read_bytes(),two.read_bytes())
                source.unlink()
                with self.assertRaises(OSError):v2_jarvis.save_to_downloads("test")

    async def test_http_save_downloads_and_browser_download(self):
        import httpx
        import io
        from pptx import Presentation
        from docx import Document
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            svc=v2_service.Service.__new__(v2_service.Service)
            svc.root=root/"studio";svc.root.mkdir()
            svc.queue=EchoQueue(svc.root/"jobs.db");svc.guard=GameGuard();svc.active=None;svc.resources=Resources()
            folder=root/"Downloads"
            with patch.object(v2_service,"current",return_value=svc),patch.object(v2_service.v2_storage,"free_bytes",return_value=100*1024**3),patch.object(v2_jarvis,"downloads_directory",return_value=folder),patch.object(v2_jarvis.store,"get_settings",return_value={"files_enabled":True,"studio_enabled":True}),patch.object(server.security,"pin_set",return_value=False):
                transport=httpx.ASGITransport(app=server.app,client=("127.0.0.1",12345))
                async with httpx.AsyncClient(transport=transport,base_url="http://localhost") as client:
                    for fmt in ("pptx","docx"):
                        ident=await svc.submit(v2_service.JobRequest(kind="studio",title="American Revolution",text="Origins\n- Independence\n\nLegacy\n- Constitution",format=fmt))
                        path="/api/v2/files/"+ident
                        original=await client.get(path)
                        self.assertEqual(original.status_code,200,original.text[:100] if original.status_code!=200 else "")
                        self.assertIn("attachment",original.headers["content-disposition"])
                        saved=await client.post(path+"/save-downloads",json={})
                        self.assertEqual(saved.status_code,200,saved.text)
                        target=Path(saved.json()["saved_to"])
                        self.assertEqual(target.parent,folder)
                        self.assertEqual(target.read_bytes(),original.content)
                        if fmt=="pptx":self.assertGreaterEqual(len(Presentation(io.BytesIO(original.content)).slides),2)
                        else:self.assertTrue(Document(io.BytesIO(original.content)).paragraphs)
                        again=await client.post(path+"/save-downloads",json={})
                        self.assertEqual(again.status_code,200)
                        self.assertNotEqual(again.json()["saved_to"],str(target))
                        (svc.root/(ident+"."+fmt)).unlink()
                        self.assertEqual((await client.get(path)).status_code,404)
                        self.assertEqual((await client.post(path+"/save-downloads",json={})).status_code,400)
