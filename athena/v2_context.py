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


def reasoning_level(requested, text, *, complex_context=False):
    """Classify locally without a second model call. Legacy Normal becomes Auto."""
    if requested in ("quick", "cognition", "deep"):
        return requested
    if complex_context:
        return "deep"
    text = str(text or "").strip()
    if re.search(r"\b(?:step by step|think (?:harder|deeply|carefully)|debug|troubleshoot|prove|research|compare and contrast|analyze in detail|design an architecture|write (?:a |the )?(?:program|script|code)|create (?:a |the )?(?:presentation|powerpoint|spreadsheet))\b", text, re.I) or len(text) > 1200 or text.count("\n") > 12:
        return "deep"
    if is_greeting(text) or re.fullmatch(r"(?:thanks|thank you|goodbye|bye|how are you)[.!? ]*", text, re.I):
        return "quick"
    if re.fullmatch(r"(?:what is |calculate )?[-+]?\d+(?:\.\d+)?\s*[+\-*/×÷]\s*[-+]?\d+(?:\.\d+)?[? ]*", text, re.I):
        return "quick"
    if len(text) <= 90 and re.fullmatch(r"(?:define|what does)\s+[\w -]{1,50}(?:\s+mean)?[?.!]?", text, re.I):
        # Ambiguous personal/current references keep ordinary context and tools.
        if not re.search(r"\b(?:my|our|this|that|it|today|latest|current)\b", text, re.I):
            return "quick"
    return "cognition"


def standalone_reflex(text):
    """Only discard older context for unmistakably standalone greetings or arithmetic."""
    text=str(text or "").strip()
    return is_greeting(text) or bool(re.fullmatch(r"(?:what is |calculate )?[-+]?\d+(?:\.\d+)?\s*[+\-*/×÷]\s*[-+]?\d+(?:\.\d+)?[? ]*",text,re.I))
