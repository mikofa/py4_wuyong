"""Tests of registration, sign in and the login wall."""

import sqlite3

from app.db import BASE_DIR, database_path


def test_register_creates_an_account(client):
    response = client.post(
        "/register",
        data={
            "username": "alice",
            "password": "secret123",
            "password_confirm": "secret123",
        },
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    with sqlite3.connect(database_path()) as conn:
        found = conn.execute(
            "SELECT COUNT(*) FROM users WHERE username = 'alice'"
        ).fetchone()[0]
    assert found == 1


def test_register_stores_the_password_as_a_hash(client):
    client.post(
        "/register",
        data={
            "username": "alice",
            "password": "secret123",
            "password_confirm": "secret123",
        },
    )
    with sqlite3.connect(database_path()) as conn:
        stored = conn.execute(
            "SELECT password_hash FROM users WHERE username = 'alice'"
        ).fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$")
    assert "secret" not in stored


def test_register_with_taken_username_shows_an_error(client):
    response = client.post(
        "/register",
        data={
            "username": "demo",
            "password": "whatever123",
            "password_confirm": "whatever123",
        },
    )
    assert response.status_code == 422
    assert "already taken" in response.text


def test_register_rejects_a_short_password(client):
    response = client.post(
        "/register",
        data={
            "username": "alice",
            "password": "short",
            "password_confirm": "short",
        },
    )
    assert response.status_code == 422
    assert "at least 8 characters" in response.text
    with sqlite3.connect(database_path()) as conn:
        found = conn.execute(
            "SELECT COUNT(*) FROM users WHERE username = 'alice'"
        ).fetchone()[0]
    assert found == 0


def test_register_rejects_two_different_passwords(client):
    response = client.post(
        "/register",
        data={
            "username": "alice",
            "password": "secret123",
            "password_confirm": "secret456",
        },
    )
    assert response.status_code == 422
    assert "do not match" in response.text
    with sqlite3.connect(database_path()) as conn:
        found = conn.execute(
            "SELECT COUNT(*) FROM users WHERE username = 'alice'"
        ).fetchone()[0]
    assert found == 0


def test_register_checks_the_fields_in_order(client):
    # the name is checked first
    response = client.post(
        "/register",
        data={"username": "ab", "password": "abc", "password_confirm": "abc"},
    )
    assert "at least 3 characters" in response.text
    # the length is checked before the two fields are compared
    response = client.post(
        "/register",
        data={"username": "carol", "password": "abc", "password_confirm": "xyz"},
    )
    assert "at least 8 characters" in response.text
    # the fields are compared before the name is looked up
    response = client.post(
        "/register",
        data={
            "username": "demo",
            "password": "longenough",
            "password_confirm": "otherlong",
        },
    )
    assert "do not match" in response.text


def test_register_never_echoes_the_password(client):
    response = client.post(
        "/register",
        data={
            "username": "alice",
            "password": "supersecret",
            "password_confirm": "different",
        },
    )
    assert response.status_code == 422
    assert 'value="alice"' in response.text
    assert "supersecret" not in response.text
    assert "different" not in response.text


def test_login_with_wrong_password_shows_an_error(client):
    response = client.post(
        "/login", data={"username": "demo", "password": "wrong"}
    )
    assert response.status_code == 401
    assert "Wrong name or password" in response.text


def test_login_with_unknown_name_shows_the_same_error(client):
    response = client.post(
        "/login", data={"username": "nobody", "password": "wrong"}
    )
    assert response.status_code == 401
    assert "Wrong name or password" in response.text


def test_demo_account_still_logs_in(client):
    response = client.post(
        "/login", data={"username": "demo", "password": "demo123"}
    )
    assert response.status_code == 303
    assert client.get("/").status_code == 200


def test_pages_require_a_session(client):
    response = client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_login_opens_the_pages(client):
    client.post("/login", data={"username": "demo", "password": "demo123"})
    assert client.get("/").status_code == 200


def test_logout_closes_the_session(client):
    client.post("/login", data={"username": "demo", "password": "demo123"})
    client.post("/logout")
    response = client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_tests_use_a_temporary_database(temp_db, client):
    """The suite never touches the tasks.db of the project folder."""
    assert database_path() == temp_db
    assert database_path() != BASE_DIR / "tasks.db"
