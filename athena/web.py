"""Web abilities: search the internet (DuckDuckGo, no account needed) and read pages."""
from __future__ import annotations

import asyncio
import html
import xml.etree.ElementTree as ET
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse

import httpx

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
MAX_PAGE = 12_000


def _clean(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _real_url(href: str) -> str:
    href = html.unescape(href)
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    host = (parsed.hostname or "").lower()
    if (host == "duckduckgo.com" or host.endswith(".duckduckgo.com")) and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(target) or href
    return href


def parse_results(page: str, limit: int = 8) -> list[dict[str, str]]:
    results = []
    blocks = re.split(r'<div[^>]+class="[^"]*\bresult\b[^"]*"', page)[1:] or [page]
    for block in blocks:
        link = re.search(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, re.S) or \
            re.search(r'<a[^>]+href="([^"]+)"[^>]+class="[^"]*result__a[^"]*"[^>]*>(.*?)</a>', block, re.S)
        if not link:
            continue
        url = _real_url(link.group(1))
        if "duckduckgo.com/y.js" in url or not url.startswith("http"):
            continue  # ads
        snippet = re.search(r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div|td)>', block, re.S)
        results.append({"title": _clean(link.group(2)), "url": url, "snippet": _clean(snippet.group(1)) if snippet else ""})
        if len(results) >= limit:
            break
    return results


def parse_lite(page: str, limit: int = 8) -> list[dict[str, str]]:
    results = []
    links = re.findall(r"<a[^>]+href=\"([^\"]+)\"[^>]+class='result-link'[^>]*>(.*?)</a>", page, re.S)
    links += re.findall(r'<a[^>]+class="result-link"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    snippets = re.findall(r"class=['\"]result-snippet['\"][^>]*>(.*?)</td>", page, re.S)
    for i, (href, title) in enumerate(links[:limit]):
        results.append({"title": _clean(title), "url": _real_url(href), "snippet": _clean(snippets[i]) if i < len(snippets) else ""})
    return results


def parse_bing_rss(body: str, limit: int = 8) -> list[dict[str, str]]:
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    return [{"title": _clean(item.findtext("title", "")), "url": item.findtext("link", "").strip(),
             "snippet": _clean(item.findtext("description", ""))}
            for item in root.findall("./channel/item")[:limit]
            if item.findtext("link", "").startswith(("http://", "https://"))]


def parse_wikipedia(data: dict, limit: int = 8) -> list[dict[str, str]]:
    return [{"title": item["title"], "url": "https://en.wikipedia.org/wiki/" + quote(item["title"].replace(" ", "_")),
             "snippet": _clean(item.get("snippet", ""))}
            for item in data.get("query", {}).get("search", [])[:limit] if isinstance(item.get("title"), str)]


def search_subject(query: str) -> str:
    return re.sub(r"^(?:what (?:is|are|was|were)|who (?:is|was)|tell me about|look up|search (?:the web )?for)\s+",
                  "", query.strip(), flags=re.I).rstrip("?!.")


async def search(client: httpx.AsyncClient, query: str, limit: int = 8) -> dict[str, Any]:
    """Try independent providers; a blocked search engine does not mean the PC is offline."""
    query = (query or "").strip()
    if not query:
        return {"error": "No search query"}
    attempts = []

    async def attempt(name, url, parser, **kwargs):
        try:
            response = await client.get(url, headers=UA, timeout=5, follow_redirects=True, **kwargs)
            if not response.is_success:
                attempts.append(f"{name}: HTTP {response.status_code}")
                return []
            rows = parser(response)
            attempts.append(f"{name}: {len(rows)} results" if rows else f"{name}: no usable results")
            return rows
        except (httpx.HTTPError, ValueError, TypeError, AttributeError) as exc:
            attempts.append(f"{name}: {type(exc).__name__}")
            return []

    results = await attempt("DuckDuckGo", "https://html.duckduckgo.com/html/",
                            lambda r: parse_results(r.text, limit), params={"q": query})
    if results:
        return {"query": query, "results": results, "provider": "DuckDuckGo", "attempts": attempts}
    # The HTML endpoint is often challenged, and its Lite endpoint shares the same provider.
    # Independent RSS and encyclopedia APIs are more robust than retrying it indefinitely.
    bing, wiki = await asyncio.gather(
        attempt("Bing", "https://www.bing.com/search", lambda r: parse_bing_rss(r.text, limit),
                params={"q": query, "format": "rss"}),
        attempt("Wikipedia", "https://en.wikipedia.org/w/api.php", lambda r: parse_wikipedia(r.json(), min(limit, 3)),
                params={"action": "query", "list": "search", "srsearch": search_subject(query),
                        "srlimit": min(limit, 3), "format": "json"}))
    if bing or wiki:
        # Prefer general results, then add independent encyclopedia evidence.
        combined = (bing[:max(1, limit-1)] + wiki) if bing and wiki else bing or wiki
        return {"query": query, "results": combined[:limit], "provider": "Bing + Wikipedia" if bing and wiki else "Bing" if bing else "Wikipedia", "attempts": attempts}
    return {"error": "No usable live results from DuckDuckGo, Bing or Wikipedia. The internet may still be connected.",
            "unavailable": True, "attempts": attempts}


def source_search_subject(query: str) -> str:
    """Turn a location question into encyclopedia terms without inventing facts."""
    subject = search_subject(query)
    location = re.fullmatch(r"where (?:is |was )?(?:the )?(?:lost )?(?:ghost town of )?(.+?)(?: is| was)? in (.+)", subject, re.I)
    if location:
        return f"{location[1]} {location[2]}".strip()
    return re.sub(r"^where (?:is|was) ", "", subject, flags=re.I)


async def public_source_search(client: httpx.AsyncClient, query: str, *, allow_bing=True, limit=12):
    """Machine-readable public discovery, not a retry of a challenged HTML page.

    Never query a refused provider or DuckDuckGo. The browser independently
    validates and opens returned public URLs; snippets are not page reads.
    """
    async def fetch(url, params, parser):
        try:
            response = await client.get(url, params=params, timeout=6,
                                        headers={"User-Agent": "Athena/2.0 (public research)"}, follow_redirects=False)
            if response.is_success:
                return parser(response)
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            pass
        return []

    wiki = fetch("https://en.wikipedia.org/w/api.php",
                 {"action":"query","list":"search","srsearch":source_search_subject(query),
                  "srlimit":limit,"format":"json"}, lambda r: parse_wikipedia(r.json(), limit))
    if allow_bing:
        bing, encyclopedia = await asyncio.gather(
            fetch("https://www.bing.com/search", {"q":source_search_subject(query),"format":"rss"},
                  lambda r: parse_bing_rss(r.text, limit)), wiki)
    else:
        bing, encyclopedia = [], await wiki
    rows = []
    seen = set()
    for provider, matches in (("Bing RSS", bing), ("Wikipedia API", encyclopedia)):
        for row in matches:
            url = row.get("url", "")
            if url.startswith("https://") and url not in seen:
                rows.append({**row, "provider":provider})
                seen.add(url)
    return rows[:limit]


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside", "iframe"}
    BLOCK = {"p", "div", "section", "article", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "pre", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag in ("h1", "h2", "h3"):
            self.parts.append("## ")
        elif tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def extract_text(page: str) -> tuple[str, str]:
    parser = _TextExtractor()
    parser.feed(page)
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return parser.title.strip(), text.strip()


async def read_page(client: httpx.AsyncClient, url: str) -> dict[str, Any]:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        resp = await client.get(url, headers=UA, timeout=20, follow_redirects=True)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        return {"error": f"Couldn't open {url} ({exc.__class__.__name__})"}
    ctype = resp.headers.get("content-type", "")
    if "html" not in ctype and "text" not in ctype:
        return {"error": f"{url} is not a web page ({ctype or 'unknown type'})"}
    title, text = extract_text(resp.text) if "html" in ctype else ("", resp.text)
    return {"url": str(resp.url), "title": title, "content": text[:MAX_PAGE], "truncated": len(text) > MAX_PAGE}
