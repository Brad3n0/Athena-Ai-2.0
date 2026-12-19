import unittest
from unittest.mock import patch
from athena import v2_inbox
class EchoInboxTests(unittest.TestCase):
    def setUp(self):
        for p in (patch.object(v2_inbox,"_seen",None),patch.object(v2_inbox,"_state",{"status":"Not connected","mail":[],"agenda":[],"checked":None}),patch.object(v2_inbox.v2_gmail,"accounts",return_value=[])):
            p.start()
            self.addCleanup(p.stop)

    def test_opt_in_and_new_mail(self):
        with patch.object(v2_inbox.store,"get_settings",return_value={}),patch.object(v2_inbox,"_read") as read:
            v2_inbox.poll()
            read.assert_not_called()
            self.assertFalse(v2_inbox.snapshot()["enabled"])
        settings={"custom_v2_outlook_read":True}
        item={"id":"1","account":"School","subject":"School","sender":"Professor","received":"Today"}
        with patch.object(v2_inbox.store,"get_settings",return_value=settings),patch("athena.v2_voice.protected",return_value=False),patch.object(v2_inbox,"_read",return_value=([item],[],["School"])) as read,patch.object(v2_inbox.events,"publish") as pub:
            v2_inbox.poll()
            pub.assert_not_called()
            self.assertEqual(v2_inbox.snapshot()["mail"][0]["subject"],"School")
            self.assertNotIn("id",v2_inbox.snapshot()["mail"][0])
            read.return_value=([item,{**item,"id":"2"}],[],["School"])
            v2_inbox.poll()
            pub.assert_called_once()
            self.assertTrue(pub.call_args.kwargs["quiet"])
        with patch.object(v2_inbox.store,"get_settings",return_value=settings),patch("athena.v2_voice.protected",return_value=True),patch.object(v2_inbox,"_read") as read:
            v2_inbox.poll()
            read.assert_not_called()


    def test_watched_mail_across_accounts(self):
        settings={"custom_v2_outlook_read":True,"custom_v2_outlook_all_accounts":True,"custom_v2_outlook_watch":"exam, advisor"}
        school={"id":"school:1","account":"School","subject":"Exam date","sender":"Professor","received":"Today"}
        personal={"id":"personal:1","account":"Personal","subject":"Hello","sender":"Friend","received":"Today"}
        with patch.object(v2_inbox,"_seen",None),patch.object(v2_inbox.store,"get_settings",return_value=settings),patch("athena.v2_voice.protected",return_value=False),patch.object(v2_inbox,"_read",return_value=([personal],[],["Personal","School"])) as read,patch.object(v2_inbox.events,"publish") as pub:
            v2_inbox.poll()
            read.return_value=([personal,school],[],["Personal","School"])
            v2_inbox.poll()
            state=v2_inbox.snapshot()
            self.assertTrue(state["all_accounts"])
            self.assertEqual(state["mail"][0]["account"],"School")
            self.assertTrue(state["mail"][0]["important"])
            self.assertIn("1 watched email",pub.call_args.kwargs["text"])


    def test_transient_failure_does_not_repeat_notifications(self):
        settings={"custom_v2_outlook_read":True}
        item={"id":"1","account":"School","subject":"Exam","sender":"Advisor","received":"Today"}
        with patch.object(v2_inbox.store,"get_settings",return_value=settings),patch("athena.v2_voice.protected",return_value=False),patch.object(v2_inbox,"_read",side_effect=[([item],[],["School"]),RuntimeError("offline"),([item],[],["School"]),([item,{**item,"id":"2"}],[],["School"])]),patch.object(v2_inbox.events,"publish") as pub:
            for _ in range(3):v2_inbox.poll()
            pub.assert_not_called()
            v2_inbox.poll()
            pub.assert_called_once()

    def test_refresh_discards_inflight_result(self):
        settings={"custom_v2_outlook_read":True}
        item={"id":"1","account":"School","subject":"Old result","sender":"Advisor","received":"Today"}
        def read():
            v2_inbox.request_refresh(reset=True)
            return [item],[],["School"]
        with patch.object(v2_inbox,"_generation",0),patch.object(v2_inbox.store,"get_settings",return_value=settings),patch("athena.v2_voice.protected",return_value=False),patch.object(v2_inbox,"_read",side_effect=read),patch.object(v2_inbox.events,"publish") as pub:
            v2_inbox.poll()
            self.assertEqual(v2_inbox.snapshot()["mail"],[])
            pub.assert_not_called()
