"""Recognize requests to watch a search before the conversational model runs."""
from dataclasses import dataclass
import re

from . import learning, research


@dataclass(frozen=True)
class Watch:
    topic: str
    edge: bool = False
    demo: str = ""

    @property
    def prompt(self):
        return "What should I research in " + ("Microsoft Edge?" if self.edge else "the visible browser?")


_PREFIX = r"^(?:(?:hey |ok )?athena[, ]+)?(?:(?:can you|could you|would you|please|i want you to) )*"
_WATCH = (r"(?:(?:i (?:want to|wanna|would like to)|i['’]d like to|can i|could i|let me) "
          r"(?:watch|see) you |show me (?:how )?(?:you |your )?)")
_EDGE = r"(?:microsoft )?edge"
_BROWSER = rf"(?:{_EDGE}|(?:a |the |your )?(?:visible )?browser)"
_SEARCH = r"(?:(?:do |doing |run |running |perform )?(?:(?:the|a|your|live|web|deep) )*(?:research(?:ing)?|search(?:ing)?|look(?:ing)? up|googl(?:e|ing)))"
_GENERIC = {"", "this", "that", "it", "that again", "it again", "again", "the same thing", "the last topic"}
_CANCEL = re.compile(r"^(?:no|nope|stop|cancel|never ?mind|nvm|forget it|thanks|thank you|don't|do not|instead|open|close|send|delete|save|create|make|write|run|launch|hey|hello|hi|yes|ok|okay)\b", re.I)


def steam_game_browse(text):
    if not isinstance(text, str) or not _safe_topic(text):
        return False
    return bool(re.match(
        _PREFIX + r"(?:scroll(?: through)?|browse|explore|look through|check out) (?:the )?(?:steam(?: store)?)(?:[ .,!]|$)",
        text.strip(), re.I) and re.search(r"\b(?:game|games|gaming)\b", text, re.I))


def browser_demo(text):
    """A supported, explicit request to demonstrate a public browser session.
    Full-match only: never reinterpret a topic, URL, or additional instruction.
    """
    if not isinstance(text, str) or len(text) > 200 or "\n" in text:
        return ""
    value = re.sub(_PREFIX, "", " ".join(text.split()), flags=re.I).strip(" .?!")
    watch = re.match(_WATCH, value, re.I)
    if watch:
        value = value[watch.end():]
    else:
        value = re.sub(r"^(?:watch|see) you ", "", value, flags=re.I)
    if re.fullmatch(r"(?:just )?(?:browse|scroll(?: through)?|explore|look around(?: on)?|look through) (?:the )?youtube(?: (?:website|homepage))?", value, re.I):
        return "youtube"
    return ""


def watch_capability(text):
    if not isinstance(text, str) or len(text) > 150 or "\n" in text:
        return False
    value = re.sub(_PREFIX, "", " ".join(text.split()), flags=re.I).strip(" .?!")
    return bool(re.fullmatch(r"(?:can i|could i|may i|let me|i want to|i wanna) (?:watch|see) you work(?: live| in real time)?", value, re.I))


def parse(text):
    if not isinstance(text,str) or not text or len(text)>400 or "\n" in text:
        return None
    if demo := browser_demo(text):
        return Watch(text.strip(), demo=demo)
    if steam_game_browse(text):
        return Watch(text.strip())
    value = re.sub(_PREFIX,""," ".join(text.split()),flags=re.I).strip(" .?!")
    # Accept common misspellings in the command without rewriting the search subject.
    value = re.sub(r"\bre(?:a?se+a?r|a?ser|saer|serar)ch\b", "research", value, flags=re.I,count=1)
    watch = re.match(_WATCH,value,re.I)
    if watch:
        value = value[watch.end():]
    begin = re.match(rf"(?:(?:open|use|on|in) )?({_BROWSER})(?: and| to|,)? ",value,re.I)
    if begin:
        value = value[begin.end():]
    search = re.match(_SEARCH+r"\b",value,re.I)
    if not search:
        return None
    rest = value[search.end():].strip(" ,:")
    browser = re.search(rf"(?:^| )(?:on|in|using|with) ({_BROWSER})(?: please)?$",rest,re.I)
    front = re.match(rf"^(?:on|in|using|with) ({_BROWSER})(?: |$)",rest,re.I)
    suffix = re.search(r" (?:so i can watch|and (?:let me watch|show me the browser))$",rest,re.I)
    if not (watch or begin or browser or front or suffix):
        return None
    if suffix:
        rest = rest[:suffix.start()]
        browser = re.search(rf"(?:^| )(?:on|in|using|with) ({_BROWSER})$",rest,re.I)
    if browser:
        rest = rest[:browser.start()]
    elif front:
        rest = rest[front.end():]
    topic = re.sub(r"^(?:about|on|for|the topic of) +","",rest.strip(" ,:"),flags=re.I)
    edge = any(m and re.fullmatch(_EDGE,m.group(1),re.I) for m in (begin,browser,front))
    return Watch("" if topic.casefold() in _GENERIC else topic,edge)


def _safe_topic(text):
    return (isinstance(text,str) and 0<len(text.strip())<=200 and "\n" not in text
            and "@" not in text and not learning.private_message(text)
            and not re.search(r"https?://|[\\\\]|\b(?:my|mine|our|address|email|phone number)\b",text,re.I))


def resolve(text, history):
    """Only reuse an immediately preceding public research question in this chat."""
    current = parse(text)
    if len(history)<3 or not all(isinstance(m,dict) for m in history[-3:]):
        return current
    previous,answer = history[-3:-1]
    if (previous.get("role")!="user" or answer.get("role")!="assistant" or previous.get("images")):
        return current
    last = previous.get("content","")
    if current is None:
        pending = parse(last)
        if (pending and not pending.topic and answer.get("content")==pending.prompt
                and _safe_topic(text) and not _CANCEL.match(text.strip())):
            return Watch(text.strip(),pending.edge)
        return None
    if current.topic or not _safe_topic(last):
        return current
    prior = parse(last)
    if prior:
        return Watch(prior.topic,current.edge or prior.edge,prior.demo)
    if research.should_lookup(last) or answer.get("was_research") is True:
        return Watch(last.strip(),current.edge)
    explicit = re.match(_PREFIX+r"(?:research|look up|search for) (.+)",last,re.I)
    if explicit:
        return Watch(explicit.group(1),current.edge)
    return current


def blocked_reason(settings,local):
    if not local:
        return "Open Athena on the PC running it to watch the browser. Remote chat cannot open a window on that PC."
    if settings.get("offline_mode"):
        return "Offline mode is on. Turn it off in Settings → Capabilities to watch live research."
    if not settings.get("tools_enabled",True):
        return "Tools are off. Enable them in Settings → Capabilities to use the browser."
    if not settings.get("web_enabled",True):
        return "Web access is off. Enable it in Settings → Capabilities to watch live research."
    if settings.get("research_mode")=="offline":
        return "Research mode is offline. Select Online in Settings → Capabilities → Research mode."
    if settings.get("research_browser_mode")=="background":
        return "Background research is selected. Choose Watch browser in Settings → Capabilities → Deep Research browser."
    if settings.get("custom_v2_protect") or settings.get("custom_v2_mode") in ("gaming","idle"):
        return "Manual performance protection is pausing the browser. Turn off manual protection and select Auto or Balanced."
    return ""
