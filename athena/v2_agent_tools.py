"""Small read-only specialist tools. No shell, writes, or arbitrary network URLs."""
from __future__ import annotations

import ast
import asyncio
import json
import re
from pathlib import Path

from . import calculator, learning, research, research_intent, v2_agent_evidence as evidence, web, workspace

MAX_ACTIONS = 24
MAX_FILE = 128 * 1024
MAX_SEARCH_FILES = 80
DESCRIPTIONS = {
    "list_project": 'list_project {} — list allowed source paths',
    "read_project": 'read_project {"path":"relative/path.py","line":1} — read up to 40 lines',
    "search_project": 'search_project {"query":"literal text"} — bounded literal search',
    "check_project": 'check_project {"path":"relative/path.py"} — parse Python or JSON syntax, not execution',
    "calculate": 'calculate {"expression":"12*34"} — verified numeric arithmetic',
    "browse_public_tab": 'browse_public_tab {} — actually open a browser tab, search the original public topic, scroll, click a grounded result and read the listing or page',
    "search_public": 'search_public {} — search the public topic explicitly supplied by the user; returns snippets and URLs, not opened pages',
}


def public_topic(task):
    match = re.fullmatch(r"\s*(?:research online(?: about)?|search the web for|look up online|/api-docs)\s+([^\n]+)", task, re.I)
    if not match:
        return ""
    topic = match[1].strip()
    if (not 2 <= len(topic) <= 180 or learning.private_message(topic)
        or re.search(r"[@/\\:=]|\b(?:my|our|me|mine|personal|address|phone|account|inbox|email|private|local files?)\b", topic, re.I)):
        return ""
    return topic


def parse_action(answer):
    """None means a normal deliverable. Malformed tool-shaped output is rejected."""
    value = answer.strip()
    if value.startswith('```'):
        match = re.fullmatch(r"```(?:json)?\s*(\{.*\})\s*```", value, re.S | re.I)
        if match:
            value = match[1]
    if not value.startswith("{"):
        return None
    try:
        obj = json.loads(value)
    except (ValueError, RecursionError):
        if re.search(r'"tool"\s*:', value):
            return "", {}
        return None
    if not isinstance(obj, dict) or "tool" not in obj:
        return None
    if set(obj) != {"tool", "args"} or not isinstance(obj["tool"], str) or not isinstance(obj["args"], dict):
        return "", {}
    return obj["tool"], obj["args"]


