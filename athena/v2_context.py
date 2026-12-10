"""Small, deterministic context helpers; no model calls or hardware changes."""
import re

_GREETING = re.compile(r"(?:(?:hey|hi|hello|yo|hiya|howdy|good morning|good afternoon|good evening)(?:[\s,]+athena)?|athena)[\s!.?]*", re.IGNORECASE)

def is_greeting(text):
    return isinstance(text, str) and bool(_GREETING.fullmatch(text.strip()))

def is_context_error(text):
    low = str(text).lower()
    return any(phrase in low for phrase in (
        "context size", "context length", "context window", "context limit",
        "exceeds the available context", "exceeds available context", "too many tokens",
        "prompt is too long", "prompt too long", "n_ctx",
    ))

def can_retry_context(text, round_index, retried, content, calls):
    # Never replay a tool round or discard already streamed answers.
    return (round_index == 0 and not retried and not content and not calls
            and is_context_error(text))


def fallback_summary(previous, messages, limit=6000):
    """Retain exact excerpts when the summarizer is unavailable."""
    lines=[]
    for m in messages:
        if not isinstance(m,dict) or m.get("role") not in ("user","assistant"):continue
        text=str(m.get("content") or "").strip()
        if text:lines.append(m["role"].title()+": "+text[:550])
    prefix=(previous or "")[:2000]
    budget=max(0,limit-len(prefix)-60)
    recent="\n".join(lines)[-budget:] if budget else ""
    return (prefix+"\nEarlier message excerpts (summary unavailable):\n"+recent).strip()[:limit]
