"""Application entry point: the FastAPI instance and its routes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.db import init_db, list_tasks
from app.models import PRIORITY_LABELS, STATUS_LABELS, STATUSES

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
    version="0.3.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def task_list(request: Request, status: str | None = None) -> HTMLResponse:
    """The task list, narrowed down to one status when the query asks for it."""
    active_status = status if status in STATUSES else None
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "tasks": list_tasks(active_status),
            "statuses": STATUSES,
            "status_labels": STATUS_LABELS,
            "priority_labels": PRIORITY_LABELS,
            "active_status": active_status,
        },
    )
