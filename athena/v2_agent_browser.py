"""Bounded, observable browsing assignments and independent discovery strategies.

Specific public discovery tasks have separate query lanes. Neither a model nor
a page may choose arbitrary navigation targets, execute scripts, or sign in.
"""
from collections import OrderedDict
from dataclasses import dataclass
import random
import re
import threading

from . import research_intent


_GENRES = "action|adventure|puzzle|racing|roleplay|rpg|strategy|simulation|simulator|survival|sports|platformer|horror"
YOUTUBE_TOPICS = (
    "PC gaming tips", "science space exploration", "technology explained",
    "wildlife nature documentary", "woodworking projects", "history educational documentary",
    "indie game development", "robotics engineering", "ocean exploration",
    "creative photography techniques", "computer hardware comparisons", "architecture explained",
    "astronomy discoveries", "music production basics", "how animation works", "cooking techniques",
)
ROBLOX_GENRES = ("popular","action","adventure","racing","simulation","strategy","puzzle","roleplay","survival","platformer","sports","horror")
STEAM_GENRES = ("action","adventure","strategy","simulation","racing","indie","puzzle","survival","roleplaying","platformer","cooperative","city building")
_GAME_WORDS = r"(?:some |a few |a |the )?(?:good |best |fun |new |popular )?"
_BROWSE = r"(?:browse|explore|scroll(?: through)?|look around(?: on)?|look through|check out)"
_FIND = r"(?:find(?: me)?|recommend|look for|search(?: for)?|show me)"


def _games(site, genre=None):
    genre = (genre or "popular").lower()
    label = f"{site.capitalize()} {genre} games"
    if site == "steam" and genre == "popular":
        queries = STEAM_GENRES
    elif site == "steam":
        queries = tuple(f"{genre} {tail}".strip() for tail in ("", "multiplayer", "cooperative", "single player", "indie", "fast paced", "story rich", "exploration", "beginner friendly", "local co-op"))
    elif genre == "popular":
        queries = tuple(f"Roblox {kind} games" for kind in ROBLOX_GENRES)
    else:
        queries = tuple(f"Roblox {genre} games {tail}".strip() for tail in ("", "multiplayer", "beginner friendly", "cooperative", "popular", "fast paced", "single player", "exploration", "casual", "challenge"))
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
        return Explore("youtube", YOUTUBE_TOPICS, "YouTube")
    # A natural curiosity request stays bounded to a few independent public lanes.
    if re.fullmatch(r"(?:explore|browse|scroll(?: through)?|look around(?: on)?|look through) (?:the )?(?:internet|web)(?: for (?:a (?:couple of |few )?minutes?|a couple minutes|[1-3] minutes?))?(?: and (?:tell me what you found|give me (?:a |a little |a quick )?(?:rundown|summary)(?: of what you (?:saw|found))?))?", clean, re.I):
        return Explore("web", ("space exploration", "technology explained", "indie", "Roblox action games", "marine biology", "science documentary",
                        "architecture", "game development", "puzzle", "Roblox adventure games", "astronomy", "wildlife documentary",
                        "robotics", "creative photography", "strategy", "Roblox racing games"), "public web",
                       ("web", "youtube", "steam", "roblox", "web", "youtube", "web", "youtube", "steam", "roblox", "web", "youtube",
                        "web", "youtube", "steam", "roblox"))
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
        return Explore("roblox", tuple(f"Roblox {genre} games {tail}".strip() for tail in ("", "multiplayer", "beginner friendly", "cooperative", "popular", "fast paced", "single player", "exploration", "casual", "challenge")), f"Roblox {genre} games")
    if re.fullmatch(r"(?:browse|explore|scroll(?: through)?|look through) (?:the )?roblox(?: (?:games|website))?", clean, re.I):
        return Explore("roblox", tuple(f"Roblox {genre} games" for genre in ROBLOX_GENRES), "Roblox games")
    if research_intent.steam_game_browse(clean) and re.fullmatch(r"(?:browse|explore|scroll(?: through)?|look through|check out) (?:the )?steam(?: store)?(?: and (?:find(?: me)?|recommend) (?:a |some )?(?:good |fun |new |popular )?games?(?: to (?:play|check out|try))?)?", clean, re.I):
        return Explore("steam", STEAM_GENRES, "Steam games")
    # A team asked to investigate a public fact should not depend on a
    # local model volunteering a browser tool call. Reuse the independent
    # browser workflow for natural research questions, not local tasks.
    if team:
        question = re.fullmatch(
            r"(?:find out )?((?:where|what|who|when|why|how|whether) "
            r"[^\n]+)", clean, re.I)
        explicit = re.fullmatch(
            r"(?:research(?: online)?(?: about| on)?|look up(?: online)?|"
            r"search(?: online)? for|tell me about) (.+)", clean, re.I)
        topic = (question or explicit)
        if topic:
            query = topic[1].strip()
            # No private context, arbitrary destinations, arithmetic, code
            # or project instructions. Keep the original public topic intact.
            if (_safe_search_topic(query) and re.search(r"[a-z]", query, re.I)
                    and not re.search(
                        r"[=+*<>\[\]{}]|\b(?:me|your|yours|you|we|this|that|these|those|"
                        r"local files?|workspace|project files?|source code|the bug|"
                        r"the answer|the result)\b", query, re.I)):
                return Explore("public", (query,), query)
    return None


