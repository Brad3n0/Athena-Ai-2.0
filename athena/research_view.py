"""Visible, isolated, user-initiated Chromium research. No global desktop mouse control."""
from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import ipaddress
import math
import re
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
import time
from urllib.parse import parse_qs, urlencode, urlparse

def _public_host(host: str) -> bool:
    if not host or host.lower() == "localhost" or host.lower().endswith((".local", ".internal", ".localhost")):
        return False
    try:
        addresses = socket.getaddrinfo(host, None)
        return bool(addresses) and all(ipaddress.ip_address(a[4][0]).is_global for a in addresses)
    except (ValueError, OSError):
        return False


def _public_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return (parsed.scheme in ("http", "https") and not parsed.username and not parsed.password
                and parsed.port in (None, 80, 443) and _public_host(parsed.hostname or ""))
    except ValueError:
        return False


async def public_url(url: str) -> bool:
    try:
        return await asyncio.wait_for(asyncio.to_thread(_public_url, url), 3)
    except asyncio.TimeoutError:
        return False


def result_url(url: str) -> str:
    """Resolve a Google result redirect without clicking an arbitrary action."""
    parsed = urlparse(url)
    if parsed.hostname in ("www.google.com", "google.com") and parsed.path == "/url":
        query = parse_qs(parsed.query)
        return (query.get("q") or query.get("url") or [url])[0]
    if parsed.hostname in ("duckduckgo.com", "www.duckduckgo.com") and parsed.path.rstrip("/") == "/l":
        return (parse_qs(parsed.query).get("uddg") or [url])[0]
    if parsed.hostname in ("www.bing.com", "bing.com") and parsed.path.startswith("/ck/a"):
        value = (parse_qs(parsed.query).get("u") or [""])[0]
        if value.startswith("a1"):
            try:
                encoded = value[2:]
                return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8")
            except (ValueError, UnicodeError):
                pass
    return parsed._replace(fragment="").geturl()


def browser_executable(driver):
    """Use the same browser discovery for diagnostics, tests and real research."""
    from .desktop import find_browser
    system = find_browser()
    if system and sys.platform.startswith("linux"):
        # Some distributions leave a launcher script when its browser package is absent.
        try:
            if subprocess.run([system, "--version"], capture_output=True, timeout=3).returncode:
                system = None
        except (OSError, subprocess.TimeoutExpired):
            system = None
    if system:
        return system
    bundled = Path(driver.chromium.executable_path)
    return str(bundled) if bundled.is_file() else None


# A gold cursor in the isolated research browser, not the user's desktop cursor.
# It follows real Playwright pointer events; no animation is shown until input occurs.
CURSOR_SCRIPT = r"""(() => {
  if (window.top !== window) return;
  let cursor, ring;
  function install() {
    if (cursor || !document.documentElement) return;
    const host = document.createElement('div');
    host.setAttribute('data-athena-research-pointer', '');
    host.style.cssText = 'position:fixed!important;inset:0!important;z-index:2147483647!important;pointer-events:none!important;overflow:hidden!important';
    const shadow = host.attachShadow({mode:'closed'});
    // DOM methods rather than innerHTML also work on Trusted Types sites.
    ring = document.createElement('div');
    ring.style.cssText = 'position:absolute;width:34px;height:34px;border:2px solid #f5c542;border-radius:50%;opacity:0;pointer-events:none';
    cursor = document.createElementNS('http://www.w3.org/2000/svg','svg');
    cursor.setAttribute('viewBox','0 0 22 28');
    cursor.style.cssText = 'position:absolute;width:22px;height:28px;opacity:0;filter:drop-shadow(0 2px 4px #000);pointer-events:none';
    const path = document.createElementNS('http://www.w3.org/2000/svg','path');
    path.setAttribute('d','M2 2 L2 23 L8 17 L12 26 L16 24 L12 15 L21 14 Z');
    path.setAttribute('fill','#f5c542'); path.setAttribute('stroke','#302000');
    path.setAttribute('stroke-width','1.5'); path.setAttribute('stroke-linejoin','round');
    cursor.append(path); shadow.append(ring,cursor);
    document.documentElement.append(host);
  }
  const move = e => { install(); if(!cursor)return; cursor.style.transform = 'translate('+e.clientX+'px,'+e.clientY+'px)'; cursor.style.opacity = '1'; };
  document.addEventListener('pointermove', move, true);
  document.addEventListener('pointerdown', e => { move(e); if(!ring)return; ring.style.transform='translate('+(e.clientX-17)+'px,'+(e.clientY-17)+'px)'; ring.animate([{opacity:1,scale:.5},{opacity:0,scale:1.4}],{duration:380,easing:'ease-out'}); }, true);
  document.addEventListener('pointerout', e => { if(cursor && !e.relatedTarget)cursor.style.opacity='0'; }, true);
})();"""


class NoUsableResults(RuntimeError):
    """The search pages opened, but no usable public listings were observed."""


