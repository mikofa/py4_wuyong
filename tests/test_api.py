"""Tests of the JSON API: the CRUD cycle, the status codes and ownership."""


def test_api_requires_login(client):
    """Without a session /api answers 401, not a redirect."""
    response = client.get("/api/tasks")
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


def test_list_tasks_returns_demo_tasks(api):
    response = api.get("/api/tasks")
    assert response.status_code == 200
    tasks = response.json()
    assert len(tasks) == 6
    assert {"id", "title", "status", "priority", "created_at"} <= set(tasks[0])


def test_create_task_returns_201(api):
    response = api.post("/api/tasks", json={"title": "From the API"})
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "From the API"
    assert response.headers["location"] == f"/api/tasks/{body['id']}"


def test_get_task_by_id(api):
    created = api.post("/api/tasks", json={"title": "Find me"}).json()
    response = api.get(f"/api/tasks/{created['id']}")
    assert response.status_code == 200
    assert response.json()["title"] == "Find me"


def test_update_task(api):
    created = api.post("/api/tasks", json={"title": "Before"}).json()
    response = api.patch(
        f"/api/tasks/{created['id']}",
        json={"title": "After", "status": "done"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "After"
    assert response.json()["status"] == "done"


def test_delete_task_returns_204(api):
    created = api.post("/api/tasks", json={"title": "Delete me"}).json()
    response = api.delete(f"/api/tasks/{created['id']}")
    assert response.status_code == 204
    assert api.get(f"/api/tasks/{created['id']}").status_code == 404


def test_get_unknown_task_returns_404(api):
    response = api.get("/api/tasks/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_create_task_without_title_returns_422(api):
    response = api.post("/api/tasks", json={"title": ""})
    assert response.status_code == 422


def test_create_task_with_unknown_status_returns_422(api):
    response = api.post("/api/tasks", json={"title": "x", "status": "finished"})
    assert response.status_code == 422


def test_cannot_read_another_users_task(client, sign_in):
    """A record of another account looks like a record that does not exist."""
    sign_in()
    demo_task = client.get("/api/tasks").json()[0]["id"]
    client.post("/logout")
    client.post("/register", data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"})
    sign_in("bob", "bobpass123")

    response = client.get(f"/api/tasks/{demo_task}")
    assert response.status_code == 404
    assert client.get("/api/tasks").json() == []


def test_cannot_delete_another_users_task(client, sign_in):
    sign_in()
    demo_task = client.get("/api/tasks").json()[0]["id"]
    client.post("/logout")
    client.post("/register", data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"})
    sign_in("bob", "bobpass123")

    assert client.delete(f"/api/tasks/{demo_task}").status_code == 404
    client.post("/logout")
    sign_in()
    assert client.get(f"/api/tasks/{demo_task}").status_code == 200
