"""Application entry point: the FastAPI instance and its routes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db import (
    create_task,
    delete_task,
    get_task,
    init_db,
    list_tasks,
    update_task,
)
from app.models import PRIORITIES, PRIORITY_LABELS, STATUS_LABELS, STATUSES

BASE_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create the database and the demo data before the first request."""
    init_db()
    yield


app = FastAPI(
    title="Task tracker",
    description="Lab #4 of the course Python in Industrial Environment",
    version="0.4.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


def _context(request: Request, **extra: object) -> dict[str, object]:
    """Values every template of the base layout needs."""
    context: dict[str, object] = {
        "statuses": STATUSES,
        "priorities": PRIORITIES,
        "status_labels": STATUS_LABELS,
        "priority_labels": PRIORITY_LABELS,
        "active_status": None,
    }
    context.update(extra)
    return context


def _clean_form(
    title: str, description: str, status: str, priority: str
) -> tuple[dict[str, str], list[str]]:
    """Validate the form: the title is required, the enums fall back to a default."""
    values = {
        "title": title.strip(),
        "description": description.strip(),
        "status": status if status in STATUSES else "todo",
        "priority": priority if priority in PRIORITIES else "medium",
    }
    errors = []
    if not values["title"]:
        errors.append("The title must not be empty.")
    return values, errors


def _task_form(
    request: Request,
    values: dict[str, str],
    errors: list[str],
    task_id: int | None,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "task_form.html",
        _context(request, values=values, errors=errors, task_id=task_id),
        status_code=status_code,
    )


@app.exception_handler(404)
async def not_found_page(request: Request, _exc: StarletteHTTPException) -> Response:
    """Our own page instead of the default JSON body of a 404."""
    return templates.TemplateResponse(
        request, "404.html", _context(request), status_code=404
    )


@app.get("/", response_class=HTMLResponse)
def task_list(request: Request, status: str | None = None) -> HTMLResponse:
    """The task list, narrowed down to one status when the query asks for it."""
    active_status = status if status in STATUSES else None
    return templates.TemplateResponse(
        request,
        "index.html",
        _context(request, tasks=list_tasks(active_status), active_status=active_status),
    )


# /tasks/new must stay above /tasks/{task_id}, otherwise "new" is read as an id.
@app.get("/tasks/new", response_class=HTMLResponse)
def task_new(request: Request) -> HTMLResponse:
    """An empty form for a new task."""
    values = {"title": "", "description": "", "status": "todo", "priority": "medium"}
    return _task_form(request, values, [], None)


@app.post("/tasks")
def task_create(
    request: Request,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
    status: Annotated[str, Form()] = "todo",
    priority: Annotated[str, Form()] = "medium",
) -> Response:
    """Store a new task and open its page."""
    values, errors = _clean_form(title, description, status, priority)
    if errors:
        return _task_form(request, values, errors, None, status_code=422)
    task_id = create_task(**values)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@app.get("/tasks/{task_id}/edit", response_class=HTMLResponse)
def task_edit_form(request: Request, task_id: int) -> HTMLResponse:
    """The form of an existing task, filled in."""
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values = {
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
    }
    return _task_form(request, values, [], task_id)


@app.post("/tasks/{task_id}/edit")
def task_edit(
    request: Request,
    task_id: int,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
    status: Annotated[str, Form()] = "todo",
    priority: Annotated[str, Form()] = "medium",
) -> Response:
    """Save the edited task and go back to its page."""
    if get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values, errors = _clean_form(title, description, status, priority)
    if errors:
        return _task_form(request, values, errors, task_id, status_code=422)
    update_task(task_id, **values)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@app.post("/tasks/{task_id}/delete")
def task_delete(task_id: int) -> Response:
    """Remove a task and go back to the list."""
    if get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    delete_task(task_id)
    return RedirectResponse(url="/", status_code=303)


@app.get("/tasks/{task_id}", response_class=HTMLResponse)
def task_detail(request: Request, task_id: int) -> HTMLResponse:
    """One task with its description and the actions that change it."""
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return templates.TemplateResponse(
        request, "task_detail.html", _context(request, task=task)
    )
