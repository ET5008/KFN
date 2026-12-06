from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from api.slack_client import SlackClient
from api.slack_worker import LocalTransport, run


class Command(BaseCommand):
    help = "Run the server-side, read-only Slack worker (continuous, 60 seconds between snapshots)"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        if not settings.SLACK_SYNC_ENABLED:
            raise CommandError("Set KFN_SLACK_SYNC_ENABLED=true only after reviewing the isolated export")
        run(LocalTransport(), SlackClient(), once=options["once"])
