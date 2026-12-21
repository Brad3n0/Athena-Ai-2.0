import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock

from athena import v2_agent_tools as tools, v2_agents, store


async def unprotected():
    return False


class ToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "main.py").write_text("def answer():\n    return 42\nAPI_KEY = 'secret value'\n")
        (self.root / "broken.py").write_text("def invalid(:")
        (self.root / ".env").write_text("sensitive")
        (self.root / "credentials.py").write_text("sensitive")
        self.settings = {"code_enabled": True, "files_enabled": True}
        self.box = tools.Toolbox(self.root, "review code", lambda: self.settings, None)

    async def test_real_project_actions_and_no_writes(self):
        r = await self.box.run("Engineer", "list_project", {})
        self.assertIn("main.py", r["result"])
        self.assertNotIn("credentials.py", r["result"])
        self.assertNotIn(".env", r["result"])
        r = await self.box.run("Engineer", "read_project", {"path": "main.py", "line": 2})
        self.assertIn("2:     return 42", r["result"])
        self.assertNotIn("secret value", r["result"])
        r = await self.box.run("Engineer", "search_project", {"query": "return 42"})
        self.assertIn("main.py:2", r["result"])
        r = await self.box.run("Reviewer", "check_project", {"path": "broken.py"})
        self.assertIn("Syntax issue", r["summary"])
        r = await self.box.run("Reviewer", "check_project", {"path": "main.py"})
        self.assertIn("passed", r["summary"])
        self.assertIn("no runtime tests", r["result"])
        r = await self.box.run("Data", "calculate", {"expression": "17*31"})
        self.assertEqual(r["result"], "527")
        self.assertIn("secret value", (self.root / "main.py").read_text())

    async def test_reject_escape_symlink_private_and_wrong_role(self):
        try: (self.root/"alias.py").symlink_to(self.root/"main.py")
        except (OSError, NotImplementedError): pass
        for path in ("../outside.py", "/etc/passwd", "C:/Windows/a.py", ".env", "credentials.py", "alias.py"):
            with self.assertRaises(ValueError):
                await self.box.run("Engineer", "read_project", {"path": path})
        with self.assertRaises(ValueError):
            await self.box.run("Planner","read_project",{"path":"main.py"})
        with self.assertRaises(ValueError):
            await self.box.run("Engineer","shell", {"command":"delete"})
        self.settings["files_enabled"] = False
        with self.assertRaises(ValueError):
            await self.box.run("Engineer","read_project",{"path":"main.py"})
        self.box.remaining = 0
        with self.assertRaises(ValueError):
            await self.box.run("Data","calculate",{"expression":"1+1"})

    async def test_public_search_only_explicit_topic_and_online_settings(self):
        for task in ("research online my password", "search the web for my email", "review my files", "search the web for C:/private", "research online me@example.com"):
            self.assertEqual(tools.public_topic(task),"")
        box = tools.Toolbox(None, "research online Python syntax", lambda: self.settings, None)
        mock = AsyncMock(return_value={"provider":"Test","results":[{"title":"Python","url":"https://example.com/docs","snippet":"Example snippet"}]})
        with patch.object(tools.web,"search",mock):
            with self.assertRaises(ValueError):
                await box.run("Research","search_public",{"query":"private info"})
            result=await box.run("Research","search_public",{})
            self.assertIn("https://example.com/docs",result["result"])
            self.assertIn("Example snippet",result["result"])
            await box.run("Documentation","search_public",{})
            mock.assert_awaited_once_with(None,"Python syntax",limit=5)
            self.settings["offline_mode"]=True
            with self.assertRaises(ValueError): await box.run("Research","search_public",{})

    async def test_browser_tool_scoped_to_original_public_topic(self):
        browser=AsyncMock(return_value={"title":"Real article","url":"https://example.com/article",
                                        "description":"Observed source description","clicked":True,"scrolled":True})
        box=tools.Toolbox(None,"research online Python syntax",lambda:self.settings,None,browse=browser)
        self.assertIn("browse_public_tab",box.allowed("Research"))
        self.assertNotIn("calculate",box.allowed("Research"))
        self.assertNotIn("browse_public_tab",box.allowed("Planner"))
        with self.assertRaises(ValueError):
            await box.run("Research","browse_public_tab",{"url":"http://localhost"})
        result=await box.run("Research","browse_public_tab",{})
        browser.assert_awaited_once_with("Python syntax","Research")
        self.assertIn("https://example.com/article",result["result"])
        self.assertIn("Observed source description",result["result"])
        self.settings["research_browser_mode"]="background"
        self.assertNotIn("browse_public_tab",box.allowed("Research"))
        self.settings["research_browser_mode"]="visible"
        self.settings["offline_mode"]=True
        self.assertNotIn("browse_public_tab",box.allowed("Research"))

    async def test_actual_tool_event_then_model_receives_result(self):
        calls=[]
        async def call(system,user,tokens):
            calls.append((system,user))
            if "Engineer specialist" in system and "Observed action result" not in user:
                return '{"tool":"read_project","args":{"path":"main.py","line":1}}'
            if "Engineer specialist" in system:
                self.assertIn("return 42",user)
                return "Observed answer function."
            if "Reviewer specialist" in system:
                self.assertIn("Read main.py",user)
            return "Deliverable"
        events=[e async for e in v2_agents.run_specialists(v2_agents.TeamRequest(3,"review code"),"code",call,unprotected,toolbox=self.box)]
        actions=[e for e in events if e.get("kind")=="action"]
        self.assertEqual([e["status"] for e in actions],["running","complete"])
        self.assertIn("return 42",actions[1]["result"])
        self.assertEqual(len(calls),4)
        self.assertEqual(events[-1]["status"],"complete")

    async def test_tool_request_not_permission_and_budget_is_bounded(self):
        async def model(*args):
            return '{"tool":"shell","args":{"command":"sensitive"}}'
        events=[e async for e in v2_agents.run_specialists(v2_agents.TeamRequest(2,"review code"),"code",model,unprotected,toolbox=self.box)]
        self.assertEqual(sum(e.get("kind")=="action" and e["status"]=="failed" for e in events),4)
        self.assertTrue(all(e["tool"]=="unavailable_action" for e in events if e.get("kind")=="action"))
        self.assertTrue(all(e["status"]=="failed" for e in events if not e.get("kind") and e["status"]!="running"))
        self.assertNotIn("sensitive",str(events))

    async def test_guard_cancels_action(self):
        entered=asyncio.Event()
        cancelled=asyncio.Event()
        async def action():
            entered.set()
            try: await asyncio.Future()
            finally: cancelled.set()
        async def blocked():return entered.is_set()
        with self.assertRaises(v2_agents.Protected):
            await v2_agents.guarded_operation(action,blocked,interval=.001)
        self.assertTrue(cancelled.is_set())

    def test_parser(self):
        self.assertEqual(tools.parse_action('```json\n{"tool":"calculate","args":{"expression":"1+2"}}\n```')[0],"calculate")
        self.assertEqual(tools.parse_action('{"tool":"calculate","args":[] }'),("",{}))
        self.assertIsNone(tools.parse_action("A normal result."))


