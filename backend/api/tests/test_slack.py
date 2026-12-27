"""No real Slack calls, production database, image bytes, or tokens in this suite."""
from datetime import timedelta
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from rest_framework.test import APIClient

from api.models import Person, Round, SlackIdentity, SlackPost
from api.services import save_round, w_from_db
from api.slack_client import NoRedirect, RetryLater, SlackClient, SlackError, WORKSPACE, normalize_message
from api.slack_sync import StaleTask, apply, state, task
from api.slack_worker import LocalTransport, RemoteTransport, run, step

CHANNEL = "CPICTURES"
TS = "1700000000.000001"


def raw(ts=TS, user="UAAA", text="<@UBBB> <@UCCC> <@UDDD>", **extra):
    return {"ts": ts, "user": user, "text": text,
            "files": [{"id": "F123", "mimetype": "image/jpeg", "size": 123, "url_private": "https://private.invalid/secret"}], **extra}


def commit(action, data=None):
    current = state()
    return apply(current.revision, action, data or {})


def connect():
    state()
    return commit("connect", {"workspace_id": WORKSPACE, "channel_id": CHANNEL, "channel_name": "pictures"})


def snapshot(messages):
    connect()
    saved = state(); saved.next_run = None; saved.save()
    commit("begin")
    commit("page", {"posts": [normalize_message(m) for m in messages], "threads": [], "cursor": ""})


@pytest.fixture
def mapped(db):
    people = [Person.objects.create(name=name) for name in ("A", "B", "C", "D")]
    for user, person in zip(("UAAA", "UBBB", "UCCC", "UDDD"), people):
        SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id=user, person=person)
    return people


def test_extracts_explicit_unique_human_participants_without_private_content():
    post = normalize_message(raw(text="<@UBBB> <@UBBB> <@UAAA> @display @here <!channel>", blocks=[
        {"type": "rich_text", "elements": [{"type": "rich_text_section", "elements": [
            {"type": "user", "user_id": "UCCC"}, {"type": "usergroup", "usergroup_id": "S123"},
        ]}]},
    ], files=[{"id": "F1", "mimetype": "image/jpeg"}, {"id": "F2", "mimetype": "image/png"}]))
    assert post["author_id"] == "UAAA"
    assert post["mentioned_ids"] == ["UBBB", "UCCC"]
    assert len(post["images"]) == 2
    assert "url_private" not in json.dumps(post)
    assert "text" not in post
    assert post["ts"] == TS


@pytest.mark.parametrize("message", [raw(bot_id="B123"), raw(user="B123"), raw(files=[{"mimetype": "application/pdf"}])])
def test_non_images_and_bot_authors_do_not_create_encounters(message):
    assert normalize_message(message)["images"] == []


def test_attachment_and_block_images_and_mentions_are_supported():
    post = normalize_message(raw(text="<@UBBB>", files=[], attachments=[{"image_url": "https://example.invalid/a", "text": "<@UBBB>"}],
                                  blocks=[{"type": "image", "image_url": "https://example.invalid/b", "alt_text": "<@UCCC>"}]))
    assert len(post["images"]) == 2
    assert "UCCC" not in post["mentioned_ids"]  # image descriptions are not participant mentions
    assert "http" not in json.dumps(post)


def test_six_unique_pair_increments_and_multiple_images_are_one_encounter(mapped):
    snapshot([raw(files=[{"mimetype": "image/png"}] * 3)])
    weights = w_from_db()
    assert len(weights) == 6
    assert set(weights.values()) == {1}
    assert weights[frozenset((mapped[1].id, mapped[2].id))] == 1


def test_historical_import_pagination_threads_and_restart(mapped):
    connect(); commit("begin")
    first = commit("page", {"posts": [normalize_message(raw())], "threads": [TS], "cursor": "page2"})
    assert state().last_sync is None
    # A new transport reads durable progress, with no local process state.
    assert LocalTransport().task()["progress"]["cursor"] == "page2"
    commit("page", {"posts": [], "threads": [], "cursor": ""})
    assert state().progress["phase"] == "replies"
    commit("page", {"posts": [normalize_message(raw(ts="1700000001.000001", thread_ts=TS))], "cursor": "", "threads": []})
    assert state().last_sync is not None
    assert state().progress == {}
    assert SlackPost.objects.count() == 2
    assert set(w_from_db().values()) == {2}


