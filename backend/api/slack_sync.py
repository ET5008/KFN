"""Resumable, revision-fenced snapshots shared by direct and external workers."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from itertools import combinations
import re
import time
import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import GroupMember, SlackIdentity, SlackPost, SlackSyncState
from .slack_client import CHANNEL_NAME, WORKSPACE, timestamp, validate_post


class StaleTask(Exception):
    pass


def state():
    return SlackSyncState.objects.get_or_create(key="pictures")[0]


def task():
    saved = state()
    deadlines = [d for d in (saved.next_run, saved.retry_after) if d]
    cutoff = timezone.now() - timedelta(days=1)
    known = SlackIdentity.objects.filter(workspace_id=WORKSPACE)
    profiles = known.filter(name_checked_at__isnull=True) | known.filter(name_checked_at__lt=cutoff)
    profile_user = None
    if not known.filter(name_error="missing_scope", name_checked_at__gte=cutoff).exists():
        profile_user = profiles.order_by("name_checked_at", "user_id").values_list("user_id", flat=True).first()
    poll_due = bool(saved.progress and not saved.poll_progress and saved.last_poll and timezone.now() >= saved.last_poll + timedelta(seconds=60))
    return {"revision": saved.revision, "channel_id": saved.channel_id, "progress": saved.poll_progress or saved.progress,
            "poll_due": poll_due,
            "profile_user_id": profile_user,
            "next_run": max(deadlines).isoformat() if deadlines else None,
            "last_sync": saved.last_sync.isoformat() if saved.last_sync else None, "error": saved.error,
            "enabled": settings.SLACK_SYNC_ENABLED}


def start_progress():
    return {"scan": str(uuid.uuid4()), "boundary": f"{time.time():.6f}", "phase": "history", "cursor": "", "threads": [], "thread_index": 0}


@transaction.atomic
def apply(revision, action, data):
    # CAS works on SQLite too; PostgreSQL holds this row lock until commit. Never hold it over HTTP.
    if SlackSyncState.objects.filter(key="pictures", revision=revision).update(revision=revision + 1) != 1:
        raise StaleTask("Another worker already committed this task")
    saved = SlackSyncState.objects.get(key="pictures")
    now = timezone.now()
    if saved.retry_after and saved.retry_after > now and action in ("begin", "begin_poll", "page", "restart"):
        raise ValueError("Slack retry deadline has not passed")
    saved.last_contact = now
    if action == "connect":
        if data.get("workspace_id") != WORKSPACE or data.get("channel_name") != CHANNEL_NAME:
            raise ValueError("Only the authorized workspace pictures channel is permitted")
        channel_id = data.get("channel_id", "")
        if not channel_id.startswith("C") or not channel_id.isalnum():
            raise ValueError("Invalid channel ID")
        if saved.channel_id and saved.channel_id != channel_id:
            raise ValueError("Channel ID changed; administrator review is required")
        saved.channel_id = channel_id
        saved.error = ""
    elif action == "begin":
        if not saved.channel_id or saved.progress:
            raise ValueError("Cannot start this scan")
        if saved.next_run and saved.next_run > now:
            raise ValueError("Scan is not due")
        saved.progress = start_progress()
        saved.last_poll = now
        saved.error = ""
    elif action == "begin_poll":
        if not saved.progress or saved.poll_progress or not saved.last_poll or now < saved.last_poll + timedelta(seconds=60):
            raise ValueError("Recent poll is not due")
        saved.poll_progress = start_progress()
        # Overlap one second; primary keys make this safe, including exact boundaries.
        saved.poll_progress["oldest"] = f"{saved.last_poll.timestamp() - 1:.6f}"
        saved.last_poll = now
        saved.error = ""
    elif action == "retry":
        delay = min(max(float(data.get("delay", 60)), 1), 86400)
        saved.retry_after = now + timedelta(seconds=delay)
        # Only sanitized codes, never an exception containing a token or request URL.
        code = str(data.get("code", "sync_failed"))[:200]
        if not re.fullmatch(r"[a-z_]+(?: for [a-z.]+: [a-z_:,]+)?", code):
            code = "sync_failed"
        saved.error = "" if code == "pacing" else code
    elif action == "restart":
        # Expired Slack pagination cursors cannot be resumed; start a fresh, safe snapshot.
        saved.progress = start_progress()
        saved.poll_progress = {}
        saved.last_poll = now
        saved.next_run = None
        saved.retry_after = None
        saved.error = ""
    elif action == "profile":
        identity = SlackIdentity.objects.filter(workspace_id=WORKSPACE, user_id=data.get("user_id")).first()
        if identity is None:
            raise ValueError("Only identities imported from pictures may be enriched")
        allowed = {"user_id", "real_name", "display_name", "error"}
        if set(data) - allowed:
            raise ValueError("Only profile names are accepted")
        error = data.get("error", "")
        if error not in ("", "missing_scope", "user_not_found", "profile_unavailable"):
            raise ValueError("Invalid profile error")
        if not error:
            for field in ("real_name", "display_name"):
                value = data.get(field, "")
                if not isinstance(value, str) or len(value) > 255:
                    raise ValueError("Invalid profile name")
                setattr(identity, field, value.strip())
        identity.name_error = error
        identity.name_checked_at = now
        identity.save()
    elif action == "page":
        polling = bool(saved.poll_progress)
        progress = (saved.poll_progress or saved.progress).copy()
        if not progress:
            raise ValueError("No active scan")
        posts = data.get("posts", [])
        if not isinstance(posts, list) or len(posts) > 1000:
            raise ValueError("Invalid page size")
        for incoming in posts:
            post = validate_post(incoming)
            if Decimal(post["ts"]) > Decimal(progress["boundary"]):
                raise ValueError("Post outside snapshot boundary")
            keys = {"workspace_id": WORKSPACE, "channel_id": saved.channel_id, "ts": post.pop("ts")}
            if post["images"]:
                seen = progress["scan"]
                if polling and saved.progress and Decimal(keys["ts"]) <= Decimal(saved.progress["boundary"]):
                    seen = saved.progress["scan"]
                SlackPost.objects.update_or_create(**keys, defaults={**post, "seen_scan": seen, "unavailable": False})
                for user in set([post["author_id"], *post["mentioned_ids"]]):
                    SlackIdentity.objects.get_or_create(workspace_id=WORKSPACE, user_id=user)
            else:
                SlackPost.objects.filter(**keys).update(images=[], unavailable=True, seen_scan=progress["scan"])
        if progress["phase"] == "history":
            for thread in data.get("threads", []):
                timestamp(thread)
                if thread not in progress["threads"]:
                    progress["threads"].append(thread)
        cursor = data.get("cursor", "")
        if not isinstance(cursor, str) or len(cursor) > 4096:
            raise ValueError("Invalid cursor")
        if cursor and cursor == progress["cursor"]:
            raise ValueError("Slack cursor did not advance")
        progress["cursor"] = cursor
        if not cursor:
            if progress["phase"] == "replies":
                progress["thread_index"] += 1
            else:
                progress["phase"] = "replies"
            if progress["thread_index"] >= len(progress["threads"]):
                # Absence is authoritative only after ALL pages AND threads succeeded.
                # Missing can mean deletion, retention, or visibility loss; never erase the record.
                if not polling:
                    missing = SlackPost.objects.filter(workspace_id=WORKSPACE, channel_id=saved.channel_id).exclude(seen_scan=progress["scan"])
                    ids = [p.id for p in missing.only("id", "ts") if Decimal(p.ts) <= Decimal(progress["boundary"])]
                    SlackPost.objects.filter(id__in=ids).update(unavailable=True)
                    saved.last_sync = now
                    # Fixed cadence from scan start, not 60 seconds after a potentially slow scan.
                    next_tick = datetime.fromtimestamp(float(progress["boundary"]), dt_timezone.utc) + timedelta(seconds=60)
                    saved.next_run = max(now, next_tick)
                progress = {}
        if polling:
            saved.poll_progress = progress
        else:
            saved.progress = progress
        saved.error = ""
        saved.retry_after = None
        if progress or polling:
            saved.next_run = None
    else:
        raise ValueError("Unknown sync action")
    saved.save()
    return task()


def round_pairs_by_date():
    groups = {}
    for member in GroupMember.objects.filter(round__confirmed=True).select_related("round"):
        key = (member.round_id, member.group_id, member.round.created_at.date().isoformat())
        groups.setdefault(key, []).append(member.person_id)
    dated = {}
    rounds = {}
    for (rid, _, day), members in groups.items():
        pairs = {frozenset(p) for p in combinations(set(members), 2)}
        rounds.setdefault(rid, set()).update(pairs)
        for pair in pairs:
            dated.setdefault((day, pair), set()).add(rid)
    return dated, rounds


def encounter_info(post, identities, dated, rounds):
    slack_users = sorted(set([post.author_id, *post.mentioned_ids]) - {""})
    unmatched = [user for user in slack_users if identities.get(user) is None]
    members = set(post.participant_override if post.participant_override is not None else [identities[u] for u in slack_users if identities.get(u) is not None])
    pairs = {frozenset(p) for p in combinations(members, 2)}
    day = datetime.fromtimestamp(int(Decimal(post.ts)), dt_timezone.utc).date().isoformat()
    candidates = sorted({rid for pair in pairs for rid in dated.get((day, pair), set())})
    blocked = set()
    if post.decision == "round":
        blocked = rounds.get(post.linked_round_id, set())
        # If a linked round vanished, require a new decision instead of silently re-counting.
        if post.linked_round_id is None:
            blocked = pairs
    elif post.decision == "auto":
        blocked = {pair for pair in pairs if dated.get((day, pair))}
    counted = pairs - blocked
    if post.excluded or post.unavailable or not post.images:
        counted = set()
    return {"participants": sorted(members), "unmatched_ids": unmatched, "candidate_round_ids": candidates,
            "counted_pairs": [sorted(p) for p in sorted(counted, key=lambda p: sorted(p))],
            "needs_review": (post.decision == "auto" and bool(candidates)) or (post.decision == "round" and post.linked_round_id is None)}


def slack_encounters():
    identities = dict(SlackIdentity.objects.filter(workspace_id=WORKSPACE).values_list("user_id", "person_id"))
    dated, rounds = round_pairs_by_date()
    return [(post, encounter_info(post, identities, dated, rounds)) for post in SlackPost.objects.filter(workspace_id=WORKSPACE).order_by("-ts")]
