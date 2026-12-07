"""Application entry point: the FastAPI instance and its routes."""

from fastapi import FastAPI

app = FastAPI(
    title="Task tracker",
    description="Lab #4 of the course Python in Industrial Environment",
    version="0.1.0",
)


@app.get("/")
def health() -> dict[str, str]:
    """Small payload so that the service is easy to check by hand."""
    return {"service": "task tracker", "status": "ok"}
