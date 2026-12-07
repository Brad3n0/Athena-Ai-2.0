"""Voice policy for GameGuard. No continuous speech transcription while protected by default."""
from __future__ import annotations

import threading
import time

from . import store

_lock = threading.Lock()
_sampled_at = -100.0
_cached = False


def protected() -> bool:
    """Cache process/window detection briefly; the wake audio loop must not poll it per frame."""
    global _sampled_at, _cached
    with _lock:
        now = time.monotonic()
        if now - _sampled_at >= 2:
            try:
                from . import v2_service
                game, discord = v2_service.protection()
                _cached = game or discord
            except Exception:
                _cached = True
            _sampled_at = now
        return _cached


def wake_allowed(settings=None, protection=None) -> bool:
    if settings is None:
        settings = store.get_settings()
    if protection is None:
        protection = protected()
    return not protection or bool(settings.get("custom_v2_wake_protected", False))


def quiet_alerts(settings=None, protection=None) -> bool:
    if settings is None:
        settings = store.get_settings()
    if protection is None:
        protection = protected()
    return bool(protection and settings.get("custom_v2_quiet_voice", True))


def strict_address(text: str) -> bool:
    """During protected wake listening, require an explicit greeting plus Athena's name."""
    import re
    return bool(re.match(r"^\s*(?:hey|hi|hello|okay|ok|yo)[\s,]+(?:athena|athina|atena|athene|atheena|athenna|a thena|at hena)\b",
                         text or "", re.I))
