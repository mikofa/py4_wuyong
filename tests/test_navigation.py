"""Tests of the navigation bar and of the links around it."""

import re


def test_login_page_shows_only_the_brand(client):
    for path in ("/login", "/register"):
        body = client.get(path).text
        assert 'class="brand"' in body
        assert 'class="mainnav"' not in body
        assert 'class="filters"' not in body
        assert 'class="userbox"' not in body


def test_sections_are_highlighted(client, sign_in):
    sign_in()

    home = client.get("/").text
    assert 'aria-current="page">Tasks</a>' in home
    assert 'aria-current="page">Projects</a>' not in home

    projects = client.get("/projects").text
    assert 'aria-current="page">Projects</a>' in projects
    assert 'aria-current="page">Tasks</a>' not in projects

    task = client.get("/tasks/1").text
    assert 'aria-current="page">Tasks</a>' in task

    new_task = client.get("/tasks/new").text
    assert 'aria-current="page">Tasks</a>' in new_task


def test_status_filters_only_on_the_task_list(client, sign_in):
    sign_in()

    assert 'class="filters"' in client.get("/").text
    assert 'class="filters"' in client.get("/?status=todo").text
    assert 'class="filters"' not in client.get("/projects").text
    assert 'class="filters"' not in client.get("/projects/1").text
    assert 'class="filters"' not in client.get("/tasks/1").text
    assert 'class="filters"' not in client.get("/tasks/new").text
    assert 'class="filters"' not in client.get("/no-such-page").text


def test_project_tag_links_to_the_project_page(client, sign_in):
    sign_in()

    home = client.get("/").text
    assert 'class="project-tag" href="/projects/1"' in home
    assert 'class="project-tag" href="/projects/2"' in home

    first = client.get("/tasks/1").text
    assert 'class="project-tag" href="/projects/1"' in first

    # task 5 has no project, so there is no tag at all
    without = client.get("/tasks/5").text
    assert "project-tag" not in without

    # the number of tags equals the number of tasks with a project; the overdue
    # task of project 1 is not part of the All list any more
    tags = re.findall(r'class="project-tag" href="/projects/(\d+)"', home)
    assert sorted(tags) == ["1", "1", "1", "2"]
