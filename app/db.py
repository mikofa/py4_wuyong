"""SQLite access: the connection, the schema and the demo data."""

import os
import sqlite3
from pathlib import Path

from app.models import Task

BASE_DIR = Path(__file__).resolve().parent.parent

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL DEFAULT 'todo',
    priority    TEXT    NOT NULL DEFAULT 'medium',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

DEMO_TASKS = [
    ("Read the assignment brief",
     "Check the level requirements before writing code.", "done", "high"),
    ("Design the tasks table",
     "Decide the columns and the allowed values of status.", "done", "medium"),
    ("Build the task list page",
     "Render the list with Jinja2 and filter it by status.", "in_progress", "high"),
    ("Add the create form",
     "The title is required, the priority has three values.", "todo", "medium"),
    ("Write the README",
     "Installation steps and the commands that start the project.", "todo", "low"),
]


def database_path() -> Path:
    """Path of the SQLite file; DB_PATH keeps the tests away from this one."""
    raw = os.environ.get("DB_PATH")
    return Path(raw).expanduser() if raw else BASE_DIR / "tasks.db"


def get_connection() -> sqlite3.Connection:
    """Open a connection whose rows can be read by column name."""
    conn = sqlite3.connect(database_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the tables and fill them with demo data once."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        empty = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0
        if empty:
            seed_tasks(conn)
        conn.commit()
    finally:
        conn.close()


def seed_tasks(conn: sqlite3.Connection) -> None:
    """Insert a few records, so that an empty database is not a blank page."""
    conn.executemany(
        "INSERT INTO tasks (title, description, status, priority) VALUES (?, ?, ?, ?)",
        DEMO_TASKS,
    )


def list_tasks(status: str | None = None) -> list[Task]:
    """All tasks, the newest first; one status only when it is given."""
    query = "SELECT * FROM tasks"
    params: list[str] = []
    if status:
        query += " WHERE status = ?"
        params.append(status)
    query += " ORDER BY created_at DESC, id DESC"

    conn = get_connection()
    try:
        rows = conn.execute(query, params).fetchall()
    finally:
        conn.close()
    return [Task.from_row(row) for row in rows]
