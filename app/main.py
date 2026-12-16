"""Application entry point: the FastAPI instance and its routes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.auth import hash_password, session_secret, verify_password
from app.db import (
    DEFAULT_SORT,
    SORT_ORDERS,
    create_project,
    create_task,
    create_user,
    delete_project,
    delete_task,
    get_project,
    get_task,
    get_user,
    get_user_by_username,
    init_db,
    list_project_tasks,
    list_projects,
    list_tasks,
    update_project,
    update_task,
)
from app.models import (
    FILTER_LABELS,
    FILTERS,
    PRIORITIES,
    PRIORITY_LABELS,
    STATUS_LABELS,
    STATUSES,
    Project,
    Task,
    normalize_due_date,
)
from app.schemas import (
    ProjectCreate,
    ProjectOut,
    TaskCreate,
    TaskOut,
    TaskPatch,
    TaskReplace,
)

BASE_DIR = Path(__file__).resolve().parent

MIN_PASSWORD_LENGTH = 8

SORT_OPTIONS = (
    ("newest", "Newest first"),
    ("oldest", "Oldest first"),
    ("priority", "Priority"),
)

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create the database and the demo data before the first request."""
    init_db()
    yield


app = FastAPI(
    title="Task tracker",
    description="Lab #4 of the course Python in Industrial Environment",
    version="0.6.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

PUBLIC_PATHS = {"/login", "/register", "/docs", "/redoc", "/openapi.json"}


# The middleware added last ends up on the outside, so the session middleware is
# added after this check: by then request.session is already filled in.
@app.middleware("http")
async def require_login(request: Request, call_next):
    """Every page needs a live session; the API answers 401 instead of redirecting."""
    path = request.url.path
    if path in PUBLIC_PATHS or path.startswith("/static"):
        return await call_next(request)

    user_id = request.session.get("user_id")
    user = None
    if user_id is not None:
        user = await run_in_threadpool(get_user, int(user_id))
    if user is None:
        # The account may be gone, for example when a fresh database was created.
        request.session.clear()
        if path.startswith("/api"):
            return JSONResponse({"detail": "Not authenticated"}, status_code=401)
        return RedirectResponse(url="/login", status_code=303)
    return await call_next(request)


app.add_middleware(SessionMiddleware, secret_key=session_secret())


def _owner(request: Request) -> int:
    """The id of the signed-in user; the middleware already checked the session."""
    return int(request.session["user_id"])


def current_user_id(request: Request) -> int:
    """The same check as a dependency, for the JSON API endpoints."""
    user_id = request.session.get("user_id")
    if user_id is None or get_user(int(user_id)) is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return int(user_id)


def _context(request: Request, **extra: object) -> dict[str, object]:
    """Values every template of the base layout needs."""
    context: dict[str, object] = {
        "statuses": STATUSES,
        "filters": FILTERS,
        "filter_labels": FILTER_LABELS,
        "priorities": PRIORITIES,
        "status_labels": STATUS_LABELS,
        "priority_labels": PRIORITY_LABELS,
        "active_status": None,
        "search": "",
        "sort": DEFAULT_SORT,
        "sort_options": SORT_OPTIONS,
    }
    context.update(extra)
    return context


def _clean_query(raw: str | None) -> str | None:
    """The search term without surrounding spaces; empty means no search."""
    cleaned = (raw or "").strip()
    return cleaned or None


def _checked_sort(raw: str | None) -> str:
    """The sort key for the API: an unknown value is a 422, not a silent default."""
    if raw is None:
        return DEFAULT_SORT
    if raw not in SORT_ORDERS:
        raise HTTPException(
            status_code=422,
            detail="sort must be one of: newest, oldest, priority",
        )
    return raw


def _parse_project_id(raw: str) -> int | None:
    """Turn the value of the project select into an id; "" means no project."""
    raw = raw.strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _clean_form(
    title: str,
    description: str,
    status: str,
    priority: str,
    project_id: str,
    owner_id: int,
    due_date: str = "",
) -> tuple[dict[str, object], list[str]]:
    """Validate the task form: the title is required, the enums fall back.

    The due date is optional; when it is given it has to be a real calendar
    date written as YYYY-MM-DD, the same rule the API uses.
    """
    chosen_project = _parse_project_id(project_id)
    values: dict[str, object] = {
        "title": title.strip(),
        "description": description.strip(),
        "status": status if status in STATUSES else "todo",
        "priority": priority if priority in PRIORITIES else "medium",
        "project_id": chosen_project,
        "due_date": (due_date or "").strip(),
    }
    errors = []
    if not values["title"]:
        errors.append("The title must not be empty.")
    if chosen_project is not None and get_project(chosen_project, owner_id) is None:
        errors.append("The selected project does not exist.")
    try:
        values["due_date"] = normalize_due_date(due_date)
    except ValueError:
        errors.append("The due date must be a real date in the YYYY-MM-DD format.")
    return values, errors


def _task_form(
    request: Request,
    values: dict[str, object],
    errors: list[str],
    task_id: int | None,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "task_form.html",
        _context(
            request,
            values=values,
            errors=errors,
            task_id=task_id,
            projects=list_projects(_owner(request)),
        ),
        status_code=status_code,
    )


def _project_page(
    request: Request,
    values: dict[str, str],
    errors: list[str],
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "projects.html",
        _context(
            request,
            projects=list_projects(_owner(request)),
            values=values,
            errors=errors,
        ),
        status_code=status_code,
    )


@app.exception_handler(404)
async def not_found(request: Request, exc: StarletteHTTPException) -> Response:
    """JSON for the API, our own page for the site."""
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": exc.detail}, status_code=404)
    return templates.TemplateResponse(
        request, "404.html", _context(request), status_code=404
    )


@app.get("/", response_class=HTMLResponse)
def task_list(
    request: Request,
    status: str | None = None,
    q: str | None = None,
    sort: str | None = None,
) -> HTMLResponse:
    """The task list, narrowed down by status and search, ordered by ``sort``.

    "All" hides overdue tasks: they live in the Overdue tab, which is a filter
    built from the due date and the status, not a stored status.
    """
    active_status = status if status in FILTERS else None
    active_query = _clean_query(q)
    active_sort = sort if sort in SORT_ORDERS else DEFAULT_SORT
    owner_id = _owner(request)
    if active_status == "overdue":
        tasks = list_tasks(
            owner_id, query=active_query, sort=active_sort, overdue=True
        )
    elif active_status is not None:
        tasks = list_tasks(
            owner_id, active_status, query=active_query, sort=active_sort
        )
    else:
        tasks = list_tasks(
            owner_id, query=active_query, sort=active_sort, overdue=False
        )
    return templates.TemplateResponse(
        request,
        "index.html",
        _context(
            request,
            tasks=tasks,
            active_status=active_status,
            search=active_query or "",
            sort=active_sort,
        ),
    )


# /tasks/new must stay above /tasks/{task_id}, otherwise "new" is read as an id.
@app.get("/tasks/new", response_class=HTMLResponse)
def task_new(request: Request, project_id: int | None = None) -> HTMLResponse:
    """An empty form for a new task, optionally already inside a project."""
    values = {
        "title": "",
        "description": "",
        "status": "todo",
        "priority": "medium",
        "project_id": project_id,
        "due_date": "",
    }
    return _task_form(request, values, [], None)


@app.post("/tasks")
def task_create(
    request: Request,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
    status: Annotated[str, Form()] = "todo",
    priority: Annotated[str, Form()] = "medium",
    project_id: Annotated[str, Form()] = "",
    due_date: Annotated[str, Form()] = "",
) -> Response:
    """Store a new task and open its page."""
    owner_id = _owner(request)
    values, errors = _clean_form(
        title, description, status, priority, project_id, owner_id, due_date
    )
    if errors:
        return _task_form(request, values, errors, None, status_code=422)
    task = create_task(**values, owner_id=owner_id)  # type: ignore[arg-type]
    return RedirectResponse(url=f"/tasks/{task}", status_code=303)


@app.get("/tasks/{task_id}/edit", response_class=HTMLResponse)
def task_edit_form(request: Request, task_id: int) -> HTMLResponse:
    """The form of an existing task, filled in."""
    task = get_task(task_id, _owner(request))
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values = {
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "project_id": task.project_id,
        "due_date": task.due_date or "",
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
    project_id: Annotated[str, Form()] = "",
    due_date: Annotated[str, Form()] = "",
) -> Response:
    """Save the edited task and go back to its page."""
    owner_id = _owner(request)
    if get_task(task_id, owner_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values, errors = _clean_form(
        title, description, status, priority, project_id, owner_id, due_date
    )
    if errors:
        return _task_form(request, values, errors, task_id, status_code=422)
    update_task(task_id, **values, owner_id=owner_id)  # type: ignore[arg-type]
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@app.post("/tasks/{task_id}/delete")
def task_delete(request: Request, task_id: int) -> Response:
    """Remove a task and go back to the list."""
    owner_id = _owner(request)
    if get_task(task_id, owner_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    delete_task(task_id, owner_id)
    return RedirectResponse(url="/", status_code=303)


@app.get("/tasks/{task_id}", response_class=HTMLResponse)
def task_detail(request: Request, task_id: int) -> HTMLResponse:
    """One task with its description and the actions that change it."""
    task = get_task(task_id, _owner(request))
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return templates.TemplateResponse(
        request, "task_detail.html", _context(request, task=task)
    )


@app.get("/projects", response_class=HTMLResponse)
def project_list(request: Request) -> HTMLResponse:
    """The projects and the form that creates a new one."""
    values = {"title": "", "description": ""}
    return _project_page(request, values, [])


@app.post("/projects")
def project_create(
    request: Request,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
) -> Response:
    """Store a new project and go back to the list."""
    values = {"title": title.strip(), "description": description.strip()}
    errors = []
    if not values["title"]:
        errors.append("The title must not be empty.")
    if errors:
        return _project_page(request, values, errors, status_code=422)
    create_project(**values, owner_id=_owner(request))
    return RedirectResponse(url="/projects", status_code=303)


@app.get("/projects/{project_id}", response_class=HTMLResponse)
def project_detail(request: Request, project_id: int) -> HTMLResponse:
    """One project with the tasks that belong to it."""
    owner_id = _owner(request)
    project = get_project(project_id, owner_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return templates.TemplateResponse(
        request,
        "project_detail.html",
        _context(
            request, project=project, tasks=list_project_tasks(project_id, owner_id)
        ),
    )


def _project_form(
    request: Request,
    values: dict[str, str],
    errors: list[str],
    project_id: int,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "project_form.html",
        _context(request, values=values, errors=errors, project_id=project_id),
        status_code=status_code,
    )


@app.get("/projects/{project_id}/edit", response_class=HTMLResponse)
def project_edit_form(request: Request, project_id: int) -> HTMLResponse:
    """The form of an existing project, filled in."""
    project = get_project(project_id, _owner(request))
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    values = {"title": project.title, "description": project.description}
    return _project_form(request, values, [], project_id)


@app.post("/projects/{project_id}/edit")
def project_edit(
    request: Request,
    project_id: int,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
) -> Response:
    """Save the edited project and go back to its page."""
    owner_id = _owner(request)
    if get_project(project_id, owner_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    values = {"title": title.strip(), "description": description.strip()}
    errors = []
    if not values["title"]:
        errors.append("The title must not be empty.")
    if errors:
        return _project_form(request, values, errors, project_id, status_code=422)
    update_project(project_id, **values, owner_id=owner_id)
    return RedirectResponse(url=f"/projects/{project_id}", status_code=303)


@app.post("/projects/{project_id}/delete")
def project_delete(request: Request, project_id: int) -> Response:
    """Delete the project; its tasks go with it."""
    owner_id = _owner(request)
    if get_project(project_id, owner_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    delete_project(project_id, owner_id)
    return RedirectResponse(url="/projects", status_code=303)


def _credentials_page(
    request: Request,
    template: str,
    username: str,
    error: str | None,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        template,
        _context(request, username=username, error=error),
        status_code=status_code,
    )


@app.get("/register", response_class=HTMLResponse)
def register_form(request: Request) -> HTMLResponse:
    """The form of a new account."""
    return _credentials_page(request, "register.html", "", None)


@app.post("/register")
def register(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    password_confirm: Annotated[str, Form()] = "",
) -> Response:
    """Create an account once the name and the two password fields pass."""
    username = username.strip()
    error = None
    if not username:
        error = "The name must not be empty."
    elif len(username) < 3:
        error = "The name must be at least 3 characters long."
    elif not password:
        error = "The password must not be empty."
    elif len(password) < MIN_PASSWORD_LENGTH:
        error = f"The password must be at least {MIN_PASSWORD_LENGTH} characters long."
    elif password != password_confirm:
        error = "The passwords do not match."
    elif get_user_by_username(username) is not None:
        error = "This name is already taken."
    if error is not None:
        return _credentials_page(request, "register.html", username, error, 422)
    create_user(username, hash_password(password))
    return RedirectResponse(url="/login", status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request) -> HTMLResponse:
    """The sign-in form."""
    return _credentials_page(request, "login.html", "", None)


@app.post("/login")
def login(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
) -> Response:
    """Check the password and keep the user in the signed session cookie."""
    username = username.strip()
    user = get_user_by_username(username)
    if user is None or not verify_password(password, user.password_hash):
        return _credentials_page(
            request, "login.html", username, "Wrong name or password.", 401
        )
    request.session["user_id"] = user.id
    request.session["username"] = user.username
    return RedirectResponse(url="/", status_code=303)


@app.post("/logout")
def logout(request: Request) -> Response:
    """Forget the session and show the sign-in form again."""
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


# ---------------------------------------------------------------------------
# JSON API: the same data for programs instead of people
# ---------------------------------------------------------------------------

api = APIRouter(prefix="/api", tags=["api"])

Owner = Annotated[int, Depends(current_user_id)]


def _task_or_404(task_id: int, owner_id: int) -> Task:
    """Return the task of this owner or stop the request with a 404."""
    task = get_task(task_id, owner_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


def _project_or_404(project_id: int, owner_id: int) -> Project:
    """Return the project of this owner or stop the request with a 404."""
    project = get_project(project_id, owner_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _checked_project(project_id: int | None, owner_id: int) -> None:
    """A task may only point at a project that exists and belongs to the owner."""
    if project_id is not None and get_project(project_id, owner_id) is None:
        raise HTTPException(status_code=422, detail="Project does not exist")


@api.get("/tasks", response_model=list[TaskOut])
def api_tasks(
    owner_id: Owner,
    status: str | None = None,
    project_id: int | None = None,
    q: str | None = None,
    sort: str | None = None,
) -> list[Task]:
    """The tasks of the caller, filtered by status, project and search term."""
    return list_tasks(
        owner_id,
        status,
        project_id,
        query=_clean_query(q),
        sort=_checked_sort(sort),
    )


@api.post("/tasks", response_model=TaskOut, status_code=201)
def api_task_create(payload: TaskCreate, response: Response, owner_id: Owner) -> Task:
    """Create a task and announce its address in the Location header."""
    _checked_project(payload.project_id, owner_id)
    task_id = create_task(**payload.model_dump(), owner_id=owner_id)
    response.headers["Location"] = f"/api/tasks/{task_id}"
    return _task_or_404(task_id, owner_id)


@api.get("/tasks/{task_id}", response_model=TaskOut)
def api_task_get(task_id: int, owner_id: Owner) -> Task:
    """One task of the caller, 404 when the id is unknown or not theirs."""
    return _task_or_404(task_id, owner_id)


@api.put("/tasks/{task_id}", response_model=TaskOut)
def api_task_replace(task_id: int, payload: TaskReplace, owner_id: Owner) -> Task:
    """Replace the whole task; fields that are not sent get their default."""
    _task_or_404(task_id, owner_id)
    _checked_project(payload.project_id, owner_id)
    update_task(task_id, **payload.model_dump(), owner_id=owner_id)
    return _task_or_404(task_id, owner_id)


@api.patch("/tasks/{task_id}", response_model=TaskOut)
def api_task_patch(task_id: int, payload: TaskPatch, owner_id: Owner) -> Task:
    """Change only the fields that the request actually sends."""
    task = _task_or_404(task_id, owner_id)
    changes = {
        field: value
        for field, value in payload.model_dump(exclude_unset=True).items()
        if field in ("project_id", "due_date") or value is not None
    }
    _checked_project(changes.get("project_id"), owner_id)
    values = {
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "project_id": task.project_id,
        "due_date": task.due_date,
    }
    values.update(changes)
    update_task(task_id, **values, owner_id=owner_id)
    return _task_or_404(task_id, owner_id)


@api.delete("/tasks/{task_id}", status_code=204)
def api_task_delete(task_id: int, owner_id: Owner) -> Response:
    """Delete a task: 204 when it worked, 404 when it was never the caller's."""
    _task_or_404(task_id, owner_id)
    delete_task(task_id, owner_id)
    return Response(status_code=204)


@api.get("/projects", response_model=list[ProjectOut])
def api_projects(owner_id: Owner) -> list[Project]:
    """The projects of the caller with the number of tasks inside each one."""
    return list_projects(owner_id)


@api.post("/projects", response_model=ProjectOut, status_code=201)
def api_project_create(
    payload: ProjectCreate, response: Response, owner_id: Owner
) -> Project:
    """Create a project and announce its address in the Location header."""
    project_id = create_project(**payload.model_dump(), owner_id=owner_id)
    response.headers["Location"] = f"/api/projects/{project_id}"
    return _project_or_404(project_id, owner_id)


@api.get("/projects/{project_id}", response_model=ProjectOut)
def api_project_get(project_id: int, owner_id: Owner) -> Project:
    """One project of the caller, 404 when the id is unknown or not theirs."""
    return _project_or_404(project_id, owner_id)


@api.delete("/projects/{project_id}", status_code=204)
def api_project_delete(project_id: int, owner_id: Owner) -> Response:
    """Delete a project and, through the cascade, the tasks inside it."""
    _project_or_404(project_id, owner_id)
    delete_project(project_id, owner_id)
    return Response(status_code=204)


app.include_router(api)
