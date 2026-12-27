import pytest


@pytest.fixture(autouse=True)
def keep_test_connection_open(monkeypatch):
    """Stop the Slack worker from closing the connection that holds the test's transaction.

    LocalTransport calls close_old_connections() between tasks. In production that recycles stale
    connections, but pytest-django wraps each test in a transaction, and on Postgres closing the
    connection there makes every later query fail. Django's own test client disables the same call.
    """
    monkeypatch.setattr("django.db.close_old_connections", lambda **kwargs: None)
