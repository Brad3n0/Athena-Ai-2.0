"""Client for NVIDIA NOCA's standalone browser controller.

Athena owns the disposable Chromium profile and enforces its normal browser
route restrictions. NOCA may observe, navigate and scroll only a verified Athena tab.
Grounded link selection, gold pointer and screenshots remain in ResearchView.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
import socket
import ssl
from urllib.parse import urlsplit

import httpx


class NocaError(RuntimeError):
    """A controller error without credentials, page content or response bodies."""


@dataclass(frozen=True)
class NocaConfig:
    url: str
    token: str = field(repr=False)
    ca_file: str
    cdp_port: int = 19223

    @classmethod
    def from_env(cls):
        url = os.environ.get("ATHENA_NOCA_BROWSER_URL", "").strip()
        if not url:
            return None
        token = os.environ.get("ATHENA_NOCA_TOKEN", "").strip()
        ca = os.environ.get("ATHENA_NOCA_CA_FILE", "").strip()
        try:
            p = urlsplit(url)
            port = int(os.environ.get("ATHENA_NOCA_CDP_PORT", "19223"))
            valid = (p.scheme == "https" and p.hostname in ("127.0.0.1", "localhost", "::1")
                     and p.port is not None and not p.username and not p.password
                     and p.path in ("", "/") and not p.fragment and not p.query
                     and 1024 <= port <= 65535 and port != p.port)
        except ValueError:
            valid = False
        if not valid or not token or not ca or not os.path.isfile(ca):
            raise NocaError("NOCA needs a loopback HTTPS URL, token, trusted CA file and a separate CDP port.")
        return cls(url.rstrip("/"), token, ca, port)

    def check_port(self):
        # An existing debugger must never be attached to or silently replaced.
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1", self.cdp_port))
        except OSError as exc:
            raise NocaError("NOCA's dedicated browser port is already in use.") from exc


class NocaBrowser:
    def __init__(self, config, *, client=None):
        self.config = config
        self.client = client if client is not None else httpx.Client(
            verify=ssl.create_default_context(cafile=config.ca_file),
            headers={"Authorization": "Bearer " + config.token},
            follow_redirects=False, trust_env=False,
            timeout=httpx.Timeout(15.0, connect=2.0),
        )
        self.session_id = None
        self.owned = False

    def _request(self, method, path, body=None):
        try:
            kwargs = {"json": body} if body is not None else {}
            response = self.client.request(method, self.config.url + path, **kwargs)
            response.raise_for_status()
            result = response.json()
            if not isinstance(result, dict):
                raise ValueError()
            return result
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise NocaError("NOCA controller did not return a usable response.") from exc

    def health(self):
        self._request("GET", "/health")

    def _session(self, path, **fields):
        if self.session_id is None:
            raise NocaError("NOCA session has not started.")
        return self._request("POST", path, {"session_id": self.session_id, **fields})

    def _state(self):
        state = self._session("/state/get_current_state").get("result")
        if not isinstance(state, dict):
            raise NocaError("NOCA could not observe its browser.")
        return state

    @staticmethod
    def target_id(page):
        session = page.context.new_cdp_session(page)
        try:
            result = session.send("Target.getTargetInfo")
            ident = result["targetInfo"]["targetId"]
            if not isinstance(ident, str) or not ident:
                raise ValueError()
            return ident
        finally:
            session.detach()

    def bind(self, page):
        """Verify NOCA sees the exact disposable tab, not a personal browser."""
        return self.bind_target(self.target_id(page), page.url)

    def verify_debugger(self, ident):
        """Before initializing NOCA, confirm the dedicated CDP port owns our tab."""
        try:
            with httpx.Client(timeout=2.0, trust_env=False, follow_redirects=False) as local:
                response = local.get(f"http://127.0.0.1:{self.config.cdp_port}/json/list")
                response.raise_for_status()
                targets = response.json()
            if not isinstance(targets, list) or not any(
                isinstance(t, dict) and t.get("id") == ident for t in targets
            ):
                raise ValueError()
        except (httpx.HTTPError, ValueError) as exc:
            raise NocaError("Athena's dedicated browser debugging port is not ready.") from exc

    def bind_target(self, ident, url):
        if self.session_id is None:
            response = self._request("POST", "/session/initiate", {})
            sid = response.get("session_id")
            if not isinstance(sid, str) or not sid or len(sid) > 512:
                raise NocaError("NOCA did not create a browser session.")
            self.session_id = sid
        state = self._state()
        tabs = state.get("tabs")
        if not isinstance(tabs, list) or not any(
            isinstance(tab, dict) and tab.get("target_id") == ident for tab in tabs
        ):
            raise NocaError("NOCA is not connected to Athena's dedicated browser.")
        self.owned = True
        if state.get("current_target_id") != ident:
            result = self._session("/navigation/switch_tab", target_id=ident).get("result")
            if not isinstance(result, dict) or result.get("switched_to_target_id") != ident:
                raise NocaError("NOCA could not select Athena's tab.")
            state = self._state()
        if state.get("current_target_id") != ident or state.get("url") != url:
            raise NocaError("NOCA's selected tab does not match Athena's current page.")
        return ident

    def scroll(self, page, distance, guard=None, *, target_id=None):
        ident = target_id or self.bind(page)
        if guard:
            guard()
        self.scroll_bound(ident, page.url, distance)

    def scroll_bound(self, ident, url, distance):
        if not isinstance(distance, int) or not 0 < distance <= 1600:
            raise NocaError("Invalid NOCA scroll distance.")
        # A lost response may have executed the action. Never replay it.
        result = self._session("/interaction/scroll", x=0, y=distance)
        if "result" not in result:
            raise NocaError("NOCA did not confirm a scroll response.")
        state = self._state()
        if state.get("current_target_id") != ident or state.get("url") != url:
            raise NocaError("NOCA browser focus changed during the scroll.")

    def navigate_bound(self, ident, url):
        result = self._session("/navigation/go_to_url", url=url)
        if "result" not in result:
            raise NocaError("NOCA did not confirm navigation.")
        state = self._state()
        if state.get("current_target_id") != ident or not isinstance(state.get("url"), str):
            raise NocaError("NOCA browser focus changed during navigation.")
        return state["url"]

    def close(self):
        try:
            # Never ask an accidentally linked controller to stop a foreign browser.
            if self.owned and self.session_id:
                self._session("/session/cleanup")
        except NocaError:
            pass
        finally:
            self.session_id = None
            self.client.close()
