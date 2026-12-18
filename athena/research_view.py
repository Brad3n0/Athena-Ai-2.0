"""Visible, isolated, user-initiated Chromium research. No global desktop mouse control."""
from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import ipaddress
import socket
import subprocess
import sys
import tempfile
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


class ResearchView:
    """One browser window, Google results tabs and bounded public source tabs.

    Playwright runs on its own single worker thread so Windows ASGI event loops
    don't need to support subprocesses. Browser input belongs only to this context.
    """
    MAX_RESULTS_TABS = 3
    MAX_SOURCE_TABS = 3
    RESULT_LINKS = "#search a:has(h3), li.b_algo h2 a, a[data-testid='result-title-a']"

    def __init__(self, *, headless=False, executable=None, edge=False):
        self.edge = edge
        self.headless = headless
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
        self.closed = False

    async def _call(self, func, *args):
        if self.closed:
            raise RuntimeError("Research browser was closed")
        return await asyncio.get_running_loop().run_in_executor(self.executor, func, *args)

    def _record(self, action, detail=""):
        self.actions.append({"action": action, "detail": str(detail)[:250]})
        self.actions = self.actions[-40:]

    def _route(self, route):
        """Block unsafe schemes, local network destinations and non-public navigations."""
        try:
            parsed = urlparse(route.request.url)
            if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
                route.abort()
                return
            host = parsed.hostname or ""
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
        # Let Playwright try its default runtime if no system browser exists.
        # This also supports installations with only the headless shell for diagnostics.
        try:
            self.context = self.driver.chromium.launch_persistent_context(
                self.profile.name, **browser_options, headless=self.headless,
                no_viewport=True, accept_downloads=False, service_workers="block",
                timeout=20000, args=["--no-first-run", "--no-default-browser-check", "--disable-sync",
                                     "--disable-extensions", "--disable-background-networking",
                                     "--window-size=1150,800", "--window-position=60,60"],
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
        page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.search_tabs.append(page)
        page.bring_to_front()
        self._record("open_browser", "Microsoft Edge" if self.edge else "Research browser")

    async def start(self):
        await self._call(self._start)

    def _new_search_tab(self):
        if self.search_tabs and self.search_tabs[-1].url == "about:blank":
            return self.search_tabs[-1]
        page = self.context.new_page()
        self.search_tabs.append(page)
        if len(self.search_tabs) > self.MAX_RESULTS_TABS:
            old = self.search_tabs.pop(0)
            old.close()
            self.links = {url: row for url, row in self.links.items() if row[0] is not old}
        self._record("open_tab", "Search results")
        return page

    def _scroll(self, page, count=2):
        size = page.evaluate("({w:innerWidth,h:innerHeight})")
        page.mouse.move(max(10, size["w"]//2), max(10, size["h"]//2))
        for _ in range(count):
            page.mouse.wheel(0, max(350, int(size["h"]*.65)))
            page.wait_for_timeout(750)
            self._record("scroll", page.url)

    def _search(self, query):
        self._start()
        for engine, base in (("Google", "https://www.google.com/search"),
                             ("Bing", "https://www.bing.com/search"),
                             ("DuckDuckGo", "https://duckduckgo.com/")):
            page = self._new_search_tab()
            page.bring_to_front()
            url = base + "?" + urlencode({"q": query})
            try:
                page.goto(url, wait_until="domcontentloaded")
            except Exception:
                if page.url == "about:blank":
                    continue
            self._record("search", engine + ": " + query)
            page.wait_for_timeout(650)
            # Show the actual results, including an empty or blocked search page.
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
                        a.scroll_into_view_if_needed(timeout=3000)
                        results.wait_for_timeout(400)
                        with self.context.expect_page(timeout=5500) as popup:
                            a.click(modifiers=["ControlOrMeta"], timeout=3500)
                        page = popup.value
                        self._record("click_link", target)
                        break
                    except Exception:
                        break
        if page is None:
            page = self.context.new_page()
            self._record("open_tab", target)
            page.bring_to_front()
            try:
                page.goto(target, wait_until="domcontentloaded")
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
        self._scroll(page, 3)
        result = page.evaluate("""() => ({url:location.href,title:document.title,
           content:(document.querySelector('article,main')||document.body)?.innerText.slice(0,12000)||''})""")
        return result if isinstance(result, dict) and _public_url(result.get("url", "")) else None

    async def visit(self, url):
        return await self._call(self._visit, url)

    def _close(self):
        try:
            if self.context:
                self.context.close()
        finally:
            self.context = None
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
