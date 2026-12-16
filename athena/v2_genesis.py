"""Genesis: bounded, local evolution from existing feedback and reflection data.

No extra inference, background process, model downloads, or executable skills.
The caller is responsible for persona filtering and the auto-learn setting.
"""
from __future__ import annotations

import re
from collections import Counter

_STOP = set("the and for that with this you your are was have can what how about from remember know tell please could would should when user assistant always never use give make answer instead more less into then than not all only will want".split())


def _words(value):
    return set(re.findall(r"[a-z0-9]{3,}", str(value or "").lower())) - _STOP


def select_lessons(items, query="", limit=25):
    """Keep recent guidance and recover up to eight relevant older lessons.

    Input is already persona-filtered, in chronological order. Return the same
    objects without modifying them; no new records are created or retained.
    """
    if limit <= 0:
        return []
    items = list(items)
    recent = items[-limit:]
    if len(items) <= limit or not (words := _words(str(query)[:4000])):
        return recent
    reserve = min(8, limit // 3)
    if not reserve:
        return recent
    older = items[:-limit]
    ranked = []
    for index, lesson in enumerate(older):
        terms = _words(lesson.get("text", ""))
        overlap = len(words & terms)
        if overlap:
            ranked.append((overlap, index, lesson))
    ranked.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    rescued = ranked[:reserve]
    if not rescued:
        return recent
    return [entry[2] for entry in sorted(rescued, key=lambda entry: entry[1])] + recent[-(limit - len(rescued)):]


def snapshot(lessons, reflections, knowledge_count, workflow_count, enabled=True):
    """Report evidence, not a fabricated intelligence score or completed fixes."""
    lessons = list(lessons)
    reflections = list(reflections)
    counts = Counter(item.get("source", "") for item in lessons)
    recent = [
        {"text": str(item.get("text", ""))[:240], "source": str(item.get("source", ""))[:40]}
        for item in lessons[-3:][::-1]
    ]
    suggestions = []
    if not enabled:
        suggestions.append("Automatic learning is off. Existing records are retained.")
    else:
        if not counts.get("👍") and not counts.get("👎"):
            suggestions.append("Rate helpful or incorrect replies to improve future guidance.")
        if not any(item.get("lessons") for item in reflections):
            suggestions.append("No reflection-derived lessons in the current history; allow idle reflection to gather evidence.")
    return {
        "enabled": bool(enabled), "saved_lessons": len(lessons),
        "positive_feedback": counts.get("👍", 0),
        "negative_feedback": counts.get("👎", 0),
        "correction_lessons": counts.get("correction", 0),
        "reflection_lessons": counts.get("reflection", 0),
        "knowledge_entries": max(0, int(knowledge_count)),
        "built_in_workflows": max(0, int(workflow_count)),
        "reflection_sessions": len(reflections), "recent": recent,
        "suggestions": suggestions,
    }
