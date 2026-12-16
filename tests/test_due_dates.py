"""Tests of the optional due date, on the pages and in the API."""

import sqlite3

from app.db import database_path


def _task_id_from_location(response):
    return int(response.headers["location"].rsplit("/", 1)[-1])


def test_html_create_with_due_date(client, sign_in):
    sign_in()
    response = client.post(
        "/tasks",
        data={
            "title": "Dated task",
            "description": "",
            "status": "todo",
            "priority": "medium",
            "project_id": "",
            "due_date": "2026-12-24",
        },
    )
    assert response.status_code == 303
    task_id = _task_id_from_location(response)

    assert "Due 2026-12-24" in client.get(f"/tasks/{task_id}").text
    assert "Due 2026-12-24" in client.get("/").text


def test_html_rejects_an_invalid_due_date(client, sign_in):
    sign_in()
    for bad in ("2026-02-30", "24/12/2026", "tomorrow"):
        response = client.post(
            "/tasks",
            data={
                "title": "Bad date",
                "description": "",
                "status": "todo",
                "priority": "medium",
                "project_id": "",
                "due_date": bad,
            },
        )
        assert response.status_code == 422
        assert "The due date must be a real date" in response.text

    with sqlite3.connect(database_path()) as conn:
        created = conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE title = 'Bad date'"
        ).fetchone()[0]
    assert created == 0


def test_html_edit_sets_and_clears_the_due_date(client, sign_in):
    sign_in()

    page = client.get("/tasks/1/edit").text
    assert '<input type="date" name="due_date"' in page
    assert "Due 2026" not in page  # the field is filled through its value

    response = client.post(
        "/tasks/1/edit",
        data={
            "title": "Read the assignment brief",
            "description": "Check the level requirements before writing code.",
            "status": "done",
            "priority": "high",
            "project_id": "1",
            "due_date": "2026-12-30",
        },
    )
    assert response.status_code == 303
    assert "Due 2026-12-30" in client.get("/tasks/1").text

    response = client.post(
        "/tasks/1/edit",
        data={
            "title": "Read the assignment brief",
            "description": "Check the level requirements before writing code.",
            "status": "done",
            "priority": "high",
            "project_id": "1",
            "due_date": "",
        },
    )
    assert response.status_code == 303
    assert "Due " not in client.get("/tasks/1").text
    with sqlite3.connect(database_path()) as conn:
        stored = conn.execute("SELECT due_date FROM tasks WHERE id = 1").fetchone()[0]
    assert stored is None


def test_api_create_with_and_without_due_date(api):
    response = api.post("/api/tasks", json={"title": "API dated", "due_date": "2026-12-31"})
    assert response.status_code == 201
    body = response.json()
    assert body["due_date"] == "2026-12-31"
    assert api.get(f"/api/tasks/{body['id']}").json()["due_date"] == "2026-12-31"

    plain = api.post("/api/tasks", json={"title": "No date"}).json()
    assert plain["due_date"] is None


def test_api_rejects_an_invalid_due_date(api):
    created = api.post("/api/tasks", json={"title": "Check me"}).json()
    assert api.post("/api/tasks", json={"title": "x", "due_date": "2026-13-01"}).status_code == 422
    assert api.post("/api/tasks", json={"title": "x", "due_date": "tomorrow"}).status_code == 422
    assert (
        api.patch(f"/api/tasks/{created['id']}", json={"due_date": "31.12.2026"}).status_code
        == 422
    )


def test_api_patch_sets_keeps_and_clears_the_due_date(api):
    created = api.post("/api/tasks", json={"title": "Patch date"}).json()
    task_id = created["id"]
    assert created["due_date"] is None

    patched = api.patch(f"/api/tasks/{task_id}", json={"due_date": "2026-12-25"}).json()
    assert patched["due_date"] == "2026-12-25"

    # a PATCH that does not mention the due date keeps it
    kept = api.patch(f"/api/tasks/{task_id}", json={"status": "done"}).json()
    assert kept["due_date"] == "2026-12-25"

    # an explicit null clears it
    cleared = api.patch(f"/api/tasks/{task_id}", json={"due_date": None}).json()
    assert cleared["due_date"] is None


def test_put_without_due_date_clears_it(api):
    created = api.post("/api/tasks", json={"title": "Put date", "due_date": "2026-12-30"}).json()
    replaced = api.put(f"/api/tasks/{created['id']}", json={"title": "Put date"}).json()
    assert replaced["due_date"] is None


def test_overdue_marker_only_for_open_late_tasks(client, sign_in):
    client.post(
        "/register",
        data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"},
    )
    sign_in("bob", "bobpass123")

    late_todo = client.post(
        "/api/tasks", json={"title": "Late todo", "due_date": "2000-01-01", "status": "todo"}
    ).json()
    late_done = client.post(
        "/api/tasks", json={"title": "Late done", "due_date": "2000-01-01", "status": "done"}
    ).json()
    client.post("/api/tasks", json={"title": "No date"})

    # the overdue task lives only in the Overdue tab, not in All
    listing = client.get("/").text
    assert 'class="badge overdue"' not in listing
    assert "Late todo" not in listing
    assert "Late done" in listing
    assert listing.count("Due 2000-01-01") == 1

    # and not in its status tab either
    todo_tab = client.get("/?status=todo").text
    assert "Late todo" not in todo_tab
    assert "No date" in todo_tab

    overdue = client.get("/?status=overdue").text
    assert overdue.count('class="badge overdue"') == 1
    assert "Late todo" in overdue
    assert "Late done" not in overdue

    assert "Overdue" in client.get(f"/tasks/{late_todo['id']}").text
    assert "Overdue" not in client.get(f"/tasks/{late_done['id']}").text


def test_all_hides_overdue_tasks_and_the_tab_shows_them(client, sign_in):
    sign_in()
    home = client.get("/").text
    assert 'class="badge overdue"' not in home
    assert "Add the create form" not in home
    assert '<span class="count">5</span>' in home

    overdue = client.get("/?status=overdue").text
    assert "Overdue tasks" in overdue
    assert '<span class="count">1</span>' in overdue
    assert "Add the create form" in overdue
    assert 'aria-current="true">Overdue</a>' in overdue

    # the Overdue badge takes the place of the status badge at the front of the card
    before_title = overdue.split("Add the create form")[0]
    assert '<span class="badge overdue">Overdue</span>' in before_title
    assert "badge status-" not in before_title

    # the status tabs hide overdue tasks as well: the tabs do not overlap
    todo = client.get("/?status=todo").text
    assert "Add the create form" not in todo
    assert '<span class="count">2</span>' in todo
    assert "Buy groceries" in todo


def test_overdue_tab_keeps_search_and_sort(client, sign_in):
    sign_in()
    page = client.get("/?status=overdue&q=create&sort=oldest").text
    assert "Add the create form" in page
    assert "status=overdue&amp;q=create&amp;sort=oldest" in page
    assert 'name="status" value="overdue"' in page


def test_overdue_tab_empty_state(client, sign_in):
    client.post(
        "/register",
        data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"},
    )
    sign_in("bob", "bobpass123")
    body = client.get("/?status=overdue").text
    assert "No overdue tasks" in body
    assert "No tasks yet" not in body
    assert 'href="/?sort=newest"' in body


def test_seeded_demo_tasks_have_due_dates(api):
    tasks = api.get("/api/tasks").json()
    with_due = [task for task in tasks if task["due_date"]]
    assert len(with_due) >= 2