def query_for(plan, index):
    return plan.queries[index % len(plan.queries)]


def site_for(plan, index):
    return plan.lane_sites[index % len(plan.lane_sites)] if plan.lane_sites else plan.site


@dataclass(frozen=True)
class Strategy:
    name: str
    goal: str
    search_scrolls: int
    detail_scrolls: int
    inspect_alternatives: int
    preference: str


STRATEGIES = (
    Strategy("Focused scan", "Find a strong match near the top of the results", 1, 1, 0, "top"),
    Strategy("Deep discovery", "Look farther down for overlooked relevant listings", 3, 2, 0, "deep"),
    Strategy("Compare results", "Inspect another real candidate before choosing", 1, 1, 1, "compare"),
    Strategy("Fresh perspective", "Favor relevant listings not seen on recent runs", 2, 2, 0, "fresh"),
)


@dataclass(frozen=True)
class BrowserAssignment:
    site: str
    query: str
    strategy: Strategy
    engine_offset: int
    seed: int


class ExplorationMemory:
    """Small in-process rotation cache; no disk history, profiles, or user accounts."""

    def __init__(self):
        self.lock = threading.Lock()
        self.queries = OrderedDict()
        self.results = {}

    def assignments(self, plan, count, rng=None):
        rng = rng or random.SystemRandom()
        pool = list(dict.fromkeys((site_for(plan, i), query) for i, query in enumerate(plan.queries)))
        if not pool:
            raise ValueError("No public browsing assignments are available")
        key = (plan.site, plan.label)
        with self.lock:
            history = self.queries.get(key, ())
            ages = {pair: i for i, pair in enumerate(history)}
            rng.shuffle(pool)
            # Least recently chosen public queries first; exact user topics stay exact.
            pool.sort(key=lambda pair: ages.get(pair, -1))
            if plan.lane_sites:
                # Cover different sites before giving a second assignment to one site.
                site_order = list(dict.fromkeys(plan.lane_sites))
                chosen = [next(pair for pair in pool if pair[0] == site) for site in site_order]
                pool = chosen + [pair for pair in pool if pair not in chosen]
            selected = [pool[i % len(pool)] for i in range(count)]
            updated = list(dict.fromkeys([pair for pair in history if pair not in selected] + selected))
            self.queries[key] = tuple(updated[-32:])
            self.queries.move_to_end(key)
            while len(self.queries) > 24:
                self.queries.popitem(last=False)
        return [BrowserAssignment(site, query, STRATEGIES[i % len(STRATEGIES)], i % 2, rng.randrange(2**32))
                for i, (site, query) in enumerate(selected)]

    def recent(self, site):
        with self.lock:
            return frozenset(self.results.get(site, ()))

    def remember(self, site, identity):
        with self.lock:
            rows = self.results.setdefault(site, OrderedDict())
            rows[identity] = None
            rows.move_to_end(identity)
            while len(rows) > 128:
                rows.popitem(last=False)


