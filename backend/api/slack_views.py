"""Organizer review endpoints and a separately authenticated, revision-fenced worker API."""
from __future__ import annotations

import hmac
from urllib.parse import urlsplit

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Person, Round, SlackIdentity, SlackPost
from .slack_client import WORKSPACE
from .slack_sync import StaleTask, apply, slack_encounters, state, task


def _same_origin(request):
    origin = request.headers.get("Origin")
    return not origin or urlsplit(origin).netloc == request.get_host()


def _post(post, info):
    return {"id": post.id, "ts": post.ts, "author_id": post.author_id, "mentioned_ids": post.mentioned_ids,
            "image_count": len(post.images), "unavailable": post.unavailable, "excluded": post.excluded,
            "decision": post.decision, "linked_round_id": post.linked_round_id,
            "participant_override": post.participant_override, "correction_note": post.correction_note, **info}


@api_view(["GET"])
def status(request):
    saved = state()
    fresh = saved.last_contact and (timezone.now() - saved.last_contact).total_seconds() < 180
    connection = "error" if saved.error else "connected" if fresh and saved.channel_id else "offline"
    if not settings.SLACK_SYNC_ENABLED:
        connection = "test" if settings.SLACK_TEST_MODE else "disabled"
    encounters = slack_encounters()
    try:
        limit = min(200, max(1, int(request.query_params.get("limit", 30))))
        offset = max(0, int(request.query_params.get("offset", 0)))
    except ValueError:
        return Response({"detail": "Invalid pagination"}, status=400)
    identities = SlackIdentity.objects.filter(workspace_id=WORKSPACE).order_by("user_id")
    return Response({
        "connection": connection, "enabled": settings.SLACK_SYNC_ENABLED, "test_mode": settings.SLACK_TEST_MODE,
        "channel_id": saved.channel_id or None, "channel_name": saved.channel_name,
        "last_sync": saved.last_sync, "last_contact": saved.last_contact, "syncing": bool(saved.progress or saved.poll_progress),
        "error": saved.error or None, "imported_posts": sum(not p.unavailable for p, _ in encounters),
        "total_records": len(encounters), "review_count": sum(i["needs_review"] for _, i in encounters),
        "identities": list(identities.values("id", "user_id", "person_id", "real_name", "display_name")),
        "encounters": [_post(p, i) for p, i in encounters[offset:offset + limit]],
        "next_offset": offset + limit if offset + limit < len(encounters) else None,
    })


@api_view(["POST"])
def sync(request):
    if not _same_origin(request):
        return Response({"detail": "Cross-origin changes are forbidden"}, status=403)
    if not settings.SLACK_SYNC_ENABLED:
        return Response({"detail": "Enable synchronization after local test review"}, status=409)
    saved = state()
    # Queue work; an HTTP request never runs a long Slack import or needs its token.
    saved.next_run = timezone.now()
    saved.save(update_fields=["next_run"])
    return Response({"queued": True}, status=202)


@api_view(["PATCH"])
@transaction.atomic
def identity(request, identity_id):
    if not _same_origin(request):
        return Response({"detail": "Cross-origin changes are forbidden"}, status=403)
    item = SlackIdentity.objects.filter(pk=identity_id, workspace_id=WORKSPACE).first()
    if not item:
        return Response({"detail": "Unknown Slack identity"}, status=404)
    person_id = request.data.get("person_id")
    if set(request.data) != {"person_id"} or (person_id is not None and (type(person_id) is not int or not Person.objects.filter(pk=person_id).exists())):
        return Response({"detail": "Choose an existing participant or null"}, status=400)
    item.person_id = person_id
    item.save(update_fields=["person"])
    return Response({"id": item.id, "user_id": item.user_id, "person_id": item.person_id,
                     "real_name": item.real_name, "display_name": item.display_name})


@api_view(["PATCH"])
@transaction.atomic
def encounter(request, post_id):
    if not _same_origin(request):
        return Response({"detail": "Cross-origin changes are forbidden"}, status=403)
    post = SlackPost.objects.select_for_update().filter(pk=post_id, workspace_id=WORKSPACE).first()
    if not post:
        return Response({"detail": "Unknown encounter"}, status=404)
    data = request.data
    allowed = {"excluded", "decision", "linked_round_id", "participant_override", "correction_note"}
    if not isinstance(data, dict) or not data or set(data) - allowed:
        return Response({"detail": "Invalid correction fields"}, status=400)
    if "excluded" in data and type(data["excluded"]) is not bool:
        return Response({"detail": "excluded must be boolean"}, status=400)
    decision = data.get("decision", post.decision)
    linked = data.get("linked_round_id", post.linked_round_id)
    if decision not in ("auto", "separate", "round"):
        return Response({"detail": "Invalid decision"}, status=400)
    if decision == "round" and (type(linked) is not int or not Round.objects.filter(pk=linked, confirmed=True).exists()):
        return Response({"detail": "Choose an existing confirmed round"}, status=400)
    override = data.get("participant_override", post.participant_override)
    if override is not None and (not isinstance(override, list) or not all(type(x) is int for x in override) or len(override) != len(set(override)) or Person.objects.filter(pk__in=override).count() != len(override)):
        return Response({"detail": "Participant override must contain unique existing participant IDs or null"}, status=400)
    note = data.get("correction_note", post.correction_note)
    if not isinstance(note, str) or len(note) > 500:
        return Response({"detail": "Correction note must be at most 500 characters"}, status=400)
    for key, value in data.items():
        setattr(post, key, value)
    post.linked_round_id = linked if decision == "round" else None
    post.save()
    return Response({"updated": True})


@api_view(["GET", "POST"])
def worker(request):
    key = settings.SLACK_WORKER_KEY
    supplied = request.headers.get("X-KFN-Worker-Key", "")
    if len(key) < 32 or not hmac.compare_digest(key.encode(), supplied.encode()):
        return Response({"detail": "Worker authentication required"}, status=403)
    if not settings.SLACK_SYNC_ENABLED:
        return Response({"detail": "Synchronization disabled"}, status=409)
    if request.method == "GET":
        return Response(task())
    try:
        if type(request.data.get("revision")) is not int:
            raise ValueError("Integer revision required")
        result = apply(request.data["revision"], request.data.get("action"), request.data.get("data", {}))
        return Response(result)
    except StaleTask:
        return Response({"detail": "Stale task; reload persisted state"}, status=409)
    except (ValueError, TypeError, KeyError):
        return Response({"detail": "Invalid worker page"}, status=400)
