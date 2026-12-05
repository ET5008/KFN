#!/bin/sh
# Build, upload and deploy the KFN Databricks App, then check /api/health/.
# Run from anywhere:  sh databricks/deploy.sh
# Settings (environment variables, all optional):
#   KFN_PROFILE        Databricks CLI profile (default: kfn)
#   KFN_APP            App name (default: kfn)
#   KFN_WORKSPACE_DIR  Upload folder (default: /Workspace/Users/<your user>/kfn)
set -e
export MSYS_NO_PATHCONV=1   # stop Git Bash on Windows rewriting /Workspace/... paths
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROFILE="${KFN_PROFILE:-kfn}"
APP="${KFN_APP:-kfn}"

json_field() { sed -n "s/.*\"$1\": *\"\([^\"]*\)\".*/\1/p" | head -n 1; }

if [ -z "$KFN_WORKSPACE_DIR" ]; then
  USER_NAME="$(databricks current-user me --profile "$PROFILE" -o json | json_field userName)"
  [ -n "$USER_NAME" ] || { echo "Could not read your Databricks user; run: databricks auth login --profile $PROFILE" >&2; exit 1; }
  KFN_WORKSPACE_DIR="/Workspace/Users/$USER_NAME/kfn"
fi

echo "==> Building"
sh "$ROOT/databricks/build_app.sh"

echo "==> Uploading to $KFN_WORKSPACE_DIR"
# Not `databricks sync`: it skips build/ because build/ is in .gitignore.
# Relative local path: with MSYS_NO_PATHCONV set, an absolute /c/... path would reach databricks.exe unconverted.
(cd "$ROOT" && databricks workspace import-dir build/app "$KFN_WORKSPACE_DIR" --overwrite --profile "$PROFILE" >/dev/null)

echo "==> Deploying App $APP"
databricks apps deploy "$APP" --source-code-path "$KFN_WORKSPACE_DIR" --profile "$PROFILE" -o json | json_field state

echo "==> Health check"
URL="$(databricks apps get "$APP" --profile "$PROFILE" -o json | json_field url)"
TOKEN="$(databricks auth token --profile "$PROFILE" -o json | json_field access_token)"
i=0
until BODY="$(curl -fsS -H "Authorization: Bearer $TOKEN" "$URL/api/health/" 2>/dev/null)"; do
  i=$((i + 1))
  [ "$i" -lt 12 ] || { echo "Health check failed at $URL/api/health/; see: databricks apps logs $APP --profile $PROFILE" >&2; exit 1; }
  sleep 5
done
echo "$BODY"
echo "Deployed: $URL"
