"""Browser interaction tests: unit tests plus a real Chromium fixture (no external traffic)."""
import asyncio
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from athena.research_view import ResearchView, result_url, browser_executable


class InteractionTests(unittest.TestCase):
    def test_wheel_scroll_is_real_browser_input(self):
        view=ResearchView()
        page=MagicMock()
        page.url="https://example.com/"
        page.evaluate.return_value={"w":1200,"h":800}
        view._scroll(page,3)
        self.assertEqual(page.mouse.wheel.call_count,3)
        page.mouse.wheel.assert_called_with(0,520)
        self.assertEqual([a["action"] for a in view.actions],["scroll"]*3)
        view.executor.shutdown()

    def test_matching_search_result_gets_clicked_in_separate_tab(self):
        view=ResearchView()
        target="https://example.com/article"
        results=MagicMock()
        results.is_closed.return_value=False
        anchor=MagicMock()
        anchor.get_attribute.return_value=target
        results.evaluate.return_value=target
        results.locator.return_value.all.return_value=[anchor]
        view.links[target]=(results,target)
        view.context=MagicMock()
        popup=MagicMock()
        tab=MagicMock()
        view.context.expect_page.return_value.__enter__.return_value=popup
        popup.value=tab
        self.assertEqual(view._open_result(target),tab)
        anchor.click.assert_called_once_with(modifiers=["ControlOrMeta"],timeout=3500)
        tab.bring_to_front.assert_called_once()
        view.context.new_page.assert_not_called()
        self.assertEqual(view.actions[-1]["action"],"click_link")
        view.executor.shutdown()

    def test_google_redirect_is_resolved(self):
        self.assertEqual(result_url("https://www.google.com/url?q=https%3A%2F%2Fexample.com%2Farticle"),
                         "https://example.com/article")


class RealChromiumFixture(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(os.name=="nt","Visible Microsoft Edge check runs on Windows")
    async def test_visible_edge_search_click_and_scroll(self):
        await self.exercise_browser(ResearchView(edge=True))

    async def test_search_click_new_tab_scroll_and_read_actual_browser(self):
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            binary=browser_executable(p)
        if not binary or not Path(binary).is_file():
            if os.environ.get("ATHENA_REQUIRE_BROWSER_TEST")=="1":
                self.fail("No Chromium-based browser was installed")
            self.skipTest("No real Chromium binary in this environment")
        await self.exercise_browser(ResearchView(headless=True,executable=binary))

    async def exercise_browser(self, view):
        target="https://example.com/article"
        def fixture_route(_, route):
            if route.request.url.startswith("https://www.google.com/search?"):
                page='<html><title>Search fixture</title><div id="search"><div class="MjjYud"><a href="'+target+'"><h3>Sample article</h3></a><p>Sample result</p></div></div>'+'<p>Google result list</p>'*100+'</html>'
            elif route.request.url==target:
                page='<html><title>Article fixture</title><main><h1>Visible evidence</h1>'+'<p>Source content for browser testing.</p>'*160+'</main></html>'
            else:
                route.abort()
                return
            route.fulfill(status=200,content_type="text/html",body=page)
        with patch.object(ResearchView,"_route",fixture_route),patch("athena.research_view._public_url",return_value=True):
            try:
                await view.start()
                rows=await view.search("Sample article")
                self.assertEqual(rows[0]["url"],target)
                page=await view.visit(target)
                self.assertEqual(page["title"],"Article fixture")
                self.assertIn("Visible evidence",page["content"])
                count,y=await view._call(lambda:(len(view.context.pages),view.source_tabs[-1].evaluate("window.scrollY")))
                self.assertGreaterEqual(count,2)
                self.assertGreater(y,0)
                self.assertIn("click_link",[a["action"] for a in view.actions])
            finally:
                await view.close()


if __name__=="__main__":
    unittest.main()
