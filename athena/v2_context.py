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