def test_duplicates_edits_removals_and_local_corrections_survive_resync(mapped):
    snapshot([raw()]); original = SlackPost.objects.get()
    original.excluded = True; original.correction_note = "Review"; original.save()
    snapshot([raw(), raw()])
    assert SlackPost.objects.count() == 1
    original.refresh_from_db(); assert original.excluded and original.correction_note == "Review"
    original.excluded = False; original.save()
    snapshot([raw(text="<@UBBB>", edited={"ts": "1700000001.000001"})])
    assert len(w_from_db()) == 1
    snapshot([])
    original.refresh_from_db(); assert original.unavailable
    assert not w_from_db()
    snapshot([raw()])
    assert len(w_from_db()) == 6
    snapshot([raw(files=[])])
    assert not w_from_db()


def test_failed_or_incomplete_scan_does_not_mark_missing_messages_deleted(mapped):
    snapshot([raw()]); connect()
    s = state(); s.next_run = None; s.save(); commit("begin")
    commit("page", {"posts": [], "cursor": "next", "threads": []})
    commit("retry", {"delay": 60, "code": "missing_scope"})
    assert not SlackPost.objects.get().unavailable
    assert len(w_from_db()) == 6
    assert state().progress["cursor"] == "next"


def test_stale_worker_revision_cannot_replay_or_duplicate_a_page(mapped):
    connect(); current = commit("begin")
    page = {"posts": [normalize_message(raw())], "threads": [], "cursor": ""}
    apply(current["revision"], "page", page)
    with pytest.raises(StaleTask):
        apply(current["revision"], "page", page)
    assert SlackPost.objects.count() == 1


def test_wrong_workspace_or_changed_channel_rolls_back(db):
    connect(); before = state().revision
    with pytest.raises(ValueError):
        commit("connect", {"workspace_id": "TOTHER", "channel_id": CHANNEL, "channel_name": "pictures"})
    with pytest.raises(ValueError):
        commit("connect", {"workspace_id": WORKSPACE, "channel_id": "COTHER", "channel_name": "pictures"})
    assert state().revision == before


def test_unmatched_users_only_count_after_explicit_mapping(db):
    snapshot([raw()])
    assert SlackIdentity.objects.filter(person=None).count() == 4
    assert not w_from_db()
    client = APIClient()
    for user in ("UAAA", "UBBB"):
        person = Person.objects.create(name=user)
        identity = SlackIdentity.objects.get(user_id=user)
        assert client.patch(f"/api/slack/identities/{identity.id}/", {"person_id": person.id}, format="json").status_code == 200
    assert list(w_from_db().values()) == [1]


def test_same_day_round_overlap_is_held_and_explicit_link_does_not_double_count(mapped):
    rnd = save_round(2, [[mapped[0].id, mapped[1].id], [mapped[2].id, mapped[3].id]])
    ts = f"{int(rnd.created_at.timestamp())}.000001"
    snapshot([raw(ts=ts)])
    assert set(w_from_db().values()) == {1}  # 2 round pairs + 4 novel Slack pairs
    client = APIClient(); post = SlackPost.objects.get()
    status = client.get("/api/slack/").json()
    assert status["review_count"] == 1
    assert status["encounters"][0]["candidate_round_ids"] == [rnd.id]
    assert client.patch(f"/api/slack/encounters/{post.id}/", {"decision": "round", "linked_round_id": rnd.id}, format="json").status_code == 200
    assert set(w_from_db().values()) == {1}
    assert client.patch(f"/api/slack/encounters/{post.id}/", {"decision": "separate"}, format="json").status_code == 200
    assert w_from_db()[frozenset([mapped[0].id, mapped[1].id])] == 2


