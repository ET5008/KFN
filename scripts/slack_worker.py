"""Free external worker: run on an existing always-on computer; no listening port needed."""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from api.slack_client import SlackClient
from api.slack_worker import RemoteTransport, run

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--url", required=True, help="HTTPS origin of the deployed app, e.g. https://kfn.onrender.com")
parser.add_argument("--once", action="store_true")
args = parser.parse_args()
# Reads KFN_SLACK_WORKER_KEY and KFN_ACCESS_PASSWORD from the environment.
run(RemoteTransport(args.url, os.environ.get("KFN_SLACK_WORKER_KEY", "")), SlackClient(), once=args.once)
