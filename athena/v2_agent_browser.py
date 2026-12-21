"""Bounded, observable browsing assignments. One isolated shared browser.

Specific public discovery tasks have separate query lanes. Neither a model nor
a page may choose arbitrary navigation targets, execute scripts, or sign in.
"""
from dataclasses import dataclass
import re

from . import research_intent


@dataclass(frozen=True)
class Explore:
    site: str
    queries: tuple[str, ...]
    label: str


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
    if re.fullmatch(r"(?:explore|browse|scroll(?: through)?|look around(?: on)?|look through) (?:the )?(?:internet|web)", clean, re.I):
        return Explore("web", ("space exploration", "computer graphics", "marine biology", "architecture", "renewable energy", "photography"), "public web")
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


def markdown_title(title):
    return re.sub(r"[\[\]<>*_`\r\n]", " ", str(title))[:150].strip()