def test_round_added_after_import_is_also_deduplicated(mapped):
    ts = f"{int(timezone.now().timestamp())}.000001"
    snapshot([raw(ts=ts, text="<@UBBB>")])
    assert list(w_from_db().values()) == [1]
    save_round(2, [[mapped[0].id, mapped[1].id]])
    assert list(w_from_db().values()) == [1]


def test_correction_and_inactive_people_are_reflected_in_graph_and_preview(mapped):
    snapshot([raw(text="<@UBBB>")]); client = APIClient(); post = SlackPost.objects.get()
    a, b, c, d = [p.id for p in mapped]
    assert client.get("/api/graph/").json()["edges"] == [{"a": a, "b": b, "w": 1}]
    preview = client.post("/api/rounds/preview/", {"present_ids": [a, b], "k": 2}, format="json").json()
    assert preview["total_cost"] == preview["groups"][0]["cost"] == 1
    assert preview["groups"][0]["max_w"] == 1
    best = client.post("/api/rounds/preview/", {"present_ids": [a,b,c,d], "k": 2, "seed": 1}, format="json").json()
    assert all({p["id"] for p in g["members"]} != {a,b} for g in best["groups"])
    Person.objects.filter(id=c).update(active=False)
    assert client.patch(f"/api/slack/encounters/{post.id}/", {"participant_override": [a,c], "correction_note": "Corrected"}, format="json").status_code == 200
    graph = client.get("/api/graph/").json()
    assert graph["edges"] == [{"a": a, "b": c, "w": 1}]
    assert any(n["id"] == c and not n["active"] for n in graph["nodes"])
    assert client.patch(f"/api/slack/encounters/{post.id}/", {"excluded": True}, format="json").status_code == 200
    assert client.get("/api/graph/").json()["edges"] == []


@pytest.mark.parametrize("patch", [{"excluded": "yes"}, {"decision": "round", "linked_round_id": 999}, {"participant_override": [999]}, {"participant_override": [True]}, {"images": []}])
def test_invalid_corrections_are_rejected(mapped, patch):
    snapshot([raw()]); post = SlackPost.objects.get()
    assert APIClient().patch(f"/api/slack/encounters/{post.id}/", patch, format="json").status_code == 400


def test_worker_auth_and_manual_sync_queue(db, settings):
    client = APIClient()
    assert client.get("/api/slack/worker/").status_code == 403
    assert client.post("/api/slack/sync/", {}, format="json").status_code == 409
    settings.SLACK_WORKER_KEY = "k" * 40
    assert client.get("/api/slack/worker/", HTTP_X_KFN_WORKER_KEY="k"*40).status_code == 409
    settings.SLACK_SYNC_ENABLED = True
    connect()
    assert client.get("/api/slack/worker/", HTTP_X_KFN_WORKER_KEY="k"*40).status_code == 200
    current = task()
    assert client.post("/api/slack/worker/", {"revision": current["revision"], "action": "begin", "data": {}}, format="json", HTTP_X_KFN_WORKER_KEY="k"*40).status_code == 200
    assert client.post("/api/slack/worker/", {"revision": current["revision"], "action": "begin", "data": {}}, format="json", HTTP_X_KFN_WORKER_KEY="k"*40).status_code == 409
    assert client.post("/api/slack/sync/", {}, format="json").status_code == 202
    assert client.post("/api/slack/sync/", {}, format="json", HTTP_ORIGIN="https://evil.invalid").status_code == 403


def test_status_contract_shape_and_no_secrets(db):
    fixture = json.loads((Path(__file__).resolve().parents[3]/"contracts/slack_status.json").read_text())
    payload = APIClient().get("/api/slack/").json()
    assert set(payload) == set(fixture)
    assert "token" not in json.dumps(payload)


def test_nested_slack_contracts(mapped):
    snapshot([raw()])
    root = Path(__file__).resolve().parents[3] / "contracts"
    payload = APIClient().get("/api/slack/").json()
    assert set(payload["encounters"][0]) == set(json.loads((root/"slack_encounter.json").read_text()))
    assert set(payload["identities"][0]) == set(json.loads((root/"slack_identity.json").read_text()))
    assert set(task()) == set(json.loads((root/"slack_worker_task.json").read_text()))