class ResearchView:
    """One browser window, Google results tabs and bounded public source tabs.

    Playwright runs on its own single worker thread so Windows ASGI event loops
    don't need to support subprocesses. Browser input belongs only to this context.
    """
    PREVIEW_INTERVAL = 1 / 12  # Bound actual live frames to 12 FPS, only during watched browsing.
    YOUTUBE_DEMO_URL = "https://www.youtube.com/results?search_query=pc+gaming"
    MAX_RESULTS_TABS = 3
    MAX_SOURCE_TABS = 3
    SEARCH_HOSTS = {"www.google.com", "www.bing.com", "duckduckgo.com"}
    # DuckDuckGo repeatedly presents automation challenges on watched lanes.
    # Use ordinary Google/Bing result pages, and stop requesting a provider
    # temporarily when it explicitly refuses automated traffic.
    SEARCH_ENGINES = (("Google", "https://www.google.com/search"),
                      ("Bing", "https://www.bing.com/search"))
    _search_cooldowns = {}
    _search_cooldown_lock = threading.Lock()
    SEARCH_COOLDOWN_SECONDS = 300
    RESULT_LINKS = "#search a:has(h3), li.b_algo h2 a, #b_results h2 a[href], a[data-testid='result-title-a'], #search_resultsRows a.search_result_row"

    def __init__(self, *, headless=False, executable=None, edge=False, watched=False, lane=0):
        self.edge = edge
        self.headless = headless
        # Parallel watched lanes are real isolated headless Chromium viewports.
        # Their actual input cursor is shown in the workspace, not on the desktop.
        self.watched = bool(watched)
        self.motion_visible = not headless or self.watched
        self.pointer_color = ("#f5c542","#70c9ff","#ad91ff","#64dfaa","#ff9c78","#f18ed7")[lane % 6]
        self.frame_interval = 1/10 if self.watched else self.PREVIEW_INTERVAL
        self.executable = executable
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="athena-research-browser")
        self.driver = None
        self.context = None
        self.profile = None
        self.search_tabs = []
        self.source_tabs = []
        self.links = {}
        self.host_cache = {}
        self.actions = []
        self.on_action = None
        self.on_frame = None
        self.on_pointer = None
        self.last_pointer_event = 0.0
        self.last_frame = 0.0
        self.sequence = 0
        self.steam = False
        self.closed = False
        self.team_site = ""
        self.team_target_host = ""
        self.agent_id = ""
        self.explored = set()
        self.explored_lock = threading.Lock()
        self.exploration_assignment = None
        self.recently_explored = frozenset()
        self.noca = None
        self.noca_retired = None
        self.noca_executor = None
        self.noca_scroll_seconds = 0.0
        self.pointer_positions = {}
        self.last_pointer = None
        self.preview_page = None
        self.preview_session = None
        self.preview_generation = 0
        self.preview_started = 0.0
        self.preview_last_seen = 0.0

    async def _call(self, func, *args):
        if self.closed:
            raise RuntimeError("Research browser was closed")
        return await asyncio.get_running_loop().run_in_executor(self.executor, func, *args)

    def _record(self, action, detail=""):
        self.sequence += 1
        row = {"action": action, "detail": str(detail)[:250], "seq": self.sequence}
        if self.agent_id:
            row["agent_id"] = self.agent_id
        self.actions.append(row)
        self.actions = self.actions[-40:]
        if self.on_action:
            try:
                self.on_action(row)
            except RuntimeError:
                pass  # request loop has already closed

    def _stop_screencast(self):
        """Retire the old tab's live stream before switching to another tab."""
        self.preview_generation += 1
        session, self.preview_session = self.preview_session, None
        self.preview_page = None
        self.preview_last_seen = 0.0
        if session:
            try:
                session.send("Page.stopScreencast")
            except Exception:
                pass
            try:
                session.detach()
            except Exception:
                pass

    def _start_screencast(self, page):
        self._stop_screencast()
        self.preview_page = page
        self.preview_started = time.monotonic()
        self.last_frame = 0.0
        session = None
        try:
            session = page.context.new_cdp_session(page)
            self.preview_session = session
            generation = self.preview_generation
            actor = self.agent_id

            def frame_received(event):
                # Acknowledge every real Chromium frame, even when dropping it.
                # No frame can arrive under a different agent/tab's identity.
                try:
                    session.send("Page.screencastFrameAck", {"sessionId":event["sessionId"]})
                except Exception:
                    return
                if (self.closed or not self.on_frame or self.preview_session is not session
                        or generation != self.preview_generation):
                    return
                now = time.monotonic()
                try:
                    data, url = event.get("data"), page.url
                    if (not isinstance(data,str) or not data.startswith("/9j/")
                            or len(data) > 200000 or urlparse(url).scheme not in ("http", "https")):
                        return
                    self.preview_last_seen = now
                    if now - self.last_frame < self.frame_interval:
                        return
                    self.last_frame = now
                    self.on_frame({"image":data,"url":url[:400],"agent_id":actor})
                except Exception:
                    pass  # Never let an optional preview interrupt browser input.

            session.on("Page.screencastFrame", frame_received)
            session.send("Page.startScreencast", {"format":"jpeg","quality":42,
                "maxWidth":840 if self.watched else 1100,
                "maxHeight":560 if self.watched else 720,"everyNthFrame":2})
        except Exception:
            # Browsers without screencast support use the existing viewport
            # screenshot path. Never fabricate or interpolate page content.
            self.preview_session = None
            if session:
                try:
                    session.detach()
                except Exception:
                    pass

    def _preview(self, page, *, force=False):
        """Stream real viewport frames without blocking pointer/NOCA actions.
        If Chromium cannot stream, capture bounded JPEG viewport screenshots.
        """
        if not self.on_frame or self.closed:
            return
        try:
            url = page.url
            if urlparse(url).scheme not in ("http", "https"):
                return
            now = time.monotonic()
            if self.motion_visible:
                if self.preview_page is not page:
                    self._start_screencast(page)
                    now = time.monotonic()
                if not force and self.preview_session and now - max(self.preview_started, self.preview_last_seen) < .65:
                    return
            if not force and now - self.last_frame < self.frame_interval:
                return
            self.last_frame = now
            image = page.screenshot(type="jpeg", quality=35, scale="css", timeout=2500)
            if isinstance(image, bytes) and 0 < len(image) <= 150000:
                self.on_frame({"image": base64.b64encode(image).decode("ascii"), "url": url[:400], "agent_id": self.agent_id,"priority":force})
        except Exception:
            pass  # A missed preview must not stop the task.

    def _route(self, route):
        """Block unsafe schemes, local network destinations and non-public navigations."""
        try:
            if self.closed:
                route.abort()
                return
            parsed = urlparse(route.request.url)
            if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
                route.abort()
                return
            host = parsed.hostname or ""
            if self.team_site:
                # Read-only browser: media is unnecessary for observing listings.
                if route.request.resource_type == "media" or host.endswith("googlevideo.com"):
                    route.abort()
                    return
                if route.request.is_navigation_request() and route.request.frame.parent_frame is None:
                    domains = {"youtube": {"www.youtube.com", "youtube.com"},
                               "roblox": {"www.roblox.com", "roblox.com"},
                               "steam": {"store.steampowered.com"},
                               "web": {"en.wikipedia.org"},
                               "public": {self.team_target_host} if self.team_target_host else set()}[self.team_site]
                    if host not in domains | self.SEARCH_HOSTS:
                        route.abort()
                        return
            if host not in self.host_cache:
                self.host_cache[host] = _public_host(host)
            if not self.host_cache[host] or parsed.port not in (None, 80, 443):
                route.abort()
                return
            route.continue_()
        except Exception:
            try:
                route.abort()
            except Exception:
                pass

    def _start(self):
        from playwright.sync_api import sync_playwright

        if self.context:
            return
        self.driver = sync_playwright().start()
        # A named Edge request must never silently open a different browser.
        executable = self.executable or (None if self.edge else browser_executable(self.driver))
        browser_options = {"channel":"msedge"} if self.edge and not executable else {"executable_path":executable}
        self.profile = tempfile.TemporaryDirectory(prefix="athena-research-")
        # Managed NOCA is the default on Windows and starts no extra model.
        # Only this disposable profile exposes a loopback CDP endpoint.
        from .noca_browser import NocaConfig, NocaBrowser
        debug_args = []
        try:
            config = NocaConfig.from_env()
            if config:
                config.check_port()
                self.noca = NocaBrowser(config)
                self.noca.health()
            elif sys.platform == "win32":
                from .noca_runtime import start_managed
                self.noca = start_managed()
            if self.noca:
                debug_args = ["--remote-debugging-address=127.0.0.1",
                              f"--remote-debugging-port={self.noca.config.cdp_port}"]
                self._record("browser_backend", "NOCA controller reachable; awaiting tab verification")
            elif sys.platform == "win32":
                self._record("browser_backend", "NOCA setup incomplete; using recovery browser")
        except Exception:
            if self.noca:
                self.noca.close()
                self.noca = None
            self._record("browser_backend", "NOCA unavailable; using Athena's isolated browser")

        # Let Playwright try its default runtime if no system browser exists.
        # This also supports installations with only the headless shell for diagnostics.
        try:
            self.context = self.driver.chromium.launch_persistent_context(
                self.profile.name, **browser_options, headless=self.headless,
                **({"viewport":{"width":960,"height":640}} if self.watched else {"no_viewport":True}),
                accept_downloads=False, service_workers="block",
                timeout=20000, args=["--no-first-run", "--no-default-browser-check", "--disable-sync",
                                     "--disable-extensions", "--disable-background-networking",
                                     "--window-size=1150,800", "--window-position=60,60", *debug_args],
            )
        except Exception as exc:
            if self.edge:
                detail = (str(exc).splitlines() or [type(exc).__name__])[0][:140]
                raise RuntimeError(f"Microsoft Edge could not start. Check that Edge is installed and run Settings → Capabilities → Diagnostics. {detail}") from exc
            if not executable:
                raise RuntimeError("Could not launch a browser. Install Edge, Chrome or Playwright Chromium.") from exc
            raise
        self.context.set_default_timeout(4500)
        self.context.set_default_navigation_timeout(12000)
        self.context.route("**/*", self._route)
        if self.motion_visible and not self.watched:
            self.context.add_init_script(CURSOR_SCRIPT.replace("#f5c542",self.pointer_color))
        page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.search_tabs.append(page)
        page.bring_to_front()
        self._record("open_browser", "Microsoft Edge" if self.edge else "Research browser")

    async def start(self):
        await self._call(self._start)

    def _new_search_tab(self):
        if self.search_tabs and self.search_tabs[-1].url == "about:blank":
            return self.search_tabs[-1]
        self._stop_screencast()
        page = self.context.new_page()
        self.search_tabs.append(page)
        if len(self.search_tabs) > self.MAX_RESULTS_TABS:
            old = self.search_tabs.pop(0)
            old.close()
            self.links = {url: row for url, row in self.links.items() if row[0] is not old}
        self._record("open_tab", "Search results")
        return page

    def _noca_call(self, page, operation, *args, guard=None):
        """Pump the Playwright dispatcher while NOCA drives the same browser.

        Otherwise a synchronous controller request can deadlock against an
        intercepted navigation or lazy-load request waiting on Playwright.
        """
        if self.noca_executor is None:
            self.noca_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1,
                thread_name_prefix="athena-noca-http")
        if self.closed:
            raise RuntimeError("Browser session stopped.")
        if guard:
            guard()
        future = self.noca_executor.submit(operation, *args)
        stopped = None
        while not future.done():
            try:
                if guard:
                    guard()
                if self.closed:
                    raise RuntimeError("Browser session stopped.")
            except Exception as exc:
                stopped = exc
            # Finish the in-flight call without issuing another action. When
            # stopped, route policy blocks fresh requests and we suppress frames.
            try:
                page.wait_for_timeout(55)
                if not stopped:
                    self._preview(page)
            except Exception:
                time.sleep(.05)
        value = future.result()
        if stopped:
            raise stopped
        if guard:
            guard()
        return value

    def _noca_bind(self, page, guard=None):
        if not self.noca:
            return None
        try:
            if guard:
                guard()
            ident = self.noca.target_id(page)
            self._noca_call(page, self.noca.verify_debugger, ident, guard=guard)
            return self._noca_call(page, self.noca.bind_target, ident, page.url, guard=guard)
        except Exception:
            self.noca_retired, self.noca = self.noca, None
            self._record("browser_backend", "NOCA tab verification failed; using recovery browser")
            if guard:
                guard()
            if self.closed:
                raise RuntimeError("Browser session stopped.")
            return None

    def _navigate(self, page, url, *, guard=None):
        if self.noca:
            # The existing route handler still validates all requests and redirects.
            if not _public_url(url):
                raise RuntimeError("Navigation target is not public.")
            ident = self._noca_bind(page, guard)
            if ident:
                try:
                    observed = self._noca_call(page, self.noca.navigate_bound, ident, url, guard=guard)
                    page.wait_for_load_state("domcontentloaded", timeout=12000)
                    if page.url != observed or not _public_url(page.url):
                        raise RuntimeError("Destination could not be verified.")
                    self._record("noca_navigate", page.url)
                    self._preview(page)
                    return
                except Exception:
                    self.noca_retired, self.noca = self.noca, None
                    self._record("browser_backend", "NOCA navigation interrupted; not replaying the action")
                    if guard:
                        guard()
                    raise RuntimeError("NOCA navigation could not be verified.")
        return page.goto(url, wait_until="domcontentloaded")

    def _settle(self, page, milliseconds, guard=None):
        """Keep visible frames flowing during brief settling; stay cancellable."""
        remaining = milliseconds
        while remaining > 0:
            if guard:
                guard()
            if self.closed:
                raise RuntimeError("Browser session stopped.")
            tick = min(35, remaining)
            page.wait_for_timeout(tick)
            self._preview(page)
            remaining -= tick

    def _emit_pointer(self, page, x, y, *, final=False):
        # Headless lanes stream actual mouse positions independently of JPEG
        # frames. A cursor is shown only after a real Playwright input succeeds.
        if not self.watched or not self.on_pointer or self.closed:
            return
        now = time.monotonic()
        if not final and now - self.last_pointer_event < .035:
            return
        try:
            url = page.url
            if urlparse(url).scheme not in ("http","https"):
                return
            self.last_pointer_event = now
            self.on_pointer({"pointer":True,"url":url[:400],"agent_id":self.agent_id,
                             "x":max(0.,min(1.,x/960)),"y":max(0.,min(1.,y/640)),"priority":final})
        except Exception:
            pass

    def _watch_page(self, page, guard):
        # Publish each lane as soon as its page loads, even if an interstitial
        # or an absent search result later prevents the requested click.
        if not self.watched or not self.on_frame:
            return
        guard()
        self._move_pointer(page, 30, 90, guard=guard)
        self._preview(page, force=True)

    def _move_pointer(self, page, x, y, guard=None, steps=18):
        if self.closed:
            raise RuntimeError("Browser session stopped.")
        if guard:
            guard()
        if not self.on_frame or not self.motion_visible:
            page.mouse.move(x, y, steps=steps)
            self._emit_pointer(page,x,y,final=True)
        else:
            # Start where the real pointer last was, including after tab switches.
            # Scale duration to travel distance and use real browser pointer events.
            self._preview(page)
            x0, y0 = self.last_pointer or self.pointer_positions.get(page, (10, 10))
            travel = math.hypot(x-x0, y-y0)
            steps = max(4, min(22, round(travel / 32)))
            if travel < 2:
                steps = 1
            for i in range(1, steps+1):
                if guard:
                    guard()
                if self.closed:
                    raise RuntimeError("Browser session stopped.")
                f = i / steps
                eased = f*f*(3-2*f)
                xx, yy = x0+(x-x0)*eased, y0+(y-y0)*eased
                page.mouse.move(xx, yy)
                self.last_pointer = (xx, yy)
                self._emit_pointer(page, xx, yy, final=i==steps)
                if i != steps:
                    page.wait_for_timeout(9)
                    self._preview(page)
            self._preview(page)
        self.last_pointer = self.pointer_positions[page] = (x, y)

    def _reveal_link(self, page, anchor, guard=None):
        if guard:
            guard()
        if self.motion_visible and self.on_frame:
            # The link is already grounded to a real observed result. Let Chromium
            # smoothly align it rather than instantly jumping to its bounding box.
            try:
                moved = anchor.evaluate("""el => {
                    const r = el.getBoundingClientRect(), pad = 20;
                    if (r.top >= pad && r.bottom <= innerHeight-pad &&
                        r.left >= 0 && r.right <= innerWidth) return false;
                    el.scrollIntoView({behavior:'smooth',block:'center',inline:'nearest'});
                    return true;
                }""")
                if moved is True:
                    self._settle(page, 280, guard)
            except Exception:
                if guard:
                    guard()
                if self.closed:
                    raise RuntimeError("Browser session stopped.")
        anchor.scroll_into_view_if_needed(timeout=3000)
        if guard:
            guard()

    def _scroll(self, page, count=2, guard=None):
        size = page.evaluate("({w:innerWidth,h:innerHeight})")
        if guard:
            guard()
        # Follow actual cursor movement in the preview as well as in the browser.
        x, y = max(10, size["w"]//2), max(10, size["h"]//2)
        self._move_pointer(page, x, y, guard=guard)
        for _ in range(count):
            if self.closed:
                return
            # The marker moves with actual input; three smaller wheels give a
            # readable scroll instead of jumping straight to the bottom.
            distance = max(350, int(size["h"]*.65))
            if self.noca:
                noca_target = self._noca_bind(page, guard)
                if noca_target:
                    before = page.evaluate("window.scrollY")
                    try:
                        distance = min(distance, 1600)
                        # Two smaller verified controller gestures during active
                        # watching; keep the same distance and avoid excess state
                        # requests in unattended or headless work.
                        watching = bool(self.on_frame and self.motion_visible)
                        if watching and self.noca_scroll_seconds > .65:
                            # A slow controller should not multiply its state
                            # checks. Use one shorter gesture on the next pass.
                            parts = (max(1,int(distance*.7)),)
                        else:
                            parts = (distance//2, distance-distance//2) if watching else (distance,)
                        for part in parts:
                            if guard:
                                guard()
                            started = time.monotonic()
                            self._noca_call(page, self.noca.scroll_bound, noca_target, page.url, part, guard=guard)
                            self.noca_scroll_seconds = time.monotonic()-started
                            if len(parts) > 1:
                                self._settle(page, 45, guard)
                        if self.on_frame and self.motion_visible:
                            self._settle(page, 170, guard)
                        else:
                            page.wait_for_timeout(250)
                        after = page.evaluate("window.scrollY")
                        self._record("noca_scroll", "Verified viewport movement" if after > before else "Scroll returned; viewport position unchanged")
                        self._preview(page)
                        continue
                    except Exception:
                        self.noca_retired, self.noca = self.noca, None
                        self._record("browser_backend", "NOCA scroll interrupted; not replaying the action")
                        if guard:
                            guard()
                        raise RuntimeError("NOCA scroll could not be verified. Try a fresh browsing run.")
            if not self.motion_visible:
                page.mouse.wheel(0, distance)
            else:
                if self.on_frame:
                    # Ease wheel input in and out without changing total distance.
                    positions = [round(distance*(f*f*(3-2*f))) for f in (0,1/6,2/6,3/6,4/6,5/6,1)]
                    parts = [b-a for a,b in zip(positions,positions[1:])]
                    delay = 38
                else:
                    parts = (distance//3, distance//3, distance-2*(distance//3))
                    delay = 140
                for part in parts:
                    if guard:
                        guard()
                    if self.closed:
                        return
                    if part:
                        page.mouse.wheel(0, part)
                    page.wait_for_timeout(delay)
                    self._preview(page)
            self._record("scroll", page.url)
            if self.on_frame and self.motion_visible:
                self._settle(page, 230, guard)
            else:
                page.wait_for_timeout(420 if self.headless else 540)
                self._preview(page)

    def _browse_demo(self, site, guard):
        """Open a known public listing and demonstrate actual viewport scrolling.
        No account, user-provided URL, arbitrary query, video playback or downloads.
        """
        if site != "youtube":
            raise ValueError("Unknown browser demonstration")
        guard()
        self._start()
        page = self._new_search_tab()
        page.bring_to_front()
        self._record("navigate", self.YOUTUBE_DEMO_URL)
        self._navigate(page, self.YOUTUBE_DEMO_URL, guard=guard)
        guard()
        if urlparse(page.url).hostname not in ("www.youtube.com", "youtube.com"):
            raise RuntimeError("YouTube redirected away from the public results page.")
        self._record("read_page", page.url)
        # Wait for actual results; a consent/interstitial page is not a successful demo.
        page.locator("ytd-video-renderer, ytd-rich-item-renderer").first.wait_for(state="visible", timeout=10000)
        guard()
        self._preview(page)
        before = page.evaluate("window.scrollY")
        self._scroll(page, 4, guard=guard)
        guard()
        after = page.evaluate("window.scrollY")
        if after <= before:
            raise RuntimeError("YouTube loaded, but the page did not scroll (it may be blocked or too short).")
        self._record("read_page", "YouTube · verified visible scroll")
        self._preview(page)
        page.wait_for_timeout(1200 if not self.headless else 0)
        guard()

    async def browse_demo(self, site, guard):
        await self._call(self._browse_demo, site, guard)

    @staticmethod
    def _explore_target(site, url):
        parsed = urlparse(url)
        host, path = parsed.hostname, parsed.path
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
            return False
        if site == "public":
            # Only actual public search-result anchors can become navigation
            # targets; never local addresses, account/payment pages or search
            # engine redirects. _route also checks DNS before any request.
            return (host not in ResearchView.SEARCH_HOSTS
                    and not re.search(r"/(?:login|signin|sign-in|signup|account|checkout|cart|download)(?:/|$)", path, re.I)
                    and _public_url(url))
        if site == "youtube":
            return host in ("www.youtube.com", "youtube.com") and path == "/watch" and bool(re.fullmatch(r"[A-Za-z0-9_-]{11}", (parse_qs(parsed.query).get("v") or [""])[0]))
        patterns = {"roblox": ({"www.roblox.com", "roblox.com"}, r"^/games/\d+(?:/|$)"),
                    "steam": ({"store.steampowered.com"}, r"^/app/\d+(?:/|$)"),
                    "web": ({"en.wikipedia.org"}, r"^/wiki/[^:/]+$")}
        if site not in patterns:
            return False
        hosts, pattern = patterns[site]
        return host in hosts and bool(re.match(pattern, path))

    def _search_available(self, url):
        host = urlparse(url).hostname
        with self._search_cooldown_lock:
            return time.monotonic() >= self._search_cooldowns.get(host, 0)

    def _search_refused(self, page, requested_url, response=None):
        """Treat a provider's visible verification or refusal as a stop, never solve it."""
        host = urlparse(requested_url).hostname
        if host not in {urlparse(base).hostname for _, base in self.SEARCH_ENGINES}:
            return False
        blocked = getattr(response, "status", None) in (403, 429)
        try:
            path = urlparse(page.url).path
            blocked = blocked or path.startswith(("/sorry/", "/turing/"))
            title = page.title()
            if isinstance(title, str):
                blocked = blocked or bool(re.search(
                    r"unusual traffic|verify (?:that )?you are human|"
                    r"are you a robot|just a moment|access denied|too many requests",
                    title, re.I))
            if not blocked:
                blocked = page.locator(
                    "form#captcha-form, form[action*='/sorry/'], #b_captcha, "
                    "iframe[src*='recaptcha'], iframe[src*='hcaptcha']"
                ).first.is_visible() is True
        except Exception:
            pass
        if blocked:
            with self._search_cooldown_lock:
                self._search_cooldowns[host] = time.monotonic() + self.SEARCH_COOLDOWN_SECONDS
            self._record("search", f"{host} requested verification or refused access; pausing that provider")
        return blocked

    def _explore_step(self, site, query, agent_id, guard):
        """Each actor gets a real focused tab, searches, scrolls and clicks one
        previously unseen result. Only observed URL/title data is returned.
        """
        from . import v2_agent_browser
        assignment = self.exploration_assignment
        strategy = assignment.strategy if assignment else None
        guard()
        if self.agent_id != agent_id:
            self._stop_screencast()
        self.team_site, self.agent_id = site, agent_id
        self.team_target_host = ""
        self._start()
        page = self._new_search_tab()
        page.bring_to_front()
        self._record("open_tab", "Agent browser tab")
        domains = {"roblox": "roblox.com/games", "steam": "store.steampowered.com/app", "web": "en.wikipedia.org/wiki"}
        if site == "youtube":
            searches = ["https://www.youtube.com/results?" + urlencode({"search_query": query})]
            selector = "a#video-title, a#video-title-link"
        else:
            from .web import source_search_subject
            q = source_search_subject(query) if site == "public" else "site:" + domains[site] + " " + query
            engines = tuple(base for _, base in self.SEARCH_ENGINES)
            if assignment:
                offset = assignment.engine_offset % len(engines)
                engines = engines[offset:] + engines[:offset]
            searches = [base + "?" + urlencode({"q": q}) for base in engines]
            selector = self.RESULT_LINKS
            if site == "roblox":
                searches.insert(0,"https://www.roblox.com/discover/?" + urlencode({"Keyword":query.replace("Roblox ","").replace(" games","")}))
                selector += ", a[href^='/games/'], a[href*='roblox.com/games/']"
            elif site == "steam":
                searches.insert(0,"https://store.steampowered.com/search/?" + urlencode({"term":query}))
        for url in searches:
            guard()
            if not self._search_available(url):
                continue
            self._record("navigate", url)
            try:
                response = self._navigate(page, url, guard=guard)
                if self._search_refused(page, url, response):
                    self._preview(page, force=True)
                    continue
                self._watch_page(page, guard)
                visible_selector = ", ".join(part.strip()+":visible" for part in selector.split(","))
                page.locator(visible_selector).first.wait_for(state="visible", timeout=10000)
            except Exception:
                guard()
                self._search_refused(page, url)
                continue
            guard()
            if self._search_refused(page, url):
                continue
            self._record("search", query)
            self._preview(page)
            before = page.evaluate("window.scrollY")
            self._scroll(page, strategy.search_scrolls if strategy else 2, guard=guard)
            guard()
            scrolled = page.evaluate("window.scrollY") > before
            # Inspect actual rendered anchors, never links from model output.
            candidates = []
            candidate_ids = set()
            for anchor in page.locator(selector).all()[:24]:
                guard()
                try:
                    if not anchor.is_visible():
                        continue
                    href = anchor.get_attribute("href") or ""
                    target = result_url(page.evaluate("(href) => new URL(href, location.href).href", href))
                    if not self._explore_target(site, target):
                        continue
                    title = (anchor.get_attribute("title") or anchor.get_attribute("aria-label") or anchor.inner_text()).strip()[:150]
                    if not title:
                        title = (anchor.locator("img[alt]").first.get_attribute("alt",timeout=300) or "").strip()[:150]
                    if not title:
                        continue
                    if site == "public":
                        try:
                            snippet = anchor.evaluate("(el) => (el.closest('li.b_algo,div.MjjYud,article')?.innerText || el.innerText || '').slice(0,1000)")
                        except Exception:
                            snippet = ""
                        if not v2_agent_browser.public_topic_matches(query, f"{title} {target} {snippet}"):
                            continue
                    target_parsed=urlparse(target)
                    # Deduplicate by content identity, not tracking parameters.
                    if site=="youtube":
                        identity="youtube:"+parse_qs(target_parsed.query)["v"][0]
                        target="https://www.youtube.com/watch?"+urlencode({"v":parse_qs(target_parsed.query)["v"][0]})
                    elif site in ("roblox","steam"):
                        identity=site+":"+target_parsed.path.split("/")[2]
                        target=target_parsed._replace(query="",fragment="").geturl()
                    elif site == "public":
                        target = target_parsed._replace(fragment="").geturl()
                        identity = target
                    else:
                        identity=target_parsed.path
                        target=target_parsed._replace(query="",fragment="").geturl()
                    with self.explored_lock:
                        if identity in self.explored:
                            continue
                    if identity in candidate_ids:
                        continue
                    candidate_ids.add(identity)
                    candidates.append((anchor, target, title, identity))
                except Exception:
                    continue
            if strategy:
                candidates = v2_agent_browser.order_candidates(candidates,query,assignment,self.recently_explored)
                self._record("scan_results",f"{strategy.name}: considered {len(candidates)} distinct visible listings")
                # A comparison is a meaningful inspection of an alternate real
                # listing, not a fabricated pointer path or another arbitrary click.
                for alt, _, alt_title, _ in candidates[1:1+strategy.inspect_alternatives]:
                    guard()
                    try:
                        self._reveal_link(page,alt,guard)
                        box=alt.bounding_box()
                        if box:
                            self._move_pointer(page,box["x"]+box["width"]/2,box["y"]+box["height"]/2,guard=guard)
                            self._record("consider_result",alt_title)
                            self._settle(page,180,guard)
                    except Exception:
                        guard()
            for anchor, target, title, identity in candidates:
                guard()
                with self.explored_lock:
                    if identity in self.explored:
                        continue
                    self.explored.add(identity)
                detail = None
                accepted = False
                try:
                    if site == "public":
                        self.team_target_host = urlparse(target).hostname
                    self._reveal_link(page, anchor, guard)
                    box = anchor.bounding_box()
                    if not box:
                        continue
                    self._move_pointer(page, box["x"]+box["width"]/2, box["y"]+box["height"]/2, guard=guard)
                    self._record("move_pointer", title)
                    page.wait_for_timeout(95)
                    self._preview(page)
                    guard()
                    # Capture the genuine pointer-down ring before releasing
                    # the gold cursor on the grounded visible link.
                    with self.context.expect_page(timeout=5500) as popup:
                        if self.headless:
                            anchor.click(modifiers=["ControlOrMeta"], delay=65, timeout=3500)
                        else:
                            hit = anchor.evaluate("(el) => { const r=el.getBoundingClientRect(); const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2); return !!hit && (el===hit || el.contains(hit)); }")
                            if not hit:
                                raise RuntimeError("Result was covered by another page element.")
                            modifier = "Meta" if sys.platform == "darwin" else "Control"
                            page.keyboard.down(modifier)
                            try:
                                page.mouse.down()
                                try:
                                    page.wait_for_timeout(65)
                                    self.last_frame=0
                                    self._preview(page)
                                finally:
                                    page.mouse.up()
                            finally:
                                page.keyboard.up(modifier)
                    detail = popup.value
                    self._stop_screencast()
                    detail.bring_to_front()
                    detail.wait_for_url(lambda u: self._explore_target(site,u),timeout=7000)
                    detail.wait_for_load_state("domcontentloaded", timeout=10000)
                    guard()
                    if not self._explore_target(site, detail.url):
                        detail.close()
                        continue
                    if site == "public" and urlparse(detail.url).hostname != self.team_target_host:
                        detail.close()
                        continue
                    self.source_tabs.append(detail)
                    while len(self.source_tabs) > self.MAX_SOURCE_TABS:
                        self.source_tabs.pop(0).close()
                    self._record("click_link", target)
                    self._watch_page(detail, guard)
                    if site == "public":
                        checked = self._read_relevant_public_page(detail, query)
                        if not checked:
                            self._record("scan_results", "Rejected a page with no verified match to the requested topic")
                            continue
                        title, description = checked
                    self._record("read_page", detail.url)
                    self._preview(detail)
                    self._scroll(detail, strategy.detail_scrolls if strategy else 1, guard=guard)
                    guard()
                    if self.watched:
                        self._preview(detail, force=True)
                    if site != "public":
                        try:
                            description = detail.evaluate("() => (document.querySelector('meta[name=description]')?.content || (document.querySelector('article,main') || document.body)?.innerText || '').trim().replace(/\\s+/g, ' ').slice(0,260)")
                        except Exception:
                            description = ""
                    accepted = True
                    if assignment:
                        v2_agent_browser.EXPLORATION_MEMORY.remember(site,identity)
                    return {"title": title, "url": detail.url, "query": query, "scrolled": scrolled, "clicked": True, "description": str(description)[:260]}
                except Exception:
                    if detail is not None and detail not in self.source_tabs:
                        try: detail.close()
                        except Exception: pass
                    guard()  # Never suppress a privacy or cancellation stop.
                    continue
                finally:
                    if not accepted:
                        with self.explored_lock:
                            self.explored.discard(identity)
            # Public factual research must actually read an on-topic page.
            # Other site discovery may still report a genuine unclicked listing.
            if site == "public":
                continue
            for _, target, title, identity in candidates:
                with self.explored_lock:
                    if identity in self.explored:
                        continue
                    self.explored.add(identity)
                if assignment:
                    v2_agent_browser.EXPLORATION_MEMORY.remember(site,identity)
                return {"title":title,"url":target,"query":query,"scrolled":scrolled,"clicked":False}
        raise NoUsableResults("No usable public results appeared. A search provider may be unavailable or requesting verification; try again later.")

    async def explore_step(self, site, query, agent_id, guard):
        return await self._call(self._explore_step, site, query, agent_id, guard)

    def _read_relevant_public_page(self, page, query):
        """Validate the actual loaded page, not just the result title or URL."""
        from . import v2_agent_browser
        title = page.title()
        content = page.evaluate("() => ((document.querySelector('article,main') || document.body)?.innerText || '').trim().slice(0,12000)")
        if not isinstance(title, str) or not isinstance(content, str) or len(content.strip()) < 40:
            return None
        if re.search(r"access denied|verify (?:that )?you are human|just a moment|captcha|performing security verification|this website uses a security service|checking your browser", title+" "+content[:600], re.I):
            return None
        if not v2_agent_browser.public_topic_matches(query, title+" "+content, final=True):
            return None
        return title, v2_agent_browser.public_excerpt(query, content)

    def _open_discovered_source(self, rows, query, agent_id, guard):
        """Open an actual API-discovered source in this live lane, never fake a click."""
        guard()
        self.team_site, self.agent_id = "public", agent_id
        self._start()
        assignment = self.exploration_assignment
        # Give each lane a separate source; claim URLs atomically across lanes.
        offset = (int(agent_id)-1) if str(agent_id).isdigit() else 0
        from . import v2_agent_browser
        rows = [row for row in rows if v2_agent_browser.public_topic_matches(
            query, f"{row.get('title','')} {row.get('url','')} {row.get('snippet','')}")]
        if rows:
            offset %= len(rows)
            rows = rows[offset:] + rows[:offset]
        for row in rows:
            guard()
            target = str(row.get("url", ""))
            if not self._explore_target("public", target):
                continue
            with self.explored_lock:
                if target in self.explored:
                    continue
                self.explored.add(target)
            accepted = False
            page = None
            try:
                self.team_target_host = urlparse(target).hostname
                page = self._new_search_tab()
                page.bring_to_front()
                self._record("search", str(row.get("provider", "Public source API")) + ": " + query)
                self._record("navigate", target)
                response = self._navigate(page, target, guard=guard)
                guard()
                if (getattr(response, "status", None) in (403, 429)
                        or not self._explore_target("public", page.url)
                        or urlparse(page.url).hostname != self.team_target_host):
                    continue
                self._watch_page(page, guard)
                self._preview(page, force=True)
                checked = self._read_relevant_public_page(page, query)
                if not checked:
                    self._record("scan_results", "Rejected a source with no verified match to the requested topic")
                    continue
                title, description = checked
                self._record("read_page", page.url)
                before = page.evaluate("window.scrollY")
                self._scroll(page, assignment.strategy.detail_scrolls if assignment else 1, guard=guard)
                scrolled = page.evaluate("window.scrollY") > before
                self._preview(page, force=True)
                guard()
                accepted = True
                return {"title":title or row.get("title", "Public source"), "url":page.url,
                        "query":query,"scrolled":scrolled,"clicked":False,"opened":True,
                        "description":description}
            except Exception:
                guard()
            finally:
                if not accepted:
                    with self.explored_lock:
                        self.explored.discard(target)
        raise NoUsableResults("Public source discovery did not return another readable page.")

    async def open_discovered_source(self, rows, query, agent_id, guard):
        return await self._call(self._open_discovered_source, rows, query, agent_id, guard)

    def _steam_search(self):
        """Read actual public Steam store listings; no account, purchases or downloads."""
        page = self._new_search_tab()
        page.bring_to_front()
        url = "https://store.steampowered.com/search/?filter=topsellers"
        self._record("navigate", url)
        self._navigate(page, url)
        self._record("search", "Steam Store · top sellers")
        page.wait_for_timeout(450)
        self._scroll(page, 3)
        rows = []
        for link in page.locator("#search_resultsRows a.search_result_row").all()[:18]:
            try:
                href = link.get_attribute("href") or ""
                parsed = urlparse(href)
                if parsed.hostname != "store.steampowered.com" or not re.match(r"^/app/\d+(?:/|$)", parsed.path):
                    continue
                if not _public_url(href):
                    continue
                target = parsed._replace(fragment="").geturl()
                title = link.locator(".title").inner_text().strip()
                if not title or any(r["url"] == target for r in rows):
                    continue
                self.links[target] = (page, href)
                rows.append({"url": target, "title": title[:180], "snippet": link.inner_text()[:800], "provider": "Steam"})
                if len(rows) >= 6:
                    break
            except Exception:
                continue
        return rows

    def _search(self, query):
        self._start()
        from .research_intent import steam_game_browse
        if steam_game_browse(query):
            self.steam = True
            return self._steam_search()
        if self.steam:
            # Follow-up queries stay scoped to the requested public store.
            query = "site:store.steampowered.com/app " + query[:160]
        for engine, base in self.SEARCH_ENGINES:
            if self.closed:
                return []
            if not self._search_available(base):
                continue
            page = self._new_search_tab()
            page.bring_to_front()
            url = base + "?" + urlencode({"q": query})
            self._record("navigate", url)
            response = None
            try:
                response = self._navigate(page, url)
            except Exception:
                if page.url == "about:blank":
                    continue
            self._record("search", engine + ": " + query)
            page.wait_for_timeout(650)
            if self._search_refused(page, url, response):
                self._preview(page, force=True)
                continue
            # Show actual results; never interact with a verification challenge.
            try:
                self._scroll(page, 2)
            except Exception:
                continue
            rows = []
            for a in page.locator(self.RESULT_LINKS).all()[:15]:
                try:
                    href = a.get_attribute("href") or ""
                    href = page.evaluate("(href) => new URL(href, location.href).href", href)
                    target = result_url(href)
                    title = a.inner_text().strip()
                    if not title or not _public_url(target):
                        continue
                    self.links[target] = (page, href)
                    snippet = a.evaluate("(el) => (el.closest('div.MjjYud,li.b_algo,article')?.innerText || el.innerText).slice(0,800)")
                    if not any(r["url"] == target for r in rows):
                        rows.append({"url": target, "title": title[:180], "snippet": snippet, "provider": engine})
                    if len(rows) >= 8:
                        break
                except Exception:
                    continue
            if rows:
                return rows
        return []

    async def search(self, query):
        return await self._call(self._search, query)

    def _open_result(self, url):
        """Click an actual matching result if available; otherwise open a verified source tab."""
        target = result_url(url)
        match = self.links.get(target)
        page = None
        if match:
            results, href = match
            if not results.is_closed():
                results.bring_to_front()
                # Use an exact href comparison, never execute instructions from page content.
                for a in results.locator(self.RESULT_LINKS).all()[:20]:
                    try:
                        actual = a.get_attribute("href") or ""
                        actual = results.evaluate("(href) => new URL(href, location.href).href", actual)
                        if actual != href or result_url(actual) != target:
                            continue
                        self._reveal_link(results, a)
                        box = None
                        if not self.headless:
                            box = a.bounding_box()
                            if box:
                                self._move_pointer(results, box["x"]+box["width"]/2, box["y"]+box["height"]/2, steps=20)
                                self._record("move_pointer", target)
                        results.wait_for_timeout(300)
                        self._preview(results)
                        with self.context.expect_page(timeout=5500) as popup:
                            if self.on_frame and not self.headless and box:
                                hit = a.evaluate("(el) => {const r=el.getBoundingClientRect();const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!hit&&(el===hit||el.contains(hit));}")
                                if not hit:
                                    raise RuntimeError("Result covered by another element.")
                                modifier = "Meta" if sys.platform == "darwin" else "Control"
                                results.keyboard.down(modifier)
                                try:
                                    results.mouse.down()
                                    try:
                                        results.wait_for_timeout(90)
                                        self.last_frame = 0
                                        self._preview(results)
                                    finally:
                                        results.mouse.up()
                                finally:
                                    results.keyboard.up(modifier)
                            else:
                                a.click(modifiers=["ControlOrMeta"], timeout=3500)
                        page = popup.value
                        self._stop_screencast()
                        self._record("click_link", target)
                        break
                    except Exception:
                        break
        if page is None:
            self._stop_screencast()
            page = self.context.new_page()
            self._record("open_tab", target)
            page.bring_to_front()
            try:
                self._navigate(page, target)
            except Exception:
                if page.url == "about:blank":
                    page.close()
                    return None
        page.bring_to_front()
        self.source_tabs.append(page)
        if len(self.source_tabs) > self.MAX_SOURCE_TABS:
            self.source_tabs.pop(0).close()
        return page

    def _visit(self, url):
        if not _public_url(url):
            return None
        self._start()
        page = self._open_result(url)
        if not page:
            return None
        try:
            page.wait_for_load_state("domcontentloaded", timeout=10000)
        except Exception:
            pass
        page.wait_for_timeout(600)
        if not _public_url(page.url):
            page.close()
            return None
        self._record("read_page", page.url)
        self._preview(page)
        self._scroll(page, 3)
        result = page.evaluate("""() => ({url:location.href,title:document.title,
           content:(document.querySelector('article,main')||document.body)?.innerText.slice(0,12000)||''})""")
        return result if isinstance(result, dict) and _public_url(result.get("url", "")) else None

    async def visit(self, url):
        return await self._call(self._visit, url)

    def _close(self):
        try:
            self._stop_screencast()
            if self.context:
                self.context.close()
                self._record("close_browser", "Research browser closed")
        finally:
            if self.noca_executor:
                self.noca_executor.shutdown(wait=True, cancel_futures=True)
                self.noca_executor = None
            for controller in (self.noca, self.noca_retired):
                if controller:
                    controller.close()
            self.noca = self.noca_retired = None
            self.context = None
            self.pointer_positions.clear()
            try:
                if self.driver:
                    self.driver.stop()
            finally:
                self.driver = None
                if self.profile:
                    self.profile.cleanup()
                    self.profile = None

    async def close(self):
        if self.closed:
            return
        self.closed = True
        cleanup = self.executor.submit(self._close)
        self.executor.shutdown(wait=False)
        await asyncio.shield(asyncio.wrap_future(cleanup))
