"""Bounded, local reply repetition checks; no additional model needed."""
import re
from difflib import SequenceMatcher

REPEAT_REQUEST = re.compile(r"\b(?:repeat|say (?:that|it|this) again|same (?:answer|reply)|copy (?:that|it|this)|verbatim|quote|recite)\b", re.I)

def normalized(text):
    return " ".join(re.findall(r"\w+", str(text or "")[:6000].casefold()))

def candidates(history, latest):
    """Don't interfere with requested repetition or resubmitting the same question."""
    if REPEAT_REQUEST.search(latest or ""):
        return []
    earlier = list(history[:-1])
    previous_user = next((m.get("content","") for m in reversed(earlier) if m.get("role")=="user"), "")
    if normalized(previous_user) == normalized(latest):
        return []
    result = []
    for m in reversed(earlier):
        if m.get("role") != "assistant":
            continue
        text = str(m.get("content") or "")
        key = normalized(text)
        if len(key) >= 80 and len(key.split()) >= 14 and "\x60\x60\x60" not in text and key not in result:
            result.append(key)
        if len(result) >= 3:
            break
    return result

def hold_prefix(text, previous):
    """Delay a copied prefix, but release fresh replies as soon as they diverge."""
    if not previous or len(text) > 6000:
        return False
    key = normalized(text)
    return any(p.startswith(key) or key.startswith(p) and len(key) <= len(p)+12 for p in previous)

def repeated(text, previous):
    key = normalized(text)
    if len(key) < 80:
        return False
    for p in previous:
        if key == p:
            return True
        if min(len(key),len(p))/max(len(key),len(p)) >= .82:
            if SequenceMatcher(None,key,p,autojunk=True).ratio() >= .92:
                return True
    return False

def retry_messages(messages, previous):
    """Remove copied assistant examples only in this retry; keep every user message."""
    result = []
    for m in messages:
        if m.get("role") == "assistant" and not m.get("tool_calls") and repeated(m.get("content",""),previous):
            result.append({**m,"content":"[Earlier assistant reply omitted to avoid repeating it.]"})
        else:
            result.append(m)
    # Keep the newest user message last.
    result.insert(max(1,len(result)-1),{"role":"system","content":"Your last attempt repeated an earlier answer or looped. Respond to the latest user message in fresh wording. Do not continue or restate your previous reply. No unsolicited closing question."})
    return result
