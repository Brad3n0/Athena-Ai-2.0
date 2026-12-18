"""Offline integration checks for routing, evidence, recall, and fast chat."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from athena import calculator, commands, learning, research, server, store, v2_doc_requests, v2_policy


class SpeedAccuracy(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = dict(store.DEFAULT_SETTINGS, research_mode="online", web_enabled=True,
                             offline_mode=False, custom_v2_source_icons=False, memory_enabled=False,
                             auto_learn=False, library_enabled=False, emotion_tracking=False,
                             custom_v2_mode="balanced", custom_v2_protect=False, knowledge_folders=[])
        for p in (patch.object(store,"get_settings",return_value=self.settings),
                  patch.object(store,"get_project",return_value=None), patch("athena.reflect.touch"),
                  patch.object(server,"build_system_prompt",return_value="Assistant"),
                  patch.object(server,"make_room",new_callable=AsyncMock)):
            p.start()
            self.addCleanup(p.stop)

    async def chat(self, messages, **options):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),
                                     base_url="http://localhost:8765") as api:
            response = await api.post("/api/chat",json=dict(model="mock",messages=messages,**options))
        self.assertEqual(response.status_code,200,response.text)
        return [json.loads(line) for line in response.text.splitlines()]

    async def test_math_bypasses_inference_and_revalidates_prior_result(self):
        history=[{"role":"user","content":"What’s 60 percent of 799?"}]
        with patch.object(server,"client",new_callable=AsyncMock) as model:
            events=await self.chat(history)
            answer="".join(e["content"] for e in events if e["type"]=="token")
            self.assertEqual(answer,"799 * 60 / 100 = 479.4")
            history.extend([{"role":"assistant","content":answer},{"role":"user","content":"minus 250"}])
            events=await self.chat(history)
            self.assertIn("229.4","".join(e["content"] for e in events if e["type"]=="token"))
            model.post.assert_not_awaited()
            history[1]["content"]="799 * 60 / 100 = 600"
            self.assertIsNone(calculator.continued_expression("minus 250",history))
        self.assertEqual(calculator.calculate(commands.match("20% off 1,250")[0][1]["expression"])["result"],1000)
        self.assertEqual(calculator.calculate("7%4")["result"],3)
        self.assertEqual(calculator.calculate("0.1 + 0.2")["result"],.3)
        self.assertEqual(calculator.calculate("1/3 * 3")["result"],1)
        for invalid in ("1/0", "10**101", "2(3)", "1+()"):
            with self.assertRaises(ValueError):
                calculator.calculate(invalid)

    async def test_quick_lookup_offline_never_searches(self):
        for settings in ({"web_enabled":False},{"research_mode":"offline"},{"offline_mode":True}):
            with patch.object(research.web,"search",new_callable=AsyncMock) as search:
                events=[e async for e in research.quick_lookup(None,"Pokémon",{**self.settings,**settings})]
                self.assertEqual(events[-1]["mode"],"offline")
                search.assert_not_awaited()

    async def test_fast_page_arrives_while_slow_site_pending(self):
        gate=asyncio.Event()
        hits=[{"url":"https://"+n+".example/","title":n} for n in ("slow","fast")]
        async def read(client,url):
            if "slow" in url:
                await gate.wait()
            return {"content":"Evidence "*40,"url":url}
        with patch.object(research.web,"search",AsyncMock(return_value={"results":hits})),patch.object(research.web,"read_page",read):
            events=[]
            async for e in research.quick_lookup(None,"test",self.settings):
                events.append(e)
                if e.get("status")=="done" and e["step"]=="read" and not gate.is_set():
                    self.assertEqual(e["title"],"fast")
                    gate.set()
        self.assertEqual([x["n"] for x in events[-1]["sources"]],[1,2])

    async def test_long_chat_starts_research_without_summary(self):
        history=[{"role":"user","content":"long "*1000} for _ in range(16)]
        history.append({"role":"user","content":"What’s UNO Splash?"})
        def handler(request):
            if request.url.path=="/api/chat":
                return httpx.Response(200,text=json.dumps({"message":{"content":"Answer"},"done":True})+"\n")
            return httpx.Response(403)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch.object(server,"client",client), patch.object(server,"fit_history",new_callable=AsyncMock) as summary:
                events=await self.chat(history)
                summary.assert_not_awaited()
                self.assertTrue(any(e.get("quick") for e in events))
                self.assertEqual(events[-1]["type"],"done")

    async def test_watched_document_reads_before_export(self):
        topic="RAM and graphics cards"
        query="Research "+topic+" and then make a PowerPoint"
        self.assertEqual(v2_doc_requests.research_document(query),(topic,"pptx"))
        url="https://example.com/graphics"
        def handler(req):
            prompt=json.loads(req.content)["messages"][-1]["content"]
            if "planning web research" in prompt:
                answer=json.dumps([topic])
            elif "important part of the question" in prompt:
                answer="[]"
            elif "Research evidence" in prompt:
                self.assertIn("Source-specific fact",prompt)
                answer="Graphics cards\n- Source-specific fact [1]"
            else:
                answer="Source-specific fact"
            return httpx.Response(200,json={"message":{"content":answer}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch.object(server,"client",client),patch("athena.research_view.ResearchView") as view,patch("athena.v2_jarvis.queue_document",AsyncMock(return_value={"status":"queued"})) as queue:
                browser=view.return_value
                browser.start=AsyncMock()
                browser.close=AsyncMock()
                browser.search=AsyncMock(return_value=[{"title":"Graphics","url":url}])
                browser.visit=AsyncMock(return_value={"content":"Source-specific fact. "*20,"url":url})
                events=await self.chat([{"role":"user","content":query}],research=True)
                browser.search.assert_awaited_once_with(topic)
                browser.visit.assert_awaited_once_with(url)
                browser.close.assert_awaited_once()
                queue.assert_awaited_once()
                self.assertIn(url,queue.await_args.args[0]["content"])
                answer="".join(e["content"] for e in events if e["type"]=="token")
                self.assertIn("queued",answer)
                self.assertNotIn("Created your",answer)

    async def test_generated_memory_must_be_user_sentence(self):
        with patch.object(learning,"_ask",AsyncMock(return_value='["I live in London", "I prefer brief answers"]')),patch.object(store,"list_memories",return_value=[]),patch.object(store,"add_memory") as save:
            saved=await learning.learn_facts(None,"","mock","I prefer brief answers.","I live in London",0)
            self.assertEqual(saved,["User said: I prefer brief answers"])
            save.assert_called_once()
        self.assertFalse(learning.worth_checking_for_facts("I live in Florida but don't remember this"))
        self.assertFalse(research.should_lookup("What's a bank account PIN 0000?"))

    def test_recall_unicode_and_supported_domains(self):
        facts=[{"text":"Pokémon is a favorite"},{"text":"User owns a PC"}]
        self.assertEqual(v2_policy.recall(facts,"Pokemon"),facts[:1])
        self.assertEqual(v2_policy.recall(facts,"My PC"),facts[1:])
        self.assertTrue(research._usable("https://www.examplex.com/page",set()))
        self.assertFalse(research._usable("https://www.x.com/page",set()))
