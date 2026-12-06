#!/bin/sh
# Start command for the Render web service (render.yaml). Run from the repo root.
# Migrations run here because Render's free plan has no pre-deploy command.
# settings.py refuses to start without DJANGO_SECRET_KEY and KFN_ACCESS_PASSWORD when DJANGO_DEBUG is false.
set -e
cd "$(dirname "$0")/.."
python backend/manage.py migrate --noinput
# External mode needs no Slack credential on the server. Direct mode is opt-in after
# running slack_probe in the Render Shell and completing the isolated test review (SLACK.md).
SYNC_PID=""
if [ "${KFN_SLACK_WORKER_MODE:-external}" = "direct" ] && [ "${KFN_SLACK_SYNC_ENABLED:-false}" = "true" ]; then
  python backend/manage.py slack_sync &
  SYNC_PID=$!
fi
gunicorn config.wsgi:application --chdir backend \
  --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" \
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
