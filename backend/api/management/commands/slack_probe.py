import json
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from django.core.management.base import BaseCommand

from api.slack_client import NoRedirect


class Command(BaseCommand):
    help = "Credential-free outbound Slack connectivity probe; run INSIDE the deployed web service (Render Shell)"

    def handle(self, *args, **options):
        try:
            request = Request("https://slack.com/api/api.test", method="GET")
            with build_opener(NoRedirect()).open(request, timeout=15) as response:
                reachable = bool(json.load(response).get("ok"))
            self.stdout.write("Slack API reachable" if reachable else "Slack response unsuccessful; use external worker")
        except (HTTPError, URLError, ssl.SSLError, OSError, ValueError):
            self.stdout.write("Slack API unreachable from this runtime; use external worker")
