"""Tests of editing a project: the form, the redirect and the owner check."""

import sqlite3

from app.db import database_path


def test_edit_project_updates_title_and_description(client, sign_in):
    sign_in()

    page = client.get("/projects/1/edit")
    assert page.status_code == 200
    assert 'value="Lab #4 work"' in page.text
    assert "Everything that belongs to the course assignment." in page.text

    response = client.post(
        "/projects/1/edit",
        data={"title": "  Renamed project  ", "description": "  Fresh description  "},
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/projects/1"

    detail = client.get("/projects/1")
    assert "Renamed project" in detail.text
    assert "Fresh description" in detail.text
    assert "4 tasks" in detail.text

    listing = client.get("/projects")
    assert "Renamed project" in listing.text
    assert "4 tasks" in listing.text

    # the description may be cleared
    cleared = client.post(
        "/projects/1/edit", data={"title": "Renamed project", "description": ""}
    )
    assert cleared.status_code == 303
    assert "Fresh description" not in client.get("/projects/1").text


def test_edit_project_with_blank_title_is_rejected(client, sign_in):
    sign_in()
    response = client.post(
        "/projects/1/edit", data={"title": "   ", "description": "Keep me"}
    )
    assert response.status_code == 422
    assert "The title must not be empty." in response.text
    assert "Keep me" in response.text

    with sqlite3.connect(database_path()) as conn:
        title, description = conn.execute(
            "SELECT title, description FROM projects WHERE id = 1"
        ).fetchone()
    assert title == "Lab #4 work"
    assert description != "Keep me"


def test_edit_project_of_another_user_is_not_reachable(client, sign_in):
    sign_in()
    client.post("/logout")
    client.post("/register", data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"})
    sign_in("bob", "bobpass123")

    assert client.get("/projects/1/edit").status_code == 404
    assert (
        client.post(
            "/projects/1/edit", data={"title": "Hacked", "description": ""}
        ).status_code
        == 404
    )

    client.post("/logout")
    sign_in()
    detail = client.get("/projects/1")
    assert "Lab #4 work" in detail.text
    assert "Hacked" not in detail.text


def test_edit_project_requires_login(client):
    response = client.get("/projects/1/edit")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"

    response = client.post(
        "/projects/1/edit", data={"title": "Anonymous", "description": ""}
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
