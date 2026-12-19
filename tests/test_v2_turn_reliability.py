import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx

from athena import engine, server, store, v2_turn_guard as guard, v2_context, v2_agents


def tool(name,args):
    return {"function":{"name":name,"arguments":args}}


def stream(*chunks):
    return httpx.Response(200,text="".join(json.dumps(c)+"\n" for c in chunks))


class LedgerTests(unittest.TestCase):
    def test_replay_protection_and_read_after_mutation(self):
        l=guard.TurnLedger()
        a={"title":"Task"}
        self.assertIsNone(l.check("add_task",a))
        l.begin("add_task",a)
        l.record("add_task",a,{"added":{"id":"one"}})
        self.assertTrue(l.check("add_task",a)["reused"])
        self.assertIsNone(l.check("add_task",{"title":"Another"}))
        q={"path":"main.py"}
        for _ in range(2):
            self.assertIsNone(l.check("read_code",q))
            l.begin("read_code",q)
        self.assertIn("limit",l.check("read_code",q)["error"])
        l.begin("write_code",{"path":"main.py","content":"x=2"})
        self.assertIsNone(l.check("read_code",q))
        l.record("write_code",q,{"denied":True})
        self.assertTrue(l.check("write_code",q)["denied"])
        l.actions=guard.MAX_ACTIONS
        self.assertIn("limit",l.check("calculate",{"expression":"2+2"})["error"])

    def test_project_tests_can_rerun_after_a_real_edit_not_arbitrary_commands(self):
        l=guard.TurnLedger()
        test={"command":"python -m unittest discover -s tests"}
        shell={"command":"python custom.py"}
        for a in (test,shell):
            l.begin("run_in_project",a)
            l.record("run_in_project",a,{"exit_code":1},"Command failed")
            self.assertIsNotNone(l.check("run_in_project",a))
        l.record("write_code",{"path":"main.py","content":"x=1"},{"written":True})
        self.assertIsNone(l.check("run_in_project",test))
        self.assertIsNotNone(l.check("run_in_project",shell))

    def test_workspace_upload_offline_and_remote_are_denied(self):
        self.assertFalse(guard.project_tool_allowed({"offline_mode":True},True,"upload_to_github"))
        self.assertFalse(guard.project_tool_allowed({},False,"read_code"))
        self.assertTrue(guard.project_tool_allowed({"offline_mode":True},True,"read_code"))

    def test_malformed_calls_and_record(self):
        for invalid in (tool("lock_computer","{"),tool("lock_computer",[]),{"function":{}},None):
            with self.assertRaises(guard.ProtocolError):guard.tool_request(invalid)
        for invalid in ("bad", "[]", '{"message":{"content":7}}','{"message":{"tool_calls":{}}}'):
            with self.assertRaises(guard.ProtocolError):guard.decode_line(invalid)
        self.assertEqual(guard.tool_request(tool("lock_computer","{}")),("lock_computer",{}))
        # Built-in engine adapter must not turn malformed arguments into {}.
        self.assertEqual(engine._calls({0:{"name":"lock_computer","arguments":"{"}})[0]["function"]["arguments"],"{")

    def test_relevant_context_keeps_latest_and_older_specific_fact(self):
        history=[{"role":"user","content":"The Athena shader uses magenta and titanium colors."}]
        history += [{"role":"user","content":"unrelated conversation "+str(i)+" filler "*2000} for i in range(30)]
        history.append({"role":"user","content":"What was the Athena shader color?"})
        kept,note=v2_context.compact_turn_context(history)
        self.assertEqual(kept[-1],history[-1])
        self.assertIn("magenta and titanium",note)
        self.assertLess(len(kept),len(history))
        self.assertLessEqual(len(note),3500)
        self.assertEqual(len(history),32)

    def test_fair_agent_evidence_includes_last_worker(self):
        notes=[("Planner","Plan"),("Reviewer","Review")]
        observed=[f"Tool{i} "+("x"*200) for i in range(24)]
        text=v2_agents.lead_context(notes,observed)
        self.assertIn("Tool0",text)
        self.assertIn("Tool23",text)


class TurnTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings=dict(store.DEFAULT_SETTINGS,emotion_tracking=False,library_enabled=False,
                           memory_enabled=False,auto_learn=False,quick_web_lookup=False,
                           offline_mode=True,auto_recover=False)
        for p in (patch.object(store,"get_settings",return_value=self.settings),
                  patch.object(store,"get_project",return_value=None),patch("athena.reflect.touch"),
                  patch.object(server,"make_room",new_callable=AsyncMock),
                  patch.object(server,"build_system_prompt",return_value="Assistant"),
                  patch("athena.commands.match",return_value=None),patch("athena.routines.match_phrase",return_value=None),
                  patch("athena.library.from_tool")):
            p.start();self.addCleanup(p.stop)

    async def invoke(self,responses,*,messages=None,**options):
        self.payloads=[]
        def handler(req):
            self.payloads.append(json.loads(req.content))
            return responses.pop(0)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as model:
            with patch.object(server,"client",model):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app),base_url="http://localhost:8765") as api:
                    r=await api.post("/api/chat",json=dict(model="reliability-mock",messages=messages or [{"role":"user","content":"Help me complete this workflow."}],**options))
        self.assertEqual(r.status_code,200,r.text)
        return [json.loads(line) for line in r.text.splitlines()]

    async def test_duplicate_mutation_executed_once(self):
        c={"message":{"tool_calls":[tool("add_task",{"title":"One task"})]},"done":True}
        with patch.object(server,"run_tool",return_value={"added":{"id":"a"}}) as run:
            events=await self.invoke([stream(c),stream(c),stream({"message":{"content":"Task created."},"done":True})],auto_approve=True)
        run.assert_called_once_with("add_task",{"title":"One task"})
        self.assertEqual(sum(e["type"]=="tool_start" for e in events),1)
        self.assertIn("NOT executed again",json.dumps(self.payloads[-1]))
        self.assertEqual(events[-1]["type"],"done")

    async def test_incomplete_or_malformed_stream_runs_no_tools(self):
        c={"message":{"tool_calls":[tool("add_task",{"title":"One task"})]},"done":False}
        for resp in (stream(c),httpx.Response(200,text=json.dumps(c)+"\n{bad\n"),
                     stream({**c,"done":True,"done_reason":"length"}),
                     stream({"message":{"tool_calls":[tool("lock_computer","{")]},"done":True})):
            with patch.object(server,"run_tool") as run:
                events=await self.invoke([resp],auto_approve=True)
            run.assert_not_called()
            self.assertEqual(events[-1]["type"],"error")
            self.assertFalse(any(e["type"]=="done" for e in events))

    async def test_declined_action_never_reopens_approval(self):
        c={"message":{"tool_calls":[tool("add_task",{"title":"One task"})]},"done":True}
        with patch.object(server,"run_tool") as run,patch.object(server,"approval_summary",return_value="Approve task?") as ask,patch.object(server,"APPROVAL_TIMEOUT",0):
            events=await self.invoke([stream(c),stream(c),stream({"message":{"content":"Action declined."},"done":True})])
        run.assert_not_called()
        ask.assert_called_once()
        self.assertEqual(sum(e["type"]=="approval" for e in events),1)
        self.assertIn("declined",str(events).lower())

    async def test_repeated_actions_stop_instead_of_looping(self):
        c={"message":{"tool_calls":[tool("add_task",{"title":"One task"})]},"done":True}
        with patch.object(server,"run_tool",return_value={"added":{"id":"a"}}) as run:
            events=await self.invoke([stream(c),stream(c),stream(c)],auto_approve=True)
        run.assert_called_once()
        self.assertIn("kept requesting",events[-1]["message"])
        self.assertEqual(events[-1]["type"],"error")

    async def test_workspace_tools_never_bypass_disabled_settings(self):
        self.settings["files_enabled"]=False
        self.settings["code_enabled"]=False
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"main.py"
            p.write_text("safe")
            call={"message":{"tool_calls":[tool("write_code",{"path":"main.py","content":"changed"})]},"done":True}
            with patch("athena.workspace.run") as run:
                events=await self.invoke([stream(call),stream({"message":{"content":"No edit performed."},"done":True})],mode="code",workspace=folder,auto_approve=True)
            run.assert_not_called()
            self.assertEqual(p.read_text(),"safe")
            self.assertNotIn("write_code",[x["function"]["name"] for x in self.payloads[0].get("tools",[])])
            self.assertIn("Unresolved tool results",str(events))

    async def test_no_tool_request_cannot_execute_hallucinated_tools(self):
        call={"message":{"tool_calls":[tool("lock_computer",{})]},"done":True}
        with patch.object(server,"run_tool") as run:
            events=await self.invoke([stream(call),stream({"message":{"content":"No action."},"done":True})],no_tools=True)
        run.assert_not_called()
        self.assertIn("Unresolved tool results",str(events))

    async def test_long_everyday_chat_uses_one_model_call(self):
        messages=[{"role":"user","content":"I prefer the Athena shader in magenta."}]
        messages += [{"role":"user","content":"unrelated filler "*4000} for _ in range(15)]
        messages.append({"role":"user","content":"Can you tell me what color we chose for the Athena shader?"})
        with patch.object(server,"fit_history",new_callable=AsyncMock) as summary:
            # production prompt includes the compact context even with mocked build_system_prompt
            events=await self.invoke([stream({"message":{"content":"Magenta."},"done":True})],messages=messages,think_level="cognition")
        summary.assert_not_awaited()
        self.assertEqual(len(self.payloads),1)
        self.assertIn("magenta",self.payloads[0]["messages"][0]["content"])
        self.assertLess(len(json.dumps(self.payloads[0])),len(json.dumps(messages)))
        self.assertFalse(any(e["type"]=="summary" for e in events))

    async def test_research_incomplete_answer_not_cached(self):
        with patch.object(server,"make_room",new_callable=AsyncMock),patch("athena.library.from_research") as cache:
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:stream({"message":{"content":"Partial"},"done":False}))) as model:
                with patch.object(server,"client",model):
                    events=[json.loads(e) async for e in server._research_stream("mock","assistant",self.settings,[{"role":"user","content":"Test topic"}],"",False,quick=True)]
            cache.assert_not_called()
        self.assertEqual(events[-1]["type"],"error")


