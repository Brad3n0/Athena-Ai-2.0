"""Request-local tool replay protection and strict model-stream validation.

This is not a permission grant or persistent exactly-once transaction: a user can
explicitly request an action again on a new turn. Unknown operations are treated
as potentially mutating rather than replayed.
"""
from __future__ import annotations

import hashlib
import json
import re

# Only these clearly read-only actions may be repeated during the same turn.
READ_ONLY = frozenset({
    "get_current_datetime", "calculate", "list_tasks", "search_chats",
    "list_folder", "read_file", "find_files", "preview_organize", "list_reminders",
    "flashcard_decks", "web_search", "search_atlas", "read_webpage", "get_weather",
    "get_clipboard", "look_at_screen", "search_documents", "list_home_devices",
    "pc_status", "sports_games", "sports_team", "sports_player", "sports_standings",
    "list_contacts", "list_routines", "studio_status", "assistant_status",
    "project_tree", "read_code", "search_code", "screenshot_page", "check_athena",
})
MAX_ACTIONS = 40
MAX_CALLS_PER_ROUND = 20


def project_tool_allowed(settings, local, name):
    return bool(local and settings.get("code_enabled",True) and settings.get("files_enabled",True)
                and not (settings.get("offline_mode") and name in {"upload_to_github","save_self_changes"}))

class ProtocolError(ValueError):
    pass


def decode_line(line):
    try:
        chunk = json.loads(line)
    except (ValueError, RecursionError) as exc:
        raise ProtocolError("invalid JSON") from exc
    if not isinstance(chunk, dict):
        raise ProtocolError("invalid record")
    msg = chunk.get("message") or {}
    if not isinstance(msg, dict):
        raise ProtocolError("invalid message")
    for field in ("content", "thinking"):
        if msg.get(field) is not None and not isinstance(msg[field], str):
            raise ProtocolError("invalid message text")
    if msg.get("tool_calls") is not None and not isinstance(msg["tool_calls"], list):
        raise ProtocolError("invalid tool list")
    return chunk


def tool_request(call):
    """Do not turn malformed function arguments into an empty action."""
    if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
        raise ProtocolError("Malformed tool request.")
    fn = call["function"]
    name = fn.get("name")
    if not isinstance(name, str) or not name or len(name) > 80:
        raise ProtocolError("Invalid tool name.")
    raw = fn.get("arguments")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ProtocolError("Invalid tool arguments.") from exc
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ProtocolError("Tool arguments must be an object.")
    try:
        encoded = json.dumps(raw, sort_keys=True, ensure_ascii=False, allow_nan=False)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ProtocolError("Invalid tool arguments.") from exc
    if len(encoded) > 500_000:
        raise ProtocolError("Tool arguments exceed the action size limit.")
    return name, raw


def key(name, args):
    # Bound ledger memory even with large write_code payloads.
    normalized = {k:v for k,v in args.items() if v is not None and v != ""}
    return name, hashlib.sha256(json.dumps(normalized, sort_keys=True, ensure_ascii=True).encode("utf-8")).hexdigest()


class TurnLedger:
    def __init__(self):
        self.actions = 0
        self.entries = {}
        self.denied = set()
        self.read_counts = {}
        self.project_revision = 0

    def _entry_key(self,name,args):
        base=key(name,args)
        # A recognized test/build command may be rerun after a successful code
        # edit. Arbitrary shell commands retain the normal duplicate guard.
        cmd=str(args.get("command","")).strip()
        if name=="run_in_project" and re.fullmatch(r"(?:python(?:3|\.exe)? -m (?:pytest|unittest)|pytest|npm (?:test|run (?:test|build|lint)))(?: [\w./ -]+)?",cmd,re.I):
            return (*base,self.project_revision)
        return base

    def check(self, name, args):
        k = key(name, args)
        if k in self.denied:
            return {"error": "This exact action was declined. Do not retry it.", "denied": True, "reused": True}
        if name not in READ_ONLY and self._entry_key(name,args) in self.entries:
            previous = self.entries[self._entry_key(name,args)]
            return {"reused": True, "previous_result": previous,
                    "instruction": "This action already returned in this request. It was NOT executed again. Report the original result, not a new action."}
        if self.actions >= MAX_ACTIONS:
            return {"error": "Action limit reached. Report actual completed work and ask before continuing."}
        if name in READ_ONLY and self.read_counts.get(k, 0) >= 2:
            return {"error": "Repeated read limit reached. Use the results already returned or choose a different check."}
        return None

    def begin(self, name, args):
        self.actions += 1
        if name in READ_ONLY:
            k = key(name, args)
            self.read_counts[k] = self.read_counts.get(k, 0) + 1
        else:
            # A subsequent read may legitimately need to observe changed state.
            self.read_counts.clear()

    def record(self, name, args, result, failure=""):
        k = key(name, args)
        if isinstance(result, dict) and result.get("denied"):
            self.denied.add(k)
        if name not in READ_ONLY:
            # Preserve the factual outcome for follow-up without storing large
            # images or binary artifacts twice. A failed mutation is not replayed
            # automatically: its side effects may be uncertain.
            text = json.dumps(result, ensure_ascii=False, default=str)
            self.entries[self._entry_key(name,args)] = {"result_excerpt": text[:2400], "failure": failure,
                               "truncated": len(text) > 2400}
        if name in {"write_code","edit_code","undo_code_edit","undo_self_changes"} and not failure and isinstance(result,dict) and not result.get("denied"):
            self.project_revision += 1
