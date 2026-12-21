import unittest
from athena.v2_voice import wake_allowed, quiet_alerts, strict_address

class VoicePolicyTests(unittest.TestCase):
    def test_wake(self):
        self.assertTrue(wake_allowed({}, True))
        self.assertFalse(wake_allowed({"custom_v2_wake_protected": False}, True))
        self.assertTrue(wake_allowed({}, False))
        self.assertTrue(wake_allowed({"custom_v2_wake_protected": True}, True))
    def test_alerts(self):
        self.assertTrue(quiet_alerts({}, True))
        self.assertFalse(quiet_alerts({}, False))
        self.assertFalse(quiet_alerts({"custom_v2_quiet_voice": False}, True))
    def test_address(self):
        self.assertTrue(strict_address("Hey Athena, what time is it?"))
        self.assertTrue(strict_address("Okay Athena."))
        self.assertFalse(strict_address("I was talking about Athena"))
        self.assertFalse(strict_address("Athena"))


    def test_background_wake_requires_explicit_phrase(self):
        from athena.wake import match
        self.assertEqual(match("Hey Athena"), "")
        self.assertEqual(match("Hey Athena, what time is it?"), "what time is it")
        self.assertEqual(match("HEY ATENA!"), "")
        for text in ("Athena", "What is the weather?", "I was talking about Athena",
                     "I said Hey Athena yesterday", "Okay Athena"):
            self.assertIsNone(match(text))

    def test_wake_pending_once(self):
        from athena import wake
        from unittest.mock import patch
        with patch.object(wake.events,"publish"),patch.object(wake,"on_wake",[]),patch.dict(wake.state,{"last_wake":0}):
            wake._fire("open Spotify")
            self.assertEqual(wake.take_pending(),"open Spotify")
            self.assertIsNone(wake.take_pending())

    def test_native_input_rate_fallback(self):
        from athena import wake
        class Fake:
            def query_devices(self,device,kind):return {"default_samplerate":48000}
            def check_input_settings(self,**kw):
                if kw["samplerate"]==16000:raise ValueError("unsupported rate")
        self.assertEqual(wake.input_config(Fake(),"3"),(3,48000))

    def test_explicit_screen_command(self):
        from athena import commands
        self.assertEqual(commands.match("What is this object on my screen?")[0][0],"look_at_screen")
        self.assertEqual(commands.match("Look at my screen")[0][0],"look_at_screen")
        self.assertEqual(commands.confirm([("look_at_screen",{},{"screen":"A calculator"})]),"A calculator")
        self.assertIsNone(commands.match("What is a computer screen?"))

    def test_titlebar_colorref(self):
        from athena.desktop import colorref
        self.assertEqual(colorref((16,21,31)),0x1f1510)
        self.assertEqual(colorref((245,197,66)),0x42c5f5)

    def test_wake_screen_is_captured_once_before_overlay(self):
        from athena import wake,pc,store
        from unittest.mock import patch
        order=[]
        with patch.object(wake.events,"publish",side_effect=lambda *a,**k:order.append("event")),patch.object(wake,"on_wake",[lambda c:order.append("overlay")]),patch.object(store,"get_settings",return_value={"screen_enabled":True}),patch.object(pc,"screenshot",side_effect=lambda:(order.append("capture") or "image")),patch.dict(wake.state,{"last_wake":0}):
            wake._fire("what is this sword in my game")
            self.assertEqual(order,["capture","event","overlay"])
            self.assertEqual(wake.take_screen("What is this sword in my game?"),"image")
            self.assertIsNone(wake.take_screen("What is this sword in my game?"))
            wake.take_pending()

    def test_pause_lease_expires(self):
        from athena import wake
        from unittest.mock import patch
        with patch.dict(wake.state,{"paused":False}),patch.object(wake,"_pause_until",0):
            with patch.object(wake.time,"monotonic",return_value=100):
                wake.set_paused(True)
                self.assertTrue(wake.paused())
            with patch.object(wake.time,"monotonic",return_value=126):
                self.assertFalse(wake.paused())


class DesktopVoicePopupTests(unittest.TestCase):
    def test_top_center_position(self):
        from athena.desktop import voice_popup_position
        self.assertEqual(voice_popup_position(1920),(848,12))
        self.assertEqual(voice_popup_position(2560),(1168,12))
        self.assertEqual(voice_popup_position(200),(0,12))

    def test_recognized_phrase_reaches_desktop_callback_once(self):
        from athena import wake
        from unittest.mock import patch
        seen=[]
        with patch.object(wake.events,"publish"),patch.object(wake,"on_wake",[seen.append]),patch.dict(wake.state,{"last_wake":0}):
            command=wake.match("Hey Athena, open Discord")
            self.assertIsNotNone(command)
            wake._fire(command)
            self.assertEqual(seen,["open Discord"])
            self.assertEqual(wake.take_pending(),"open Discord")
            self.assertIsNone(wake.take_pending())

    def test_voice_window_uses_independent_profile_and_fallback(self):
        from athena import desktop, wake
        from unittest.mock import patch, MagicMock
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            profile=Path(directory)/"voice-profile"
            with patch.object(desktop,"WIN",True),patch.object(desktop,"VOICE_PROFILE_DIR",profile),patch.object(desktop,"find_browser",return_value="edge.exe"),patch.object(desktop,"_voice_windows",return_value=[]),patch.object(desktop.ctypes,"windll",MagicMock(),create=True),patch.object(desktop.subprocess,"Popen") as popen,patch.object(desktop.threading,"Thread"),patch.object(desktop.store,"get_settings",return_value={}),patch.dict(desktop.running,{"active":True,"voice_popup":True}),patch.dict(wake.state,{}):
                desktop.ctypes.windll.user32.GetSystemMetrics.return_value=1920
                app=desktop.DesktopApp("http://localhost:8765/")
                app.show_wake()
                args=popen.call_args.args[0]
                self.assertIn(f"--user-data-dir={profile}",args)
                self.assertTrue(any("voice_popup=1" in arg for arg in args))
                app.show_wake()
                popen.assert_called_once()
                with patch.object(app,"show") as show:
                    app._fallback_voice()
                    self.assertFalse(desktop.running["voice_popup"])
                    show.assert_called_once_with(voice=True,wake_request=True)
