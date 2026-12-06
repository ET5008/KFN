import json
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from api.models import SlackPost
from api.slack_client import SlackClient, WORKSPACE
from api.slack_sync import state
from api.slack_worker import LocalTransport, run


class Command(BaseCommand):
    help = "Export authorized picture metadata into ignored .local/ using isolated SQLite only; resumable"

    def handle(self, *args, **options):
        if not settings.SLACK_TEST_MODE or connection.vendor != "sqlite":
            raise CommandError("Run with KFN_SLACK_TEST_MODE=true and migrate the separate test database first")
        run(LocalTransport(), SlackClient(), once=True, testing=True)
        saved = state()
        if not saved.last_sync or saved.progress or saved.error:
            raise CommandError("Snapshot incomplete; rerun to resume. No final dataset was exported.")
        dataset = {"schema_version": 1, "workspace_id": WORKSPACE, "channel_id": saved.channel_id,
                   "channel_name": "pictures", "exported_at": timezone.now().isoformat(),
                   "posts": list(SlackPost.objects.filter(unavailable=False).values("ts", "author_id", "mentioned_ids", "images", "thread_ts", "edited_ts"))}
        target = Path(settings.BASE_DIR).parent / ".local" / "slack-pictures.json"
        temporary = target.with_suffix(".tmp")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as output:
            json.dump(dataset, output, indent=2)
        temporary.replace(target)
        self.stdout.write(f"Exported {len(dataset['posts'])} image posts (metadata only) to {target}")
