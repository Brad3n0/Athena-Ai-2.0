import tempfile
import unittest
from pathlib import Path

from athena import v2_skills, v2_doc_requests, v2_service, knowledge
from athena.v2_studio import create_artifact


class SkillTests(unittest.TestCase):
    def test_only_relevant_skills(self):
        self.assertEqual(v2_skills.select("hello"), ())
        self.assertEqual(v2_skills.select("open Discord"), ())
        self.assertEqual(v2_skills.select("/humanizer this paragraph"), ("humanizer",))
        self.assertEqual(v2_skills.select("fix this bug"), ("engineering",))
        self.assertEqual(v2_skills.select("make a network diagram"), ("diagram",))
        self.assertEqual(v2_skills.select("teach me Python"), ("tutor",))
        self.assertEqual(v2_skills.select("summarize my PDF"), ("documents",))
        self.assertEqual(v2_skills.select("Echo plan my project"), ("echo",))

    def test_prompts_are_scoped(self):
        self.assertEqual(v2_skills.prompt("hello"), "")
        self.assertIn("actual test results", v2_skills.prompt("/superpowers fix it"))
        self.assertIn("Layout: process", v2_doc_requests.prompt_for("pptx"))
        self.assertNotIn("Layout: process", v2_doc_requests.prompt_for("docx"))

    def test_editable_process_and_comparison(self):
        from pptx import Presentation
        spec=v2_service.make_spec("Example", "Process\nLayout: process\n- Input\n- Review\n- Export\n\nCompare\nLayout: comparison\n- A: first option\n- B: second option", "pptx")
        self.assertEqual(spec["slides"][0]["layout"], "process")
        self.assertEqual(spec["slides"][1]["layout"], "comparison")
        self.assertEqual(spec["slides"][0]["points"], ["Input", "Review", "Export"])
        with tempfile.TemporaryDirectory() as directory:
            path=create_artifact(Path(directory),"example.pptx",spec)
            deck=Presentation(path)
            self.assertEqual(len(deck.slides),3)
            self.assertIn("Export", knowledge.extract(path))
            self.assertIn("first option", knowledge.extract(path))
            for slide in deck.slides:
                for shape in slide.shapes:
                    self.assertGreaterEqual(shape.left,0)
                    self.assertLessEqual(shape.left+shape.width,deck.slide_width+100)
                    self.assertLessEqual(shape.top+shape.height,deck.slide_height+100)

    def test_excel_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            path=create_artifact(Path(directory),"example.xlsx",{"rows":[["Fruit","Count"],["Apple",3]]})
            text=knowledge.extract(path)
            self.assertIn("Apple",text)
            self.assertIn("3",text)
