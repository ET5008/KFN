import io
import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from rest_framework.test import APIClient

from api.models import Person, SlackIdentity
from api.slack_client import SlackClient, SlackError, WORKSPACE
from api.slack_sync import apply, state, task
from api.slack_worker import LocalTransport, refresh_one_profile


def test_profile_lookup_retains_names_only_and_checks_stable_id():
    opener = Mock()
    opener.open.return_value = io.BytesIO(json.dumps({"ok": True, "user": {
        "id": "UAAA", "name": "ada", "real_name": "Ada Example",
        "profile": {"real_name": " Ada Example ", "display_name": "Ada", "email": "private@example.invalid", "image_512": "https://private.invalid/avatar"},
    }}).encode())
    client = SlackClient("xoxp-test-only", opener=opener)
    assert client.fetch_profile("UAAA") == {"user_id": "UAAA", "real_name": "Ada Example", "display_name": "Ada"}
    request = opener.open.call_args.args[0]
    assert request.get_method() == "GET" and "users.info?user=UAAA" in request.full_url
    assert "xoxp" not in request.full_url
    with pytest.raises(SlackError, match="invalid_user_id"):
        client.fetch_profile("not-a-slack-user")


def test_profile_lookup_falls_back_when_real_name_is_not_supplied():
    opener = Mock(); opener.open.return_value = io.BytesIO(json.dumps({"ok": True, "user": {"id": "UAAA", "name": "ada", "profile": {"display_name": "Ada"}}}).encode())
    assert SlackClient("xoxp-test-only", opener=opener).fetch_profile("UAAA") == {"user_id": "UAAA", "real_name": "", "display_name": "Ada"}


def test_only_imported_users_can_be_enriched_and_profile_does_not_remap_them(db):
    person = Person.objects.create(name="Organizer chosen name")
    identity = SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id="UAAA", person=person)
    saved = state()
    with pytest.raises(ValueError, match="imported"):
        apply(saved.revision, "profile", {"user_id": "UOTHER", "real_name": "Other"})
    apply(saved.revision, "profile", {"user_id": "UAAA", "real_name": "Ada Example", "display_name": "Ada"})
    identity.refresh_from_db(); person.refresh_from_db()
    assert identity.person_id == person.id and person.name == "Organizer chosen name"
    result = APIClient().get("/api/slack/").json()["identities"][0]
    assert result["real_name"] == "Ada Example" and result["user_id"] == "UAAA"
    assert not SlackIdentity.objects.filter(user_id="UOTHER").exists()


def test_name_refresh_runs_only_in_idle_time_and_uses_daily_cache(db, settings):
    settings.SLACK_SYNC_ENABLED = True
    identity = SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id="UAAA")
    saved = state(); saved.channel_id = "CPICTURES"; saved.next_run = timezone.now()+timedelta(seconds=40); saved.save()
    client = Mock(); client.channel_id = "CPICTURES"
    client.fetch_profile.return_value = {"user_id": "UAAA", "real_name": "Ada Example", "display_name": "Ada"}
    assert task()["profile_user_id"] == "UAAA"
    refresh_one_profile(LocalTransport(), client)
    assert task()["profile_user_id"] is None
    refresh_one_profile(LocalTransport(), client)
    assert client.fetch_profile.call_count == 1
    identity.refresh_from_db(); identity.name_checked_at = timezone.now()-timedelta(days=2); identity.save()
    saved.refresh_from_db(); saved.progress = {"scan": "in-progress"}; saved.save()
    refresh_one_profile(LocalTransport(), client)
    assert client.fetch_profile.call_count == 1  # names cannot interrupt history imports


def test_missing_name_scope_is_nonfatal_and_preserves_cached_names(db, settings):
    settings.SLACK_SYNC_ENABLED = True
    identity = SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id="UAAA", real_name="Cached Name")
    SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id="UBBB")
    saved = state(); saved.channel_id = "CPICTURES"; saved.next_run = timezone.now()+timedelta(seconds=40); saved.save()
    client = Mock(); client.channel_id = "CPICTURES"; client.fetch_profile.side_effect = SlackError("missing_scope for users.info: users:read")
    refresh_one_profile(LocalTransport(), client)
    identity.refresh_from_db()
    assert identity.real_name == "Cached Name" and identity.name_error == "missing_scope"
    assert task()["profile_user_id"] is None  # don't repeatedly request a missing scope for every user
    assert task()["error"] == ""  # picture imports remain healthy


def test_test_preview_renaming_changes_only_generated_labels(db, settings, monkeypatch):
    settings.SLACK_TEST_MODE = True
    # The command only runs on SQLite. Present it as SQLite so CI's Postgres leg checks the renaming too.
    monkeypatch.setattr("api.management.commands.slack_refresh_names.connection", SimpleNamespace(vendor="sqlite"))
    generated = Person.objects.create(name="Test UAAA")
    custom = Person.objects.create(name="Organizer chosen name")
    SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id="UAAA", person=generated)
    SlackIdentity.objects.create(workspace_id=WORKSPACE, user_id="UBBB", person=custom)
    client = Mock()
    client.fetch_profile.side_effect = lambda user: {"user_id": user, "real_name": "Shared Name", "display_name": ""}
    monkeypatch.setattr("api.management.commands.slack_refresh_names.SlackClient", lambda: client)
    call_command("slack_refresh_names", rename_test_participants=True)
    generated.refresh_from_db(); custom.refresh_from_db()
    assert generated.name == "Shared Name" and custom.name == "Organizer chosen name"
    assert SlackIdentity.objects.values("person_id").distinct().count() == 2
    settings.SLACK_TEST_MODE = False
    with pytest.raises(CommandError, match="isolated"):
        call_command("slack_refresh_names", rename_test_participants=True)
