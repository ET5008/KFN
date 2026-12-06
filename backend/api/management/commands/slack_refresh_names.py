"""Read and cache names only for identities already imported from pictures."""
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from api.models import SlackIdentity
from api.slack_client import RetryLater, SlackClient, SlackError, WORKSPACE
from api.slack_sync import apply, state


class Command(BaseCommand):
    help = "Refresh imported Slack users' names without reading unrelated workspace users"

    def add_arguments(self, parser):
        parser.add_argument("--rename-test-participants", action="store_true",
                            help="Replace only Test <Slack ID> labels in isolated local SQLite")

    def handle(self, *args, **options):
        rename = options["rename_test_participants"]
        if rename and (not settings.SLACK_TEST_MODE or connection.vendor != "sqlite"):
            raise CommandError("Test participant renaming requires isolated Slack test mode")
        client = SlackClient()
        # Establish the authorized workspace/channel before resolving any identities.
        client.connect()
        count = renamed = 0
        for identity in SlackIdentity.objects.filter(workspace_id=WORKSPACE).select_related("person").order_by("user_id"):
            while True:
                try:
                    profile = client.fetch_profile(identity.user_id)
                    break
                except RetryLater as retry:
                    deadline = time.monotonic() + retry.delay
                    while time.monotonic() < deadline:
                        time.sleep(min(deadline - time.monotonic(), 60))
                except SlackError as error:
                    if str(error).startswith("missing_scope"):
                        raise CommandError("The user token needs users:read to retrieve profile names") from None
                    if str(error) == "user_not_found":
                        profile = {"user_id": identity.user_id, "error": "user_not_found"}
                        break
                    raise CommandError(str(error)) from None
            saved = state()
            apply(saved.revision, "profile", profile)
            name = profile.get("real_name") or profile.get("display_name")
            if name:
                count += 1
                if rename and identity.person and identity.person.name == "Test " + identity.user_id:
                    identity.person.name = name[:100]
                    identity.person.save(update_fields=["name"])
                    renamed += 1
            self.stdout.write(f"Resolved {count} names; replaced {renamed} temporary labels", ending="\r")
        self.stdout.write(f"\nCached {count} Slack names; replaced {renamed} temporary preview labels. No Slack writes.")
