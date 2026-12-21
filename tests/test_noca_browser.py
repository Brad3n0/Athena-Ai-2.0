import json
import os
import tempfile
import sys
import ssl
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

import httpx

from athena.noca_browser import NocaBrowser, NocaConfig, NocaError
from athena import noca_runtime
from athena.research_view import ResearchView


class NocaProtocolTests(unittest.TestCase):
    def setUp(self):
        self.config = NocaConfig("https://127.0.0.1:8001", "test-token", "unused")
        self.page = MagicMock()
        self.page.url = "https://www.youtube.com/results?search_query=technology"
        self.page.context.new_cdp_session.return_value.send.return_value = {
            "targetInfo": {"targetId": "athena-tab"}
        }
        self.focus = "athena-tab"
        self.tabs = ["athena-tab", "second-tab"]
        self.requests = []
        self.fail_scroll = False
        self.change_focus = False

    def handler(self, req):
        self.requests.append((req.method, req.url.path, json.loads(req.content or b"{}")))
        if req.url.path == "/health":
            return httpx.Response(200, json={"status": "healthy"})
        if req.url.path == "/session/initiate":
            return httpx.Response(200, json={"session_id": "session"})
        self.assertEqual(json.loads(req.content)["session_id"], "session")
        if req.url.path == "/state/get_current_state":
            return httpx.Response(200, json={"result": {"url": self.page.url,
                "current_target_id": self.focus, "tabs": [{"target_id": t} for t in self.tabs]}})
        if req.url.path == "/navigation/switch_tab":
            self.focus = json.loads(req.content)["target_id"]
            return httpx.Response(200, json={"result": {"switched_to_target_id": self.focus}})
        if req.url.path == "/navigation/go_to_url":
            self.page.url = json.loads(req.content)["url"]
            return httpx.Response(200, json={"result": "Navigated"})
        if req.url.path == "/interaction/scroll":
            if self.fail_scroll:
                raise httpx.ReadTimeout("lost response", request=req)
            if self.change_focus:
                self.focus = "second-tab"
            return httpx.Response(200, json={"result": "Scrolled"})
        if req.url.path == "/session/cleanup":
            return httpx.Response(200, json={"result": "Cleaned"})
        self.fail("Unexpected route " + req.url.path)

    def controller(self):
        client = httpx.Client(transport=httpx.MockTransport(self.handler))
        return NocaBrowser(self.config, client=client)

    def test_verified_tab_scroll_and_cleanup(self):
        self.focus = "second-tab"
        controller = self.controller()
        controller.health()
        controller.scroll(self.page, 640)
        controller.close()
        paths = [p for _, p, _ in self.requests]
        self.assertEqual(paths, ["/health", "/session/initiate", "/state/get_current_state",
            "/navigation/switch_tab", "/state/get_current_state", "/interaction/scroll",
            "/state/get_current_state", "/session/cleanup"])
        self.assertEqual(self.requests[5][2], {"session_id": "session", "x": 0, "y": 640})

    def test_navigation_returns_observed_page(self):
        controller = self.controller()
        target = controller.bind(self.page)
        url = "https://www.youtube.com/results?search_query=music"
        self.assertEqual(controller.navigate_bound(target, url), url)
        controller.close()

    def test_foreign_browser_never_switched_scrolled_or_closed(self):
        self.focus = "second-tab"
        self.tabs = ["second-tab"]
        controller = self.controller()
        with self.assertRaisesRegex(NocaError, "dedicated browser"):
            controller.scroll(self.page, 640)
        controller.close()
        self.assertEqual([p for _, p, _ in self.requests], ["/session/initiate", "/state/get_current_state"])

    def test_uncertain_scroll_not_retried(self):
        self.fail_scroll = True
        controller = self.controller()
        with self.assertRaises(NocaError):
            controller.scroll(self.page, 640)
        controller.close()
        self.assertEqual(sum(p == "/interaction/scroll" for _, p, _ in self.requests), 1)

    def test_focus_change_is_not_verified(self):
        self.change_focus = True
        controller = self.controller()
        with self.assertRaisesRegex(NocaError, "focus changed"):
            controller.scroll(self.page, 640)
        controller.close()

    def test_guard_prevents_scroll(self):
        controller = self.controller()
        with self.assertRaisesRegex(RuntimeError, "Stopped"):
            controller.scroll(self.page, 640, lambda: (_ for _ in ()).throw(RuntimeError("Stopped")))
        controller.close()
        self.assertNotIn("/interaction/scroll", [p for _, p, _ in self.requests])

    def test_opt_in_requires_local_tls_and_credentials(self):
        with tempfile.NamedTemporaryFile() as ca:
            base = {"ATHENA_NOCA_CA_FILE": ca.name, "ATHENA_NOCA_TOKEN": "test",
                    "ATHENA_NOCA_BROWSER_URL": "https://localhost:8001"}
            with patch.dict(os.environ, base, clear=True):
                self.assertIsNotNone(NocaConfig.from_env())
                for url in ("http://localhost:8001", "https://example.com:8001",
                            "https://localhost:8001/path", "https://localhost:8001?token=bad"):
                    with patch.dict(os.environ, {"ATHENA_NOCA_BROWSER_URL": url}):
                        with self.assertRaises(NocaError):
                            NocaConfig.from_env()
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(NocaConfig.from_env())


