"""Django database backend for Databricks Lakebase. Owner: lane B.

Lakebase is Postgres, but the password is a short-lived OAuth token (1 hour by default).
This backend asks Databricks for a fresh token each time Django opens a connection.
settings.py sets CONN_MAX_AGE = 1800 so no connection outlives its token.

Enabled by KFN_DB=lakebase. Needs, from app.yaml (or your shell for local testing):
  PGHOST, PGDATABASE, PGUSER, PGPORT, PGSSLMODE   connection details
  ENDPOINT_NAME   projects/{project_id}/branches/{branch_id}/endpoints/{endpoint_id}
Inside a Databricks App, WorkspaceClient() authenticates as the App's service principal and
PGUSER is that principal's client id. Locally, PGUSER is your Databricks email and
WorkspaceClient() uses your Databricks CLI login.

Source: databricks-sdk >= 0.81.0, PostgresAPI.generate_database_credential(endpoint=...),
and https://docs.databricks.com/aws/en/oltp/projects/tutorial-databricks-apps-autoscaling
Verified Dec 5 on Free Edition: the App migrates and serves /api/people/ through this backend,
and locally with PGUSER = your email and the `kfn` CLI profile.
"""

from __future__ import annotations

import os

from django.db.backends.postgresql import base as postgresql


def fresh_token() -> str:
    from databricks.sdk import WorkspaceClient  # imported lazily: not needed for local SQLite

    endpoint = os.environ["ENDPOINT_NAME"]
    return WorkspaceClient().postgres.generate_database_credential(endpoint=endpoint).token


class DatabaseWrapper(postgresql.DatabaseWrapper):
    def get_connection_params(self) -> dict:
        params = super().get_connection_params()
        params["password"] = fresh_token()
        return params
