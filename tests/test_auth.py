"""Tests of registration, sign in and the login wall."""

import sqlite3

from app.db import BASE_DIR, database_path


def test_register_creates_an_account(client):
    response = client.post(
        "/register", data={"username": "alice", "password": "secret"}
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    with sqlite3.connect(database_path()) as conn:
        found = conn.execute(
            "SELECT COUNT(*) FROM users WHERE username = 'alice'"
        ).fetchone()[0]
    assert found == 1


def test_register_stores_the_password_as_a_hash(client):
    client.post("/register", data={"username": "alice", "password": "secret"})
    with sqlite3.connect(database_path()) as conn:
        stored = conn.execute(
            "SELECT password_hash FROM users WHERE username = 'alice'"
        ).fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$")
    assert "secret" not in stored


def test_register_with_taken_username_shows_an_error(client):
    response = client.post(
        "/register", data={"username": "demo", "password": "whatever"}
    )
    assert response.status_code == 422
    assert "already taken" in response.text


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
