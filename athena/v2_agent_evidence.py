"""Bounded local code evidence for an explicitly opened project.

Only safe source/manifest excerpts are fed to the local specialist model. No
shell, writes, network calls, symlink traversal, or background indexing.
"""
from __future__ import annotations

import re
from pathlib import Path
from . import workspace

_SOURCE_EXTS = {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".html", ".css", ".rs", ".go", ".java", ".cs", ".cpp", ".c", ".h"}
_MANIFESTS = {"readme.md", "pyproject.toml", "package.json", "requirements.txt", "cargo.toml", "go.mod"}
_PRIVATE = re.compile(r"(^|[_.-])(secret|secrets|credential|credentials|password|token|key|keys|auth|private|env)([_.-]|$)", re.I)
_IGNORE = {"data", "backups", "logs", "chats", "node_modules", "vendor", "dist", "build", "uploads"}


def _eligible(path: Path, root: Path):
    try:
        rel = path.relative_to(root)
        if (not path.is_file() or not path.resolve().is_relative_to(root)
            or any(p.is_symlink() or getattr(p, "is_junction", lambda: False)() or bool(getattr(p.lstat(), "st_file_attributes", 0) & 0x400) for p in (path, *[parent for parent in path.parents if parent != root and parent.is_relative_to(root)]))):
            return False
        if any(part.startswith(".") or part.lower() in _IGNORE or _PRIVATE.search(part) for part in rel.parts):
            return False
        return path.name.lower() in _MANIFESTS or path.suffix.lower() in _SOURCE_EXTS
    except (OSError, ValueError):
        return False


def redact(text):
    return re.sub(r"(?im)^.*(?:api[_ -]?key|secret|password|authorization|access[_ -]?token)\s*[:=].*$", "[potential credential omitted]", text)

def collect(path, task):
    root = workspace.open_root(path)
    if root is None:
        return "", []
    matches = []
    words = set(re.findall(r"[a-z0-9_]{3,}", task.lower())) - {"the","and","with","this","that","code","fix","build","make","review","project","app"}
    for candidate in workspace.walk(root):
        if not _eligible(candidate, root):
            continue
        rel = candidate.relative_to(root).as_posix()
        tokens = set(re.findall(r"[a-z0-9_]{3,}", rel.lower()))
        score = 3 * len(tokens & words) + int(candidate.name.lower() in _MANIFESTS)
        matches.append((score, rel, candidate))
    matches.sort(key=lambda x: (-x[0], x[1]))
    # Include a small actual file list and at most three relevant text excerpts.
    tree = "\n".join(x[1] for x in matches[:60])
    snippets, files = [], []
    for score, rel, candidate in matches[:3]:
        if not score:
            continue
        try:
            with candidate.open("r", encoding="utf-8", errors="replace") as f:
                text = f.read(1100)
            if not text.strip() or "\x00" in text:
                continue
        except OSError:
            continue
        # Never put likely secret assignments in the model context.
        text = redact(text)
        snippets.append(f"Excerpt from {rel} (first 1100 characters):\n{text}")
        files.append(rel)
    if not tree:
        return "", []
    return "Observed source file names (partial list):\n" + tree[:1800] + "\n\n" + "\n\n".join(snippets), files
