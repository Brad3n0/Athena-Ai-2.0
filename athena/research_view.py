"""Opt-in, local-only research browser. Never drives the user's mouse or personal browser profile."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import socket
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlencode, urlparse

import httpx


async def public_url(url: str) -> bool:
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.port not in (None, 80, 443):
            return False
        addresses = await asyncio.wait_for(asyncio.to_thread(socket.getaddrinfo, p.hostname, None), 3)
        return bool(addresses) and all(ipaddress.ip_address(a[4][0]).is_global for a in addresses)
    except (ValueError, OSError, asyncio.TimeoutError):
        return False


class ResearchView:
    def __init__(self):
        self.profile = None
        self.process = None
        self.ws = None
        self.seq = 0

    async def command(self, method, params=None):
        self.seq += 1
        seq = self.seq
        await self.ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
        async def receive():
            while True:
                msg = json.loads(await self.ws.recv())
                if msg.get("id") == seq:
                    if "error" in msg:
                        raise RuntimeError(method)
                    return msg.get("result", {})
        return await asyncio.wait_for(receive(), 4)

    async def start(self):
        from .desktop import find_browser
        from websockets import connect

        browser = find_browser()
        if not browser:
            raise RuntimeError("Edge or Chrome not found")
        self.profile = tempfile.TemporaryDirectory(prefix="athena-research-")
        self.process = subprocess.Popen([
            browser, "--user-data-dir=" + self.profile.name, "--remote-debugging-port=0",
            "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
            "--disable-sync", "--disable-extensions", "--disable-background-networking",
            "--new-window", "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        portfile = Path(self.profile.name) / "DevToolsActivePort"
        async def connect_page():
            while not portfile.exists():
                if self.process.poll() is not None:
                    raise RuntimeError("Research browser closed")
                await asyncio.sleep(.2)
            port = int(portfile.read_text().splitlines()[0])
            async with httpx.AsyncClient(trust_env=False, timeout=2) as client:
                while True:
                    response = await client.get(f"http://127.0.0.1:{port}/json/list")
                    pages = [p for p in response.json() if p.get("type") == "page"]
                    if pages:
                        break
                    await asyncio.sleep(.2)
            ws_url = pages[0]["webSocketDebuggerUrl"]
            if urlparse(ws_url).hostname not in ("127.0.0.1", "localhost"):
                raise RuntimeError("Unexpected browser debugger address")
            self.ws = await connect(ws_url, open_timeout=3, close_timeout=1, max_size=2**22)
            await self.command("Browser.setDownloadBehavior", {"behavior": "deny"})
            await self.command("Page.enable")
        await asyncio.wait_for(connect_page(), 10)

    async def evaluate(self, expression):
        result = await self.command("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        return result.get("result", {}).get("value")

    async def navigate(self, url):
        if not await public_url(url):
            return False
        if self.ws is None:
            await self.start()
        result = await self.command("Page.navigate", {"url": url})
        if result.get("errorText"):
            raise RuntimeError(result["errorText"])
        for _ in range(8):
            await asyncio.sleep(.4)
            if await self.evaluate("document.readyState === 'complete' && location.href !== 'about:blank'"):
                break
        return True

    async def search(self, query):
        # Start on a real search page, so the user can see the query even if HTTP providers fail.
        if not await self.navigate("https://www.google.com/search?" + urlencode({"q": query})):
            return []
        script = """Array.from(document.querySelectorAll('#search a')).filter(a => a.querySelector('h3'))
          .slice(0, 12).map(a => ({url: a.href, title: a.querySelector('h3').innerText,
          snippet: (a.closest('div.MjjYud')?.innerText || '').slice(0, 800)}))"""
        for _ in range(4):
            rows = await self.evaluate(script)
            if rows:
                candidates = [r for r in rows if isinstance(r, dict)][:8]
                checks = await asyncio.gather(*(public_url(r.get("url", "")) for r in candidates))
                return [r for r, ok in zip(candidates, checks) if ok]
            await asyncio.sleep(.6)
        return []

    async def visit(self, url: str):
        if not await self.navigate(url):
            return None
        for _ in range(2):
            await self.evaluate("window.scrollBy({top: Math.round(innerHeight * 0.65), behavior: 'smooth'})")
            await asyncio.sleep(.8)
        page = await self.evaluate("({url:location.href,title:document.title,content:(document.querySelector('article,main')||document.body)?.innerText.slice(0,12000)||''})")
        if isinstance(page, dict) and await public_url(page.get("url", "")):
            return page
        return None

    async def close(self):
        try:
            if self.ws is not None:
                try:
                    await self.ws.send(json.dumps({"id": 999999, "method": "Browser.close"}))
                    await self.ws.close()
                except Exception:
                    pass
        finally:
            self.ws = None
            if self.process is not None and self.process.poll() is None:
                self.process.terminate()
        if self.process is not None:
            try:
                await asyncio.to_thread(self.process.wait, 3)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    await asyncio.to_thread(self.process.wait, 2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
            self.process = None
        if self.profile is not None:
            try:
                self.profile.cleanup()
            except OSError:
                pass
            self.profile = None
