"""Tests of the sort parameter on the task page and in the API."""

NEWEST = [
    "Buy groceries",
    "Write the README",
    "Add the create form",
    "Build the task list page",
    "Design the tasks table",
    "Read the assignment brief",
]
OLDEST = list(reversed(NEWEST))
BY_PRIORITY = [
    "Build the task list page",
    "Read the assignment brief",
    "Add the create form",
    "Design the tasks table",
    "Buy groceries",
    "Write the README",
]


def test_default_sort_is_newest(api):
    response = api.get("/api/tasks")
    assert response.status_code == 200
    assert [task["title"] for task in response.json()] == NEWEST


def test_oldest_reverses_the_default(api):
    response = api.get("/api/tasks", params={"sort": "oldest"})
    assert response.status_code == 200
    assert [task["title"] for task in response.json()] == OLDEST


def test_priority_orders_high_medium_low(api):
    tasks = api.get("/api/tasks", params={"sort": "priority"}).json()
    assert [task["title"] for task in tasks] == BY_PRIORITY
    assert [task["priority"] for task in tasks] == [
        "high", "high", "medium", "medium", "low", "low",
    ]


def test_sort_combines_with_status_and_search(api):
    todo = api.get("/api/tasks", params={"sort": "oldest", "status": "todo"}).json()
    assert [task["title"] for task in todo] == [
        "Add the create form", "Write the README", "Buy groceries",
    ]

    found = api.get("/api/tasks", params={"q": "readme", "sort": "oldest"}).json()
    assert [task["title"] for task in found] == ["Write the README"]


def test_api_rejects_unknown_sort(api):
    response = api.get("/api/tasks", params={"sort": "cheapest"})
    assert response.status_code == 422
    detail = response.json()["detail"]
    for word in ("newest", "oldest", "priority"):
        assert word in detail


def test_page_sort_selector_keeps_the_filters(client, sign_in):
    sign_in()

    page = client.get("/")
    assert '<option value="newest" selected>' in page.text
    # the default order on the page is unchanged
    assert page.text.index("Buy groceries") < page.text.index("Read the assignment brief")

    filtered = client.get(
        "/", params={"status": "todo", "q": "readme", "sort": "priority"}
    )
    body = filtered.text
    # the search form carries the sort, the sort form carries status and q
    assert '<input type="hidden" name="sort" value="priority">' in body
    assert '<input type="hidden" name="status" value="todo">' in body
    assert '<input type="hidden" name="q" value="readme">' in body
    # the status tabs keep both the search and the sort
    assert "status=todo&amp;q=readme&amp;sort=priority" in body

    oldest = client.get("/", params={"sort": "oldest"})
    assert oldest.text.index("Read the assignment brief") < oldest.text.index("Buy groceries")


def test_page_falls_back_on_unknown_sort(client, sign_in):
    sign_in()
    response = client.get("/", params={"sort": "nonsense"})
    assert response.status_code == 200
    assert '<option value="newest" selected>' in response.text
    assert response.text.index("Buy groceries") < response.text.index("Read the assignment brief")