class NocaResearchTests(unittest.TestCase):
    def test_research_uses_actual_controller_and_verifies_viewport(self):
        view = ResearchView(headless=True)
        view.noca = MagicMock()
        view.noca.bind_target.return_value = "athena-tab"
        page = MagicMock()
        page.evaluate.side_effect = [{"w": 1024, "h": 800}, 0, 520]
        try:
            view._scroll(page, count=1)
            view.noca.scroll_bound.assert_called_once_with("athena-tab", page.url, 520)
            page.mouse.wheel.assert_not_called()
            self.assertEqual(view.actions[-1]["action"], "noca_scroll")
            self.assertIn("Verified", view.actions[-1]["detail"])
        finally:
            view.executor.shutdown()
            if view.noca_executor: view.noca_executor.shutdown()

    def test_visible_scroll_uses_smaller_real_controller_gestures(self):
        view=ResearchView()
        view.on_frame=lambda frame:None
        view.noca=MagicMock()
        view.noca.bind_target.return_value="athena-tab"
        page=MagicMock(url="https://example.com/")
        page.evaluate.side_effect=[{"w":1024,"h":800},0,520]
        try:
            with patch.object(view,"_preview"):
                view._scroll(page,count=1)
            self.assertEqual([c.args[2] for c in view.noca.scroll_bound.call_args_list],[260,260])
            page.mouse.wheel.assert_not_called()
            self.assertEqual(view.actions[-1]["action"],"noca_scroll")
            self.assertIn("Verified",view.actions[-1]["detail"])
        finally:
            view.executor.shutdown()
            if view.noca_executor:view.noca_executor.shutdown()

    def test_visible_scroll_failure_is_not_replayed(self):
        view=ResearchView()
        view.on_frame=lambda frame:None
        controller=view.noca=MagicMock()
        controller.bind_target.return_value="athena-tab"
        controller.scroll_bound.side_effect=[None,NocaError("lost response")]
        page=MagicMock(url="https://example.com/")
        page.evaluate.side_effect=[{"w":1024,"h":800},0,520]
        try:
            with patch.object(view,"_preview"):
                with self.assertRaisesRegex(RuntimeError,"could not be verified"):
                    view._scroll(page,count=1)
            self.assertEqual(controller.scroll_bound.call_count,2)
            page.mouse.wheel.assert_not_called()
            self.assertIs(view.noca_retired,controller)
        finally:
            view.executor.shutdown()
            if view.noca_executor:view.noca_executor.shutdown()

    def test_real_navigation_uses_controller_when_bound(self):
        view = ResearchView(headless=True)
        c = view.noca = MagicMock()
        c.bind_target.return_value = "athena-tab"
        page = MagicMock()
        url = "https://example.com/article"
        page.url = url
        c.navigate_bound.return_value = url
        try:
            with patch("athena.research_view._public_url", return_value=True):
                view._navigate(page, url)
            c.navigate_bound.assert_called_once_with("athena-tab", url)
            page.goto.assert_not_called()
            self.assertEqual(view.actions[-1]["action"], "noca_navigate")
        finally:
            view.executor.shutdown()
            if view.noca_executor: view.noca_executor.shutdown()

    def test_preflight_failure_falls_back_but_uncertain_action_does_not(self):
        for preflight in (True, False):
            view = ResearchView(headless=True)
            c = view.noca = MagicMock()
            c.bind_target.return_value = "athena-tab"
            page = MagicMock()
            page.evaluate.side_effect = [{"w": 1024, "h": 800}, 0, 520]
            try:
                if preflight:
                    c.bind_target.side_effect = NocaError("foreign")
                    view._scroll(page, count=1)
                    page.mouse.wheel.assert_called_once_with(0, 520)
                    c.scroll_bound.assert_not_called()
                else:
                    c.scroll_bound.side_effect = NocaError("lost response")
                    with self.assertRaisesRegex(RuntimeError, "could not be verified"):
                        view._scroll(page, count=1)
                    page.mouse.wheel.assert_not_called()
                self.assertIsNone(view.noca)
                self.assertIs(view.noca_retired, c)
            finally:
                view.executor.shutdown()
                if view.noca_executor: view.noca_executor.shutdown()


