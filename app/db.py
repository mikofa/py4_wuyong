"""SQLite access: the connection, the schema and the demo data."""

import os
import sqlite3
from pathlib import Path

from app.auth import hash_password
from app.models import Project, Task, User

BASE_DIR = Path(__file__).resolve().parent.parent

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL DEFAULT 'todo',
    priority    TEXT    NOT NULL DEFAULT 'medium',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    project_id  INTEGER REFERENCES projects (id) ON DELETE CASCADE
);
"""

TASK_SELECT = """
SELECT t.id, t.title, t.description, t.status, t.priority, t.created_at,
       t.project_id, p.title AS project_title
FROM tasks AS t
LEFT JOIN projects AS p ON p.id = t.project_id
"""

PROJECT_SELECT = """
SELECT p.id, p.title, p.description, p.created_at,
       COUNT(t.id) AS task_count
FROM projects AS p
LEFT JOIN tasks AS t ON t.project_id = p.id
GROUP BY p.id
"""

DEMO_PROJECTS = [
    ("Lab #4 work", "Everything that belongs to the course assignment."),
    ("Personal", "Small things that are not part of the course."),
]

# title, description, status, priority, index of the project (None = no project)
DEMO_TASKS = [
    ("Read the assignment brief",
     "Check the level requirements before writing code.", "done", "high", 0),
    ("Design the tasks table",
     "Decide the columns and the allowed values of status.", "done", "medium", 0),
    ("Build the task list page",
     "Render the list with Jinja2 and filter it by status.", "in_progress", "high", 0),
    ("Add the create form",
     "The title is required, the priority has three values.", "todo", "medium", 0),
    ("Write the README",
     "Installation steps and the commands that start the project.", "todo", "low", None),
    ("Buy groceries",
     "Milk, bread and something for dinner.", "todo", "low", 1),
]


# The demo account, documented in README.md. It holds demo data only.
DEMO_USER = ("demo", "demo123")


def database_path() -> Path:
    """Path of the SQLite file; DB_PATH keeps the tests away from this one."""
    raw = os.environ.get("DB_PATH")
    return Path(raw).expanduser() if raw else BASE_DIR / "tasks.db"


def get_connection() -> sqlite3.Connection:
    """Open a connection whose rows can be read by column name.

    SQLite ignores foreign keys unless they are switched on for the connection,
    and the switch is off by default, so it is set here every time.
    """
    conn = sqlite3.connect(database_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create the tables and fill them with demo data once."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            seed_user(conn)
        if conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            seed_projects(conn)
        if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            seed_tasks(conn)
        conn.commit()
    finally:
        conn.close()


def seed_user(conn: sqlite3.Connection) -> None:
    """Create the demo account that owns the demo data."""
    username, password = DEMO_USER
    conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, hash_password(password)),
    )


def seed_projects(conn: sqlite3.Connection) -> None:
    """Insert the demo projects."""
    conn.executemany(
        "INSERT INTO projects (title, description) VALUES (?, ?)", DEMO_PROJECTS
    )


def seed_tasks(conn: sqlite3.Connection) -> None:
    """Insert the demo tasks and attach them to the demo projects."""
    project_ids = [
        row["id"] for row in conn.execute("SELECT id FROM projects ORDER BY id")
    ]
    rows = []
    for title, description, status, priority, index in DEMO_TASKS:
        project_id = None
        if index is not None and index < len(project_ids):
            project_id = project_ids[index]
        rows.append((title, description, status, priority, project_id))
    conn.executemany(
        "INSERT INTO tasks (title, description, status, priority, project_id)"
        " VALUES (?, ?, ?, ?, ?)",
        rows,
    )


def list_tasks(
    status: str | None = None, project_id: int | None = None
) -> list[Task]:
    """All tasks, the newest first, narrowed down by the given filters."""
    query = TASK_SELECT
    clauses: list[str] = []
    params: list[object] = []
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if project_id is not None:
        clauses.append("t.project_id = ?")
        params.append(project_id)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY t.created_at DESC, t.id DESC"

    conn = get_connection()
    try:
        rows = conn.execute(query, params).fetchall()
    finally:
        conn.close()
    return [Task.from_row(row) for row in rows]


def get_task(task_id: int) -> Task | None:
    """One task by its id, or None when there is no such row."""
    conn = get_connection()
    try:
        row = conn.execute(TASK_SELECT + " WHERE t.id = ?", (task_id,)).fetchone()
    finally:
        conn.close()
    return Task.from_row(row) if row is not None else None


def create_task(
    title: str,
    description: str,
    status: str,
    priority: str,
    project_id: int | None = None,
) -> int:
    """Insert a task and return the id the database gave it."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO tasks (title, description, status, priority, project_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (title, description, status, priority, project_id),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def update_task(
    task_id: int,
    title: str,
    description: str,
    status: str,
    priority: str,
    project_id: int | None = None,
) -> None:
    """Overwrite the editable fields of one task."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE tasks SET title = ?, description = ?, status = ?, priority = ?,"
            " project_id = ? WHERE id = ?",
            (title, description, status, priority, project_id, task_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_task(task_id: int) -> None:
    """Remove one task; the route checks that it exists before calling this."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
    finally:
        conn.close()


def list_projects() -> list[Project]:
    """All projects with the number of tasks that belong to each of them."""
    conn = get_connection()
    try:
        rows = conn.execute(PROJECT_SELECT + " ORDER BY p.id").fetchall()
    finally:
        conn.close()
    return [Project.from_row(row) for row in rows]


def get_project(project_id: int) -> Project | None:
    """One project by its id, or None when there is no such row."""
    query = """
    SELECT p.id, p.title, p.description, p.created_at,
           (SELECT COUNT(*) FROM tasks AS t WHERE t.project_id = p.id) AS task_count
    FROM projects AS p
    WHERE p.id = ?
    """
    conn = get_connection()
    try:
        row = conn.execute(query, (project_id,)).fetchone()
    finally:
        conn.close()
    return Project.from_row(row) if row is not None else None


def create_project(title: str, description: str) -> int:
    """Insert a project and return the id the database gave it."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO projects (title, description) VALUES (?, ?)",
            (title, description),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def delete_project(project_id: int) -> None:
    """Remove a project; its tasks go with it, because of ON DELETE CASCADE."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()
    finally:
        conn.close()


def list_project_tasks(project_id: int) -> list[Task]:
    """The tasks that belong to one project, the newest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            TASK_SELECT + " WHERE t.project_id = ? ORDER BY t.created_at DESC, t.id DESC",
            (project_id,),
        ).fetchall()
    finally:
        conn.close()
    return [Task.from_row(row) for row in rows]


def count_orphan_tasks() -> int:
    """Tasks that point at a project which no longer exists; must stay zero."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM tasks"
            " WHERE project_id IS NOT NULL"
            " AND project_id NOT IN (SELECT id FROM projects)"
        ).fetchone()
    finally:
        conn.close()
    return int(row[0])


def create_user(username: str, password_hash: str) -> int:
    """Insert an account and return the id the database gave it."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def get_user(user_id: int) -> User | None:
    """One account by its id, or None when there is no such row."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()
    return User.from_row(row) if row is not None else None


def get_user_by_username(username: str) -> User | None:
    """One account by its name, used by the login and the registration form."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
    finally:
        conn.close()
    return User.from_row(row) if row is not None else None
