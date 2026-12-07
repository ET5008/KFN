"""Worker loop independent of the dashboard; remote mode needs no database credentials."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from .slack_client import NoRedirect, RetryLater, SlackClient, SlackError


class LocalTransport:
    def task(self):
        from django.db import close_old_connections
        from .slack_sync import task
        close_old_connections()
        return task()

    def apply(self, revision, action, data):
        from .slack_sync import apply
        return apply(revision, action, data)


class BasicAuth:
    """Header for the shared-password gate in front of the deployed app (config/access.py)."""

    def __init__(self, password):
        self.header = "Basic " + base64.b64encode(("kfn:" + password).encode()).decode()

    def authenticate(self):
        return {"Authorization": self.header}


def allowed_host(hostname):
    custom = os.environ.get("KFN_PUBLIC_HOST", "").strip().lower()
    return hostname.endswith(".onrender.com") or (bool(custom) and hostname == custom)


class RemoteTransport:
    def __init__(self, url, key, *, password=None, opener=None):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or not allowed_host(parsed.hostname) or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.port not in (None, 443):
            raise ValueError("Use the exact HTTPS origin of the deployed app (*.onrender.com or KFN_PUBLIC_HOST)")
        if len(key) < 32:
            raise ValueError("KFN_SLACK_WORKER_KEY must be at least 32 characters")
        self.url = url.rstrip("/") + "/api/slack/worker/"
        self.key = key
        self.password = password
        self.opener = opener or build_opener(NoRedirect())
        self.config = None

    def request(self, payload=None):
        # The app's shared password gets through the gate; the worker key authorizes the endpoint.
        if self.config is None:
            password = self.password if self.password is not None else os.environ.get("KFN_ACCESS_PASSWORD", "")
            if not password:
                raise SlackError("KFN_ACCESS_PASSWORD is not set")
            self.config = BasicAuth(password)
        headers = dict(self.config.authenticate())
        headers.update({"X-KFN-Worker-Key": self.key, "Content-Type": "application/json", "Accept": "application/json"})
        body = json.dumps(payload).encode() if payload is not None else None
        try:
            with self.opener.open(Request(self.url, data=body, headers=headers, method="POST" if body else "GET"), timeout=45) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 409:
                raise SlackError("backend_conflict_or_disabled") from None
            raise SlackError("backend_http_" + str(error.code)) from None
        except (URLError, TimeoutError, OSError, json.JSONDecodeError):
            raise SlackError("backend_unreachable") from None

    def task(self):
        return self.request()

    def apply(self, revision, action, data):
        return self.request({"revision": revision, "action": action, "data": data})


def step(transport, client, *, testing=False, now=None):
    current = transport.task()
    if not current["enabled"] and not testing:
        raise SlackError("sync_disabled")
    now = now or datetime.now(timezone.utc)
    due = current.get("next_run")
    if due:
        remaining = (datetime.fromisoformat(due) - now).total_seconds()
        if remaining > 0:
            return min(remaining, 10)
    revision = current["revision"]
    try:
        if client.channel_id is None:
            connected = client.connect()
            if current["channel_id"] and current["channel_id"] != connected["channel_id"]:
                raise SlackError("authorized_channel_changed")
            transport.apply(revision, "connect", connected)
        elif current.get("poll_due"):
            transport.apply(revision, "begin_poll", {})
        elif not current["progress"]:
            # Verify name/authorization before each complete scan, never auto-switch IDs.
            client.verify_channel()
            transport.apply(revision, "begin", {})
        else:
            transport.apply(revision, "page", client.fetch_page(current["progress"]))
    except RetryLater as retry:
        transport.apply(revision, "retry", {"delay": retry.delay, "code": str(retry)})
        if not current["channel_id"]:
            client.channel_id = None
        return min(retry.delay, 10)
    except SlackError as error:
        if str(error) in ("invalid_cursor", "invalid_ts_latest", "invalid_ts_oldest"):
            transport.apply(revision, "restart", {})
            return 1
        transport.apply(revision, "retry", {"delay": 60, "code": str(error)})
        # No progress is discarded, and missing posts are never inferred on a failed scan.
        client.channel_id = None
        return 10
    return 0


def refresh_one_profile(transport, client, *, now=None):
    """Use idle time for names without changing the message-polling step contract."""
    current = transport.task()
    now = now or datetime.now(timezone.utc)
    due = current.get("next_run")
    remaining = (datetime.fromisoformat(due) - now).total_seconds() if due else 0
    user_id = current.get("profile_user_id")
    if remaining <= 2 or current["progress"] or current.get("error") or not client.channel_id or not user_id:
        return 10
    try:
        profile = client.fetch_profile(user_id)
        transport.apply(current["revision"], "profile", profile)
        return 0.05
    except RetryLater as retry:
        if str(retry) != "pacing":
            transport.apply(current["revision"], "retry", {"delay": retry.delay, "code": str(retry)})
        return min(retry.delay, remaining, 10)
    except SlackError as error:
        code = "missing_scope" if str(error).startswith("missing_scope") else "user_not_found" if str(error) == "user_not_found" else "profile_unavailable"
        transport.apply(current["revision"], "profile", {"user_id": user_id, "error": code})
        return 0.05


def run(transport, client, *, once=False, testing=False, sleep=time.sleep):
    previous_sync = transport.task().get("last_sync")
    while True:
        try:
            delay = step(transport, client, testing=testing)
            current = transport.task()
            transient = {"pacing", "rate_limited", "ratelimited", "slack_unavailable", "slack_unreachable", "internal_error", "fatal_error", "service_unavailable"}
            if once and current.get("error") and current["error"] not in transient:
                raise SlackError("sync_incomplete: " + current["error"])
            if once and current.get("last_sync") != previous_sync and not current["progress"] and not current.get("error"):
                return
            if delay > 2:
                delay = min(delay, refresh_one_profile(transport, client))
            sleep(max(0.05, delay))
        except KeyboardInterrupt:
            return
        except Exception as error:
            # Auth/config/transport/DB failures: no request bodies or tokens in logs.
            print("Slack worker paused (" + type(error).__name__ + "); retrying in 10 seconds", flush=True)
            if once:
                raise SlackError("worker_failed; inspect connection status and credentials") from None
            sleep(10)
