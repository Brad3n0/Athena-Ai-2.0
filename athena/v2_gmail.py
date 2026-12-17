"""Read-only Gmail metadata using user-created app passwords stored in Windows Credential Manager."""
from __future__ import annotations

import email
import imaplib
import re
import ssl
import sys
from email.header import decode_header, make_header
from email import policy

from . import store

KEY = "custom_v2_gmail_accounts"
PREFIX = "AthenaAI:Gmail:"


def accounts():
    values = store.get_settings().get(KEY, [])
    return [v for v in values if isinstance(v, str) and re.fullmatch(r"[^\s@]+@gmail\.com", v, re.I)][:10] if isinstance(values, list) else []


def _address(address):
    address = address.strip().lower()
    if not re.fullmatch(r"[a-z0-9.+_-]+@gmail\.com", address):
        raise ValueError("Enter a personal @gmail.com address. School Microsoft 365 accounts use Outlook.")
    return address


def _credential_module():
    if not sys.platform.startswith("win"):
        raise RuntimeError("Direct Gmail connections currently require Windows Credential Manager.")
    import win32cred
    return win32cred


def _read_password(address):
    c = _credential_module()
    blob = c.CredRead(PREFIX + address, c.CRED_TYPE_GENERIC)["CredentialBlob"]
    return blob.decode("utf-8") if isinstance(blob, bytes) else blob


def _imap(address, password):
    connection = imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=ssl.create_default_context(), timeout=10)
    try:
        connection.login(address, password)
        return connection
    except Exception:
        try:
            connection.logout()
        except Exception:
            pass
        raise


def connect(address, password):
    address = _address(address)
    password = password.replace(" ", "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9]{16}", password):
        raise ValueError("Use a 16-character Google app password, not your regular password.")
    if store.get_settings().get("offline_mode"):
        raise ValueError("Turn off global Offline mode before connecting Gmail.")
    c = _credential_module()
    current = accounts()
    if len(current) >= 10 and address not in current:
        raise ValueError("At most ten Gmail accounts can be connected.")
    try:
        conn = _imap(address, password)
        conn.logout()
    except (imaplib.IMAP4.error, OSError):
        raise ValueError("Gmail could not authenticate. Check your app password and connection.") from None
    c.CredWrite({"Type": c.CRED_TYPE_GENERIC, "TargetName": PREFIX + address, "UserName": address,
                 "CredentialBlob": password.encode("utf-8"), "Persist": c.CRED_PERSIST_LOCAL_MACHINE,
                 "Comment": "Athena read-only Gmail connection"}, 0)
    store.update_settings({KEY: list(dict.fromkeys(current + [address]))})
    return address


def disconnect(address):
    address = _address(address)
    if address not in accounts():
        return
    c = _credential_module()
    try:
        c.CredDelete(PREFIX + address, c.CRED_TYPE_GENERIC)
    except Exception as exc:
        # Windows ERROR_NOT_FOUND means the credential is already gone.
        if getattr(exc, "winerror", None) != 1168:
            raise
    store.update_settings({KEY: [a for a in accounts() if a != address]})


def _header(value):
    try:
        return str(make_header(decode_header(value or "")))[:200]
    except (ValueError, UnicodeError, TypeError):
        return str(value or "")[:200]


def read_unread(address):
    """Fetch headers only, never mark mail read. No messages or secrets are written to disk."""
    conn = _imap(address, _read_password(address))
    try:
        typ, _ = conn.select("INBOX", readonly=True)
        if typ != "OK":
            raise RuntimeError("Inbox inaccessible")
        typ, data = conn.uid("search", None, "UNSEEN")
        if typ != "OK":
            raise RuntimeError("Unread lookup failed")
        rows = []
        for uid in reversed((data[0] or b"").split()[-20:]):
            typ, parts = conn.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            if typ != "OK":
                continue
            raw = next((p[1] for p in parts if isinstance(p, tuple) and isinstance(p[1], bytes)), b"")
            if not raw:
                continue
            msg = email.message_from_bytes(raw, policy=policy.default)
            rows.append({"id": address + ":" + uid.decode("ascii"), "account": address,
                         "subject": _header(str(msg.get("Subject") or "(No subject)")),
                         "sender": _header(str(msg.get("From") or "")), "received": str(msg.get("Date") or "")[:100]})
        return rows
    finally:
        try:
            conn.logout()
        except Exception:
            pass
