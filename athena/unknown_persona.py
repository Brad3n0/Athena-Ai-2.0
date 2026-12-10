"""Local PIN gate for the Unknown personality (not a chat-history encryption feature)."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
import time

from . import store

_lock = threading.RLock()
_failures = 0
_retry_at = 0.0

def _path():
    return store.DATA_DIR / "unknown-persona-pin.json"

def configured():
    return _path().exists()

def _hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), bytes.fromhex(salt), 240_000).hex()

def unlock(pin, confirm=""):
    global _failures, _retry_at
    if not (pin.isascii() and pin.isdigit() and 4 <= len(pin) <= 12):
        raise ValueError("Enter a PIN of 4–12 digits.")
    with _lock:
        now = time.monotonic()
        if now < _retry_at:
            raise PermissionError(f"Try again in {int(_retry_at-now)+1} seconds.")
        path = _path()
        if not path.exists():
            if not hmac.compare_digest(pin, confirm):
                raise ValueError("The PINs do not match.")
            salt = secrets.token_hex(16)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"salt": salt, "hash": _hash(pin, salt)}), encoding="utf-8")
            tmp.replace(path)
        else:
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                valid = hmac.compare_digest(_hash(pin, saved["salt"]), saved["hash"])
            except (ValueError, KeyError, TypeError):
                raise ValueError("The local Unknown PIN file is invalid.") from None
            if not valid:
                _failures += 1
                if _failures >= 5:
                    _retry_at = now + 30
                    _failures = 0
                raise PermissionError("Incorrect PIN.")
        _failures = 0
        _retry_at = 0.0