class NocaRuntimeTests(unittest.TestCase):
    def test_parallel_controller_ports_are_reserved_independently(self):
        with patch.object(noca_runtime,"free_port",side_effect=[12001,12002,12001,12003,12002,12004]):
            first=noca_runtime.reserve_ports()
            second=noca_runtime.reserve_ports()
        try:
            self.assertEqual(first,(12001,12002))
            self.assertEqual(second,(12003,12004))
            self.assertFalse(set(first)&set(second))
        finally:
            noca_runtime.release_ports(first)
            noca_runtime.release_ports(second)

    def test_ephemeral_credentials_are_private_and_tls_valid(self):
        with tempfile.TemporaryDirectory() as directory:
            cert, key, tokenfile, token = noca_runtime.credentials(Path(directory))
            self.assertEqual(tokenfile.read_text(), token)
            self.assertGreaterEqual(len(token), 48)
            self.assertNotEqual(cert.read_bytes(), key.read_bytes())
            self.assertIsInstance(ssl.create_default_context(cafile=str(cert)), ssl.SSLContext)


@unittest.skipUnless(sys.platform == "win32" and os.environ.get("ATHENA_REQUIRE_NOCA_TEST") == "1",
                     "Actual managed NOCA/Chromium compatibility runs on Windows CI.")
class ManagedNocaIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_managed_controller_drives_real_browser(self):
        self.assertTrue(noca_runtime.installed(), "NOCA's actual dependency installation did not finish.")
        view = ResearchView(headless=True)
        # A real Chromium page, deterministic network response. No external
        # site or model is needed to prove NOCA actually drove the browser.
        def fixture_route(_, route):
            if route.request.url == "https://example.com/athena-noca-fixture":
                route.fulfill(status=200, content_type="text/html", body=
                    "<html><title>NOCA fixture</title><main>" + "<p>Browser test</p>"*180 + "</main></html>")
            else:
                route.abort()
        try:
            with patch.object(ResearchView, "_route", fixture_route), patch("athena.research_view._public_url", return_value=True):
                await view.start()
                def run():
                    page = view.search_tabs[0]
                    view._navigate(page, "https://example.com/athena-noca-fixture")
                    self.assertEqual(page.title(), "NOCA fixture")
                    view._scroll(page, count=1)
                    self.assertGreater(page.evaluate("window.scrollY"), 0)
                await view._call(run)
                self.assertIn("noca_navigate", [a["action"] for a in view.actions], view.actions)
                self.assertIn("noca_scroll", [a["action"] for a in view.actions], view.actions)
                self.assertTrue(any(a["action"] == "noca_scroll" and "Verified" in a["detail"] for a in view.actions))
                process = view.noca.process
            await view.close()
            self.assertIsNotNone(process.poll(), "NOCA process remained alive after research completed.")
        finally:
            await view.close()


if __name__ == "__main__":
    unittest.main()
