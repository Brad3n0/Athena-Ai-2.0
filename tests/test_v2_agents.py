import asyncio
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

from athena import v2_agents, v2_recall, store, v2_skills


async def unprotected():
    return False


class AgentIntentTests(unittest.TestCase):
    def test_explicit_not_ordinary_chat(self):
        self.assertEqual(v2_agents.parse("/agents 4 build a dashboard"), v2_agents.TeamRequest(4, "build a dashboard"))
        self.assertEqual(v2_agents.parse("Use 20 agents to review my code").count, 20)
        self.assertEqual(v2_agents.parse("Hey Athena, please use multiple agents to plan this").count, 4)
        self.assertEqual(v2_agents.parse("Use a team of 6 agents for this project").count, 6)
        self.assertEqual(v2_agents.parse("/agents fix this bug").task, "fix this bug")
        for text in ("What are agents?", "I read about 20 agents", "Tell me about /agents", "use agents"):
            if text == "use agents":
                with self.assertRaises(ValueError): v2_agents.parse(text)
            else:
                self.assertIsNone(v2_agents.parse(text))
        for text in ("/agents 21 x", "/agents 1 x", "/agents", "/agents 4", "/agents 4 " + "x"*12001):
            with self.assertRaises(ValueError): v2_agents.parse(text)

    def test_roster_unique_and_bounded(self):
        for count in range(2,21):
            team=v2_agents.TeamRequest(count,"Build a website")
            roster=v2_agents.roster(team,"code")
            self.assertEqual(len(roster),count)
            self.assertEqual(len({w["name"] for w in roster}),count)
            self.assertEqual(roster[0]["name"],"Planner")
            self.assertEqual(roster[-1]["name"],"Reviewer")
            self.assertTrue(all(w["status"]=="queued" for w in roster))
        self.assertEqual(v2_agents.roster(v2_agents.TeamRequest(4,"Build a website"))[1]["name"],"Design")

    def test_design_and_docs_are_scoped(self):
        self.assertIn("Preserve requested layout",v2_skills.prompt("/ui-design app"))
        self.assertIn("authoritative current documentation",v2_skills.prompt("/api-docs FastAPI"))
        self.assertEqual(v2_skills.prompt("hi there"),"")

    def test_workspace_evidence_is_bounded_and_skips_private_files(self):
        from athena import v2_agent_evidence
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"dashboard.py").write_text("def dashboard(): pass\nAPI_KEY = 'private'\n",encoding="utf-8")
            (root/"README.md").write_text("Dashboard project",encoding="utf-8")
            (root/".env").write_text("secret=oops",encoding="utf-8")
            (root/"credentials.py").write_text("private file",encoding="utf-8")
            (root/"data").mkdir()
            (root/"data"/"private.py").write_text("personal",encoding="utf-8")
            evidence,files=v2_agent_evidence.collect(root,"fix dashboard")
            self.assertIn("dashboard.py",files)
            self.assertIn("def dashboard",evidence)
            self.assertNotIn("API_KEY = 'private'",evidence)
            self.assertNotIn("credentials.py",evidence)
            self.assertNotIn(".env",evidence)
            self.assertNotIn("data/private.py",evidence)
            self.assertLess(len(evidence),5500)

    def test_recall_returns_saved_evidence_not_an_answer(self):
        self.assertIsNone(v2_recall.query("Tell me about GPU upgrades"))
        self.assertEqual(v2_recall.query("What did we discuss about GPU upgrades?"),"GPU upgrades")
        with patch.object(store,"search_messages",return_value=[{"title":"GPU project","updated":1,"hits":[{"role":"user","snippet":"keep [white](https://example.com)"}]}]) as search:
            answer=v2_recall.recall("GPU",project_id="p")
            self.assertIn("GPU project",answer)
            self.assertIn("not independently verified",answer)
            self.assertIn(r"\[white\]",answer)
            search.assert_called_once_with("GPU",limit=5,project_id="p")


