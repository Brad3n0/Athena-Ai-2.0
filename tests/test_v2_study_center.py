import unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch
from athena import v2_study_center as study

class StudyCenterTests(unittest.TestCase):
    def test_source_prompt_and_limits(self):
        topic,notes,method,count=study.request({"topic":"Cells","notes":"ATP","method":"cards","count":10})
        system,user=study.prompt(topic,notes,method,count)
        self.assertIn("only information supported",system)
        self.assertEqual(json.loads(user)["source_material"],"ATP")
        with self.assertRaises(ValueError):study.request({"notes":"x"*18001,"method":"cards"})
    def test_cards_saved_and_removed(self):
        data=study.validate('{"title":"Cells","items":[{"front":"Energy carrier?","back":"ATP"}]}',"cards",5)
        with tempfile.TemporaryDirectory() as d,patch.object(study,"path",return_value=Path(d)/"sets.json"):
            item=study.save(data,"cards","Provided material")
            self.assertEqual(study.list_sets()[0]["items"][0]["back"],"ATP")
            self.assertTrue(study.delete(item["id"]))
            self.assertEqual(study.list_sets(),[])
    def test_bad_quiz_and_duplicate_matching(self):
        with self.assertRaises(ValueError):study.validate('{"title":"Quiz","items":[{"q":"Q","choices":["A","B","C","D"],"answer":4,"explain":"E"}]}',"quiz",5)
        with self.assertRaises(ValueError):study.validate('{"title":"Match","items":[{"front":"A","back":"X"},{"front":"B","back":"X"}]}',"match",5)
    def test_guide(self):
        data=study.validate('{"title":"Guide","sections":[{"heading":"ATP","text":"Energy carrier"}],"checklist":["Define ATP"]}',"guide",10)
        self.assertEqual(data["checklist"],["Define ATP"])
