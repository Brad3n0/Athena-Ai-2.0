"""Exercise actual chat routing, with browser and network doubles."""
import json
import asyncio
import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
from athena import research_intent, server, store, research_view
from athena.research_view import ResearchView

SCREENSHOT = "i want to watch you do the reaseerch on edge"

def user(text):
    return {"role":"user","content":text}

def assistant(text, **extra):
    return {"role":"assistant","content":text,**extra}


class WatchChat(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = dict(store.DEFAULT_SETTINGS, research_mode="online", web_enabled=True,
                             offline_mode=False, research_browser_mode="visible",
                             library_enabled=False, custom_v2_source_icons=False,
                             custom_v2_mode="balanced", custom_v2_protect=False)
        def setup(target):
            item=target.start()
            self.addCleanup(target.stop)
            return item
        setup(patch.object(store,"get_settings",return_value=self.settings))
        setup(patch("athena.reflect.touch"))
        setup(patch.object(server,"build_system_prompt",return_value="Assistant"))
        self.browser=setup(patch.object(research_view,"ResearchView"))
        view=self.browser.return_value
        view.start=AsyncMock()
        view.close=AsyncMock()
        view.browse_demo=AsyncMock()
        view.actions=[]
        view.closed=False
        url="https://example.org/article"
        view.search=AsyncMock(return_value=[{"url":url,"title":"Article"}])
        view.visit=AsyncMock(return_value={"url":url,"title":"Article","content":"Readable source material. "*18})
        self.requests=[]
        self.web=setup(patch("athena.web.search",new_callable=AsyncMock))

    def model(self, req):
        payload=json.loads(req.content)
        self.requests.append(payload)
        if payload["stream"]:
            return httpx.Response(200,text=json.dumps({"message":{"content":"Summary [1]"},"done":True})+"\n")
        prompt=payload["messages"][-1]["content"]
        output="Source notes" if "Write concise notes" in prompt else "[]"
        return httpx.Response(200,json={"message":{"content":output}})

    async def chat(self, messages, **options):
        async with httpx.AsyncClient(transport=httpx.MockTransport(self.model)) as engine, httpx.AsyncClient(
                transport=httpx.ASGITransport(app=server.app),base_url="http://localhost:8765") as api:
            with patch.object(server,"client",engine):
                result=await api.post("/api/chat",json={"model":"mock","think_level":"quick","messages":messages,**options})
                self.assertEqual(result.status_code,200)
                events=[json.loads(row) for row in result.text.splitlines()]
                self.assertEqual(events[-1]["type"],"done",events)
                self.events=events
                return "".join(e["content"] for e in events if e["type"]=="token")

    async def test_screenshot_followup_uses_only_previous_research_topic(self):
        answer=await self.chat([user("What is Pokémon?"),assistant("Some previous answer"),user(SCREENSHOT)])
        self.browser.assert_called_once_with(edge=True)
        self.browser.return_value.start.assert_awaited_once()
        self.browser.return_value.search.assert_awaited_once_with("What is Pokémon?")
        self.browser.return_value.visit.assert_awaited_once_with("https://example.org/article")
        self.browser.return_value.close.assert_awaited_once()
        self.assertIn("Summary [1]",answer)
        self.assertTrue(any(e.get("step")=="browser" and "Edge" in e.get("message","") for e in self.events))
        self.assertNotIn("Some previous answer",json.dumps(self.requests))
        self.web.assert_not_awaited()

    async def test_agent_site_requests_use_independent_real_browsing_assignments(self):
        cases=[
            ("/agents 3 scroll through steam and find a good game to check out","steam",3),
            ("/agents 2 i want to watch you scroll through youtube","youtube",2),
            ("/agents 4 find me some good roblox action games","roblox",4),
            ("/agents 4 browse roblox to find a game","roblox",4),
            ("/agents 4 find out where the lost ghost town of croom is in florida","public",4),
            ("/agents 4 research online about graphics card reviews","public",4),
            ("/agents 4 where is the ghost town of Croom in Florida","public",4),
            ("Use 3 agents to explore Roblox and find a horror game","roblox",3),
        ]
        cases.append(("/agents 6 explore YouTube","youtube",6))
        for question,site,count in cases:
            views=[]
            active=0
            peak=0
            def factory(**kwargs):
                self.assertTrue(kwargs["headless"] and kwargs["watched"])
                view=MagicMock(closed=False)
                views.append(view)
                async def close():
                    view.closed=True
                view.close=AsyncMock(side_effect=close)
                async def browse(actual, query, actor, guard):
                    nonlocal active,peak
                    self.assertEqual(actual,site)
                    guard()
                    active+=1
                    peak=max(peak,active)
                    try:
                        await asyncio.sleep(.025)
                        url=f"https://example.org/{actor}"
                        # Sequence 1 can occur independently in every lane.
                        view.on_action({"seq":1,"action":"click_link","detail":url,"agent_id":actor})
                        view.on_frame({"url":url,"image":"/9j/AA==","agent_id":actor})
                        view.on_pointer({"pointer":True,"url":url,"agent_id":actor,"x":.2,"y":.4,"priority":True})
                        return {"title":"Public listing "+actor,"url":url,"query":query,"scrolled":True,"clicked":True}
                    finally:
                        active-=1
                view.explore_step=AsyncMock(side_effect=browse)
                return view
            self.browser.side_effect=factory
            with patch.dict(os.environ,{"ATHENA_NOCA_BROWSER_URL":""}),patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)):
                answer=await self.chat([user(question)])
            self.browser.side_effect=None
            self.assertIn(f"{count} distinct public listings",answer)
            self.assertEqual(len(views),count)
            self.assertEqual(peak,min(count,4))
            self.assertEqual({v.explore_step.call_args.args[2] for v in views},{str(i) for i in range(1,count+1)})
            self.assertEqual(len({v.exploration_assignment.strategy.name for v in views}),min(count,4))
            for view in views:
                self.assertEqual(view.exploration_assignment.query,view.explore_step.call_args.args[1])
                view.explore_step.assert_awaited_once()
                view.close.assert_awaited_once()
            event=next(e for e in self.events if e["type"]=="agent_team")
            self.assertEqual(event["browser_slots"],min(count,4))
            self.assertTrue(event["parallel_browsers"])
            self.assertEqual(len([e for e in self.events if e.get("type")=="agent_action" and e.get("status")=="complete"]),count)
            self.assertEqual(len({w["browser_strategy"] for w in event["workers"]}),min(count,4))
            self.assertTrue(any(e.get("step")=="browser_action" and e.get("action",{}).get("agent_id")=="1" for e in self.events))
            self.assertEqual({e.get("agent_id") for e in self.events if e.get("step")=="browser_pointer"},{str(i) for i in range(1,count+1)})
            self.assertEqual({e.get("agent_id") for e in self.events if e.get("step")=="browser_frame"},{str(i) for i in range(1,count+1)})
        self.assertFalse(self.requests)
        self.web.assert_not_awaited()

    async def test_four_public_lanes_fall_back_to_one_source_lookup(self):
        rows = [{"url":f"https://example.org/{i}","title":f"Public source {i}","provider":"Wikipedia API"} for i in range(1,5)]
        views = []
        def factory(**kwargs):
            view = MagicMock(closed=False)
            views.append(view)
            view.close = AsyncMock()
            view._search_available.return_value = False
            view.explore_step = AsyncMock(side_effect=research_view.NoUsableResults("empty search"))
            async def opened(sources, query, actor, guard):
                guard()
                self.assertEqual(sources, rows)
                row = sources[int(actor)-1]
                view.on_frame({"url":row["url"],"image":"/9j/AA==","agent_id":actor})
                view.on_pointer({"pointer":True,"url":row["url"],"agent_id":actor,"x":.2,"y":.4,"priority":True})
                return {**row,"query":query,"scrolled":True,"clicked":False,"opened":True,"description":"Observed page text"}
            view.open_discovered_source = AsyncMock(side_effect=opened)
            return view
        self.browser.side_effect = factory
        query = "where the lost ghost town of croom is in florida"
        with patch.dict(os.environ, {"ATHENA_NOCA_BROWSER_URL":""}), \
                patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)), \
                patch("athena.web.public_source_search",new=AsyncMock(return_value=rows)) as lookup:
            answer = await self.chat([user("/agents 4 find out "+query)])
        self.assertIn("4 distinct public listings", answer)
        self.assertEqual(answer.count("opened and inspected"),4)
        self.assertNotIn("page not opened",answer)
        lookup.assert_awaited_once()
        self.assertEqual(lookup.await_args.args[1],query)
        self.assertFalse(lookup.await_args.kwargs["allow_bing"])
        self.assertEqual(len(views),4)
        self.assertTrue(all(v.open_discovered_source.await_count==1 for v in views))
        self.assertEqual({e["agent_id"] for e in self.events if e.get("step")=="browser_frame"}, {"1","2","3","4"})
        self.assertEqual(len([e for e in self.events if e.get("type")=="agent_action" and e.get("status")=="complete"]),4)

    async def test_public_source_api_never_retries_refused_provider(self):
        from athena import web
        requests=[]
        def handler(req):
            requests.append(req)
            return httpx.Response(200,json={"query":{"search":[{"title":"Croom, Florida","snippet":"Public historical entry"}]}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            rows=await web.public_source_search(client,"where the lost ghost town of croom is in florida",allow_bing=False)
        self.assertEqual(len(requests),1)
        self.assertEqual(requests[0].url.host,"en.wikipedia.org")
        self.assertEqual(requests[0].url.params["srsearch"],"croom florida")
        self.assertEqual(rows[0]["provider"],"Wikipedia API")

    async def test_external_controller_remains_serial(self):
        view=self.browser.return_value
        active=0
        async def browse(site,query,actor,guard):
            nonlocal active
            active+=1
            self.assertEqual(active,1)
            try:
                await asyncio.sleep(.005)
                return {"title":"Listing "+actor,"url":"https://example.org/"+actor,"clicked":True,"scrolled":True}
            finally:
                active-=1
        view.explore_step=AsyncMock(side_effect=browse)
        with patch.dict(os.environ,{"ATHENA_NOCA_BROWSER_URL":"https://localhost:1234"}),patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)):
            answer=await self.chat([user("/agents 3 explore YouTube")])
        self.browser.assert_called_once_with()
        view.close.assert_awaited_once()
        self.assertIn("3 distinct public listings",answer)
        event=next(e for e in self.events if e["type"]=="agent_team")
        self.assertEqual(event["browser_slots"],1)
        self.assertFalse(event["parallel_browsers"])

    async def test_stop_closes_all_running_browser_lanes(self):
        from athena import v2_agent_browser, v2_agents
        views=[]
        async def wait(*args):
            await asyncio.Future()
        def factory(**kwargs):
            view=MagicMock(closed=False)
            views.append(view)
            view.explore_step=AsyncMock(side_effect=wait)
            async def close():
                view.closed=True
            view.close=AsyncMock(side_effect=close)
            return view
        self.browser.side_effect=factory
        team=v2_agents.TeamRequest(6,"explore YouTube")
        with patch.dict(os.environ,{"ATHENA_NOCA_BROWSER_URL":""}),patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)):
            stream=server._browser_exploration_stream(v2_agent_browser.parse(team.task,team=True),self.settings,True,team)
            async for raw in stream:
                ev=json.loads(raw)
                if ev.get("type")=="agent_update" and ev.get("id")=="4" and ev.get("status")=="running":
                    break
            await stream.aclose()
        self.assertEqual(len(views),4)
        for view in views:
            view.close.assert_awaited_once()

    async def test_just_explore_youtube_routes_real_observed_clicks(self):
        self.browser.return_value.explore_step=AsyncMock(return_value={"title":"Observed result","url":"https://www.youtube.com/watch?v=abcdefghijk","scrolled":True,"clicked":True})
        with patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)):
            answer=await self.chat([user("i want to watch you just explore youtube")])
        self.assertIn("opened and inspected",answer)
        self.assertEqual(self.browser.return_value.explore_step.await_count,3)
        self.assertFalse(self.requests)

    async def test_agent_browser_offline_does_not_open_window(self):
        with patch.dict(self.settings,{"offline_mode":True}):
            answer=await self.chat([user("/agents 4 find me some good roblox action games")])
        self.assertIn("Offline mode",answer)
        self.browser.assert_not_called()

    async def test_generic_public_specialist_browses_with_real_tool_events(self):
        from athena import v2_agents, v2_agent_tools
        team=v2_agents.TeamRequest(3,"research online graphics card reviews")
        box=v2_agent_tools.Toolbox(None,team.task,lambda:self.settings,None)
        view=self.browser.return_value
        async def browse(site, query, actor, guard):
            guard()
            self.assertEqual(site,"public")
            self.assertEqual(query,"graphics card reviews")
            view.on_action({"seq":1,"action":"click_link","detail":"https://example.org/article","agent_id":actor})
            view.on_frame({"url":"https://example.org/article","image":"/9j/AA==","agent_id":actor})
            await asyncio.sleep(.01)
            return {"title":"Observed article","url":"https://example.org/article","description":"Observed evidence",
                    "clicked":True,"scrolled":True}
        view.explore_step=AsyncMock(side_effect=browse)
        async def model(system,user,tokens):
            if "Research specialist" in system and "Observed action result" not in user:
                self.assertIn("browse_public_tab",system)
                self.assertNotIn("calculate",system)
                return '{"tool":"browse_public_tab","args":{}}'
            if "Research specialist" in system:
                self.assertIn("Observed evidence",user)
            return "Specialist returned a useful deliverable."
        with patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)):
            events=[e async for e in server._specialist_events(team,"assistant",model,box,v2_agents.roster(team))]
        tool_events=[e for e in events if e.get("tool")=="browse_public_tab"]
        self.assertEqual([e["status"] for e in tool_events],["running","complete"])
        self.assertIn("https://example.org/article",tool_events[-1]["result"])
        browser_events=[json.loads(e["payload"]) for e in events if e.get("kind")=="browser_event"]
        self.assertTrue(any(e.get("step")=="browser_action" and e["action"]["agent_id"]=="2" for e in browser_events))
        self.assertTrue(any(e.get("step")=="browser_frame" and e["agent_id"]=="2" for e in browser_events))
        view.close.assert_awaited_once()

    async def test_screenshot_task_respects_disabled_tools(self):
        with patch.dict(self.settings,{"tools_enabled":False}):
            answer=await self.chat([user("/agents 4 browse roblox to find a game")])
        self.assertIn("Tools are off",answer)
        self.browser.assert_not_called()
        self.assertFalse(self.requests)

    async def test_public_browser_search_keeps_original_topic(self):
        view=self.browser.return_value
        async def browse(site, query, actor, guard):
            guard()
            self.assertEqual(site, "public")
            self.assertEqual(query, "graphics card reviews")
            return {"title":"Observed article "+actor,"url":"https://example.org/"+actor,"clicked":True,"scrolled":True}
        view.explore_step=AsyncMock(side_effect=browse)
        with patch.object(server,"_agent_protected",new=AsyncMock(return_value=False)):
            answer=await self.chat([user("/agents 2 browse the web for graphics card reviews")])
        self.assertIn("2 distinct public listings",answer)
        self.assertEqual(view.explore_step.await_count,2)
        self.assertFalse(self.requests)

    def test_exploration_parser_is_bounded(self):
        from athena import v2_agent_browser as b
        for text in ("explore the internet","find me some good roblox action games","i want to watch you just explore youtube",
                     "browse roblox to find a game","browse Steam for adventure games",
                     "search YouTube for PC building tutorials","find a game on Roblox"):
            self.assertIsNotNone(b.parse(text))
        for text in ("explore youtube and open arbitrary links","browse http://localhost","find me some roblox games and buy one","please open my account",
                     "browse Roblox to find a game and buy one", "browse YouTube for my account",
                     "browse Roblox to sign in", "browse the web for http://localhost"):
            self.assertIsNone(b.parse(text))

    def test_natural_public_team_research_does_not_capture_local_tasks(self):
        from athena import v2_agent_browser as b
        question = "find out where the lost ghost town of croom is in florida"
        plan = b.parse(question, team=True)
        self.assertEqual(plan.site, "public")
        self.assertEqual(plan.queries, ("where the lost ghost town of croom is in florida",))
        self.assertIsNone(b.parse(question))
        for task in ("what is my address", "find out where my files are",
                     "where is the bug in this project", "what is 2+2",
                     "look up online me@example.com", "research online my account",
                     "find out where https://localhost is", "build a dashboard",
                     "find out where to buy a game", "where is the project workspace"):
            with self.subTest(task=task):
                self.assertIsNone(b.parse(task, team=True))

    async def test_natural_public_browser_team_respects_offline_permissions(self):
        with patch.dict(self.settings, {"offline_mode": True}):
            answer = await self.chat([user("/agents 4 find out where the lost ghost town of croom is in florida")])
        self.assertIn("Offline mode is on", answer)
        self.browser.assert_not_called()
        self.assertFalse(self.requests)

    def test_browser_team_diversifies_topics_and_keeps_specific_search_intact(self):
        import random
        from athena import v2_agent_browser as b
        memory=b.ExplorationMemory()
        plan=b.parse("explore YouTube",team=True)
        first=memory.assignments(plan,4,random.Random(42))
        second=memory.assignments(plan,4,random.Random(42))
        self.assertEqual(len({x.strategy.name for x in first}),4)
        self.assertEqual(len({x.query for x in first}),4)
        self.assertFalse({x.query for x in first}&{x.query for x in second})
        self.assertGreater(len({x.strategy.search_scrolls for x in first}),1)
        mixed=memory.assignments(b.parse("explore the internet",team=True),4,random.Random(1))
        self.assertEqual({x.site for x in mixed},{"youtube","roblox","steam","web"})
        focused=memory.assignments(b.parse("browse the web for graphics card reviews",team=True),4,random.Random(1))
        self.assertTrue(all(x.query=="graphics card reviews" for x in focused))
        self.assertEqual({x.engine_offset for x in focused},{0,1})
        for i in range(140):
            memory.remember("youtube","video:"+str(i))
        self.assertEqual(len(memory.recent("youtube")),128)
        self.assertNotIn("video:0",memory.recent("youtube"))

    def test_candidate_selection_uses_relevance_novelty_and_different_strategies(self):
        from athena import v2_agent_browser as b
        candidates=[(None,f"https://example.org/{i}",f"Gaming guide {i}",str(i)) for i in range(8)]
        quick=b.BrowserAssignment("public","Gaming guide",b.STRATEGIES[0],0,123)
        deep=b.BrowserAssignment("public","Gaming guide",b.STRATEGIES[1],1,123)
        self.assertEqual(b.order_candidates(candidates,quick.query,quick,set())[0][3],"0")
        self.assertEqual(b.order_candidates(candidates,deep.query,deep,set())[0][3],"4")
        self.assertEqual(b.order_candidates(candidates,quick.query,quick,{"0","1"})[0][3],"2")
        unrelated=(None,"https://example.org/unrelated","Gardening", "unrelated")
        chosen=b.order_candidates(candidates+[unrelated],quick.query,quick,{str(i) for i in range(8)})[0]
        self.assertNotEqual(chosen[3],"unrelated")
        self.assertEqual(candidates[0][3],"0")

    def test_public_relevance_requires_requested_entity_and_region(self):
        from athena import v2_agent_browser as b
        for query in ("where the ghost town of croom is in florida",
                      "where the lost ghost town of croom is in florida",
                      "where is the ghost town of Croom in Florida"):
            self.assertTrue(b.public_topic_matches(query,"Croom, Florida history",final=True))
            self.assertTrue(b.public_topic_matches(query,"Croom history"))
            self.assertFalse(b.public_topic_matches(query,"Croom in Maryland",final=True))
            for unrelated in ("Ghost Swedish band", "GHOST supplements", "Ghost Wikipedia",
                              "Lost TV show", "Florida ghost towns without names"):
                self.assertFalse(b.public_topic_matches(query,unrelated))
        self.assertFalse(b.public_topic_matches("where is the ghost town of Croom","Ghost town history"))
        self.assertTrue(b.public_topic_matches("where is the ghost town of Croom","History of Croom"))
        self.assertTrue(b.public_topic_matches("graphics card reviews","Graphics cards and benchmarks",final=True))
        self.assertFalse(b.public_topic_matches("graphics card reviews","Credit card offers",final=True))

    def test_curiosity_explores_multiple_public_sites(self):
        from athena import v2_agent_browser as b
        plan = b.parse("explore the internet for a couple minutes and give me a little rundown of what you saw")
        self.assertIsNotNone(plan)
        self.assertEqual([b.site_for(plan, i) for i in range(4)], ["web", "youtube", "steam", "roblox"])
        self.assertIsNone(b.parse("explore the internet and sign in to my account"))
        self.assertEqual(b.parse("browse the web for graphics card reviews", team=True).site, "public")
        self.assertEqual(b.parse("search YouTube for PC building tutorials", team=True).queries, ("PC building tutorials",))
        self.assertIsNone(b.parse("browse the web for my personal email", team=True))
        self.assertIsNone(b.parse("browse the web for http://localhost", team=True))

    async def test_youtube_watch_requests_route_without_model_or_hidden_web(self):
        for question in ("i want to watch you browse youtube", "watch you scroll through YouTube", "let me see you browse youtube"):
            view=self.browser.return_value
            view.browse_demo.reset_mock()
            async def demo(site, guard):
                self.assertEqual(site,"youtube")
                guard()
                view.on_action({"seq":1,"action":"scroll","detail":"https://www.youtube.com/"})
                view.on_frame({"url":"https://www.youtube.com/","image":"/9j/AA=="})
            view.browse_demo.side_effect=demo
            answer=await self.chat([user(question)])
            self.assertIn("scrolled the actual page",answer)
            view.browse_demo.assert_awaited_once()
            self.assertTrue(any(e.get("step")=="browser_frame" for e in self.events))
            self.assertTrue(any(e.get("step")=="browser_action" for e in self.events))
        self.assertFalse(self.requests)
        self.web.assert_not_awaited()

    async def test_watch_capability_does_not_launch_browser(self):
        self.assertIn("gold pointer",await self.chat([user("can i watch you work?")]))
        self.browser.assert_not_called()
        self.assertFalse(self.requests)

    async def test_youtube_demo_failure_never_claims_completion(self):
        self.browser.return_value.browse_demo.side_effect=RuntimeError("page did not scroll")
        self.assertIn("page did not scroll",await self.chat([user("I want to watch you browse YouTube")]))
        self.assertTrue(any(e.get("stopped") for e in self.events))
        self.browser.return_value.close.assert_awaited_once()
        self.web.assert_not_awaited()

    async def test_youtube_demo_obeys_settings_and_changes(self):
        view=self.browser.return_value
        with patch.dict(self.settings,{"offline_mode":True}):
            self.assertIn("Offline mode",await self.chat([user("browse YouTube")]))
        self.browser.assert_not_called()
        async def demo(site,guard):
            with patch.dict(self.settings,{"research_browser_mode":"background"}):
                guard()
        view.browse_demo.side_effect=demo
        self.assertIn("setting changed",await self.chat([user("browse YouTube")]))
        view.close.assert_awaited_once()
        self.web.assert_not_awaited()

    def test_demo_intent_does_not_capture_other_tasks(self):
        for text in ("watch a YouTube video","browse YouTube for a particular video","browse YouTube and open a link","browse https://example.org","explain YouTube","browse YouTube\nand do something else"):
            self.assertFalse(research_intent.browser_demo(text))
        self.assertEqual(research_intent.parse("I want to watch you browse YouTube").demo,"youtube")

    async def test_topic_prompt_and_next_reply(self):
        history=[user("My password is secret"),assistant("OK"),user(SCREENSHOT)]
        prompt=await self.chat(history)
        self.assertEqual(prompt,"What should I research in Microsoft Edge?")
        self.browser.assert_not_called()
        self.assertFalse(self.requests)
        await self.chat(history+[assistant(prompt),user("UNO Splash")])
        self.browser.return_value.search.assert_awaited_once_with("UNO Splash")

    async def test_edge_launch_failure_reports_real_issue(self):
        self.browser.return_value.start.side_effect=RuntimeError("Edge could not start")
        reply=await self.chat([user("Open Edge and search for UNO Splash")],research=True)
        self.assertIn("Edge could not start",reply)
        self.browser.return_value.close.assert_awaited_once()
        self.assertFalse(self.requests)
        self.web.assert_not_awaited()

    async def test_empty_results_do_not_trigger_hidden_search(self):
        self.browser.return_value.search.return_value=[]
        reply=await self.chat([user("Research UNO Splash on Edge")])
        self.assertIn("No usable links",reply)
        self.web.assert_not_awaited()

    async def test_blocked_page_does_not_trigger_hidden_fetch(self):
        self.browser.return_value.visit.return_value=None
        with patch("athena.web.read_page",new_callable=AsyncMock) as fetch:
            reply=await self.chat([user("Research UNO Splash on Edge")])
            self.assertIn("Visible research stopped",reply)
            fetch.assert_not_awaited()
        self.web.assert_not_awaited()

    async def test_settings_are_respected(self):
        for key,value,expected in (("web_enabled",False,"Web access"),("research_mode","offline","Research mode"),
                ("offline_mode",True,"Offline mode"),("research_browser_mode","background","Watch browser"),
                ("custom_v2_mode","gaming","protection")):
            with patch.dict(self.settings,{key:value}):
                self.assertIn(expected,await self.chat([user("Research Pokémon in Edge")]))
        self.browser.assert_not_called()
        self.web.assert_not_awaited()
        self.assertFalse(self.requests)
        self.assertIn("Remote",research_intent.blocked_reason(self.settings,False))

    def test_watch_intents_and_limits(self):
        for text in (SCREENSHOT,"I want to watch you do the research on Edge","let me see you research it in Edge"):
            self.assertEqual(research_intent.parse(text),research_intent.Watch("",True))
        for text in ("watch a movie on Edge","don't research this on Edge","how do I use Edge to research things?", "what is Edge?","Open Discord"):
            self.assertIsNone(research_intent.parse(text))
        self.assertEqual(research_intent.parse("Research UNO Splash in Microsoft Edge").topic,"UNO Splash")
        self.assertEqual(research_intent.parse("Show me how you research Pokémon").topic,"Pokémon")
        preceding=[user(SCREENSHOT),assistant(research_intent.Watch("",True).prompt)]
        for text in ("cancel","open Discord","my password","send an email"):
            self.assertIsNone(research_intent.resolve(text,preceding+[user(text)]))

    def test_edge_channel_requires_real_visible_edge(self):
        with patch("playwright.sync_api.sync_playwright") as driver:
            view = ResearchView(edge=True)
            try:
                view._start()
                launch=driver.return_value.start.return_value.chromium.launch_persistent_context
                self.assertEqual(launch.call_args.kwargs["channel"],"msedge")
                self.assertFalse(launch.call_args.kwargs["headless"])
                self.assertNotIn("executable_path",launch.call_args.kwargs)
            finally:
                view._close()
                view.executor.shutdown()

