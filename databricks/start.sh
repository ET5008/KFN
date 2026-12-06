#!/bin/sh
# Entry point inside the Databricks App.
# Verified Dec 5: the App sets DATABRICKS_APP_PORT (8000) and runs Python 3.11.
# Don't `cd` here: the App's PATH has a relative `.venv/bin`, so python is only found from the bundle root.
# DJANGO_SECRET_KEY comes from the secret scope `kfn` (App resource `django-secret`, see app.yaml);
# settings.py refuses to start without it when DJANGO_DEBUG is false.
set -e
python backend/manage.py migrate --noinput
# External mode needs no Slack credential on Databricks. Direct mode is opt-in after
# running slack_probe inside this runtime and completing the isolated test review.
SYNC_PID=""
if [ "${KFN_SLACK_WORKER_MODE:-external}" = "direct" ] && [ "${KFN_SLACK_SYNC_ENABLED:-false}" = "true" ]; then
  python backend/manage.py slack_sync &
  SYNC_PID=$!
fi
gunicorn config.wsgi:application --chdir backend \
  --bind "0.0.0.0:${DATABRICKS_APP_PORT:-8000}" --workers 2 \
  --access-logfile - --error-logfile - &
WEB_PID=$!
cleanup() {
  trap - EXIT INT TERM
  if [ -n "$SYNC_PID" ]; then kill "$SYNC_PID" 2>/dev/null || true; fi
  kill "$WEB_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM
wait "$WEB_PID"
