"""Hybrid Research regression tests. All network/model responses are simulated."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock

import httpx

from athena import knowledge, library, research, server, store, web


QUESTION = "Pokemon franchise origins"
URL = "https://example.org/pokemon"
NOTE = "Pokemon originated in Japan, and the first games were released in 1996. This is source-specific evidence."
PAGE = "<html><title>Pokemon history</title><article>" + NOTE * 5 + "</article></html>"
SEARCH = f'<div class="result"><a class="result__a" href="{URL}">Pokemon history</a><a class="result__snippet">Pokemon history</a></div>'


class HybridResearchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.settings = {**store.DEFAULT_SETTINGS, "research_mode": "online", "offline_mode": False,
                         "emotion_tracking": False, "memory_enabled": False, "auto_learn": False,
                         "knowledge_folders": [], "keep_alive": "0", "custom_v2_source_icons": False}
        for obj, name, value in (
            (library, "LIBRARY_FILE", self.root / "library.jsonl"),
            (library, "_cache", {"mtime": -1, "items": []}),
            (store, "get_settings", lambda: self.settings),
            (knowledge, "CHUNKS_FILE", self.root / "chunks.json"),
            (server, "OLLAMA", "http://127.0.0.1:11434"),
            (server, "build_system_prompt", lambda *args, **kwargs: "Local assistant."),
        ):
            p = patch.object(obj, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.requests = []
        self.fail_web = False
        self.empty_web = False

    def handler(self, request):
        self.requests.append(str(request.url))
        if request.url.host == "127.0.0.1":
            payload = json.loads(request.content)
            if payload["stream"]:
                self.report_prompt = payload["messages"][-1]["content"]
                return httpx.Response(200, text=json.dumps({"message": {"content": "Answer from the supplied evidence."},
                                                            "done": True}) + "\n")
            prompt = payload["messages"][-1]["content"]
            if "planning web research" in prompt:
                answer = '["Pokemon franchise origins", "Pokemon early history"]'
            elif "important part of the question" in prompt:
                answer = "[]"
            else:
                answer = NOTE
            return httpx.Response(200, json={"message": {"content": answer}})
        if self.fail_web:
            raise httpx.ConnectError("Network offline", request=request)
        if self.empty_web:
            return httpx.Response(200, text="<html>No search results</html>")
        if request.url.host.endswith("duckduckgo.com"):
            return httpx.Response(200, text=SEARCH)
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})

    async def stream(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(self.handler)) as client:
            with patch.object(server, "client", client):
                return [json.loads(x) async for x in server._research_stream(
                    "mock", "assistant", self.settings, [{"role": "user", "content": QUESTION}], "", None)]

    def check_answer(self, events, mode):
        self.assertFalse(any(e["type"] == "error" for e in events), events)
        self.assertEqual(events[-1]["type"], "done")
        received_mode = [e for e in events if e["type"] == "research" and e["step"] == "mode"][-1]["mode"]
        self.assertEqual(received_mode, mode)
        return next(e["sources"] for e in events if e["type"] == "research" and e["step"] == "sources")

    async def test_live_saves_source_notes_then_offline_reuses_them_and_online_refreshes(self):
        self.check_answer(await self.stream(), "online")
        self.assertTrue(any(x["kind"] == "research_source" and x["source"] == URL for x in library.search(QUESTION, min_score=0)))
        self.settings["research_mode"] = "offline"
        self.requests.clear()
        events = await self.stream()
        sources = self.check_answer(events, "offline")
        self.assertTrue(any(s.get("url") == URL and s["kind"] == "saved" and s["date"] for s in sources))
        self.assertIn("saved/indexed", self.report_prompt)
        self.assertTrue(all("127.0.0.1" in url for url in self.requests))
        self.settings["research_mode"] = "online"
        self.requests.clear()
        self.check_answer(await self.stream(), "online")
        self.assertTrue(any("duckduckgo.com" in url for url in self.requests))

    async def test_disconnected_search_auto_falls_back_without_repeated_timeouts(self):
        self.fail_web = True
        events = await self.stream()
        self.assertEqual(self.check_answer(events, "offline"), [])
        self.assertEqual(sum("duckduckgo.com" in url for url in self.requests), 1)
        self.assertIn("No matching saved sources", "".join(e.get("content", "") for e in events if e["type"] == "token"))
        self.assertIn("No matching local evidence", self.report_prompt)
        self.assertFalse(library.LIBRARY_FILE.exists())

    async def test_global_offline_and_disabled_web_override_online(self):
        for setting, value in (("offline_mode", True), ("web_enabled", False)):
            with self.subTest(setting=setting):
                old = self.settings[setting]
                self.settings[setting] = value
                self.requests.clear()
                self.check_answer(await self.stream(), "offline")
                self.assertEqual(len(self.requests), 1)
                self.assertTrue(all("127.0.0.1" in url for url in self.requests))
                self.settings[setting] = old

    async def test_empty_live_search_falls_back_to_saved(self):
        library.from_research_source(QUESTION, "Pokemon history", URL, NOTE)
        self.empty_web = True
        self.assertTrue(self.check_answer(await self.stream(), "offline"))

    async def test_local_index_and_settings_permissions(self):
        path = self.root / "Pokemon notes.txt"
        path.write_text(NOTE, encoding="utf-8")
        knowledge.CHUNKS_FILE.write_text(json.dumps([{"file": str(path), "text": NOTE, "mtime": path.stat().st_mtime}]), encoding="utf8")
        self.settings.update(research_mode="offline", knowledge_folders=[str(self.root)])
        sources = self.check_answer(await self.stream(), "offline")
        self.assertTrue(any(s["kind"] == "document" and s["title"] == path.name for s in sources))
        self.settings["docs_enabled"] = False
        self.assertEqual(self.check_answer(await self.stream(), "offline"), [])
        self.settings["docs_enabled"] = True
        self.settings["knowledge_folders"] = [str(self.root / "other")]
        self.assertEqual(self.check_answer(await self.stream(), "offline"), [])
        self.assertTrue(all("127.0.0.1" in url for url in self.requests))

    async def test_library_disabled_does_not_cache_or_recall(self):
        library.from_research_source(QUESTION, "Pokemon history", URL, NOTE)
        self.settings.update(library_enabled=False, research_mode="offline")
        self.assertEqual(self.check_answer(await self.stream(), "offline"), [])
        before = library.LIBRARY_FILE.read_bytes()
        self.settings["research_mode"] = "online"
        self.check_answer(await self.stream(), "online")
        self.assertEqual(library.LIBRARY_FILE.read_bytes(), before)

    async def test_http_error_page_is_not_evidence(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(
                lambda req: httpx.Response(503, text=PAGE, headers={"content-type": "text/html"}))) as client:
            self.assertIn("error", await web.read_page(client, URL))

    async def test_api_offline_research_is_a_successful_stream(self):
        self.settings["offline_mode"] = True
        request = {"model": "mock", "mode": "assistant", "research": True,
                   "messages": [{"role": "user", "content": QUESTION}]}
        async with httpx.AsyncClient(transport=httpx.MockTransport(self.handler)) as model_client:
            with patch.object(server, "client", model_client), patch("athena.reflect.touch"), patch.object(store, "get_project", return_value=None):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://localhost:8765") as api:
                    response = await api.post("/api/chat", json=request)
        self.assertEqual(response.status_code, 200, response.text)
        self.check_answer([json.loads(line) for line in response.text.splitlines()], "offline")


    async def test_quick_lookup_definition_route_and_fallback(self):
        for q in ("What is Pokémon?", "what is uno splash", "Who is Marie Curie?"):
            self.assertTrue(research.should_lookup(q), q)
        for q in ("hello", "What is my password?", "what is 2 + 2", "what is this?", "open Discord"):
            self.assertFalse(research.should_lookup(q), q)
        request = {"model": "mock", "mode": "assistant",
                   "messages": [{"role": "user", "content": "What is Pokémon?"}]}
        async with httpx.AsyncClient(transport=httpx.MockTransport(self.handler)) as model_client:
            with patch.object(server, "client", model_client), patch("athena.reflect.touch"), patch.object(store, "get_project", return_value=None):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://localhost:8765") as api:
                    response = await api.post("/api/chat", json=request)
                    self.assertEqual(response.status_code, 200)
                    events = [json.loads(x) for x in response.text.splitlines()]
                    self.assertTrue(self.check_answer(events, "online"))
                    self.assertTrue(any(e.get("quick") for e in events))
                    self.assertEqual(sum("duckduckgo.com" in url for url in self.requests), 1)
                    self.assertEqual(sum("127.0.0.1" in url for url in self.requests), 1)
                    self.fail_web = True
                    response = await api.post("/api/chat", json=request)
                    self.assertEqual(self.check_answer([json.loads(x) for x in response.text.splitlines()], "offline"), [])

    async def test_visible_research_browser_is_optional_and_gameguard_protected(self):
        async def run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(self.handler)) as client:
                with patch.object(server, "client", client):
                    return [json.loads(x) async for x in server._research_stream(
                        "mock", "assistant", self.settings, [{"role": "user", "content": QUESTION}], "", None, visible=True)]
        with patch("athena.research_view.ResearchView") as view, patch("athena.v2_service.protection", return_value=(False, False)):
            view.return_value.start = AsyncMock()
            view.return_value.search = AsyncMock(return_value=[])
            view.return_value.visit = AsyncMock(return_value={"url": URL, "title": "Pokemon", "content": NOTE * 5})
            view.return_value.close = AsyncMock()
            self.check_answer(await run(), "online")
            view.return_value.start.assert_awaited_once()
            view.return_value.search.assert_awaited()
            view.return_value.visit.assert_awaited_with(URL)
            view.return_value.close.assert_awaited_once()
        # Automatic GameGuard/Discord cannot suppress explicit foreground research.
        with patch("athena.research_view.ResearchView") as view, patch("athena.v2_service.protection", return_value=(True, True)):
            view.return_value.start = AsyncMock()
            view.return_value.search = AsyncMock(return_value=[])
            view.return_value.visit = AsyncMock(return_value={"url": URL, "title": "Pokemon", "content": NOTE * 5})
            view.return_value.close = AsyncMock()
            self.check_answer(await run(), "online")
            view.return_value.start.assert_awaited_once()
        self.settings["custom_v2_mode"] = "gaming"
        with patch("athena.research_view.ResearchView") as view:
            self.check_answer(await run(), "online")
            view.assert_not_called()
        self.settings["custom_v2_mode"] = "balanced"
        self.settings["offline_mode"] = True
        with patch("athena.research_view.ResearchView") as view:
            self.check_answer(await run(), "offline")
            view.assert_not_called()



    async def test_provider_failure_uses_independent_live_results(self):
        def handler(req):
            if "duckduckgo.com" in req.url.host:
                return httpx.Response(403)
            if req.url.host == "www.bing.com":
                return httpx.Response(200, text='<rss><channel><item><title>UNO Splash</title><link>https://example.com/uno</link><description>Water resistant card game</description></item></channel></rss>')
            if req.url.path == "/w/api.php":
                return httpx.Response(200, json={"query":{"search":[{"title":"Uno (card game)", "snippet":"A card game"}]}})
            return httpx.Response(200, text=PAGE, headers={"content-type":"text/html"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await web.search(client, "What is UNO Splash?")
            self.assertEqual(result["provider"], "Bing + Wikipedia")
            self.assertEqual(len(result["results"]), 2)
            self.assertIn("DuckDuckGo: HTTP 403", result["attempts"])
            events = [ev async for ev in research.quick_lookup(client, "What is UNO Splash?", self.settings)]
            self.assertEqual(events[-1]["mode"], "online")
            self.assertEqual(len(events[-1]["sources"]), 2)
            self.assertTrue(any(e["step"]=="read" for e in events))

    async def test_visible_browser_is_search_fallback_when_all_http_providers_fail(self):
        self.fail_web = True
        with patch("athena.research_view.ResearchView") as view, patch("athena.v2_service.protection", return_value=(False, False)):
            view.return_value.start = AsyncMock()
            view.return_value.search = AsyncMock(return_value=[{"url":URL,"title":"Pokemon","snippet":NOTE}])
            view.return_value.visit = AsyncMock(return_value={"url":URL,"title":"Pokemon","content":NOTE*5})
            view.return_value.close = AsyncMock()
            async with httpx.AsyncClient(transport=httpx.MockTransport(self.handler)) as client:
                with patch.object(server, "client", client):
                    events = [json.loads(x) async for x in server._research_stream(
                        "mock","assistant",self.settings,[{"role":"user","content":QUESTION}],"",None,visible=True)]
            self.assertTrue(self.check_answer(events,"online"))
            self.assertTrue(any(e.get("provider")=="Visible browser (Google)" for e in events))


if __name__ == "__main__":
    unittest.main()