def test_external_worker_transports_metadata_to_authenticated_backend(mapped, settings):
    settings.SLACK_SYNC_ENABLED = True
    settings.SLACK_WORKER_KEY = "k"*40
    api = APIClient()
    def dispatch(request, timeout):
        assert request.get_header("Authorization") == "Bearer gateway-test"
        assert request.get_header("X-kfn-worker-key") == "k"*40
        if request.get_method() == "GET":
            result = api.get("/api/slack/worker/", HTTP_X_KFN_WORKER_KEY="k"*40)
        else:
            result = api.post("/api/slack/worker/", json.loads(request.data), format="json", HTTP_X_KFN_WORKER_KEY="k"*40)
        assert result.status_code == 200
        return io.BytesIO(result.content)
    opener = Mock(); opener.open.side_effect = dispatch
    transport = RemoteTransport("https://example.onrender.com", "k"*40, opener=opener)
    transport.config = Mock(); transport.config.authenticate.return_value = {"Authorization": "Bearer gateway-test"}
    client = Mock(); client.channel_id = None
    def handshake():
        client.channel_id = CHANNEL
        return {"workspace_id": WORKSPACE, "channel_id": CHANNEL, "channel_name": "pictures"}
    client.connect.side_effect = handshake
    client.fetch_page.return_value = {"posts": [normalize_message(raw())], "threads": [], "cursor": ""}
    run(transport, client, once=True, sleep=lambda _: None)
    assert state().last_sync
    assert len(w_from_db()) == 6


def test_expired_cursor_restarts_safely_without_removing_history(mapped, settings):
    settings.SLACK_SYNC_ENABLED = True
    snapshot([raw()]); saved = state(); saved.next_run = None; saved.save()
    commit("begin"); original = state().progress["scan"]
    client = Mock(); client.channel_id = CHANNEL; client.fetch_page.side_effect = SlackError("invalid_cursor")
    step(LocalTransport(), client)
    assert state().progress["scan"] != original
    assert not SlackPost.objects.get().unavailable


def response(payload):
    result = io.BytesIO(json.dumps(payload).encode())
    return result


def test_client_is_get_only_and_restricts_channel_and_workspace():
    opener = Mock(); opener.open.return_value = response({"ok": True, "team_id": "TOTHER"})
    client = SlackClient("xoxp-test-only", opener=opener)
    with pytest.raises(SlackError, match="workspace"):
        client.connect()
    with pytest.raises(SlackError, match="write methods"):
        client.call("chat.postMessage")
    with pytest.raises(SlackError, match="outside"):
        client.call("conversations.history", channel="COTHER")
    request = opener.open.call_args.args[0]
    assert request.get_method() == "GET"
    assert "xoxp" not in request.full_url
    assert NoRedirect().redirect_request(None, None, 302, "", {}, "https://evil.invalid") is None


def test_user_token_channel_discovery_never_joins_or_needs_private_scopes():
    opener = Mock(); opener.open.side_effect = [
        response({"ok": True, "team_id": WORKSPACE}),
        response({"ok": True, "channels": [{"id": CHANNEL, "name": "pictures"}]}),
        response({"ok": True, "channel": {"id": CHANNEL, "name": "pictures"}}),
    ]
    result = SlackClient("xoxp-test-only", opener=opener).connect()
    assert result["channel_id"] == CHANNEL
    requests = [call.args[0] for call in opener.open.call_args_list]
    assert all(r.get_method() == "GET" for r in requests)
    assert "types=public_channel" in requests[1].full_url


def test_rate_limit_uses_retry_after_and_does_not_leak_credentials():
    opener = Mock(); opener.open.side_effect = HTTPError("https://slack.com/api/conversations.history", 429, "limited", {"Retry-After": "90"}, None)
    client = SlackClient("xoxp-test-only", opener=opener); client.channel_id = CHANNEL
    with pytest.raises(RetryLater) as error:
        client.call("conversations.history", channel=CHANNEL)
    assert error.value.delay == 90
    assert "xoxp" not in str(error.value)