class Toolbox:
    def __init__(self, project, task, settings, client, *, browse=None):
        self.settings = settings
        self.client = client
        self.topic = public_topic(task)
        self.browse = browse
        self.remaining = MAX_ACTIONS
        self._search_result = None
        try:
            self.root = workspace.open_root(project)
        except (OSError, ValueError, workspace.WorkspaceError):
            self.root = None
        self._files = None

    def _project_allowed(self):
        s = self.settings()
        return bool(self.root and s.get("code_enabled", True) and s.get("files_enabled", True))

    def allowed(self, role):
        # The generic calculator was distracting small models from web work.
        tools = set() if self.topic else {"calculate"}
        if self._project_allowed():
            tools.add("list_project")
            if role != "Planner":
                tools.update(("read_project", "search_project"))
            if role in {"Engineer", "Quality", "Testing", "Reviewer", "Compatibility", "Reliability", "Security"}:
                tools.add("check_project")
        if self.topic and research.online_allowed(self.settings()) and role in {"Research", "Documentation", "Reviewer"}:
            tools.add("search_public")
            if self.browse and not research_intent.blocked_reason(self.settings(), True):
                from .v2_agent_browser import _safe_search_topic
                if _safe_search_topic(self.topic):
                    tools.add("browse_public_tab")
        return sorted(tools)

    def prompt(self, role):
        return "\n".join(DESCRIPTIONS[t] for t in self.allowed(role))

    def _paths(self):
        if self._files is None:
            self._files = [p for p in workspace.walk(self.root) if evidence._eligible(p, self.root)]
        return self._files

    def _path(self, name):
        if not isinstance(name, str) or not name or len(name) > 260 or "\\" in name or ":" in name:
            raise ValueError("Use an allowed relative path from the project list.")
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Path must remain inside the opened project.")
        candidate = self.root / path
        if candidate not in self._paths() or not evidence._eligible(candidate, self.root):
            raise ValueError("File is not an allowed project source.")
        return candidate

    def _read(self, p):
        if not evidence._eligible(p, self.root):
            raise ValueError("File is no longer an allowed project source.")
        with p.open("rb") as f:
            raw = f.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE or b"\x00" in raw:
            raise ValueError("File exceeds the specialist text limit or is binary.")
        return raw.decode("utf-8", errors="replace")

    def _local(self, name, args):
        if not self._project_allowed():
            raise ValueError("Project tools are disabled.")
        if name == "list_project":
            if args: raise ValueError("list_project takes no arguments.")
            files = self._paths()
            return {"summary": f"Listed {min(len(files), 60)} of {len(files)} eligible source paths in the bounded scan.",
                    "result": "\n".join(p.relative_to(self.root).as_posix() for p in files[:60])[:2400]}
        if name == "search_project":
            q = args.get("query")
            if set(args) != {"query"} or not isinstance(q, str) or not 1 <= len(q) <= 120 or learning.private_message(q):
                raise ValueError("Provide a short, non-sensitive literal search term.")
            hits = []
            scanned = 0
            files = self._paths()
            for p in files[:MAX_SEARCH_FILES]:
                try:
                    lines = evidence.redact(self._read(p)).splitlines()
                except (OSError, ValueError):
                    continue
                scanned += 1
                for i, line in enumerate(lines, 1):
                    if q.casefold() in line.casefold():
                        hits.append(f"{p.relative_to(self.root).as_posix()}:{i}: {line[:180]}")
                        if len(hits) >= 12: break
                if len(hits) >= 12: break
            return {"summary": f"Found {len(hits)} shown matches across {scanned} scanned source files (bounded search).",
                    "result": "\n".join(hits)[:2400] or "No matches in the scanned files."}
        if name not in {"read_project", "check_project"}:
            raise ValueError("Unknown tool.")
        if not set(args) <= ({"path", "line"} if name == "read_project" else {"path"}):
            raise ValueError("Unexpected arguments.")
        p = self._path(args.get("path"))
        rel = p.relative_to(self.root).as_posix()
        raw = self._read(p)
        if name == "read_project":
            line = args.get("line", 1)
            if type(line) is not int or line < 1:
                raise ValueError("Line must be a positive integer.")
            lines = evidence.redact(raw).splitlines()
            if line > len(lines) + 1:
                raise ValueError("Requested line is beyond the file.")
            return {"summary": f"Read {rel}, starting at line {line} (up to 40 lines).",
                    "result": "\n".join(f"{i}: {s[:300]}" for i,s in enumerate(lines[line-1:line+39],line))[:2400]}
        if p.suffix.lower() not in {".py", ".json"}:
            raise ValueError("Static syntax checks support Python and JSON only.")
        try:
            ast.parse(raw) if p.suffix.lower() == ".py" else json.loads(raw)
        except (SyntaxError, ValueError, RecursionError) as exc:
            # Don't include the parser's source text or raw error string.
            line = getattr(exc, "lineno", None)
            return {"summary": f"Syntax issue in {rel}" + (f" at line {line}." if line else "."), "result": "Static parser rejected this file; no code was executed."}
        return {"summary": f"Static syntax check passed for {rel}.", "result": "Syntax only; no runtime tests or code execution."}

    async def run(self, role, name, args):
        if self.remaining <= 0:
            raise ValueError("Team action limit reached.")
        self.remaining -= 1
        if name not in self.allowed(role):
            raise ValueError("This tool is not permitted for this role or settings.")
        if name == "calculate":
            if set(args) != {"expression"}: raise ValueError("Provide a numeric expression.")
            result = calculator.calculate(args["expression"])
            return {"summary": f"Calculated {result['expression']} = {result['result']}", "result": str(result["result"])}
        if name == "browse_public_tab":
            if args:
                raise ValueError("Only the original public topic can be browsed.")
            row = await self.browse(self.topic, role)
            summary = ("Opened and inspected a public result." if row.get("clicked")
                       else "Observed a search listing; opening it could not be verified.")
            if not row.get("scrolled"):
                summary += " Results viewport movement was not verified."
            return {"summary": summary, "result": f"{row['title']} — {row['url']}\n{row.get('description', '')}"[:2400]}
        if name == "search_public":
            if args: raise ValueError("Only the original public topic can be sent to search.")
            if self._search_result is not None:
                return {**self._search_result, "summary":"Reused actual public search results from this team."}
            rows = await web.search(self.client, self.topic, limit=5)
            hits = rows.get("results") or []
            if not hits:
                raise ValueError("Public search returned no usable results.")
            # Links are informational only; workers cannot fetch arbitrary URLs.
            sources = []
            for hit in hits[:5]:
                url = str(hit.get("url", ""))[:400]
                if not url.startswith(("https://","http://")):
                    continue
                sources.append(f"{str(hit.get('title',''))[:100]} — {url}\n{str(hit.get('snippet',''))[:300]}")
            if not sources:
                raise ValueError("Public search returned no usable results.")
            self._search_result = {"summary": f"Retrieved {len(sources)} public search snippets via {str(rows.get('provider','search'))[:80]}.",
                    "result": "\n\n".join(sources)[:2400]}
            return self._search_result
        return await asyncio.to_thread(self._local, name, args)
