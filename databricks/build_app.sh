#!/bin/sh
# Builds the folder that gets uploaded as the Databricks App.
# Run from the repo root:  sh databricks/build_app.sh
# Result: build/app/ with app.yaml, start.sh, requirements.txt, backend/, contracts/, frontend/dist/
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/build/app"

(cd "$ROOT/frontend" && npm run build)

rm -rf "$OUT"
mkdir -p "$OUT/frontend"
cp "$ROOT/databricks/app.yaml" "$ROOT/databricks/start.sh" "$OUT/"
cp "$ROOT/backend/requirements.txt" "$OUT/requirements.txt"
cp -r "$ROOT/backend" "$OUT/backend"
cp -r "$ROOT/contracts" "$OUT/contracts"
cp -r "$ROOT/frontend/dist" "$OUT/frontend/dist"
# Local-only files: the venv is OS-specific (the App installs requirements.txt itself).
rm -rf "$OUT/backend/db.sqlite3" "$OUT/backend/.pytest_cache" "$OUT/backend/.venv" "$OUT/backend/venv"
find "$OUT" -name __pycache__ -type d -prune -exec rm -rf {} +
find "$OUT" -type f \( -name '.env' -o -name '.env.*' -o -name '*.sqlite3' -o -name '*.sqlite3-*' \) -delete
find "$OUT" -name .local -type d -prune -exec rm -rf {} +
echo "Built $OUT"
