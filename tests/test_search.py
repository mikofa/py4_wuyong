"""Tests of the search: the page form, the API parameter and the empty state."""


def test_search_matches_title_and_description(client, sign_in):
    sign_in()

    by_title = client.get("/", params={"q": "readme"})
    assert by_title.status_code == 200
    assert "Write the README" in by_title.text
    assert "Buy groceries" not in by_title.text

    by_description = client.get("/", params={"q": "dinner"})
    assert "Buy groceries" in by_description.text
    assert "Write the README" not in by_description.text


def test_search_is_case_insensitive_and_wildcards_are_literal(client, sign_in):
    sign_in()

    upper = client.get("/", params={"q": "README"})
    assert "Write the README" in upper.text

    # % and _ are wildcards in LIKE; they must be treated as plain characters
    for wildcard in ("%", "_", "\\"):
        response = client.get("/", params={"q": wildcard})
        assert response.status_code == 200
        assert "No tasks match" in response.text
        assert '<span class="count">0</span>' in response.text


def test_blank_search_is_treated_as_no_search(client, sign_in):
    sign_in()
    response = client.get("/", params={"q": "   "})
    assert response.status_code == 200
    # the All list holds the five tasks that are not overdue
    assert '<span class="count">5</span>' in response.text


def test_status_and_search_combine(client, sign_in):
    sign_in()

    combined = client.get("/", params={"status": "todo", "q": "readme"})
    assert "Write the README" in combined.text

    # "Write the README" is a todo, so the done column has no match
    empty = client.get("/", params={"status": "done", "q": "readme"})
    assert empty.status_code == 200
    assert "No tasks match" in empty.text
    assert "No tasks yet" not in empty.text
    assert "Clear search" in empty.text


def test_links_and_form_keep_parameters(client, sign_in):
    sign_in()
    response = client.get("/", params={"status": "todo", "q": "read me"})
    body = response.text

    # the search form carries the current status along
    assert 'name="status" value="todo"' in body
    # the status tabs keep the search text, url-encoded
    assert "q=read%20me" in body
    assert "status=todo&amp;q=read%20me" in body


def test_api_search_matches_and_combines(api):
    response = api.get("/api/tasks", params={"q": "dinner"})
    assert response.status_code == 200
    assert [task["title"] for task in response.json()] == ["Buy groceries"]

    combined = api.get("/api/tasks", params={"q": "readme", "status": "todo"})
    assert [task["title"] for task in combined.json()] == ["Write the README"]

    nothing = api.get("/api/tasks", params={"q": "zzz-nothing-matches"})
    assert nothing.json() == []


def test_api_search_requires_login(client):
    response = client.get("/api/tasks", params={"q": "readme"})
    assert response.status_code == 401


def test_api_search_does_not_leak_other_users_tasks(client, sign_in):
    sign_in()
    client.post("/logout")
    client.post("/register", data={"username": "bob", "password": "bobpass123", "password_confirm": "bobpass123"})
    sign_in("bob", "bobpass123")

    response = client.get("/api/tasks", params={"q": "readme"})
    assert response.status_code == 200
    assert response.json() == []
