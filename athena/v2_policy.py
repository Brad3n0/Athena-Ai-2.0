"""Small pure policies used by GameGuard, Mind, and Recall; no model or GPU required."""
import re

MODES = {"auto", "gaming", "balanced", "idle"}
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
    limit = 5 if protected else 30 if tray_standby or mode == "idle" else None
    if limit is None:
        return original
    return min(original,limit) if original is not None else limit

def recall(memories, query, limit=20):
    """Retrieve only matching saved facts; broad explicit recall can include recent facts."""
    def words(value):
        import unicodedata
        text=unicodedata.normalize("NFKD",str(value).casefold())
        text="".join(c for c in text if not unicodedata.combining(c))
        text=text.replace("favourite","favorite").replace("colour","color")
        terms=set(re.findall(r"[^\W_]{3,}|\b(?:pc|ai|tv|vr|os)\b",text))
        return terms-{"the","and","for","that","with","this","you","your","are","was","have","can","what","how","about","from","remember","know","tell","please","could","would","should","user","said"}
    items=[x for x in memories if isinstance(x,dict) and isinstance(x.get("text"),str)]
    if limit<=0 or not items:
        return []
    q=words(query)
    if re.search(r"\b(?:what do you (?:know|remember) about me|what have you remembered|list (?:my |your )?(?:saved )?memories|what do you remember about (?:my life|me))\b",str(query),re.I):
        return items[-limit:]
    if not q:
        return []
    from collections import Counter
    tokens=[words(item["text"]) for item in items]
    freq=Counter(word for terms in tokens for word in terms)
    ranked=sorted((i for i in range(len(items)) if q&tokens[i]),
                  key=lambda i:(sum(1.0/freq[word] for word in q&tokens[i]),i),reverse=True)
    return [items[i] for i in sorted(ranked[:limit])]
