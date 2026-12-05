#!/bin/sh
# Entry point inside the Databricks App. Owner: lane B.
# TODO(lane B): VERIFY the port variable name (DATABRICKS_APP_PORT) on the first deploy.
set -e
cd backend
python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${DATABRICKS_APP_PORT:-8000}" --workers 2
