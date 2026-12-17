import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from athena import files,v2_context,v2_doc_requests,v2_inbox,v2_service,commands,v2_gmail
from athena.v2_studio import create_artifact

class OptimizationTests(unittest.TestCase):
    def test_content_search_real_office_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            create_artifact(root,"unrelated.docx",{"title":"Notes","sections":[{"text":"Unique mitochondria term"}]})
            create_artifact(root,"slides.pptx",{"title":"Biology","slides":[{"title":"Cells","points":["Unique mitochondria term"]}]})
            create_artifact(root,"data.xlsx",{"title":"Data","rows":[["Unique mitochondria term"]]})
            with patch.object(files,"roots",return_value=[root]):
                result=files.find_files(contains="unique mitochondria")
                self.assertEqual(result["count"],3)
                self.assertIn("Unique mitochondria term",files.read_file(str(root/"unrelated.docx"))["content"])
                self.assertIn("Unique mitochondria term",files.read_file(str(root/"slides.pptx"))["content"])

    def test_speaker_notes_are_not_visible_bullets(self):
        from pptx import Presentation
        with tempfile.TemporaryDirectory() as d:
            spec=v2_service.make_spec("Science","Cells\n- Cell structure\nNotes: Explain the membrane.","pptx")
            self.assertEqual(spec["slides"][0]["points"],["Cell structure"])
            path=create_artifact(Path(d),"notes.pptx",spec)
            slide=Presentation(path).slides[1]
            self.assertIn("Explain the membrane.",slide.notes_slide.notes_text_frame.text)
            self.assertFalse(any("Explain the membrane." in s.text for s in slide.shapes if s.has_text_frame))

    def test_briefing_and_context(self):
        self.assertTrue(v2_doc_requests.briefing_request("give me my morning briefing"))
        self.assertFalse(v2_doc_requests.briefing_request("write an email to my professor"))
        with patch.object(v2_inbox,"snapshot",return_value={"enabled":False,"status":"Not connected"}),patch("athena.scheduler.pending",return_value=[]):
            self.assertIn("Connect your accounts",v2_inbox.briefing())
        with patch.object(v2_inbox,"snapshot",return_value={"enabled":True,"status":"Connected","checked":1,"mail":[{"subject":"Exam","sender":"Professor","important":True}],"agenda":[]}),patch("athena.scheduler.pending",return_value=[]):
            self.assertIn("Watched: Exam",v2_inbox.briefing())
        self.assertIn("User: prefer navy",v2_context.fallback_summary("Earlier",[{"role":"user","content":"prefer navy"}]))
        self.assertEqual(commands.match("what am I looking at")[0][0],"look_at_screen")

    def test_gmail_credentials_never_enter_settings(self):
        cred=MagicMock(CRED_TYPE_GENERIC=1,CRED_PERSIST_LOCAL_MACHINE=2)
        conn=MagicMock()
        address="example@gmail.com"
        password="abcd efgh ijkl mnop"
        with patch.object(v2_gmail,"_credential_module",return_value=cred),patch.object(v2_gmail,"_imap",return_value=conn),patch.object(v2_gmail.store,"get_settings",return_value={}),patch.object(v2_gmail.store,"update_settings") as save:
            self.assertEqual(v2_gmail.connect(address,password),address)
            self.assertEqual(cred.CredWrite.call_args.args[0]["CredentialBlob"],b"abcdefghijklmnop")
            save.assert_called_once_with({v2_gmail.KEY:[address]})
            with self.assertRaises(ValueError):v2_gmail.connect("school@university.edu",password)
            with self.assertRaises(ValueError):v2_gmail.connect(address,"regular-password-too-long")

    def test_gmail_fetches_only_headers_in_readonly_mailbox(self):
        conn=MagicMock()
        conn.select.return_value=("OK",[b"1"])
        conn.uid.side_effect=[("OK",[b"123"]),("OK",[(b"header",b"From: Advisor <advisor@example.com>\r\nSubject: Exam dates\r\nDate: Thu, 17 Dec 2026 12:00:00 +0000\r\n\r\n")])]
        with patch.object(v2_gmail,"_read_password",return_value="test"),patch.object(v2_gmail,"_imap",return_value=conn):
            rows=v2_gmail.read_unread("example@gmail.com")
        conn.select.assert_called_once_with("INBOX",readonly=True)
        self.assertEqual(conn.uid.call_args_list[-1].args,("fetch",b"123","(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"))
        self.assertEqual(rows[0]["subject"],"Exam dates")
        self.assertEqual(rows[0]["account"],"example@gmail.com")

    def test_echo_aggregates_multiple_accounts(self):
        settings={"custom_v2_outlook_read":True,"custom_v2_outlook_watch":"advisor"}
        mail={"id":"1","account":"school@example.edu","subject":"Exam","sender":"Advisor","received":"today"}
        gmail={"id":"2","account":"example@gmail.com","subject":"Personal","sender":"Friend","received":"today"}
        with patch.object(v2_inbox.store,"get_settings",return_value=settings),patch.object(v2_gmail,"accounts",return_value=["example@gmail.com"]),patch.object(v2_gmail,"read_unread",return_value=[gmail]),patch.object(v2_inbox,"_read",return_value=([mail],[],["school@example.edu"])),patch("athena.v2_voice.protected",return_value=False),patch.object(v2_inbox,"_seen",None),patch.object(v2_inbox,"_state",{}):
            v2_inbox.poll()
            state=v2_inbox.snapshot()
            self.assertEqual(len(state["mail"]),2)
            self.assertEqual(state["accounts"],["school@example.edu","example@gmail.com"])
            self.assertTrue(state["mail"][0]["important"])

    def test_connection_intent_and_address_follow_up(self):
        for query in ("hey athena how do i connect my emails to you", "Connect my Gmail", "how do I link my school email", "like that's your email", "forward my emails to you"):
            self.assertTrue(v2_doc_requests.email_setup_request(query),query)
        history=[{"role":"user","content":"How do I connect my emails to you?"},{"role":"assistant","content":"Wrong old instructions."},{"role":"user","content":"do example@gmail.com"}]
        self.assertTrue(v2_doc_requests.email_setup_request(history[-1]["content"],history))
        for query in ("Write an email to my professor","Send an email to Alex","Save a contact for example@gmail.com","How do I add my inbox to Thunderbird?"):
            self.assertFalse(v2_doc_requests.email_setup_request(query),query)
        self.assertTrue(v2_doc_requests.briefing_request("do i have any new emails"))


class EmailConnectionRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def test_account_setup_bypasses_model_even_in_research(self):
        import json, httpx
        from athena import server, store
        settings={**store.DEFAULT_SETTINGS,"emotion_tracking":False}
        with patch.object(store,"get_settings",return_value=settings),patch("athena.reflect.touch"),patch.object(v2_inbox,"snapshot",return_value={"enabled":False,"accounts":[]}),patch.object(server,"build_system_prompt",side_effect=AssertionError("Model should not run")):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),base_url="http://localhost:8765") as api:
                response=await api.post("/api/chat",json={"model":"mock","mode":"assistant","research":True,"messages":[{"role":"user","content":"hey athena how do i connect my emails to you"}]})
        self.assertEqual(response.status_code,200)
        events=[json.loads(line) for line in response.text.splitlines()]
        self.assertTrue(any(e.get("type")=="account_setup" and e.get("target")=="echo" for e in events))
        text="".join(e.get("content","") for e in events)
        self.assertIn("don't need an email address for me",text)
        self.assertNotIn("forward",text)
        self.assertFalse(any(e["type"]=="tool_start" for e in events))

    async def test_connect_outlook_requires_local_explicit_action(self):
        from athena import server,store
        from fastapi import HTTPException
        with patch.object(server,"_from_this_pc",return_value=True),patch.object(store,"get_settings",return_value={}),patch.object(store,"update_settings") as save,patch.object(v2_inbox,"open_classic_outlook") as launch,patch.object(v2_inbox,"request_refresh") as refresh:
            result=await v2_service.echo_outlook_connect(MagicMock())
            self.assertFalse(result["verified"])
            launch.assert_called_once()
            save.assert_called_once_with({"custom_v2_outlook_read":True,"custom_v2_outlook_all_accounts":True})
            refresh.assert_called_once_with(reset=True)
        with patch.object(server,"_from_this_pc",return_value=False),patch.object(v2_inbox,"open_classic_outlook") as launch:
            with self.assertRaises(HTTPException) as error:
                await v2_service.echo_outlook_connect(MagicMock())
            self.assertEqual(error.exception.status_code,403)
            launch.assert_not_called()
