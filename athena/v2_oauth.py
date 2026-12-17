"""Local desktop OAuth for Echo (Google Gmail metadata and Microsoft Mail.ReadBasic).

No embedded/shared client identities. The developer configures their own registered
desktop clients once. Windows DPAPI protects registration material and refresh
tokens; only the provider's external browser handles account passwords/consent.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, quote, urlencode, urlparse

import httpx

from . import store

GOOGLE_SCOPE = "https://www.googleapis.com/auth/gmail.metadata"
MS_SCOPE = "https://graph.microsoft.com/Mail.ReadBasic https://graph.microsoft.com/User.Read offline_access"
PROVIDERS = {
    "google": ("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", GOOGLE_SCOPE),
    "microsoft": ("https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
                  "https://login.microsoftonline.com/common/oauth2/v2.0/token", MS_SCOPE),
}
_lock = threading.RLock()
_flows = {}
_access = {}
FLOW_SECONDS = 240


def _windows():
    return sys.platform == "win32"


def _path():
    return store.DATA_DIR / "echo_oauth.dpapi"


def _load():
    path = _path()
    if not path.exists():
        return {"clients": {}, "accounts": {}}
    if not _windows():
        raise RuntimeError("OAuth vault requires Windows DPAPI.")
    import win32crypt
    raw = win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 0)[1]
    return json.loads(raw.decode("utf-8"))


def _save(data):
    if not _windows():
        raise RuntimeError("OAuth vault requires Windows DPAPI.")
    import win32crypt
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    ciphertext = win32crypt.CryptProtectData(json.dumps(data).encode("utf-8"), "Athena Echo email", None, None, None, 0)
    fd, temp = tempfile.mkstemp(prefix=".echo-oauth-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(ciphertext)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def snapshot():
    """Only public account labels, readiness and flow state; never client secrets/tokens."""
    with _lock:
        try:
            data = _load()
        except Exception:
            return {"available": False, "configured": {}, "accounts": []}
        return {"available": _windows(),
                "configured": {p: p in data["clients"] for p in PROVIDERS},
                "accounts": [{"id": key, "provider": row["provider"], "address": row["address"]}
                             for key, row in data["accounts"].items()]}


def configure(provider, registration):
    if provider == "google":
        try:
            installed = json.loads(registration)["installed"]
            cid, secret = installed["client_id"], installed["client_secret"]
            if not isinstance(cid, str) or not cid.endswith(".apps.googleusercontent.com") or not isinstance(secret, str) or not secret:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            raise ValueError("Import the Google Desktop OAuth client JSON, not a web client or service account.") from None
        client = {"client_id": cid, "client_secret": secret}
    elif provider == "microsoft":
        try:
            client = {"client_id": str(uuid.UUID(registration.strip()))}
        except (ValueError, AttributeError):
            raise ValueError("Enter the Microsoft Entra Application (client) ID.") from None
    else:
        raise ValueError("Unknown email provider.")
    with _lock:
        data = _load()
        old = data["clients"].get(provider)
        if old and old != client and any(a["provider"] == provider for a in data["accounts"].values()):
            raise ValueError("Disconnect this provider's existing accounts before changing its developer registration.")
        data["clients"][provider] = client
        _save(data)


def _auth_url(provider, client, redirect, state, verifier):
    auth, _, scope = PROVIDERS[provider]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
    params = {"client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code",
              "scope": scope, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}
    if provider == "google":
        params.update(access_type="offline", prompt="consent select_account")
    else:
        params.update(prompt="select_account", response_mode="query")
    return auth + "?" + urlencode(params)


def _token(provider, client, parameters):
    _, endpoint, _ = PROVIDERS[provider]
    form = {"client_id": client["client_id"], **parameters}
    if provider == "google":
        form["client_secret"] = client["client_secret"]
    with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as http:
        response = http.post(endpoint, data=form)
        if not response.is_success:
            raise RuntimeError("Provider authorization failed or expired. Retry Connect and review provider consent.")
        result = response.json()
        if not isinstance(result.get("access_token"), str):
            raise RuntimeError("The provider did not return an access token.")
        return result


def _get(http, url, token, params=None):
    response = http.get(url, headers={"Authorization": "Bearer " + token}, params=params)
    if not response.is_success:
        raise RuntimeError("The provider did not permit this inbox request. Check consent or reconnect.")
    return response.json()


def _identity(provider, token):
    with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as http:
        if provider == "google":
            data = _get(http, "https://gmail.googleapis.com/gmail/v1/users/me/profile", token)
            address = data.get("emailAddress")
        else:
            data = _get(http, "https://graph.microsoft.com/v1.0/me", token, {"$select": "mail,userPrincipalName"})
            address = data.get("mail") or data.get("userPrincipalName")
    if not isinstance(address, str) or "@" not in address or len(address) > 254:
        raise RuntimeError("The provider did not return a mailbox address.")
    return address


def _finish(provider, client, result, flow_id=None):
    address = _identity(provider, result["access_token"])
    with _lock:
        if flow_id and _flows.get(flow_id, {}).get("status") != "pending":
            raise RuntimeError("Sign-in cancelled or expired.")
        data = _load()
        if data["clients"].get(provider) != client:
            raise RuntimeError("The developer registration changed. Connect again.")
        key = next((k for k, a in data["accounts"].items() if a["provider"] == provider and a["address"].casefold() == address.casefold()), uuid.uuid4().hex)
        previous = data["accounts"].get(key, {})
        refresh = result.get("refresh_token") or previous.get("refresh_token")
        if not refresh:
            raise RuntimeError("The provider did not grant offline access. Connect again and approve the requested consent.")
        data["accounts"][key] = {"provider": provider, "address": address, "refresh_token": refresh}
        _save(data)
        _access[key] = (result["access_token"], time.monotonic() + max(0, int(result.get("expires_in", 3600)) - 60))
        if flow_id:
            _set_flow(flow_id, "connected", "Provider verified this mailbox. Echo will check unread mail.", address=address)
    return address


def _set_flow(flow_id, status, message, **extra):
    with _lock:
        current = _flows.get(flow_id)
        if current is not None and current.get("status") == "pending":
            current.update(status=status, message=message, **extra)


def status(flow_id):
    with _lock:
        row = _flows.get(flow_id)
        if not row:
            raise ValueError("Sign-in session expired. Start again.")
        return {k: v for k, v in row.items() if k in ("provider", "status", "message", "address")}


def cancel(flow_id):
    _set_flow(flow_id, "cancelled", "Sign-in cancelled.")
    return status(flow_id)


def start(provider):
    if provider not in PROVIDERS:
        raise ValueError("Unknown email provider.")
    if not _windows():
        raise ValueError("Direct OAuth currently requires Windows.")
    if store.get_settings().get("offline_mode"):
        raise ValueError("Turn off Offline mode before connecting an email account.")
    with _lock:
        data = _load()
        client = data["clients"].get(provider)
        if not client:
            raise ValueError("Register Athena with this provider once in Developer setup.")
        for ident, row in list(_flows.items()):
            if row.get("expires", 0) < time.monotonic():
                del _flows[ident]
            elif row["provider"] == provider and row["status"] == "pending":
                raise ValueError("A sign-in is already pending. Complete it or wait for it to expire.")
        flow_id, state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        callback = {}
        deadline = time.monotonic() + FLOW_SECONDS

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(3)
            def log_message(self, *_):
                pass  # callback URL contains private authorization code
            def do_GET(self):
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                received = (params.get("state") or [""])[0]
                ok = parsed.path == "/" and hmac.compare_digest(received, state)
                if ok and (params.get("code") or params.get("error")) and not callback:
                    callback.update(code=(params.get("code") or [None])[0], error=(params.get("error") or [None])[0])
                message = "Return to Athena to finish connecting your account." if ok else "Invalid sign-in request."
                self.send_response(200 if ok else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'none'")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(("<!doctype html><title>Athena Echo</title><h1>Athena Echo</h1><p>"+message+"</p>").encode())

        server = HTTPServer(("127.0.0.1", 0), Handler)
        server.timeout = .5
        host = "127.0.0.1" if provider == "google" else "localhost"
        redirect = f"http://{host}:{server.server_port}/"
        url = _auth_url(provider, client, redirect, state, verifier)
        _flows[flow_id] = {"provider": provider, "status": "pending", "message": "Finish signing in in your browser.", "expires": deadline}

    def wait():
        try:
            while not callback and time.monotonic() < deadline and status(flow_id)["status"] == "pending":
                server.handle_request()
            if status(flow_id)["status"] != "pending":
                return
            if not callback:
                raise RuntimeError("Sign-in timed out. Try again.")
            if callback.get("error") or not callback.get("code"):
                raise RuntimeError("Consent was cancelled or denied. Connect again if desired.")
            if store.get_settings().get("offline_mode"):
                raise RuntimeError("Offline mode was enabled; connect again when online.")
            result = _token(provider, client, {"grant_type": "authorization_code", "code": callback["code"],
                        "redirect_uri": redirect, "code_verifier": verifier, **({"scope": MS_SCOPE} if provider == "microsoft" else {})})
            address = _finish(provider, client, result, flow_id)
            from . import v2_inbox
            v2_inbox.request_refresh(reset=True)
            _set_flow(flow_id, "connected", "Provider verified this mailbox. Echo will check unread mail.", address=address)
        except Exception as exc:
            message = str(exc) if isinstance(exc, RuntimeError) else "Could not complete provider sign-in. Try again."
            _set_flow(flow_id, "failed", message[:180])
        finally:
            server.server_close()

    threading.Thread(target=wait, name="athena-oauth", daemon=True).start()
    try:
        if not webbrowser.open(url, new=2):
            _set_flow(flow_id, "pending", "Browser did not open. Open the provider sign-in link from Echo.")
    except Exception:
        pass
    # Local endpoint only. URL contains a state challenge, no secrets or tokens.
    return {"flow_id": flow_id, "authorization_url": url}


def disconnect(key):
    with _lock:
        data = _load()
        if data["accounts"].pop(key, None) is not None:
            _save(data)
        _access.pop(key, None)


def _access_token(key):
    with _lock:
        data = _load()
        account = data["accounts"].get(key)
        if not account:
            raise RuntimeError("Account disconnected.")
        cached = _access.get(key)
        if cached and time.monotonic() < cached[1]:
            return cached[0], account
        client = data["clients"][account["provider"]]
    provider = account["provider"]
    result = _token(provider, client, {"grant_type": "refresh_token", "refresh_token": account["refresh_token"],
                                     **({"scope": MS_SCOPE} if provider == "microsoft" else {})})
    with _lock:
        data = _load()
        if data["accounts"].get(key) != account:
            raise RuntimeError("Account disconnected or reconnected.")
        if result.get("refresh_token"):
            data["accounts"][key]["refresh_token"] = result["refresh_token"]
            _save(data)
        _access[key] = (result["access_token"], time.monotonic() + max(0, int(result.get("expires_in", 3600)) - 60))
    return result["access_token"], account


def read_unread(key):
    if store.get_settings().get("offline_mode"):
        raise RuntimeError("Offline mode.")
    token, account = _access_token(key)
    address, provider = account["address"], account["provider"]
    rows = []
    with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as http:
        if provider == "google":
            root = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
            found = _get(http, root, token, [("labelIds", "INBOX"), ("labelIds", "UNREAD"), ("maxResults", "20")])
            for item in found.get("messages", [])[:20]:
                message_id = str(item["id"])
                message = _get(http, root + "/" + quote(message_id, safe=""), token,
                               [("format", "metadata"), ("metadataHeaders", "Subject"), ("metadataHeaders", "From"), ("metadataHeaders", "Date")])
                headers = {h["name"].casefold(): h.get("value", "") for h in message.get("payload", {}).get("headers", [])}
                rows.append({"id": key+":"+message_id, "account": address, "subject": headers.get("subject", "(No subject)")[:200],
                             "sender": headers.get("from", "")[:160], "received": headers.get("date", "")[:100]})
        else:
            found = _get(http, "https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages", token,
                         {"$filter": "isRead eq false", "$top": "20",
                          "$select": "id,subject,from,receivedDateTime,isRead"})
            for item in found.get("value", [])[:20]:
                sender = (item.get("from") or {}).get("emailAddress") or {}
                rows.append({"id": key+":"+str(item["id"]), "account": address, "subject": str(item.get("subject") or "(No subject)")[:200],
                             "sender": str(sender.get("name") or sender.get("address") or "")[:160], "received": str(item.get("receivedDateTime") or "")[:100]})
    return rows
