"""Data structures shared by the database layer and the routes."""

from dataclasses import dataclass

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")

STATUS_LABELS = {"todo": "To do", "in_progress": "In progress", "done": "Done"}
PRIORITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High"}


@dataclass
class Task:
    """One task, exactly as it is stored in the tasks table."""

    id: int
    title: str
    description: str
    status: str
    priority: str
    created_at: str

    @classmethod
    def from_row(cls, row) -> "Task":
        """Build a Task from a sqlite3.Row returned by the database layer."""
        return cls(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            status=row["status"],
            priority=row["priority"],
            created_at=row["created_at"],
        )
