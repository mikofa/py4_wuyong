"""Tests of the shared empty-state cards on the project pages."""

import sqlite3

from app.db import database_path


def _sign_in_fresh_user(client, sign_in):
    client.post("/register", data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"})
    sign_in("bob", "bobpass123")


def test_projects_empty_state(client, sign_in):
    _sign_in_fresh_user(client, sign_in)
    body = client.get("/projects").text
    assert 'class="card empty-state"' in body
    assert "No projects yet" in body
    assert 'href="#new-project"' in body


def test_project_detail_empty_state(client, sign_in):
    _sign_in_fresh_user(client, sign_in)
    client.post("/projects", data={"title": "Empty project", "description": ""})
    with sqlite3.connect(database_path()) as conn:
        project_id = conn.execute(
            "SELECT id FROM projects WHERE title = 'Empty project'"
        ).fetchone()[0]

    body = client.get(f"/projects/{project_id}").text
    assert "Empty project" in body
    assert 'class="card empty-state"' in body
    assert "No tasks in this project yet" in body
    assert f"/tasks/new?project_id={project_id}" in body
