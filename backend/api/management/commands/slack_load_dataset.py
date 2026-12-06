import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from api.slack_client import WORKSPACE, validate_post
from api.slack_sync import apply, state


class Command(BaseCommand):
    help = "Replay an exported metadata dataset into the isolated Slack test SQLite database"

    def add_arguments(self, parser):
        parser.add_argument("path")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.SLACK_TEST_MODE or connection.vendor != "sqlite":
            raise CommandError("Dataset replay is permitted only in KFN_SLACK_TEST_MODE=true")
        dataset = json.loads(Path(options["path"]).read_text())
        if dataset.get("schema_version") != 1 or dataset.get("workspace_id") != WORKSPACE or dataset.get("channel_name") != "pictures":
            raise CommandError("Dataset must belong to the authorized pictures channel")
        posts = [validate_post(p) for p in dataset["posts"]]
        saved = state()
        apply(saved.revision, "connect", dataset)
        saved.refresh_from_db()
        # Replay represents a complete snapshot; reset only the isolated test scan.
        saved.progress = {}
        saved.poll_progress = {}
        saved.next_run = None
        saved.retry_after = None
        saved.save()
        apply(saved.revision, "begin", {})
        for offset in range(0, max(len(posts), 1), 100):
            saved.refresh_from_db()
            apply(saved.revision, "page", {"posts": posts[offset:offset+100], "cursor": str(offset + 100) if offset + 100 < len(posts) else "", "threads": []})
        self.stdout.write(f"Replayed {len(posts)} posts into isolated test data")
