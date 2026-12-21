"""Bounded, observable browsing assignments. One isolated shared browser.

Specific public discovery tasks have separate query lanes. Neither a model nor
a page may choose arbitrary navigation targets, execute scripts, or sign in.
"""
from dataclasses import dataclass
import re

from . import research_intent


_GENRES = "action|adventure|puzzle|racing|roleplay|rpg|strategy|simulation|simulator|survival|sports|platformer|horror"
_GAME_WORDS = r"(?:some |a few |a |the )?(?:good |best |fun |new |popular )?"
_BROWSE = r"(?:browse|explore|scroll(?: through)?|look around(?: on)?|look through|check out)"
_FIND = r"(?:find(?: me)?|recommend|look for|search(?: for)?|show me)"


def _games(site, genre=None):
    genre = (genre or "popular").lower()
    label = f"{site.capitalize()} {genre} games"
    if site == "steam":
        queries = tuple(f"{genre} {tail}".strip() for tail in ("", "multiplayer", "cooperative", "single player", "indie", "fast paced"))
    elif genre == "popular":
        queries = tuple(f"Roblox {kind} games" for kind in ("popular", "action", "adventure", "racing", "simulation", "strategy"))
    else:
        queries = tuple(f"Roblox {genre} games {tail}".strip() for tail in ("", "multiplayer", "beginner friendly", "cooperative", "popular", "fast paced"))
    return Explore(site, queries, label)


def _safe_search_topic(topic):
    # Only user-supplied, public search text; no account actions, navigation URLs,
    # private identifiers or multi-command requests. Page content never sets this.
    return (research_intent._safe_topic(topic) and len(topic) <= 120
            and not re.search(r"[/:@\\;]|\b(?:login|log in|sign in|password|account|inbox|private|credentials|download|install|buy|purchase|send|delete|upload|execute|run command|click|open links?|enter|submit|and then)\b", topic, re.I))


@dataclass(frozen=True)
class Explore:
    site: str
    queries: tuple[str, ...]
    label: str
    lane_sites: tuple[str, ...] = ()


