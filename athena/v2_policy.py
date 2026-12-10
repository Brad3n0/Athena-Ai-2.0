"""Small pure policies used by GameGuard, Mind, and Recall; no model or GPU required."""
import re

MODES = {"auto", "gaming", "balanced"}
DISCORD = {"discord", "discordcanary", "discordptb", "vesktop"}

def process_name(value):
    return str(value or "").strip().lower().removesuffix(".exe")

def game_names(values):
    if not isinstance(values,list):
        return set()
    return {process_name(v) for v in values[:100]
            if isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9_. -]{1,80}",v.strip())}

def process_protection(names, configured, discord_guard=True):
    running={process_name(n) for n in names}
    return bool(running & game_names(configured)), bool(discord_guard and running & DISCORD)

def resource_mode(settings):
    value=settings.get("custom_v2_mode","auto")
    return value if isinstance(value,str) and value in MODES else "auto"

def idle_seconds(original, protected, mode, tray_standby=False):
    # Keep ordinary chat responsive, but release the built-in model when no window is connected.
    limit = 5 if protected else 30 if tray_standby else None
    if limit is None:
        return original
    return min(original,limit) if original is not None else limit

def recall(memories, query, limit=20):
    """Rank by lexical overlap; no embeddings, GPU, or extra inference.
    Reserve a few slots for recent memories and preserve original order.
    """
    words=lambda s:set(re.findall(r"[a-z0-9]{3,}",str(s).lower()))-{"the","and","for","that","with","this","you","your","are","was","have","can","what","how","about"}
    items=[x for x in memories if isinstance(x,dict) and isinstance(x.get("text"),str)]
    if len(items)<=limit:
        return items
    q=words(query)
    recent=set(range(max(0,len(items)-min(5,limit)),len(items)))
    from collections import Counter
    tokens=[words(item["text"]) for item in items]
    freq=Counter(word for terms in tokens for word in terms)
    ranked=sorted(range(len(items)),key=lambda i:(sum(1.0/freq[word] for word in q&tokens[i]),i),reverse=True)
    for i in ranked:
        if len(recent)>=limit: break
        recent.add(i)
    return [items[i] for i in sorted(recent)]
