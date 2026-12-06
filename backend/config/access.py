"""Shared-password gate: HTTP Basic auth in front of the whole app (API and frontend).

KFN has a single organizer and no logins (SPEC.md), so on a public host this is the only
access control. Set KFN_ACCESS_PASSWORD; any username is accepted. With no password set
(local dev and tests) the gate is off; settings.py refuses to start in production without one.
The browser asks once, then sends the header on every same-origin request, so the frontend
needs no change. /api/health/ stays open for the host's health check.

Browsers also attach saved Basic credentials to cross-site form posts, so while the gate is on,
changes (POST/PUT/PATCH/DELETE) whose Origin header names another site are refused, using the same
rule as the Slack views. Non-browser clients send no Origin and are unaffected.
"""

from __future__ import annotations

import base64
import binascii
import hmac
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpRequest, HttpResponse

OPEN_PATHS = frozenset({"/api/health/"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def cross_site(request: HttpRequest) -> bool:
    origin = request.headers.get("Origin")
    return bool(origin) and urlsplit(origin).netloc != request.get_host()


def password_from(header: str) -> str | None:
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        decoded = base64.b64decode(encoded.strip(), validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return None
    user, sep, password = decoded.partition(":")
    return password if sep else None


class SharedPasswordMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        expected = settings.ACCESS_PASSWORD
        if not expected or request.path in OPEN_PATHS:
            return self.get_response(request)
        given = password_from(request.headers.get("Authorization", ""))
        if given is not None and hmac.compare_digest(given.encode(), expected.encode()):
            if request.method not in SAFE_METHODS and cross_site(request):
                return HttpResponse("Cross-origin changes are forbidden", status=403, content_type="text/plain")
            return self.get_response(request)
        response = HttpResponse("Authentication required", status=401, content_type="text/plain")
        response["WWW-Authenticate"] = 'Basic realm="KFN", charset="UTF-8"'
        return response
