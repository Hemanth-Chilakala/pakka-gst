"""The few calls to Runpod's REST API v2 that this project may make. Anything else is refused here, before it is sent.

No call for volumes, account settings, templates, secrets or serverless is on the list. Standard library only.
"""
from __future__ import annotations

import email.utils
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

BASE = "https://api.runpod.io/v2"
ALLOWED = [(m, re.compile(p)) for m, p in (
    ("GET", r"/pods"), ("GET", r"/pods/[\w-]+"), ("POST", r"/pods"), ("DELETE", r"/pods/[\w-]+"),
    ("POST", r"/pods/[\w-]+/action"), ("GET", r"/catalog/gpus"), ("GET", r"/billing/balance"), ("GET", r"/billing/pods"))]


class ApiError(Exception):
    """`status` is None when no answer came back: the call may or may not have taken effect."""

    def __init__(self, status: int | None, text: str):
        super().__init__(f"{status or 'no answer'}: {text[:300]}")
        self.status = status

    @property
    def refused(self) -> bool:
        """The server certainly did nothing."""
        return self.status is not None and 400 <= self.status < 500 and self.status != 408


def send(method: str, url: str, headers: dict, body: bytes | None, timeout: float) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class Api:
    def __init__(self, key_file: str | Path = "~/.secrets/runpod_token", transport: Callable = send, clock=time.time):
        self.key_file, self.transport, self.clock = Path(key_file).expanduser(), transport, clock
        self.skew: float | None = None  # Runpod's clock minus ours, from the last answer

    def now(self) -> float:
        """Runpod's time. A wrong clock on this machine must not move a deadline."""
        if self.skew is None:
            raise ApiError(None, "Runpod's time is not known yet")
        return self.clock() + self.skew

    def call(self, method: str, path: str, body: dict | None = None, query: dict | None = None, key: str | None = None):
        if not any(m == method and p.fullmatch(path) for m, p in ALLOWED):
            raise PermissionError(f"{method} {path} is not on the list of allowed calls")
        if path.endswith("/action") and (body or {}).get("action") != "stop":
            raise PermissionError("the only allowed Pod action is stop")
        headers = {"Authorization": "Bearer " + self.key_file.read_text().strip(), "Accept": "application/json",
                   "User-Agent": "python-client"}
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        if key:
            headers["Idempotency-Key"] = key
        url = BASE + path + ("?" + urllib.parse.urlencode(query) if query else "")
        before = self.clock()
        try:
            status, got, raw = self.transport(method, url, headers, data, 25.0)
        except Exception as e:  # time-out, reset, DNS, cut-off answer
            raise ApiError(None, type(e).__name__) from None
        date = next((v for k, v in got.items() if k.lower() == "date"), None)
        try:
            self.skew = email.utils.parsedate_to_datetime(date).timestamp() - (before + self.clock()) / 2
        except (TypeError, ValueError):
            pass
        if status >= 400:
            raise ApiError(status, raw.decode(errors="replace"))
        try:
            return json.loads(raw) if raw.strip() else {}
        except ValueError:
            raise ApiError(None, "the answer is not JSON") from None

    def pods(self) -> list[dict]:
        out, cursor = [], None
        while True:
            page = self.call("GET", "/pods", query={"includeClusterPods": "true", **({"cursor": cursor} if cursor else {})})
            if not isinstance(page.get("pods"), list):
                raise ApiError(None, "no Pod list in the answer")
            out += page["pods"]
            more = page.get("pagination") or {}
            cursor = more.get("nextCursor")
            if not more.get("hasNextPage") or not cursor:
                return out

    def pod(self, pod_id: str) -> dict | None:
        """None if it no longer exists."""
        try:
            pod = self.call("GET", f"/pods/{pod_id}")
        except ApiError as e:
            if e.status == 404:
                return None
            raise
        return None if pod.get("status") == "TERMINATED" else pod

    def create(self, body: dict, key: str) -> dict:
        return self.call("POST", "/pods", body, key=key)

    def delete(self, pod_id: str) -> None:
        self.call("DELETE", f"/pods/{pod_id}")

    def stop(self, pod_id: str) -> None:
        self.call("POST", f"/pods/{pod_id}/action", {"action": "stop"})

    def balance(self) -> tuple[float, str]:
        b = self.call("GET", "/billing/balance")
        return float(b["balanceAmount"]), str(b["billingMode"])

    def gpus(self, availability: bool = False) -> list[dict]:
        query = {"include": "AVAILABILITY", "product": "POD", "cloud": "SECURE", "count": 1} if availability else None
        return self.call("GET", "/catalog/gpus", query=query)["gpus"]