def parse(text, *, team=False):
    if not isinstance(text, str) or len(text) > 240 or "\n" in text:
        return None
    clean = re.sub(research_intent._PREFIX, "", " ".join(text.split()), flags=re.I).strip(" .?!")
    watch = re.match(research_intent._WATCH, clean, re.I)
    if watch:
        clean = clean[watch.end():]
    clean = re.sub(r"^(?:(?:watch|see) you |just |(?:the )?agents (?:to )?)+", "", clean, flags=re.I)
    clean = re.sub(r" (?:so i can watch|and let me watch)$", "", clean, flags=re.I)
    if research_intent.browser_demo(text) or re.fullmatch(r"(?:explore|browse|scroll(?: through)?|look around(?: on)?|look through) (?:the )?youtube(?: (?:site|website|homepage))?", clean, re.I):
        return Explore("youtube", ("PC gaming tips", "science space exploration", "technology explained", "wildlife nature documentary", "woodworking projects", "history educational documentary"), "YouTube")
    # A natural curiosity request stays bounded to a few independent public lanes.
    if re.fullmatch(r"(?:explore|browse|scroll(?: through)?|look around(?: on)?|look through) (?:the )?(?:internet|web)(?: for (?:a (?:couple of |few )?minutes?|a couple minutes|[1-3] minutes?))?(?: and (?:tell me what you found|give me (?:a |a little |a quick )?(?:rundown|summary)(?: of what you (?:saw|found))?))?", clean, re.I):
        return Explore("web", ("space exploration", "technology explained", "indie", "Roblox action games", "marine biology", "science documentary"), "public web",
                       ("web", "youtube", "steam", "roblox", "web", "youtube"))
    # A site name followed by a purpose is a browsing request, not model-only
    # planning. Accept the actual screenshot command, singular/plural, and
    # natural intent connectors ("to find", "and find", "for").
    m = re.fullmatch(
        rf"{_BROWSE} (?:the )?(roblox|steam)(?: website| store)? "
        rf"(?:(?:to|and) {_FIND} |for ){_GAME_WORDS}(?:({_GENRES}) )?games?"
        r"(?: to (?:play|check out|try))?", clean, re.I)
    if m:
        return _games(m[1].lower(), m[2])
    m = re.fullmatch(
        rf"{_FIND} {_GAME_WORDS}(?:(roblox|steam) )?(?:({_GENRES}) )?games?"
        r"(?: (?:on|in) (roblox|steam))?(?: to (?:play|check out|try))?", clean, re.I)
    if m and (m[1] or m[3]) and (not m[1] or not m[3] or m[1].lower() == m[3].lower()):
        return _games((m[1] or m[3]).lower(), m[2])
    # Search the named site using only the public topic typed by the user.
    m = re.fullmatch(
        rf"{_BROWSE} (?:the )?(youtube|roblox|steam)(?: website| store)? "
        rf"(?:(?:to|and) {_FIND} |for )(.+)", clean, re.I)
    if not m:
        m = re.fullmatch(
            r"(?:search(?: on)?|look up) (youtube|roblox|steam)(?: website| store)? (?:for )?(.+)", clean, re.I)
    if m and _safe_search_topic(m[2]):
        site, topic = m[1].lower(), m[2].strip()
        query = f"Roblox {topic} games" if site == "roblox" else topic
        return Explore(site, (query,), f"{m[1].capitalize()} · {topic}")
    # Explicit team browser searches can visit real public web search results,
    # not just the fixed curiosity lanes. No arbitrary URL or personal profile.
    m = re.fullmatch(
        rf"(?:{_BROWSE}|search) (?:the )?(?:internet|web|browser)(?: (?:to|and) {_FIND}| for) (.+)",
        clean, re.I)
    if team and m and _safe_search_topic(m[1]):
        return Explore("public", (m[1].strip(),), m[1].strip())
    # Strict action/genre patterns only. No arbitrary destinations or additional instructions.
    m = re.fullmatch(r"(?:find(?: me)?|recommend|look for|search(?: for)?|show me) (?:some |a few |a |the )?(?:good |best |fun |new |popular )?(?:roblox )?(?:(action|adventure|puzzle|racing|roleplay|rpg|strategy|simulation|simulator|survival|sports|platformer|horror) )?(?:roblox )?games(?: (?:on|in) roblox)?(?: to (?:play|check out|try))?", clean, re.I)
    if m and re.search(r"\broblox\b", clean, re.I):
        genre = (m[1] or "popular").lower()
        return Explore("roblox", tuple(f"Roblox {genre} games {tail}".strip() for tail in ("", "multiplayer", "beginner friendly", "cooperative", "popular", "fast paced")), f"Roblox {genre} games")
    if re.fullmatch(r"(?:browse|explore|scroll(?: through)?|look through) (?:the )?roblox(?: (?:games|website))?", clean, re.I):
        return Explore("roblox", ("Roblox action games", "Roblox adventure games", "Roblox racing games", "Roblox puzzle games", "Roblox simulation games", "Roblox strategy games"), "Roblox games")
    if research_intent.steam_game_browse(clean) and re.fullmatch(r"(?:browse|explore|scroll(?: through)?|look through|check out) (?:the )?steam(?: store)?(?: and (?:find(?: me)?|recommend) (?:a |some )?(?:good |fun |new |popular )?games?(?: to (?:play|check out|try))?)?", clean, re.I):
        return Explore("steam", ("action", "adventure", "strategy", "simulation", "racing", "indie"), "Steam games")
    return None


def query_for(plan, index):
    return plan.queries[index % len(plan.queries)]


def site_for(plan, index):
    return plan.lane_sites[index % len(plan.lane_sites)] if plan.lane_sites else plan.site


def markdown_title(title):
    return re.sub(r"[\[\]<>*_`\r\n]", " ", str(title))[:150].strip()