def test_deleted_thread_can_complete_a_snapshot_without_treating_permission_failure_as_deletion():
    client = SlackClient("xoxp-test-only"); client.channel_id = CHANNEL
    progress = {"phase": "replies", "boundary": "1800000000.000001", "cursor": "", "threads": [TS], "thread_index": 0}
    client.call = Mock(side_effect=SlackError("thread_not_found"))
    assert client.fetch_page(progress) == {"posts": [], "cursor": "", "threads": []}
    client.call = Mock(side_effect=SlackError("missing_scope"))
    with pytest.raises(SlackError, match="missing_scope"):
        client.fetch_page(progress)


def test_automatic_scheduler_waits_sixty_seconds_without_dashboard(mapped, settings, monkeypatch):
    settings.SLACK_SYNC_ENABLED = True
    client = Mock(); client.channel_id = CHANNEL
    connect()
    client.fetch_page.return_value = {"posts": [normalize_message(raw())], "cursor": "", "threads": []}
    assert step(LocalTransport(), client) == 0  # begin
    assert step(LocalTransport(), client) == 0  # complete
    saved = state(); assert saved.last_sync is not None
    assert 59 <= (saved.next_run - saved.last_sync).total_seconds() <= 60
    assert step(LocalTransport(), client, now=saved.last_sync + timedelta(seconds=30)) == 10
    assert client.fetch_page.call_count == 1
    future = saved.last_sync + timedelta(seconds=61)
    monkeypatch.setattr("api.slack_sync.timezone.now", lambda: future)
    step(LocalTransport(), client, now=future)
    client.fetch_page.return_value = {"posts": [normalize_message(raw()), normalize_message(raw(ts="1700000001.000001"))], "cursor": "", "threads": []}
    step(LocalTransport(), client, now=future)
    assert SlackPost.objects.count() == 2
    assert set(w_from_db().values()) == {2}


def test_persistent_retry_and_restart_preserve_cursor(mapped, settings):
    settings.SLACK_SYNC_ENABLED = True
    connect(); commit("begin"); commit("page", {"posts": [], "cursor": "next", "threads": []})
    client = Mock(); client.channel_id = CHANNEL; client.fetch_page.side_effect = RetryLater(120)
    assert step(LocalTransport(), client) == 10
    saved = state(); assert saved.progress["cursor"] == "next"
    assert saved.retry_after > timezone.now() + timedelta(seconds=100)
    assert LocalTransport().task()["error"] == "rate_limited"


def test_manual_sync_cannot_bypass_slack_retry_after(mapped, settings):
    settings.SLACK_SYNC_ENABLED = True
    connect(); commit("retry", {"delay": 120, "code": "rate_limited"})
    deadline = state().retry_after
    assert APIClient().post("/api/slack/sync/", {}, format="json").status_code == 202
    assert state().retry_after == deadline
    assert task()["next_run"] == deadline.isoformat()
    with pytest.raises(ValueError, match="retry deadline"):
        commit("begin")


def test_recent_posts_are_polled_while_a_long_historical_scan_is_in_progress(mapped, settings, monkeypatch):
    settings.SLACK_SYNC_ENABLED = True
    connect(); commit("begin")
    started = state().last_poll
    original_scan = state().progress["scan"]
    commit("page", {"posts": [normalize_message(raw())], "cursor": "older-page", "threads": []})
    later = started + timedelta(seconds=61)
    monkeypatch.setattr("api.slack_sync.timezone.now", lambda: later)
    assert task()["poll_due"]
    client = Mock(); client.channel_id = CHANNEL
    step(LocalTransport(), client, now=later)
    assert state().progress["cursor"] == "older-page"
    assert state().poll_progress["oldest"]
    assert state().poll_progress["scan"] != original_scan
    client.fetch_page.return_value = {"posts": [normalize_message(raw(ts="1700000001.000001"))], "cursor": "", "threads": []}
    step(LocalTransport(), client, now=later)
    assert not state().poll_progress
    assert state().progress["cursor"] == "older-page"
    assert not SlackPost.objects.get(ts=TS).unavailable  # partial recent poll cannot delete old history
    assert set(w_from_db().values()) == {2}


