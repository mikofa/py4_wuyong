"""Pydantic models used by the JSON API.

The HTML forms clean their values by hand, because a user who mistypes a status
should see the page again. The API is stricter: a wrong value is a 422.
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import PRIORITIES, STATUSES, normalize_due_date


def _check_choice(value: str, allowed: tuple[str, ...], name: str) -> str:
    if value not in allowed:
        raise ValueError(f"{name} must be one of: {', '.join(allowed)}")
    return value


class TaskCreate(BaseModel):
    """Body of POST /api/tasks."""

    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: str = "todo"
    priority: str = "medium"
    project_id: int | None = None
    due_date: str | None = None

    @field_validator("status")
    @classmethod
    def status_is_known(cls, value: str) -> str:
        return _check_choice(value, STATUSES, "status")

    @field_validator("priority")
    @classmethod
    def priority_is_known(cls, value: str) -> str:
        return _check_choice(value, PRIORITIES, "priority")

    @field_validator("due_date")
    @classmethod
    def due_date_is_a_date(cls, value: str | None) -> str | None:
        return normalize_due_date(value)


class TaskReplace(TaskCreate):
    """Body of PUT /api/tasks/{id}: the whole task is replaced."""


class TaskPatch(BaseModel):
    """Body of PATCH /api/tasks/{id}: only the sent fields change."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    project_id: int | None = None
    due_date: str | None = None

    @field_validator("status")
    @classmethod
    def status_is_known(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _check_choice(value, STATUSES, "status")

    @field_validator("priority")
    @classmethod
    def priority_is_known(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _check_choice(value, PRIORITIES, "priority")

    @field_validator("due_date")
    @classmethod
    def due_date_is_a_date(cls, value: str | None) -> str | None:
        return normalize_due_date(value)


class TaskOut(BaseModel):
    """One task as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: str
    priority: str
    created_at: str
    due_date: str | None = None
    project_id: int | None = None
    project_title: str | None = None


class ProjectCreate(BaseModel):
    """Body of POST /api/projects."""

    title: str = Field(min_length=1, max_length=200)
    description: str = ""


class ProjectOut(BaseModel):
    """One project as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    created_at: str
    task_count: int = 0
