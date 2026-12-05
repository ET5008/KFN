#!/bin/sh
# Entry point inside the Databricks App.
# Verified Dec 5: the App sets DATABRICKS_APP_PORT (8000) and runs Python 3.11.
# Don't `cd` here: the App's PATH has a relative `.venv/bin`, so python is only found from the bundle root.
# DJANGO_SECRET_KEY comes from the secret scope `kfn` (App resource `django-secret`, see app.yaml);
# settings.py refuses to start without it when DJANGO_DEBUG is false.
set -e
python backend/manage.py migrate --noinput
exec gunicorn config.wsgi:application --chdir backend \
  --bind "0.0.0.0:${DATABRICKS_APP_PORT:-8000}" --workers 2 \
  --access-logfile - --error-logfile -
