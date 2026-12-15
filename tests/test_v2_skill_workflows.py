import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from athena import v2_learning_paths, v2_service, v2_review_workflow, store
from athena.v2_studio import create_artifact

class LearningTests(unittest.TestCase):
    def test_persistence_and_validation(self):
        with tempfile.TemporaryDirectory() as d, patch.object(v2_learning_paths,"_file",return_value=Path(d)/"paths.json"):
            item=v2_learning_paths.create("Python",["Basics","Projects"])
            v2_learning_paths.update(item["id"],0,True)
            self.assertTrue(v2_learning_paths.paths()[0]["lessons"][0]["done"])
            with self.assertRaises(ValueError):v2_learning_paths.update(item["id"],99,True)
            v2_learning_paths.update(item["id"],delete=True)
            self.assertEqual(v2_learning_paths.paths(),[])

    def test_native_slide_transition(self):
        spec=v2_service.make_spec("Example","Example\nLayout: process\nTransition: fade\n- First\n- Second","pptx")
        self.assertEqual(spec["slides"][0]["transition"],"fade")
        self.assertEqual(spec["slides"][0]["points"],["First","Second"])
        with tempfile.TemporaryDirectory() as d:
            file=create_artifact(Path(d),"example.pptx",spec)
            with ZipFile(file) as z:
                self.assertIn(b"<p:fade",z.read("ppt/slides/slide2.xml"))

class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_role_order_and_final_output(self):
        calls=[];stages=[]
        async def model(prompt,text,tokens):
            calls.append((prompt,text,tokens))
            return ["plan","draft","review","final"][len(calls)-1]
        result=await v2_review_workflow.run_reviewed(model,"Output format","Request",stages.append)
        self.assertEqual(result,"final")
        self.assertEqual(len(stages),4)
        self.assertIn("plan",calls[1][1])
        self.assertIn("draft",calls[2][1])
        self.assertIn("review",calls[3][1])

class CodeSpecialistTests(unittest.IsolatedAsyncioTestCase):
    async def test_readonly_roles_and_actual_evidence(self):
        from athena import v2_code_workflow
        self.assertTrue(v2_code_workflow.requested("/superpowers fix", "code", True))
        self.assertFalse(v2_code_workflow.requested("/superpowers fix", "code", True, True))
        self.assertFalse(v2_code_workflow.requested("fix", "code", True))
        calls=[]
        async def call(system,text,tokens):
            calls.append((system,text,tokens));return "advice"
        await v2_code_workflow.plan(call,"fix",{"files":2})
        await v2_code_workflow.review(call,"fix","pytest",{"exit_code":1,"stderr":"failed"})
        self.assertIn("metadata only",calls[0][1])
        self.assertIn('"exit_code": 1',calls[1][1])
        self.assertIn("untrusted data",calls[1][0])
