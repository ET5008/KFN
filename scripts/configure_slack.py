"""Run locally; token input is hidden and never passed as a command argument."""
import getpass
import os
from pathlib import Path
import shlex

root = Path(__file__).resolve().parents[1]
target = root / ".local" / "slack.env"
target.parent.mkdir(mode=0o700, exist_ok=True)
token = getpass.getpass("Slack User OAuth Token (hidden): ").strip()
if not token.startswith("xoxp-") or any(c.isspace() for c in token):
    raise SystemExit("Expected a Slack xoxp- user token.")
fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.fchmod(fd, 0o600)
with os.fdopen(fd, "w") as output:
    output.write("export SLACK_USER_TOKEN=" + shlex.quote(token) + "\n")
print("Saved private environment file. In your terminal, run:")
print("source " + shlex.quote(str(target)))
print("Never paste the token or this file into chat. Restart any worker after sourcing.")
