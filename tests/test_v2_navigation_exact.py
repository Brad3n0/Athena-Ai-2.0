import unittest
from unittest.mock import patch
from pathlib import Path
from athena import commands, pc

class ExactNavigationTests(unittest.TestCase):
    def test_website_navigation_is_not_an_app_launch(self):
        self.assertEqual(commands.match("go to Steam"),[("open_website",{"site":"steam"})])
        self.assertEqual(commands.match("open Steam"),[("open_app",{"name":"steam"})])
        with patch.object(pc.webbrowser,"open") as opened:
            self.assertEqual(pc.open_website("steam")["opened"],"https://store.steampowered.com")
            opened.assert_called_once_with("https://store.steampowered.com")

    def test_unknown_shortcut_does_not_fuzzy_launch_or_guess(self):
        with patch.object(pc,"WIN",True),patch.object(pc,"_start_menu_shortcuts",return_value={"example":Path("example.lnk")}),patch.object(pc.os,"startfile",create=True) as start,patch.object(pc.webbrowser,"open") as browser:
            with self.assertRaises(pc.PCError):
                pc.open_app("examply")
            with self.assertRaises(pc.PCError):
                pc.open_website("examply")
            start.assert_not_called()
            browser.assert_not_called()