class ShimTests(unittest.IsolatedAsyncioTestCase):
    async def test_builtin_shim_completed_response_is_preserved(self):
        data='data: '+json.dumps({"choices":[{"delta":{"content":"Hello"},"finish_reason":"stop"}]})+'\n\ndata: [DONE]\n\n'
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,text=data))) as upstream:
            with patch("athena.engine.httpx.AsyncClient",return_value=upstream):
                app=engine.build_shim()
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://localhost") as api:
                with patch("athena.engine.ensure_running",return_value=True):
                    response=await api.post("/api/chat",json={"model":"mock","messages":[{"role":"user","content":"test"}]})
        events=[json.loads(l) for l in response.text.splitlines()]
        self.assertTrue(events[-1]["done"])
        self.assertEqual(events[0]["message"]["content"],"Hello")


    async def test_builtin_shim_never_invents_completion(self):
        data='data: '+json.dumps({"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"lock_computer","arguments":"{"}}]}}]})+'\n\n'
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,text=data))) as upstream:
            with patch("athena.engine.httpx.AsyncClient",return_value=upstream),patch("athena.engine.ensure_running",return_value=True):
                app=engine.build_shim()
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://localhost") as api:
                with patch("athena.engine.ensure_running",return_value=True):
                    response=await api.post("/api/chat",json={"model":"mock","messages":[{"role":"user","content":"test"}]})
        events=[json.loads(l) for l in response.text.splitlines()]
        self.assertIn("error",events[-1])
        self.assertFalse(any(e.get("done") for e in events))
