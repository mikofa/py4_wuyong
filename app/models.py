"""Data structures shared by the database layer and the routes."""

import re
from dataclasses import dataclass
from datetime import date

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")

STATUS_LABELS = {"todo": "To do", "in_progress": "In progress", "done": "Done"}
PRIORITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High"}
# "overdue" is not a stored status: it is a filter built from due_date and
# status, but the tab bar shows it next to the statuses, so it has a label too.
FILTER_LABELS = {**STATUS_LABELS, "overdue": "Overdue"}
FILTERS = STATUSES + ("overdue",)

DUE_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_due_date(raw: str | None) -> str | None:
    """Return the due date as YYYY-MM-DD, or None when the value is empty.

    Raises ValueError for anything that is not a real calendar date written in
    that exact format, so the forms and the API share one rule.
    """
    text = (raw or "").strip()
    if not text:
        return None
    if not DUE_DATE_PATTERN.match(text):
        raise ValueError("due date must be in the YYYY-MM-DD format")
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("due date is not a real calendar date") from exc
    return text


@dataclass
class User:
    """One account. The password hash is never shown on a page."""

    id: int
    username: str
    password_hash: str
    created_at: str

    @classmethod
    def from_row(cls, row) -> "User":
        """Build a User from a sqlite3.Row returned by the database layer."""
        data = dict(row)
        return cls(
            id=data["id"],
            username=data["username"],
            password_hash=data["password_hash"],
            created_at=data["created_at"],
        )


@dataclass
class Project:
    """One project; a task may belong to at most one of them."""

    id: int
    title: str
    description: str
    created_at: str
    owner_id: int = 0
    task_count: int = 0

    @classmethod
    def from_row(cls, row) -> "Project":
        """Build a Project from a sqlite3.Row returned by the database layer."""
        data = dict(row)
        return cls(
            id=data["id"],
            title=data["title"],
            description=data["description"],
            created_at=data["created_at"],
            owner_id=data.get("owner_id", 0),
            task_count=data.get("task_count", 0),
        )


@dataclass
class Task:
    """One task, exactly as it is stored in the tasks table.

    ``project_title`` is filled in by the query, not stored on the task.
    """

    id: int
    title: str
    description: str
    status: str
    priority: str
    created_at: str
    due_date: str | None = None
    project_id: int | None = None
    project_title: str | None = None
    owner_id: int = 0

    @classmethod
    def from_row(cls, row) -> "Task":
        """Build a Task from a sqlite3.Row returned by the database layer."""
        data = dict(row)
        return cls(
            id=data["id"],
            title=data["title"],
            description=data["description"],
            status=data["status"],
            priority=data["priority"],
            created_at=data["created_at"],
            due_date=data.get("due_date"),
            project_id=data.get("project_id"),
            project_title=data.get("project_title"),
            owner_id=data.get("owner_id", 0),
        )

    @property
    def is_overdue(self) -> bool:
        """True when the due date is before today and the task is not done."""
        if not self.due_date or self.status == "done":
            return False
        return self.due_date < date.today().isoformat()