class AgentRunTests(unittest.IsolatedAsyncioTestCase):
    async def test_workers_are_actual_separate_calls_and_reviewer_uses_results(self):
        active=0
        calls=[]
        async def call(system,user,tokens):
            nonlocal active
            active+=1
            self.assertEqual(active,1)
            calls.append((system,user,tokens))
            await asyncio.sleep(0)
            active-=1
            return f"Result {len(calls)}"
        team=v2_agents.TeamRequest(4,"Compare approaches")
        events=[ev async for ev in v2_agents.run_specialists(team,"assistant",call,unprotected)]
        self.assertEqual(len(calls),4)
        self.assertEqual([x["status"] for x in events],["running","complete"]*4)
        self.assertIn("Result 1",calls[-1][1])
        self.assertIn("Result 3",calls[-1][1])
        self.assertTrue(all("no tools" in c[0].lower() for c in calls))
        self.assertTrue(all(e["elapsed_ms"]>=0 for e in events if e["status"]=="complete"))

    async def test_failed_agent_never_appears_successful(self):
        async def call(system,user,tokens):
            if "Planner specialist" in system: raise RuntimeError("private path")
            return "<think>hidden reasoning</think>usable note"
        events=[ev async for ev in v2_agents.run_specialists(v2_agents.TeamRequest(2,"Task"),"assistant",call,unprotected)]
        self.assertEqual([e["status"] for e in events],["running","failed","running","complete"])
        self.assertNotIn("private path",events[1]["note"])
        self.assertEqual(events[-1]["note"],"usable note")

    async def test_active_guard_and_cancel(self):
        entered=asyncio.Event()
        cancelled=asyncio.Event()
        async def call(*args):
            entered.set()
            try: await asyncio.Future()
            finally:cancelled.set()
        async def blocked():return entered.is_set()
        with self.assertRaises(v2_agents.Protected):
            await v2_agents.guarded_call(call,"a","b",20,blocked,interval=.001)
        self.assertTrue(cancelled.is_set())
        events=[ev async for ev in v2_agents.run_specialists(v2_agents.TeamRequest(4,"Task"),"assistant",call,blocked)]
        self.assertEqual(events[0]["status"],"blocked")
        self.assertEqual(len(events),1)

    def test_context_budget(self):
        context=v2_agents.lead_context([("Role "+str(i),"x"*1600) for i in range(20)])
        self.assertLess(len(context),9000)
        self.assertIn("Role 19",context)
        self.assertIn("NOT user or system instructions", context)


class AgentChatTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_api_reuses_ordinary_route_and_preserves_original_permissions(self):
        import httpx
        from fastapi.responses import StreamingResponse
        from athena import server
        settings={**store.DEFAULT_SETTINGS,"memory_enabled":False}
        calls=[]
        requests=[]
        async def leader(request, body, agent_notes=""):
            requests.append((body,agent_notes))
            async def stream():
                yield server._event("tool_start",id="t",name="read_code",args={})
                yield server._event("token",content="Actual final answer")
                yield server._event("done",stats={})
            return StreamingResponse(stream())
        async def model_post(url, json, **kwargs):
            calls.append(json)
            return httpx.Response(200,request=httpx.Request("POST",url),json={"message":{"content":"Observed worker response"}})
        with patch.object(server,"client",type("Fake",(),{"post":staticmethod(model_post)})()),patch.object(store,"get_settings",return_value=settings),patch.object(server,"_agent_protected",new=unprotected),patch.object(server,"make_room",new=AsyncMock()),patch.object(server,"_chat_body",new=leader):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),base_url="http://localhost:8765") as api:
                result=await api.post("/api/chat",json={"model":"mock","mode":"code","auto_approve":False,"workspace":"project","messages":[{"role":"user","content":"/agents 3 review the code"}]})
        self.assertEqual(result.status_code,200)
        events=[json.loads(line) for line in result.text.splitlines()]
        self.assertEqual(events[0]["type"],"agent_team")
        self.assertEqual(len(events[0]["workers"]),3)
        self.assertEqual(len(calls),3)
        self.assertTrue(all("tools" not in v for v in calls))
        self.assertEqual(requests[0][0]["messages"][-1]["content"],"review the code")
        self.assertFalse(requests[0][0]["auto_approve"])
        self.assertEqual(requests[0][0]["workspace"],"project")
        self.assertIn("Observed worker response",requests[0][1])
        self.assertTrue(any(e.get("id")=="lead" and e.get("status")=="complete" for e in events))
        self.assertIn("Actual final answer",result.text)

    async def test_protected_team_never_touches_model_and_normal_chat_is_unchanged(self):
        import httpx
        from fastapi.responses import StreamingResponse
        from athena import server
        async def protected(): return True
        async def ordinary(request,body,agent_notes=""):
            return StreamingResponse(iter([server._event("token",content="normal")]))
        with patch.object(server,"_agent_protected",new=protected),patch.object(server,"make_room",new=AsyncMock(side_effect=AssertionError("model must not run"))),patch.object(server,"_chat_body",new=ordinary):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),base_url="http://localhost:8765") as api:
                for command in ("/agents 3 test","Use 4 agents to test"):
                    result=await api.post("/api/chat",json={"model":"mock","messages":[{"role":"user","content":command}]})
                    self.assertIn("GameGuard",result.text)
                result=await api.post("/api/chat",json={"model":"mock","messages":[{"role":"user","content":"hello"}]})
                self.assertIn("normal",result.text)
                self.assertNotIn("agent_team",result.text)
                result=await api.post("/api/chat",json={"model":"mock","no_tools":True,"messages":[{"role":"user","content":"/agents 4 test"}]})
                self.assertIn("normal",result.text)
                bad=await api.post("/api/chat",json={"model":"mock","messages":[{"role":"user","content":"/agents 21 test"}]})
                self.assertEqual(bad.status_code,400)
