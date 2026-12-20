"""Regression tests for the performance and reliability refinements."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from athena import automation, learning, research, server, store, v2_benchmark, v2_service, v2_diagnostics

class OverhaulTests(unittest.IsolatedAsyncioTestCase):
    async def test_explicit_preference_protected_and_opt_out(self):
        req=SimpleNamespace(json=AsyncMock(return_value={"model":"test","user":"My preferred language is English."}))
        with tempfile.TemporaryDirectory() as folder, patch.object(store,"MEMORY_FILE",Path(folder)/"memories.json"), patch.object(store,"get_settings",return_value={**store.DEFAULT_SETTINGS,"memory_enabled":True,"auto_learn":True}) as settings, patch("athena.v2_voice.protected",return_value=True), patch.object(learning,"_ask",new_callable=AsyncMock) as ask:
            self.assertEqual((await server.learn(req))["facts"],["User's preferred language is English."])
            self.assertEqual(len(store.list_memories()),1)
            settings.return_value["auto_learn"]=False
            req.json.return_value["user"]="My preferred language is Japanese."
            self.assertEqual((await server.learn(req))["facts"],[])
            self.assertEqual(store.list_memories()[0]["text"],"User's preferred language is English.")
            ask.assert_not_awaited()

    async def test_research_exact_evidence_without_additional_inference(self):
        content="An unrelated introduction about landscapes and trees. "*110+" The Neptune orbital period is 165 Earth years. "+"Other information about forests and animals. "*90
        worker=research.Researcher(None,"","test",0)
        with patch.object(worker,"ask",new_callable=AsyncMock) as ask:
            excerpt=await worker.notes("What is Neptune orbital period?",{"content":content})
        ask.assert_not_awaited()
        self.assertIn("Neptune orbital period is 165 Earth years",excerpt)
        self.assertLessEqual(len(excerpt),2200)
        for span in excerpt.split("\n…\n"):
            self.assertIn(span,content)
        self.assertFalse(research._usable("http://www.example.com/a?utm_campaign=hello#bottom",{"https://example.com/a"}))

    async def test_web_disable_before_retrieval(self):
        current=True
        def allowed():
            if not current: raise RuntimeError("Access disabled")
        hit={"title":"Example","url":"https://example.com/page","snippet":"Facts"}
        with patch.object(research.web,"search",new_callable=AsyncMock,return_value={"results":[hit]}), patch.object(research,"bounded_page",new_callable=AsyncMock) as page:
            stream=research.quick_lookup(None,"test",{"web_enabled":True,"research_mode":"online"},allow_live=allowed)
            try:
                async for event in stream:
                    if event["step"]=="search" and event["status"]=="done":
                        current=False
            except RuntimeError as exc:
                self.assertEqual(str(exc),"Access disabled")
            else: self.fail("Research continued after permission changed")
            page.assert_not_awaited()

    async def test_gameguard_keeps_discord_preference(self):
        with patch.object(store,"update_settings") as update, patch.object(v2_service,"protection",return_value=(True,False)), patch.object(v2_service,"app_context",return_value={}):
            await v2_service.performance(v2_service.PerformanceRequest(mode="gaming"))
            update.assert_called_once_with({"custom_v2_mode":"gaming"})

    async def test_benchmark_protected_and_local_only(self):
        req=SimpleNamespace()
        with patch.object(server,"_from_this_pc",return_value=True) as local, patch.object(store,"get_settings",return_value={**store.DEFAULT_SETTINGS,"custom_v2_mode":"gaming"}), patch.object(v2_service,"protection",return_value=(True,False)), patch.object(v2_service,"voice_active",return_value=False), patch.object(v2_benchmark,"measure",return_value={"sample_seconds":.65}) as sample:
            self.assertTrue((await server.resource_benchmark(req))["protected"])
            sample.assert_called_once_with(include_gpu=False)
            local.return_value=False
            with self.assertRaises(server.HTTPException) as exc:
                await server.resource_benchmark(req)
            self.assertEqual(exc.exception.status_code,403)

    def test_real_resource_sample(self):
        result=v2_benchmark.measure(.25,include_gpu=False)
        self.assertGreaterEqual(result["sample_seconds"],.25)
        self.assertTrue(0<=result["athena_cpu_percent"]<=100)
        self.assertGreater(result["athena_rss_mib"],0)
        self.assertGreaterEqual(result["process_count"],1)
        self.assertIsNone(result["gpu"])

    def test_targeted_input_stops_on_focus_switch(self):
        api=SimpleNamespace(GetForegroundWindow=Mock(side_effect=[123,456]))
        with patch.object(automation,"WIN",True), patch.object(automation,"user32",api,create=True), patch.object(automation,"_send") as send, patch.object(automation.time,"sleep"):
            with self.assertRaisesRegex(automation.ControlError,"no longer in front"):
                automation.type_text("x"*300,expected_hwnd=123)
            self.assertEqual(send.call_count,1)
        api.GetForegroundWindow=Mock(return_value=456)
        with patch.object(automation,"WIN",True), patch.object(automation,"user32",api,create=True), patch.object(automation,"_send") as send:
            with self.assertRaises(automation.ControlError):
                automation.press_keys("ctrl+v",expected_hwnd=123)
            send.assert_not_called()

    def test_outcomes_and_memory_validation(self):
        for result in [{"success":False},{"ok":False},{"status":"CANCELLED"}]:
            self.assertTrue(v2_diagnostics.tool_failure(result))
        self.assertFalse(v2_diagnostics.tool_failure({"status":"pending"}))
        for text in ["My favorite color is maybe red.","My preferred name is Sam or Alex.","My favorite color is blue today."]:
            self.assertIsNone(learning.explicit_preference(text))
