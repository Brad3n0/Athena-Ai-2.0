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
        self.assertEqual(page.mouse.wheel.call_count,9)
        self.assertEqual(sum(call.args[1] for call in page.mouse.wheel.call_args_list),1560)
        self.assertGreater(page.mouse.move.call_args.kwargs["steps"],1)
        self.assertEqual([a["action"] for a in view.actions],["scroll"]*3)
        view.executor.shutdown()

    def test_matching_search_result_gets_clicked_in_separate_tab(self):
        view=ResearchView()
        target="https://example.com/article"
        results=MagicMock()
        results.is_closed.return_value=False
        anchor=MagicMock()
        anchor.get_attribute.return_value=target
        anchor.bounding_box.return_value={"x":50,"y":100,"width":200,"height":40}
        results.evaluate.return_value=target
        results.locator.return_value.all.return_value=[anchor]
        view.links[target]=(results,target)
        view.context=MagicMock()
        popup=MagicMock()
        tab=MagicMock()
        view.context.expect_page.return_value.__enter__.return_value=popup
        popup.value=tab
        self.assertEqual(view._open_result(target),tab)
        results.mouse.move.assert_called_once_with(150,120,steps=20)
        anchor.click.assert_called_once_with(modifiers=["ControlOrMeta"],timeout=3500)
        tab.bring_to_front.assert_called_once()
        view.context.new_page.assert_not_called()
        self.assertEqual(view.actions[-1]["action"],"click_link")
        view.executor.shutdown()

    def test_steam_store_reads_only_actual_game_links(self):
        view=ResearchView(headless=True)
        page=MagicMock()
        target="https://store.steampowered.com/app/12345/Example_Game/"
        valid=MagicMock()
        valid.get_attribute.return_value=target
        valid.locator.return_value.inner_text.return_value="Example Game"
        valid.inner_text.return_value="Example Game · positive reviews"
        bad=MagicMock()
        bad.get_attribute.return_value="https://example.com/app/99"
        page.locator.return_value.all.return_value=[bad,valid]
        page.evaluate.return_value={"w":1200,"h":800}
        try:
            with patch.object(view,"_start"),patch.object(view,"_new_search_tab",return_value=page),patch("athena.research_view._public_url",return_value=True):
                rows=view._search("scroll through Steam and find a good game to check out")
                self.assertEqual(rows,[{"url":target,"title":"Example Game","snippet":"Example Game · positive reviews","provider":"Steam"}])
                page.goto.assert_called_once_with("https://store.steampowered.com/search/?filter=topsellers",wait_until="domcontentloaded")
                self.assertIn(target,view.links)
        finally:
            view.executor.shutdown()

    def test_preview_uses_real_viewport_and_is_throttled(self):
        view=ResearchView(headless=True)
        page=MagicMock()
        page.url="https://example.com/"
        page.screenshot.return_value=b"\xff\xd8\xfffixture"
        frames=[]
        view.on_frame=frames.append
        try:
            view._preview(page)
            view._preview(page)
            page.screenshot.assert_called_once_with(type="jpeg", quality=35, scale="css", timeout=2500)
            self.assertEqual(len(frames),1)
            self.assertEqual(frames[0]["url"],page.url)
            self.assertTrue(frames[0]["image"].startswith("/9j/"))
            self.assertEqual(view.actions,[])
            view.last_frame=0
            page.screenshot.return_value=b"x"*150001
            view._preview(page)
            self.assertEqual(len(frames),1)
            view.last_frame=0
            page.screenshot.side_effect=RuntimeError("capture unavailable")
            view._preview(page)
            self.assertEqual(len(frames),1)
        finally:
            view.executor.shutdown()

    def test_screencast_streams_real_frames_without_blocking_screenshots(self):
        view=ResearchView()
        frames=[]
        view.on_frame=frames.append
        page=MagicMock()
        page.url="https://example.com/"
        session=page.context.new_cdp_session.return_value
        try:
            view.agent_id="1"
            view._preview(page)
            session.send.assert_called_once_with("Page.startScreencast",{"format":"jpeg","quality":42,
                "maxWidth":1100,"maxHeight":720,"everyNthFrame":2})
            callback=session.on.call_args.args[1]
            callback({"sessionId":1,"data":"/9j/AA=="})
            callback({"sessionId":2,"data":"/9j/AA=="})
            self.assertEqual(len(frames),1)
            self.assertEqual(frames[0]["agent_id"],"1")
            page.screenshot.assert_not_called()
            self.assertEqual(sum(c.args[0]=="Page.screencastFrameAck" for c in session.send.call_args_list),2)
            view._stop_screencast()
            view.last_frame=0
            callback({"sessionId":3,"data":"/9j/AA=="})
            self.assertEqual(len(frames),1) # detached tab cannot republish a stale frame
            session.detach.assert_called_once()
        finally:
            view._stop_screencast()
            view.executor.shutdown()

    def test_screencast_failing_uses_bounded_screenshot(self):
        view=ResearchView()
        frames=[]
        view.on_frame=frames.append
        page=MagicMock(url="https://example.com/")
        page.context.new_cdp_session.side_effect=RuntimeError("not supported")
        page.screenshot.return_value=b"\xff\xd8\xfffixture"
        try:
            view._preview(page)
            page.screenshot.assert_called_once()
            self.assertEqual(len(frames),1)
        finally:
            view.executor.shutdown()

    def test_pointer_eases_from_last_position_across_tabs(self):
        view=ResearchView()
        view.on_frame=lambda frame:None
        page=MagicMock()
        view.last_pointer=(100,140)
        try:
            with patch.object(view,"_preview"):
                view._move_pointer(page,700,140)
            points=[c.args for c in page.mouse.move.call_args_list]
            self.assertGreater(len(points),15)
            self.assertGreater(points[0][0],100)
            self.assertLess(points[0][0],125)
            self.assertEqual(points[-1],(700,140))
            self.assertEqual(view.last_pointer,(700,140))
            self.assertTrue(all(a[0]<b[0] for a,b in zip(points,points[1:])))
        finally:
            view.executor.shutdown()

    def test_watched_lane_is_real_fast_colored_pointer(self):
        view=ResearchView(headless=True,watched=True,lane=2)
        view.on_frame=lambda frame:None
        view.last_pointer=(100,140)
        page=MagicMock(url="https://example.com/")
        positions=[]
        view.on_pointer=positions.append
        view.agent_id="3"
        try:
            with patch.object(view,"_preview"):
                view._move_pointer(page,700,140)
            self.assertTrue(view.motion_visible)
            self.assertEqual(view.pointer_color,"#ad91ff")
            self.assertTrue(positions)
            self.assertEqual(positions[-1]["agent_id"],"3")
            self.assertAlmostEqual(positions[-1]["x"],700/960)
            self.assertAlmostEqual(positions[-1]["y"],140/640)
            self.assertTrue(positions[-1]["priority"])
            self.assertEqual(page.mouse.move.call_args.args,(700,140))
            self.assertLessEqual(page.mouse.move.call_count,22)
            self.assertTrue(all(c.args[0]==9 for c in page.wait_for_timeout.call_args_list))
        finally:
            view.executor.shutdown()

    def test_watched_lane_publishes_initial_view_even_before_results(self):
        view=ResearchView(headless=True,watched=True)
        view.on_frame=lambda frame:None
        view.on_pointer=MagicMock()
        page=MagicMock(url="https://example.com/")
        try:
            with patch.object(view,"_preview") as preview:
                view._watch_page(page,lambda:None)
            preview.assert_called_with(page,force=True)
            self.assertEqual(page.mouse.move.call_args.args,(30,90))
            self.assertTrue(view.on_pointer.called)
        finally:
            view.executor.shutdown()

    def test_failed_physical_mouse_move_does_not_invent_cursor_position(self):
        view=ResearchView(headless=True,watched=True)
        view.on_frame=lambda frame:None
        view.on_pointer=MagicMock()
        page=MagicMock(url="https://example.com/")
        page.mouse.move.side_effect=RuntimeError("Browser closed")
        try:
            with patch.object(view,"_preview"),self.assertRaises(RuntimeError):
                view._move_pointer(page,75,90)
            view.on_pointer.assert_not_called()
        finally:
            view.executor.shutdown()

    def test_youtube_demo_uses_real_pointer_and_wheel_and_checks_scroll(self):
        view=ResearchView()
        page=MagicMock()
        page.url=view.YOUTUBE_DEMO_URL
        page.evaluate.side_effect=[0, {"w":1200,"h":800}, 2080]
        try:
            with patch.object(view,"_start"),patch.object(view,"_new_search_tab",return_value=page):
                view._browse_demo("youtube",lambda:None)
            page.goto.assert_called_once_with(view.YOUTUBE_DEMO_URL,wait_until="domcontentloaded")
            self.assertEqual(page.mouse.wheel.call_count,12)
            self.assertIn("verified visible scroll",view.actions[-1]["detail"])
        finally:
            view.executor.shutdown()

    def test_youtube_demo_rejects_non_scrolling_page(self):
        view=ResearchView(headless=True)
        page=MagicMock()
        page.url=view.YOUTUBE_DEMO_URL
        page.evaluate.side_effect=[0, {"w":1200,"h":800}, 0]
        try:
            with patch.object(view,"_start"),patch.object(view,"_new_search_tab",return_value=page):
                with self.assertRaisesRegex(RuntimeError,"did not scroll"):
                    view._browse_demo("youtube",lambda:None)
        finally:
            view.executor.shutdown()

    def test_browser_exploration_allowed_targets(self):
        for site,url in (
            ("youtube","https://www.youtube.com/watch?v=abcdefghijk"),
            ("roblox","https://www.roblox.com/games/12345/Example"),
            ("steam","https://store.steampowered.com/app/12345/Example"),
            ("web","https://en.wikipedia.org/wiki/Space_exploration")):
            self.assertTrue(ResearchView._explore_target(site,url))
            self.assertFalse(ResearchView._explore_target(site,"https://example.org/"))
            self.assertFalse(ResearchView._explore_target(site,"http://localhost/"))
        self.assertFalse(ResearchView._explore_target("youtube","https://www.youtube.com/signin"))
        self.assertFalse(ResearchView._explore_target("roblox","https://www.roblox.com/login"))

    def test_roblox_navigation_uses_real_browser_operations(self):
        view=ResearchView(headless=True)
        target="https://www.roblox.com/games/12345/Example"
        page=MagicMock()
        page.url="https://www.roblox.com/discover/"
        detail=MagicMock()
        detail.url=target
        detail.evaluate.return_value="Observed game details"
        anchor=MagicMock()
        anchor.get_attribute.side_effect=lambda key: target if key=="href" else "Example" if key=="title" else None
        anchor.bounding_box.return_value={"x":10,"y":10,"width":200,"height":50}
        page.locator.return_value.all.return_value=[anchor]
        scroll_positions=iter((0,900))
        page.evaluate.side_effect=lambda script,*args: next(scroll_positions) if script=="window.scrollY" else target
        view.context=MagicMock()
        view.context.expect_page.return_value.__enter__.return_value.value=detail
        try:
            with patch.object(view,"_start"),patch.object(view,"_new_search_tab",return_value=page),patch.object(view,"_scroll") as scroll:
                found=view._explore_step("roblox","Roblox popular games","1",lambda:None)
            page.goto.assert_called_once()
            self.assertIn("roblox.com/discover/",page.goto.call_args.args[0])
            anchor.click.assert_called_once_with(modifiers=["ControlOrMeta"],delay=65,timeout=3500)
            self.assertEqual(scroll.call_count,2)
            self.assertEqual(found["url"],target)
            self.assertTrue(found["clicked"])
            self.assertTrue(found["scrolled"])
            self.assertEqual(found["description"],"Observed game details")
            self.assertTrue(any(a["action"]=="click_link" and a["agent_id"]=="1" for a in view.actions))
        finally:
            view.executor.shutdown()

    def test_comparison_inspects_alternate_and_opens_new_result(self):
        from athena import v2_agent_browser as b
        view=ResearchView(headless=True)
        view.exploration_assignment=b.BrowserAssignment("roblox","Roblox games",b.STRATEGIES[2],0,1)
        view.recently_explored={"roblox:12345"}
        page=MagicMock(url="https://www.roblox.com/discover/")
        detail=MagicMock(url="https://www.roblox.com/games/54321/New")
        detail.evaluate.return_value="Observed game details"
        old=MagicMock()
        new=MagicMock()
        old.get_attribute.side_effect=lambda key: "https://www.roblox.com/games/12345/Old" if key=="href" else "Old game" if key=="title" else None
        new.get_attribute.side_effect=lambda key: detail.url if key=="href" else "New game" if key=="title" else None
        old.bounding_box.return_value={"x":10,"y":40,"width":150,"height":40}
        new.bounding_box.return_value={"x":10,"y":120,"width":150,"height":40}
        page.locator.return_value.all.return_value=[old,new,new]
        positions=iter((0,900))
        page.evaluate.side_effect=lambda script,*args: next(positions) if script=="window.scrollY" else args[0]
        view.context=MagicMock()
        view.context.expect_page.return_value.__enter__.return_value.value=detail
        try:
            with patch.object(view,"_start"),patch.object(view,"_new_search_tab",return_value=page),patch.object(view,"_scroll") as scroll,patch.object(b.EXPLORATION_MEMORY,"remember") as remember:
                found=view._explore_step("roblox","Roblox games","3",lambda:None)
            self.assertTrue(found["clicked"])
            self.assertEqual(found["url"],detail.url)
            old.click.assert_not_called()
            new.click.assert_called_once()
            self.assertEqual(scroll.call_args_list[0].args[1],1)
            self.assertTrue(any(a["action"]=="consider_result" and a["detail"]=="Old game" for a in view.actions))
            self.assertTrue(any(a["action"]=="scan_results" and "2 distinct" in a["detail"] for a in view.actions))
            remember.assert_called_once_with("roblox","roblox:54321")
        finally:
            view.executor.shutdown()

    def test_agent_switches_away_from_refused_search_and_pauses_provider(self):
        view = ResearchView(headless=True)
        other = ResearchView(headless=True)
        page = MagicMock(url="https://www.google.com/search")
        page.title.return_value = "Search results"
        page.locator.return_value.all.return_value = []
        page.evaluate.return_value = 0
        def navigate(page, url, **kwargs):
            page.url = url
            return MagicMock(status=429 if "google.com" in url else 200)
        try:
            with patch.object(ResearchView, "_search_cooldowns", {}), patch.object(view, "_start"), \
                    patch.object(view, "_new_search_tab", return_value=page), \
                    patch.object(view, "_navigate", side_effect=navigate) as nav, \
                    patch.object(view, "_scroll") as scroll, patch.object(view, "_preview"):
                with self.assertRaisesRegex(RuntimeError, "No usable public results"):
                    view._explore_step("public", "Florida history", "1", lambda: None)
                destinations = [call.args[1] for call in nav.call_args_list]
                self.assertEqual(len(destinations), 2)
                self.assertIn("google.com/search", destinations[0])
                self.assertIn("bing.com/search", destinations[1])
                self.assertNotIn("duckduckgo", " ".join(destinations))
                scroll.assert_called_once()  # Only the normal Bing page is scrolled.
                self.assertFalse(other._search_available(destinations[0]))
                self.assertTrue(other._search_available(destinations[1]))
                self.assertTrue(any("pausing that provider" in a["detail"] for a in view.actions))
        finally:
            view.executor.shutdown()
            other.executor.shutdown()

    def test_single_search_leaves_verification_page_without_interaction(self):
        view = ResearchView(headless=True)
        blocked = MagicMock(url="https://www.google.com/sorry/index")
        blocked.title.return_value = "Unusual traffic"
        normal = MagicMock(url="https://www.bing.com/search")
        normal.title.return_value = "Search results"
        normal.locator.return_value.all.return_value = []
        try:
            with patch.object(ResearchView, "_search_cooldowns", {}), patch.object(view, "_start"), \
                    patch.object(view, "_new_search_tab", side_effect=[blocked, normal]), \
                    patch.object(view, "_navigate", return_value=None) as nav, \
                    patch.object(view, "_scroll") as scroll, patch.object(view, "_preview"):
                self.assertEqual(view._search("Florida history"), [])
                scroll.assert_called_once_with(normal, 2)
                self.assertEqual(len(nav.call_args_list), 2)
                self.assertFalse(view._search_available("https://www.google.com/search"))
                self.assertTrue(view._search_available("https://www.bing.com/search"))
                blocked.mouse.click.assert_not_called()
        finally:
            view.executor.shutdown()

    def test_discovered_source_opens_actual_page_without_claiming_click(self):
        view=ResearchView(headless=True,watched=True)
        url="https://example.org/history"
        page=MagicMock(url=url)
        page.title.return_value="History record"
        page.evaluate.side_effect=["Actual public historical page content, enough to read and verify.",0,720]
        try:
            with patch("athena.research_view._public_url",return_value=True), \
                    patch.object(view,"_start"),patch.object(view,"_new_search_tab",return_value=page), \
                    patch.object(view,"_navigate",return_value=MagicMock(status=200)) as nav, \
                    patch.object(view,"_scroll"),patch.object(view,"_watch_page"),patch.object(view,"_preview"):
                row=view._open_discovered_source([{"url":url,"provider":"Wikipedia API"}],"history","1",lambda:None)
            nav.assert_called_once()
            self.assertEqual(nav.call_args.args[1],url)
            self.assertTrue(row["opened"])
            self.assertTrue(row["scrolled"])
            self.assertFalse(row["clicked"])
            self.assertIn("Actual public historical",row["description"])
            self.assertTrue(any(a["action"]=="read_page" for a in view.actions))
            self.assertFalse(any(a["action"]=="click_link" for a in view.actions))
        finally:
            view.executor.shutdown()

    def test_public_location_search_rejects_ghost_band_and_supplements_before_click(self):
        view=ResearchView(headless=True)
        query="where the ghost town of croom is in florida"
        page=MagicMock(url="https://www.google.com/search")
        detail=MagicMock(url="https://example.org/croom")
        detail.title.return_value="Croom, Florida"
        detail.evaluate.return_value="Croom was a historic settlement in Florida. This is observed source text."
        def anchor(title,url):
            a=MagicMock()
            a.get_attribute.side_effect=lambda key:url if key=="href" else title if key=="title" else None
            a.evaluate.return_value=title
            a.bounding_box.return_value={"x":10,"y":40,"width":150,"height":30}
            return a
        band=anchor("Ghost Official Site","https://ghost-official.com/")
        supplements=anchor("Ghost Lifestyle","https://ghostlifestyle.com/")
        croom=anchor("Croom, Florida","https://example.org/croom")
        page.locator.return_value.all.return_value=[band,supplements,croom]
        positions=iter((0,500))
        page.evaluate.side_effect=lambda script,*args:next(positions) if script=="window.scrollY" else args[0]
        view.context=MagicMock()
        view.context.expect_page.return_value.__enter__.return_value.value=detail
        try:
            with patch("athena.research_view._public_url",return_value=True),patch.object(view,"_start"), \
                    patch.object(view,"_new_search_tab",return_value=page),patch.object(view,"_scroll"), \
                    patch.object(view,"_search_refused",return_value=False):
                row=view._explore_step("public",query,"1",lambda:None)
            self.assertEqual(row["url"],detail.url)
            self.assertIn("Croom",row["description"])
            self.assertIn("Florida",row["description"])
            band.click.assert_not_called()
            supplements.click.assert_not_called()
            croom.click.assert_called_once()
            self.assertIn("q=croom+florida",page.goto.call_args.args[0])
        finally:
            view.executor.shutdown()

    def test_public_source_rejects_unrelated_results_and_security_interstitial(self):
        from athena.research_view import NoUsableResults
        view=ResearchView(headless=True)
        query="where the lost ghost town of croom is in florida"
        blocked=MagicMock(url="https://example.org/croom")
        blocked.title.return_value="Croom Florida"
        blocked.evaluate.return_value="Performing security verification. This website uses a security service to protect against bots."
        rows=[{"title":"Ghost band","url":"https://ghost-official.com/"},
              {"title":"Lost TV show","url":"https://example.org/lost"},
              {"title":"Croom Florida","url":blocked.url}]
        try:
            with patch("athena.research_view._public_url",return_value=True),patch.object(view,"_start"), \
                    patch.object(view,"_new_search_tab",return_value=blocked),patch.object(view,"_preview"), \
                    patch.object(view,"_navigate",return_value=MagicMock(status=200)) as nav:
                with self.assertRaises(NoUsableResults):
                    view._open_discovered_source(rows,query,"1",lambda:None)
            nav.assert_called_once()
            self.assertEqual(nav.call_args.args[1],blocked.url)
            self.assertFalse(any(a["action"]=="read_page" for a in view.actions))
        finally:
            view.executor.shutdown()

    def test_google_redirect_is_resolved(self):
        self.assertEqual(result_url("https://www.google.com/url?q=https%3A%2F%2Fexample.com%2Farticle"),
                         "https://example.com/article")
        self.assertEqual(result_url("https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Farticle"),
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

    async def test_independent_watched_lanes_use_separate_real_viewports(self):
        from playwright.async_api import async_playwright
        import threading
        async with async_playwright() as p:
            binary=browser_executable(p)
        if not binary or not Path(binary).is_file():
            if os.environ.get("ATHENA_REQUIRE_BROWSER_TEST")=="1":
                self.fail("No Chromium-based browser was installed")
            self.skipTest("No real Chromium binary in this environment")
        views=[ResearchView(headless=True,watched=True,lane=i,executable=binary) for i in range(2)]
        frames=[[],[]]
        pointers=[[],[]]
        shared=set()
        lock=threading.Lock()
        for view,own_frames,own_pointers in zip(views,frames,pointers):
            view.on_frame=own_frames.append
            view.on_pointer=own_pointers.append
            view.explored,view.explored_lock=shared,lock
        def fixture_route(_,route):
            if route.request.url.startswith("https://www.youtube.com/results?"):
                page='<html><title>Public video results</title><a id="video-title" href="https://www.youtube.com/watch?v=abcdefghijk">Sample video one</a><p>Listing</p><a id="video-title-link" href="https://www.youtube.com/watch?v=12345678901">Sample video two</a>'+'<p>Public listing</p>'*180+'</html>'
            elif route.request.url.startswith("https://www.youtube.com/watch?v="):
                page='<html><title>Public video details</title>'+'<p>Observed detail page</p>'*180+'</html>'
            else:
                route.abort();return
            route.fulfill(status=200,content_type="text/html",body=page)
        with patch.object(ResearchView,"_route",fixture_route),patch("athena.research_view._public_url",return_value=True):
            try:
                rows=await asyncio.gather(*(v.explore_step("youtube","Sample videos",str(i+1),lambda:None) for i,v in enumerate(views)))
                self.assertTrue(all(row["clicked"] for row in rows))
                self.assertNotEqual(rows[0]["url"],rows[1]["url"])
                self.assertNotEqual(views[0].profile.name,views[1].profile.name)
                for i,view in enumerate(views):
                    self.assertTrue(frames[i],"No real viewport frames observed")
                    self.assertTrue(pointers[i],"No genuine pointer movements observed")
                    self.assertTrue(all(row["agent_id"]==str(i+1) for row in pointers[i]))
                    self.assertTrue(all(row["agent_id"]==str(i+1) for row in frames[i]))
                    self.assertTrue(any(a["action"]=="move_pointer" for a in view.actions))
            finally:
                await asyncio.gather(*(v.close() for v in views))

    async def exercise_browser(self, view):
        target="https://example.com/article"
        def fixture_route(_, route):
            if route.request.url.startswith("https://www.google.com/search?"):
                page='<html><title>Search fixture</title><div id="search"><div class="MjjYud"><a href="'+target+'"><h3>Sample article</h3></a><p>Sample result</p></div></div>'+'<p>Google result list</p>'*100+'</html>'
            elif route.request.url.startswith("https://www.roblox.com/discover/"):
                page='<html><title>Roblox discovery fixture</title><a href="https://www.roblox.com/games/12345/Fixture">Example game</a>'+'<p>Game listing</p>'*180+'</html>'
            elif route.request.url.startswith("https://www.roblox.com/games/12345/"):
                page='<html><title>Example game</title><meta name="description" content="A public game description"><main>'+'<p>Game details</p>'*180+'</main></html>'
            elif route.request.url.startswith("https://www.youtube.com/results?") and route.request.url!=ResearchView.YOUTUBE_DEMO_URL:
                page='<html><title>Public video results</title><a id="video-title" href="https://www.youtube.com/watch?v=abcdefghijk">Sample video one</a><p>Listing</p>'*1+'<a id="video-title-link" href="https://www.youtube.com/watch?v=12345678901">Sample video two</a>'+'<p>Public listing</p>'*180+'</html>'
            elif route.request.url.startswith("https://www.youtube.com/watch?v="):
                page='<html><title>Public video details</title>'+'<p>Observed detail page</p>'*180+'</html>'
            elif route.request.url==ResearchView.YOUTUBE_DEMO_URL:
                page='<html><title>YouTube fixture</title><ytd-video-renderer style="display:block;height:180px">Video result</ytd-video-renderer>'+'<p>Public listing fixture</p>'*160+'</html>'
            elif route.request.url==target:
                page='<html><title>Article fixture</title><main><h1>Visible evidence</h1>'+'<p>Source content for browser testing.</p>'*160+'</main></html>'
            else:
                route.abort()
                return
            route.fulfill(status=200,content_type="text/html",body=page)
        with patch.object(ResearchView,"_route",fixture_route),patch("athena.research_view._public_url",return_value=True):
            try:
                await view.start()
                if not view.headless:
                    frames=[]
                    view.on_frame=frames.append
                    # Drive an actual visible Chromium document and verify the
                    # compositor stream, not just the screenshot fallback.
                    def exercise_screencast():
                        page=view.search_tabs[0]
                        page.goto(target,wait_until="domcontentloaded")
                        view._preview(page)
                        page.mouse.move(200,100,steps=10)
                        view._settle(page,900)
                        self.assertGreater(view.preview_last_seen,0,"No real Chromium screencast frames received")
                        self.assertTrue(frames,"No viewport frame delivered")
                    await view._call(exercise_screencast)
                    view.on_frame=None
                    await view._call(view._stop_screencast)
                rows=await view.search("Sample article")
                self.assertEqual(rows[0]["url"],target)
                page=await view.visit(target)
                self.assertEqual(page["title"],"Article fixture")
                self.assertIn("Visible evidence",page["content"])
                count,y=await view._call(lambda:(len(view.context.pages),view.source_tabs[-1].evaluate("window.scrollY")))
                self.assertGreaterEqual(count,2)
                self.assertGreater(y,0)
                self.assertIn("click_link",[a["action"] for a in view.actions])
                await view.browse_demo("youtube",lambda:None)
                y=await view._call(lambda:view.search_tabs[-1].evaluate("window.scrollY"))
                self.assertGreater(y,0)
                self.assertIn("verified visible scroll",view.actions[-1]["detail"])
                one=await view.explore_step("youtube","PC gaming tips","1",lambda:None)
                two=await view.explore_step("youtube","technology explained","2",lambda:None)
                self.assertTrue(one["clicked"])
                self.assertTrue(two["clicked"])
                self.assertNotEqual(one["url"],two["url"])
                self.assertTrue(any(a.get("agent_id")=="1" and a["action"]=="click_link" for a in view.actions))
                self.assertTrue(any(a.get("agent_id")=="2" and a["action"]=="click_link" for a in view.actions))
                game=await view.explore_step("roblox","Roblox popular games","3",lambda:None)
                self.assertTrue(game["clicked"])
                self.assertTrue(game["scrolled"])
                self.assertEqual(game["title"],"Example game")
                self.assertIn("A public game description",game["description"])
                self.assertTrue(any(a.get("agent_id")=="3" and a["action"]=="click_link" for a in view.actions))
                article=await view.explore_step("public","Sample article","4",lambda:None)
                self.assertTrue(article["clicked"])
                self.assertEqual(article["url"],target)
                self.assertIn("Visible evidence",article["description"])

            finally:
                await view.close()


if __name__=="__main__":
    unittest.main()
