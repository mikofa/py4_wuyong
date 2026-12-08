"""Application entry point: the FastAPI instance and its routes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create the database and the demo data before the first request."""
    init_db()
    yield


app = FastAPI(
    title="Task tracker",
    description="Lab #4 of the course Python in Industrial Environment",
    version="0.2.0",
    lifespan=lifespan,
)


@app.get("/")
def health() -> dict[str, str]:
    """Small payload so that the service is easy to check by hand."""
    return {"service": "task tracker", "status": "ok"}
