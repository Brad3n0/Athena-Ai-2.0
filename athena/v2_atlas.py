"""Atlas: local, read-only index of two curated public resource directories."""
from __future__ import annotations

import html
import re
import threading
import time
from urllib.parse import urlsplit

import httpx

from . import store

SOURCES = {
    "Awesome": "https://raw.githubusercontent.com/sindresorhus/awesome/main/readme.md",
    "Secret Knowledge": "https://raw.githubusercontent.com/trimstray/the-book-of-secret-knowledge/master/README.md",
}
CACHE = store.DATA_DIR / "atlas.json"
MAX_BYTES = 1_000_000
MAX_ENTRIES = 2500
_lock = threading.Lock()
_MD = re.compile(r"\[([^\[\]\n]{1,160})\]\((https://[^\s)<>]+)\)")
_HTML = re.compile(r'<a\s+href="(https://[^"<> ]+)"[^>]*>(.*?)</a>', re.I)
_WORDS = re.compile(r"[a-z0-9]{2,}")
_STOP = set("the and for with this that find show some best tools resources atlas about from help me a an to of in on is it".split())


def _plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", text)).split())[:160]


def safe_url(url):
    if len(url) > 500 or any(ord(c) < 33 or c in '<>\\' for c in url):
        return False
    try:
        u = urlsplit(url)
        return bool(u.scheme == "https" and u.hostname and not u.username and not u.password
                    and u.port in (None, 443))
    except ValueError:
        return False


def parse(source, markdown):
    """Extract titles and links only. Ignore fenced code, shell recipes and HTML scripts."""
    if source not in SOURCES:
        raise ValueError("Unknown Atlas source")
    section = ""
    fenced = False
    blocked = False
    result = []
    seen = set()
    for line in markdown.splitlines():
        line = line.strip()
        if line.startswith(("~~~", "\x60\x60\x60")):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = re.match(r"^(#{2,6})\s+(.+)", line)
        if heading:
            level = len(heading[1])
            section = _plain(heading[2].split("[")[0].replace("&nbsp;", " "))
            if level <= 4:
                blocked = bool(re.search(r"shell (?:one-liners|tricks|functions)|hacking/penetration|contents|contributors|rss feed|contributing", section, re.I))
            continue
        if blocked or not section or "<script" in line.lower():
            continue
        pairs = _MD.findall(line) if re.match(r"^[-*]\s", line) else []
        pairs += [(title, url) for url, title in _HTML.findall(line) if line.startswith("&nbsp;")]
        for title, url in pairs:
            title, url = _plain(title), html.unescape(url)
            if not title or not safe_url(url) or url in seen:
                continue
            seen.add(url)
            result.append({"title": title, "url": url, "category": section, "source": source})
            if len(result) >= MAX_ENTRIES:
                return result
    return result


def _read():
    value = store._read(CACHE, {})
    return value if isinstance(value, dict) else {}


def status():
    data = _read()
    return {"sources": [{"name": name, "count": len(data.get(name, {}).get("items", [])),
                         "updated": data.get(name, {}).get("updated")}
                        for name in SOURCES]}


def _terms(text):
    return set(_WORDS.findall(str(text).lower()[:500])) - _STOP


def search(query, limit=8):
    if not store.get_settings().get("library_enabled", True):
        return []
    words = _terms(query)
    if not words:
        return []
    hits = []
    for name, source in _read().items():
        if name not in SOURCES:
            continue
        for item in source.get("items", [])[:MAX_ENTRIES]:
            if not safe_url(item.get("url", "")):
                continue
            title = _terms(item.get("title", ""))
            category = _terms(item.get("category", ""))
            matched = words & (title | category)
            if not matched:
                continue
            score = (4 * len(words & title) + len(words & category)) / len(words)
            hits.append((score, item["title"].lower(), item))
    hits.sort(key=lambda hit: (-hit[0], hit[1]))
    return [hit[2] for hit in hits[:max(0, min(int(limit), 12))]]


def _allowed():
    from . import v2_service
    settings = store.get_settings()
    if settings.get("offline_mode") or not settings.get("web_enabled", True) or not settings.get("library_enabled", True):
        return "Enable web access and the knowledge library before refreshing Atlas."
    if (settings.get("custom_v2_pause_background") or any(v2_service.protection())
            or v2_service.voice_active() or v2_service.background_busy()):
        return "Atlas refresh is paused by GameGuard or another active task."
    return ""


def _download(client, url, allowed):
    with client.stream("GET", url, headers={"Accept": "text/plain", "Accept-Encoding": "identity"}) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_bytes(chunk_size=16384):
            if reason := allowed():
                raise RuntimeError(reason)
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("Source exceeds Atlas download limit")
    return data.decode("utf-8", errors="replace")


def refresh():
    """Explicit refresh only; preserve last good cache on partial failures."""
    if reason := _allowed():
        return {"error": reason, **status()}
    if not _lock.acquire(blocking=False):
        return {"error": "Atlas is already refreshing.", **status()}
    try:
        data = _read()
        errors = {}
        updated = []
        with httpx.Client(timeout=httpx.Timeout(12, connect=5), follow_redirects=False, trust_env=False) as client:
            for name, url in SOURCES.items():
                if reason := _allowed():
                    errors[name] = reason
                    continue
                try:
                    items = parse(name, _download(client, url, _allowed))
                    if not items:
                        raise ValueError("No resource links found; keeping previous index")
                    if reason := _allowed():
                        raise RuntimeError(reason)
                    data[name] = {"items": items, "updated": time.time()}
                    store._write(CACHE, data)
                    updated.append(name)
                except (httpx.HTTPError, OSError, ValueError, RuntimeError) as exc:
                    errors[name] = str(exc)[:200]
        return {"updated": updated, "errors": errors, **status()}
    finally:
        _lock.release()


def clear():
    if not _lock.acquire(blocking=False):
        return False
    try:
        CACHE.unlink(missing_ok=True)
        return True
    finally:
        _lock.release()