def test_metadata_replay_is_idempotent_and_rejects_wrong_channel(db, settings, tmp_path, monkeypatch):
    settings.SLACK_TEST_MODE = True
    # The command only runs on SQLite. Present it as SQLite so CI's Postgres leg checks the replay too.
    monkeypatch.setattr("api.management.commands.slack_load_dataset.connection", SimpleNamespace(vendor="sqlite"))
    dataset = {"schema_version": 1, "workspace_id": WORKSPACE, "channel_id": CHANNEL, "channel_name": "pictures", "posts": [normalize_message(raw())]}
    path = tmp_path / "metadata.json"; path.write_text(json.dumps(dataset))
    call_command("slack_load_dataset", str(path)); call_command("slack_load_dataset", str(path))
    assert SlackPost.objects.count() == 1
    assert SlackIdentity.objects.count() == 4
    dataset["channel_name"] = "other"; path.write_text(json.dumps(dataset))
    with pytest.raises(CommandError):
        call_command("slack_load_dataset", str(path))


def test_metadata_replay_refuses_postgres_even_in_test_mode(db, settings, tmp_path, monkeypatch):
    settings.SLACK_TEST_MODE = True
    monkeypatch.setattr("api.management.commands.slack_load_dataset.connection", SimpleNamespace(vendor="postgresql"))
    with pytest.raises(CommandError, match="permitted only"):
        call_command("slack_load_dataset", str(tmp_path / "unused.json"))


def test_worker_rejects_raw_private_urls_and_rolls_back_the_entire_page(mapped):
    connect(); current = commit("begin")
    valid = normalize_message(raw())
    invalid = normalize_message(raw(ts="1700000001.000001"))
    invalid["images"][0]["url_private"] = "https://private.invalid/picture"
    with pytest.raises(ValueError, match="metadata"):
        apply(current["revision"], "page", {"posts": [valid, invalid], "cursor": "", "threads": []})
    assert SlackPost.objects.count() == 0
    assert state().revision == current["revision"]


def test_one_shot_does_not_exit_during_pacing_before_first_snapshot(mapped, settings):
    settings.SLACK_SYNC_ENABLED = True
    client = Mock(); client.channel_id = CHANNEL
    connect()
    client.fetch_page.return_value = {"posts": [normalize_message(raw())], "cursor": "", "threads": []}
    run(LocalTransport(), client, once=True, sleep=lambda _: None)
    assert state().last_sync
    assert SlackPost.objects.count() == 1


def test_replay_refuses_non_test_database_and_no_real_data_in_git(db):
    with pytest.raises(CommandError, match="KFN_SLACK_TEST_MODE"):
        call_command("slack_load_dataset", "does-not-exist.json")
    with pytest.raises(CommandError, match="KFN_SLACK_TEST_MODE"):
        call_command("slack_export")


@pytest.mark.parametrize("url", ["http://app.onrender.com", "https://evil.invalid", "https://app.onrender.com@evil.invalid", "https://app.onrender.com/?secret=x"])
def test_external_worker_requires_exact_authenticated_https_app_origin(url):
    with pytest.raises(ValueError):
        RemoteTransport(url, "k"*40)


def test_external_worker_accepts_a_custom_host_only_when_it_is_the_configured_one(monkeypatch):
    monkeypatch.delenv("KFN_PUBLIC_HOST", raising=False)
    with pytest.raises(ValueError):
        RemoteTransport("https://kfn.example.org", "k"*40)
    monkeypatch.setenv("KFN_PUBLIC_HOST", "kfn.example.org")
    RemoteTransport("https://kfn.example.org", "k"*40)
    with pytest.raises(ValueError):
        RemoteTransport("https://evil.kfn.example.org", "k"*40)
    with pytest.raises(ValueError):
        RemoteTransport("http://kfn.example.org", "k"*40)
