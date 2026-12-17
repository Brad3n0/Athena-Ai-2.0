"""OAuth tests with simulated providers; real local loopback callback and PKCE."""
import copy
import hashlib
import base64
import json
import time
import unittest
from unittest.mock import patch, MagicMock
from urllib.parse import urlparse, parse_qs, urlencode

import httpx

from athena import v2_oauth, v2_inbox, v2_service, server

GOOGLE = json.dumps({"installed":{"client_id":"test.apps.googleusercontent.com","client_secret":"desktop-test-secret"}})
MICROSOFT = "00112233-4455-6677-8899-aabbccddeeff"

class OAuthTests(unittest.TestCase):
    def setUp(self):
        self.vault = {"clients":{},"accounts":{}}
        def save(value): self.vault = copy.deepcopy(value)
        for name, value in (("_load", lambda:copy.deepcopy(self.vault)),("_save",save),("_windows",lambda:True),("_flows",{}),("_access",{})):
            p=patch.object(v2_oauth,name,value);p.start();self.addCleanup(p.stop)
        p=patch.object(v2_oauth.store,"get_settings",return_value={});p.start();self.addCleanup(p.stop)

    def test_configuration_and_status_never_expose_secrets(self):
        v2_oauth.configure("google",GOOGLE)
        v2_oauth.configure("microsoft",MICROSOFT)
        self.assertEqual(v2_oauth.snapshot()["configured"],{"google":True,"microsoft":True})
        self.assertNotIn("desktop-test-secret",json.dumps(v2_oauth.snapshot()))
        with self.assertRaises(ValueError):v2_oauth.configure("google",json.dumps({"web":{"client_id":"test.apps.googleusercontent.com"}}))

    def test_pkce_and_minimum_scopes_in_provider_urls(self):
        v2_oauth.configure("google",GOOGLE)
        v2_oauth.configure("microsoft",MICROSOFT)
        for provider in ("google","microsoft"):
            parsed=urlparse(v2_oauth._auth_url(provider,self.vault["clients"][provider],"http://localhost:12345/","verify-me","verifier"))
            q=parse_qs(parsed.query)
            expected=base64.urlsafe_b64encode(hashlib.sha256(b"verifier").digest()).decode().rstrip("=")
            self.assertEqual(q["code_challenge"],[expected])
            self.assertEqual(q["code_challenge_method"],["S256"])
            self.assertEqual(q["state"],["verify-me"])
            self.assertNotIn("client_secret",q)
            self.assertNotIn("Mail.ReadWrite",q["scope"][0])
            self.assertNotIn("gmail.modify",q["scope"][0])

    def test_actual_loopback_callback_rejects_wrong_state_and_verifies_mailbox(self):
        v2_oauth.configure("google",GOOGLE)
        with patch.object(v2_oauth.webbrowser,"open",return_value=True),patch.object(v2_oauth,"_token",return_value={"access_token":"access","refresh_token":"refresh","expires_in":3600}) as token,patch.object(v2_oauth,"_identity",return_value="verified@gmail.com"),patch.object(v2_inbox,"request_refresh"):
            flow=v2_oauth.start("google")
            args=parse_qs(urlparse(flow["authorization_url"]).query)
            redirect=args["redirect_uri"][0]
            self.assertEqual(urlparse(redirect).hostname,"127.0.0.1")
            with httpx.Client(trust_env=False,timeout=3) as local:
                wrong=local.get(redirect,params={"state":"incorrect","code":"incorrect"})
                self.assertEqual(wrong.status_code,400)
                self.assertEqual(v2_oauth.status(flow["flow_id"])["status"],"pending")
                correct=local.get(redirect,params={"state":args["state"][0],"code":"provider-code"})
                self.assertEqual(correct.status_code,200)
                self.assertNotIn("provider-code",correct.text)
            for _ in range(100):
                result=v2_oauth.status(flow["flow_id"])
                if result["status"]!="pending":break
                time.sleep(.02)
            self.assertEqual(result["status"],"connected",result)
            token.assert_called_once()
            self.assertEqual(token.call_args.args[2]["code"],"provider-code")
            verifier=token.call_args.args[2]["code_verifier"]
            self.assertEqual(base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="),args["code_challenge"][0])
            self.assertEqual(v2_oauth.snapshot()["accounts"][0]["address"],"verified@gmail.com")
            self.assertNotIn("refresh",json.dumps(v2_oauth.snapshot()))
            key=v2_oauth.snapshot()["accounts"][0]["id"]
            v2_oauth.disconnect(key)
            self.assertEqual(v2_oauth.snapshot()["accounts"],[])
            self.assertNotIn(key,self.vault["accounts"])

    def test_refresh_token_rotation_and_read_only_metadata(self):
        v2_oauth.configure("microsoft",MICROSOFT)
        with patch.object(v2_oauth,"_identity",return_value="school@example.edu"):
            v2_oauth._finish("microsoft",self.vault["clients"]["microsoft"],{"access_token":"old","refresh_token":"original","expires_in":0})
        key=v2_oauth.snapshot()["accounts"][0]["id"]
        with patch.object(v2_oauth,"_token",return_value={"access_token":"fresh","refresh_token":"rotated","expires_in":3600}) as refresh,patch.object(v2_oauth,"_get",return_value={"value":[{"id":"msg","subject":"Exam","from":{"emailAddress":{"name":"Advisor"}},"receivedDateTime":"today"}]}) as get:
            rows=v2_oauth.read_unread(key)
        self.assertEqual(rows[0]["subject"],"Exam")
        self.assertEqual(refresh.call_args.args[2]["refresh_token"],"original")
        self.assertEqual(self.vault["accounts"][key]["refresh_token"],"rotated")
        self.assertEqual(get.call_args.args[3]["$select"],"id,subject,from,receivedDateTime,isRead")
        self.assertEqual(get.call_args.args[3]["$filter"],"isRead eq false")

    def test_gmail_only_requests_metadata(self):
        v2_oauth.configure("google",GOOGLE)
        with patch.object(v2_oauth,"_identity",return_value="a@gmail.com"):
            v2_oauth._finish("google",self.vault["clients"]["google"],{"access_token":"a","refresh_token":"r","expires_in":3600})
        key=v2_oauth.snapshot()["accounts"][0]["id"]
        with patch.object(v2_oauth,"_get",side_effect=[{"messages":[{"id":"one"}]},{"payload":{"headers":[{"name":"Subject","value":"Hello"}]}}]) as get:
            self.assertEqual(v2_oauth.read_unread(key)[0]["subject"],"Hello")
        self.assertIn(("labelIds","UNREAD"),get.call_args_list[0].args[3])
        self.assertIn(("format","metadata"),get.call_args_list[1].args[3])
        self.assertNotIn(("format","full"),get.call_args_list[1].args[3])


class OAuthLocalOnlyTests(unittest.IsolatedAsyncioTestCase):
    async def test_oauth_endpoints_refuse_remote_start_and_configuration(self):
        from fastapi import HTTPException
        with patch.object(server,"_from_this_pc",return_value=False),patch.object(v2_oauth,"start") as start:
            with self.assertRaises(HTTPException) as e:
                await v2_service.echo_oauth_start(v2_service.OAuthStart(provider="google"),MagicMock())
            self.assertEqual(e.exception.status_code,403)
            start.assert_not_called()


class OAuthVaultWindowsTests(unittest.TestCase):
    @unittest.skipUnless(v2_oauth._windows(), "Windows DPAPI integration test")
    def test_real_windows_vault_is_encrypted_and_roundtrips(self):
        import tempfile
        from pathlib import Path
        payload={"clients":{"google":{"client_id":"fake","client_secret":"not-a-real-secret"}}, "accounts":{"fake":{"provider":"google","address":"test@example.com","refresh_token":"not-a-real-token"}}}
        with tempfile.TemporaryDirectory() as temp,patch.object(v2_oauth.store,"DATA_DIR",Path(temp)):
            v2_oauth._save(payload)
            self.assertNotIn(b"not-a-real-token",v2_oauth._path().read_bytes())
            self.assertNotIn(b"not-a-real-secret",v2_oauth._path().read_bytes())
            self.assertEqual(v2_oauth._load(),payload)


class OAuthEchoIntegrationTests(unittest.TestCase):
    def test_oauth_mailboxes_are_aggregated_into_echo(self):
        settings={"custom_v2_outlook_read":False,"custom_v2_outlook_watch":"exam"}
        account={"id":"oauth-account","provider":"microsoft","address":"school@example.edu"}
        metadata={"id":"oauth-account:1","account":"school@example.edu","subject":"Exam dates","sender":"Advisor","received":"Today"}
        with patch.object(v2_inbox.store,"get_settings",return_value=settings),patch.object(v2_inbox.v2_gmail,"accounts",return_value=[]),patch.object(v2_oauth,"snapshot",return_value={"configured":{"microsoft":True},"accounts":[account],"available":True}),patch.object(v2_oauth,"read_unread",return_value=[metadata]),patch("athena.v2_voice.protected",return_value=False),patch.object(v2_inbox,"_seen",None),patch.object(v2_inbox,"_state",{}):
            v2_inbox.poll()
            state=v2_inbox.snapshot()
            self.assertTrue(state["enabled"])
            self.assertEqual(state["accounts"],["school@example.edu"])
            self.assertEqual(state["mail"][0]["subject"],"Exam dates")
            self.assertTrue(state["mail"][0]["important"])
