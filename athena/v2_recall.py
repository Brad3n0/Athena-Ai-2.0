"""Explicit episodic recall of local saved chat excerpts, without model calls."""
from __future__ import annotations

import re
from datetime import datetime
from . import store

_PREFIX = re.compile(r"^\s*/recall(?:\s+([\s\S]+))?\s*$", re.I)
_NATURAL = re.compile(r"^\s*(?:what did we (?:discuss|talk about|work on)|find (?:our|my) (?:previous|past|old) (?:conversation|chat))\s+(?:about|on)\s+(.+?)[?!.]*$", re.I)


def query(text):
    if match := _PREFIX.fullmatch(text or ""):
        return (match.group(1) or "").strip()
    if match := _NATURAL.fullmatch(text or ""):
        return match.group(1).strip()
    return None


def _plain(value, limit=220):
    # Don't allow excerpts to create links, Markdown images, HTML or code blocks.
    text = " ".join(str(value or "").split())[:limit]
    return re.sub(r"([\\`*_{}\[\]()<>#!|])", r"\\\1", text)


def recall(topic, *, project_id=None):
    if not topic or len(topic) > 160:
        return "Use /recall followed by a short topic, for example: /recall GPU upgrade."
    # The existing chat search has the authoritative source data and honors
    # project scoping. No extra index, embeddings, model or cloud service.
    matches = store.search_messages(topic, limit=5, project_id=project_id)
    if not matches:
        return "I couldn't find saved conversations matching that topic. Try a shorter or more specific keyword."
    out = ["I found these excerpts in your saved chats. They are past conversation records, not independently verified facts."]
    for match in matches:
        date = ""
        try:
            date = " · " + datetime.fromtimestamp(float(match.get("updated") or 0)).strftime("%b %d, %Y")
        except (ValueError, OSError, TypeError, OverflowError):
            pass
        out.append("\n**" + _plain(match.get("title") or "Untitled chat", 100) + "**" + date)
        for hit in match.get("hits", [])[:2]:
            role = "You" if hit.get("role") == "user" else "Athena"
            out.append("- " + role + ": " + _plain(hit.get("snippet")))
    return "\n".join(out)