class ServerToolTest(unittest.IsolatedAsyncioTestCase):
    async def test_ndjson_real_action_and_lead_receives_observed_evidence(self):
        import httpx
        from fastapi.responses import StreamingResponse
        from athena import server
        settings={**store.DEFAULT_SETTINGS,"memory_enabled":False}
        seen=[]
        async def lead(request,body,agent_notes=""):
            seen.append(agent_notes)
            return StreamingResponse(iter([server._event("done",stats={})]))
        async def model_post(url,json,**kwargs):
            user=json["messages"][1]["content"]
            content='{"tool":"calculate","args":{"expression":"21*2"}}' if "Observed action result" not in user and "Planner specialist" in json["messages"][0]["content"] else "Result."
            return httpx.Response(200,request=httpx.Request("POST",url),json={"message":{"content":content}})
        with patch.object(server,"client",type("Fake",(),{"post":staticmethod(model_post)})()),patch.object(store,"get_settings",return_value=settings),patch.object(server,"_agent_protected",new=unprotected),patch.object(server,"make_room",new=AsyncMock()),patch.object(server,"_chat_body",new=lead):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),base_url="http://localhost:8765") as api:
                r=await api.post("/api/chat",json={"model":"mock","messages":[{"role":"user","content":"/agents 2 calculate 21*2"}]})
        actions=[e for e in map(json.loads,r.text.splitlines()) if e["type"]=="agent_action"]
        self.assertEqual([e["status"] for e in actions],["running","complete"])
        self.assertIn("42",actions[-1]["result"])
        self.assertIn("Calculated 21*2 = 42",seen[0])
