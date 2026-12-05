#!/bin/sh
# Entry point inside the Databricks App. Owner: lane B.
# Verified Dec 5: the App sets DATABRICKS_APP_PORT (8000) and runs Python 3.11.
# Don't `cd` here: the App's PATH has a relative `.venv/bin`, so python is only found from the bundle root.
set -e
if [ -z "$DJANGO_SECRET_KEY" ]; then
  DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
  export DJANGO_SECRET_KEY
fi
python backend/manage.py migrate --noinput
exec gunicorn config.wsgi:application --chdir backend --bind "0.0.0.0:${DATABRICKS_APP_PORT:-8000}" --workers 2
