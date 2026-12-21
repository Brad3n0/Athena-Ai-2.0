"""Screen control: real observation, permissions, window identity and honest verification."""
import unittest
from unittest.mock import AsyncMock, Mock, patch

from athena import automation, server, tools

WINDOW = {"hwnd": 42, "pid": 123, "title": "Study music - Browser"}
ATHENA = {"hwnd": 96, "pid": 456, "title": "Athena AI"}
SETTINGS = {"pc_enabled": True, "screen_enabled": True}
MUSIC = {"target": "the visible study music video", "text": "Piano study music",
         "verify": "The selected video player is visible"}


class PointTests(unittest.TestCase):
    def test_strict_observation(self):
        parse = server.parse_screen_point
        self.assertEqual(parse('{"x":5,"y":20,"label":"Piano study music"}', 100, 100),
                         {"x":5,"y":20,"label":"Piano study music"})
        self.assertEqual(parse('{"x":null,"y":null,"label":""}',100,100), {"not_visible":True})
        for bad in ['No visible target, example (5,20)', '{"x":5,"y":20}',
                    '{"x":100,"y":20,"label":"Link"}', '{"x":-2,"y":20,"label":"Link"}',
                    '{"x":true,"y":20,"label":"Link"}', '{"x":NaN,"y":20,"label":"Link"}',
                    '{"x":5,"y":20,"label":" "}']:
            with self.subTest(bad=bad):
                self.assertIsNone(parse(bad,100,100))

    def test_click_independent_permissions(self):
        for setting in [{"pc_enabled":False,"screen_enabled":True},{"pc_enabled":True,"screen_enabled":False}]:
            names={t.name for t in tools.enabled_tools(setting)}
            self.assertNotIn("click_on_screen",names)
        self.assertIn("click_on_screen",{t.name for t in tools.enabled_tools(SETTINGS)})

    def test_restore_only_exact_approved_window(self):
        other={**WINDOW,"hwnd":77}
        with patch.object(automation,"foreground_window",side_effect=[ATHENA,WINDOW]),patch.object(automation,"window_identity",return_value=WINDOW),patch.object(automation,"_focus") as focus:
            self.assertEqual(automation.restore_approved_window(WINDOW),WINDOW)
            focus.assert_called_once_with(42)
        with patch.object(automation,"foreground_window",return_value=other),patch.object(automation,"window_identity",return_value=WINDOW),patch.object(automation,"_focus") as focus:
            with self.assertRaises(automation.ControlError):
                automation.restore_approved_window(WINDOW)
            focus.assert_not_called()
        with patch.object(automation,"foreground_window",return_value=ATHENA),patch.object(automation,"window_identity",return_value={**WINDOW,"pid":999}),patch.object(automation,"_focus") as focus:
            with self.assertRaises(automation.ControlError):
                automation.restore_approved_window(WINDOW)
            focus.assert_not_called()


class ClickTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.settings = patch.object(tools.store,"get_settings",return_value=SETTINGS)
        self.foreground = patch.object(automation,"foreground_window",return_value=WINDOW)
        self.find = patch.object(automation,"find_by_text",return_value=None)
        self.click = patch.object(automation,"click",return_value={"clicked":[10,20],"button":"left","double":False})
        self.sleep = patch("asyncio.sleep",new=AsyncMock())
        self.settings_mock=self.settings.start();self.foreground_mock=self.foreground.start()
        self.find_mock=self.find.start();self.click_mock=self.click.start();self.sleep.start()
        for obj in (self.settings,self.foreground,self.find,self.click,self.sleep):self.addCleanup(obj.stop)
        self.ctx={"locate_on_screen":AsyncMock(return_value={"x":10,"y":20,"label":"Piano study music"}),
                  "look_at_screen":AsyncMock(return_value={"screen":"A video player is visible. Playback is not verified."})}

    async def test_visible_text_then_observed_outcome(self):
        self.find_mock.return_value={"x":10,"y":20,"name":"Piano study music"}
        result=await tools._click(MUSIC,self.ctx)
        self.assertEqual(result["found_by"],"visible text")
        self.assertTrue(result["input_sent"])
        self.assertEqual(result["verification"],"observed")
        self.assertIn("Playback is not verified",result["screen_evidence"])
        self.click_mock.assert_called_once_with(10,20,"left",False,expected_hwnd=42)
        self.ctx["locate_on_screen"].assert_not_awaited()
        self.ctx["look_at_screen"].assert_awaited_once()
        self.assertTrue(self.find_mock.call_args.kwargs["visible_only"])

    async def test_wrong_title_never_clicked_and_one_retry(self):
        self.ctx["locate_on_screen"].return_value={"x":99,"y":55,"label":"Unrelated title"}
        result=await tools._click(MUSIC,self.ctx)
        self.assertIn("error",result)
        self.assertEqual(self.ctx["locate_on_screen"].await_count,2)
        self.click_mock.assert_not_called()

    async def test_retry_observation_only(self):
        self.ctx["locate_on_screen"].side_effect=[{"error":"Not visible","reason":"not_visible"},{"x":10,"y":20,"label":"Piano study music"}]
        result=await tools._click(MUSIC,self.ctx)
        self.assertTrue(result["input_sent"]);self.click_mock.assert_called_once()
        self.assertEqual(self.ctx["locate_on_screen"].await_count,2)

    async def test_vision_uncertain_not_retried_or_clicked(self):
        self.ctx["locate_on_screen"].return_value={"error":"Observation invalid","reason":"invalid_observation"}
        self.assertIn("error",await tools._click(MUSIC,self.ctx))
        self.ctx["locate_on_screen"].assert_awaited_once()
        self.click_mock.assert_not_called()

    async def test_permission_and_focus_changes_prevent_click(self):
        self.settings_mock.return_value={**SETTINGS,"pc_enabled":False}
        self.assertIn("error",await tools._click(MUSIC,self.ctx))
        self.foreground_mock.assert_not_called();self.click_mock.assert_not_called()
        self.settings_mock.return_value=SETTINGS
        self.foreground_mock.side_effect=[WINDOW,WINDOW,{**WINDOW,"title":"Different page"}]
        self.assertIn("error",await tools._click(MUSIC,self.ctx))
        self.click_mock.assert_not_called()

    async def test_does_not_click_athena_chat(self):
        self.foreground_mock.return_value=ATHENA
        self.assertIn("Athena's chat", (await tools._click(MUSIC,self.ctx))["error"])
        self.click_mock.assert_not_called()
        self.ctx["locate_on_screen"].assert_not_awaited()

    async def test_unverified_input_not_repeated(self):
        self.ctx["look_at_screen"].return_value={"error":"Vision unavailable"}
        result=await tools._click(MUSIC,self.ctx)
        self.assertTrue(result["input_sent"])
        self.assertEqual(result["verification"],"unconfirmed")
        self.assertIn("Vision unavailable",result["verification_note"])
        self.click_mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
