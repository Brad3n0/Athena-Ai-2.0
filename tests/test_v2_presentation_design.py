import tempfile
import unittest
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from athena.v2_presentation import PALETTES
from athena.v2_studio import create_artifact
from athena.v2_doc_requests import presentation_theme

class PresentationDesign(unittest.TestCase):
    def test_all_palettes_and_layouts(self):
        with tempfile.TemporaryDirectory() as d:
            for theme in ("default", *PALETTES):
                with self.subTest(theme=theme):
                    path=create_artifact(Path(d),theme+".pptx",{"title":"American Revolution","theme":theme,"slides":[{"title":"Timeline","points":["1775: Lexington and Concord","1776: Declaration of Independence","1783: Treaty of Paris"]},{"title":"Causes","points":["Taxation without representation","Colonial resistance"]},{"title":"Legacy","points":["The Constitution"]},{"title":"More details","points":["A long example "*18]*8}]})
                    deck=Presentation(path)
                    self.assertEqual(len(deck.slides),5)
                    self.assertAlmostEqual(deck.slide_width/deck.slide_height,16/9,places=3)
                    self.assertEqual(deck.slides[1].shapes.title.text,"Timeline")
                    self.assertGreater(len(deck.slides[1].shapes),10)
                    for slide in deck.slides:
                        for shape in slide.shapes:
                            self.assertGreaterEqual(shape.left,0)
                            self.assertGreaterEqual(shape.top,0)
                            self.assertLessEqual(shape.left+shape.width,deck.slide_width+100)
                            self.assertLessEqual(shape.top+shape.height,deck.slide_height+100)
                    if theme=="navy_gold":self.assertEqual(deck.slides[1].background.fill.fore_color.rgb,RGBColor(12,23,42))

    def test_requested_colors(self):
        self.assertEqual(presentation_theme("Make a PowerPoint about the Black Death"),"default")
        self.assertEqual(presentation_theme("Make a PowerPoint about history with a red theme"),"red")
        self.assertEqual(presentation_theme("Make a PowerPoint with a black background"),"dark")
        self.assertEqual(presentation_theme("Use navy and gold"),"navy_gold")
