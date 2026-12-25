"""HTTPS client for the ASKAI central backend (stdlib only)."""
from __future__ import annotations

import json
import platform
import socket
import ssl
import urllib.error
import urllib.request
from urllib.parse import urlparse

from .config import VERSION

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class BackendError(Exception):
    def __init__(self, kind: str, message: str, status: int = 0):
        super().__init__(message)
        self.kind = kind
        self.status = status


def check_url(url: str) -> str:
    u = urlparse(url.strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise BackendError("config", f"invalid backend URL: {url!r}")
    if u.scheme == "http" and u.hostname not in LOCAL_HOSTS:
        raise BackendError("config", "the backend URL must use https:// (plain http is only "
                                     "allowed for a server on this computer)")
    return url.strip().rstrip("/")


class BackendClient:
    def __init__(self, url: str, token: str = "", timeout: float = 285):
        self.url = check_url(url)
        self.token = token
        self.timeout = timeout
        self._ctx = ssl.create_default_context()

    def _call(self, method: str, path: str, body: dict | None = None, timeout: float | None = None) -> dict:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.url + path, data=data, method=method)
        req.add_header("User-Agent", f"ASKAI-Bridge/{VERSION}")
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout, context=self._ctx) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read() or b"{}").get("error", {})
            except ValueError:
                err = {}
            kind = err.get("kind") or {401: "unauthorized", 403: "unauthorized", 429: "limit"}.get(e.code, "server")
            raise BackendError(kind, err.get("message") or f"server error HTTP {e.code}", e.code) from None
        except ssl.SSLError as e:
            raise BackendError("tls", f"secure connection failed: {e}") from None
        except (socket.timeout, TimeoutError):
            raise BackendError("timeout", "the ASKAI server did not answer in time") from None
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                raise BackendError("timeout", "the ASKAI server did not answer in time") from None
            if isinstance(e.reason, ssl.SSLError):
                raise BackendError("tls", f"secure connection failed: {e.reason}") from None
            raise BackendError("network", f"cannot reach the ASKAI server ({e.reason})") from None
        except (ConnectionError, OSError) as e:
            raise BackendError("network", f"cannot reach the ASKAI server ({e})") from None
        except ValueError:
            raise BackendError("server", "invalid answer from the ASKAI server") from None

    def health(self) -> dict:
        return self._call("GET", "/v1/health", timeout=90)   # cloud servers may be waking up

    def me(self) -> dict:
        return self._call("GET", "/v1/me", timeout=60)

    def providers(self) -> dict:
        return self._call("GET", "/v1/providers", timeout=60)

    def enroll(self, code: str, device_name: str) -> dict:
        machine = f"{platform.node()} / {platform.platform()}"
        return self._call("POST", "/v1/enroll", {"code": code, "device_name": device_name,
                                                 "machine": machine}, timeout=90)

    def ask(self, payload: dict) -> dict:
        return self._call("POST", "/v1/ask", payload)
