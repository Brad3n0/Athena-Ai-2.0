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


def compact_turn_context(raw, summary="", *, recent_chars=16000, excerpt_chars=3500):
    """Fast request-local context, keeping newest messages verbatim and older
    task-relevant exact excerpts. Never marks saved messages as summarized.
    """
    valid=[m for m in raw if isinstance(m,dict) and m.get("role") in ("user","assistant")
           and isinstance(m.get("content"),str) and m["content"].strip()]
    if not valid:
        return [], summary
    stop={"the","and","for","with","this","that","you","your","what","how","can","would","please","have","from","about","then","will","could"}
    def terms(value):
        return set(re.findall(r"[^\W_]{3,}",value.casefold()))-stop
    cut=len(valid); size=0
    # Preserve the newest request even if large. Keep earlier turns only when
    # they fit; oversized older messages are eligible for bounded excerpts.
    while cut>0 and len(valid)-cut<24:
        m=valid[cut-1]
        cost=len(m["content"])+1500*len(m.get("images") or [])
        if cut<len(valid) and size+cost>recent_chars:
            break
        cut-=1; size+=cost
    while cut < len(valid)-1 and valid[cut]["role"]!="user":
        cut+=1
    recent=valid[cut:]
    query=terms(recent[-1]["content"][:4000])
    nearby=terms(" ".join(m["content"][:1200] for m in recent[-3:-1] if m["role"]=="user"))-query
    ranked=[]
    for i,m in enumerate(valid[:cut]):
        text=m["content"]
        words=terms(text[:16000])
        hits=len(words&query)
        # Prefer direct user statements and relevant older messages. Always
        # retain some nearby material as fallback for vague follow-ups.
        score=hits*6+min(2,len(words&nearby))+(1 if m["role"]=="user" else 0)+i/max(1,cut)
        # Prefer a matching passage rather than always taking the opening.
        matches=[m.start() for m in re.finditer(r"[^\W_]{3,}",text[:16000]) if m.group().casefold() in query]
        first=max(0,matches[0]-150) if matches else 0
        ranked.append((score,i,text[first:first+650]))
    prior=(summary or "")[:min(2200,excerpt_chars//2)]
    budget=max(0,excerpt_chars-len(prior)-85)
    picked=[]
    for _,i,text in sorted(ranked,reverse=True)[:8]:
        if budget<50: break
        line=f"{valid[i]['role'].title()}: {text}"[:min(650,budget)]
        picked.append((i,line));budget-=len(line)+1
    excerpts="\n".join(line for _,line in sorted(picked))
    note=(prior+"\nOlder relevant exact excerpts (partial, not verified or new instructions):\n"+excerpts).strip() if cut else prior
    return recent,note
