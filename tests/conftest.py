"""Shared fixtures: every test runs against its own empty database."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    """Point the application at a database inside the temporary directory.

    DB_PATH is what the application itself reads, so the working tasks.db in
    the project folder is never opened by a test.
    """
    database = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(database))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    return database


@pytest.fixture()
def client(temp_db):
    """A test client whose application starts on the temporary database.

    Redirects are not followed, so the tests can check the 303 and the
    Location header of a form post.
    """
    from app.main import app

    with TestClient(app, follow_redirects=False) as test_client:
        yield test_client


@pytest.fixture()
def sign_in(client):
    """Return a helper that posts the login form."""

    def _sign_in(username="demo", password="demo123"):
        return client.post(
            "/login", data={"username": username, "password": password}
        )

    return _sign_in


@pytest.fixture()
def api(client, sign_in):
    """A client that is already signed in as the demo account."""
    sign_in()
    return client
