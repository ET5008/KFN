"""Generate a private shared worker key; never print it or put it in command arguments."""
import os
from pathlib import Path
import secrets
import shlex

target = Path(__file__).resolve().parents[1] / ".local" / "slack-worker.env"
target.parent.mkdir(mode=0o700, exist_ok=True)
try:
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit("Worker environment file already exists; retained the existing key.")
with os.fdopen(fd, "w") as output:
    output.write("export KFN_SLACK_WORKER_KEY=" + shlex.quote(secrets.token_urlsafe(48)) + "\n")
print("Saved a new private worker environment file. Source .local/slack-worker.env in the worker terminal.")
print("Store the same value in an App secret resource using a private secret-entry workflow.")