EXPLORATION_MEMORY = ExplorationMemory()


_WORDS = re.compile(r"[a-z0-9]{2,}", re.I)
_STOP_WORDS = frozenset("a an the on of in for to and with how what are is games game roblox steam youtube video videos".split())

_PUBLIC_STOP = _STOP_WORDS | frozenset(
    "where when who why whether was were be been it find out about research search online "
    "tell me please good best new latest most popular reviews review information details "
    "located location exact".split())


def _public_terms(value):
    from urllib.parse import unquote
    tokens = re.findall(r"[^\W_]+", unquote(str(value)).casefold(), re.UNICODE)
    # Singular/plural variants, but no substring matches (e.g. Ghost != Croom).
    return {t[:-1] if len(t)>4 and t.endswith("s") and not t.endswith("ss") else t
            for t in tokens if len(t)>1 and t not in _PUBLIC_STOP}


def public_topic_matches(query, evidence, *, final=False):
    """Conservative lexical evidence gate. Location requests require the named place;
    a read page must also establish the requested region. Other topics need most
    meaningful query terms; diversity never overrides relevance.
    """
    from .web import source_search_subject
    location = re.fullmatch(r"where (?:is |was )?(?:the )?(?:lost )?(?:ghost town of )?(.+?)(?: is| was)? in (.+)", query.strip(), re.I)
    observed = _public_terms(evidence)
    if location:
        place = _public_terms(location[1])
        region = _public_terms(location[2])
        return bool(place and place <= observed and (not final or region <= observed))
    named_town = re.search(r"\bghost town of (.+?)(?: is| was)?$", query.strip(), re.I)
    if named_town:
        place = _public_terms(named_town[1])
        return bool(place and place <= observed)
    terms = _public_terms(source_search_subject(query))
    if not terms:
        return False
    required = len(terms) if len(terms)<=2 else (2*len(terms)+2)//3
    return len(terms & observed) >= required


def public_excerpt(query, content):
    """Pick a short observed passage with topic words instead of menu text."""
    from .web import source_search_subject
    terms = _public_terms(source_search_subject(query))
    parts = [p.strip() for p in re.split(r"[\n]+|(?<=[.!?])\s+", content) if len(p.strip()) >= 20]
    if not parts:
        return content[:260]
    best = max(parts,key=lambda p: len(terms & _public_terms(p)))
    return best[:260]


def order_candidates(candidates, query, assignment, recently_seen):
    """Rank only actual validated page anchors. Preserve the user's topic, then
    prefer new candidates. No external model, arbitrary URL, or fake action."""
    if not assignment or not candidates:
        return candidates
    terms = set(_WORDS.findall(query.lower())) - _STOP_WORDS
    overlaps = [len(terms.intersection(_WORDS.findall(row[2].lower()))) for row in candidates]
    any_relevant = max(overlaps, default=0) > 0
    rng = random.Random(assignment.seed)
    jitter = [rng.random() for _ in candidates]
    mode = assignment.strategy.preference
    def score(i):
        row = candidates[i]
        overlap = overlaps[i]
        # Unseen but unrelated titles never outrank results that actually match.
        relevant = bool(overlap) if any_relevant else True
        new = row[3] not in recently_seen
        if mode == "deep":
            preference = -abs(i - int((len(candidates)-1)*.65))
        elif mode == "compare":
            preference = -i
        elif mode == "fresh":
            preference = jitter[i]
        else:
            preference = -i
        return (relevant, new, overlap, preference, jitter[i])
    return [candidates[i] for i in sorted(range(len(candidates)),key=score,reverse=True)]


def markdown_title(title):
    return re.sub(r"[\[\]<>*_`\r\n]", " ", str(title))[:150].strip()

