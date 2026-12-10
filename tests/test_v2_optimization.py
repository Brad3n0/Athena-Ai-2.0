import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from athena import files,v2_context,v2_doc_requests,v2_inbox,v2_service,commands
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
