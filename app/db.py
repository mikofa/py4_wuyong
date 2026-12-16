"""SQLite access: the connection, the schema and the demo data."""

import os
import sqlite3
from datetime import date, timedelta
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
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    owner_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL DEFAULT 'todo',
    priority    TEXT    NOT NULL DEFAULT 'medium',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    due_date    TEXT,
    project_id  INTEGER REFERENCES projects (id) ON DELETE CASCADE,
    owner_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE
);
"""

TASK_SELECT = """
SELECT t.id, t.title, t.description, t.status, t.priority, t.created_at,
       t.due_date, t.project_id, t.owner_id, p.title AS project_title
FROM tasks AS t
LEFT JOIN projects AS p ON p.id = t.project_id
"""

PROJECT_SELECT = """
SELECT p.id, p.title, p.description, p.created_at, p.owner_id,
       COUNT(t.id) AS task_count
FROM projects AS p
LEFT JOIN tasks AS t ON t.project_id = p.id
"""

# Every ORDER BY is written out here; a request can only pick a key from this
# dictionary, its value never reaches the SQL text.
SORT_ORDERS = {
    "newest": "ORDER BY t.created_at DESC, t.id DESC",
    "oldest": "ORDER BY t.created_at ASC, t.id ASC",
    "priority": (
        "ORDER BY CASE t.priority"
        " WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,"
        " t.created_at DESC, t.id DESC"
    ),
}
DEFAULT_SORT = "newest"

DEMO_PROJECTS = [
    ("Lab #4 work", "Everything that belongs to the course assignment."),
    ("Personal", "Small things that are not part of the course."),
]

# title, description, status, priority, project index (None = no project),
# days from today for the due date (None = no due date)
DEMO_TASKS = [
    ("Read the assignment brief",
     "Check the level requirements before writing code.", "done", "high", 0, -7),
    ("Design the tasks table",
     "Decide the columns and the allowed values of status.", "done", "medium", 0, None),
    ("Build the task list page",
     "Render the list with Jinja2 and filter it by status.", "in_progress", "high", 0, 3),
    ("Add the create form",
     "The title is required, the priority has three values.", "todo", "medium", 0, -2),
    ("Write the README",
     "Installation steps and the commands that start the project.", "todo", "low", None, 10),
    ("Buy groceries",
     "Milk, bread and something for dinner.", "todo", "low", 1, None),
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
        owner_id = conn.execute("SELECT id FROM users ORDER BY id").fetchone()["id"]
        if conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            seed_projects(conn, owner_id)
        if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            seed_tasks(conn, owner_id)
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


def seed_projects(conn: sqlite3.Connection, owner_id: int) -> None:
    """Insert the demo projects for one account."""
    conn.executemany(
        "INSERT INTO projects (title, description, owner_id) VALUES (?, ?, ?)",
        [(title, description, owner_id) for title, description in DEMO_PROJECTS],
    )


def seed_tasks(conn: sqlite3.Connection, owner_id: int) -> None:
    """Insert the demo tasks and attach them to the demo projects."""
    project_ids = [
        row["id"] for row in conn.execute("SELECT id FROM projects ORDER BY id")
    ]
    today = date.today()
    rows = []
    for title, description, status, priority, index, due_offset in DEMO_TASKS:
        project_id = None
        if index is not None and index < len(project_ids):
            project_id = project_ids[index]
        due_date = None
        if due_offset is not None:
            due_date = (today + timedelta(days=due_offset)).isoformat()
        rows.append(
            (title, description, status, priority, due_date, project_id, owner_id)
        )
    conn.executemany(
        "INSERT INTO tasks (title, description, status, priority, due_date,"
        " project_id, owner_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )


def _like_pattern(text: str) -> str:
    """Build a LIKE pattern in which %, _ and the backslash itself are literal.

    SQLite treats % and _ as wildcards inside LIKE, so they are escaped with a
    backslash first and the query uses ESCAPE '\\'.
    """
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_tasks(
    owner_id: int,
    status: str | None = None,
    project_id: int | None = None,
    query: str | None = None,
    sort: str = DEFAULT_SORT,
    overdue: bool | None = None,
) -> list[Task]:
    """The tasks of one owner, narrowed down by the filters and the search.

    ``query`` matches the title or the description. LIKE is case-insensitive
    for ASCII letters in SQLite, which is enough for the English demo data.
    ``sort`` is a key of SORT_ORDERS; an unknown key falls back to the default.
    ``overdue`` keeps only overdue tasks (True), only tasks that are not
    overdue (False), or nothing (None, the API default).
    """
    clauses = ["t.owner_id = ?"]
    params: list[object] = [owner_id]
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if project_id is not None:
        clauses.append("t.project_id = ?")
        params.append(project_id)
    if overdue is not None:
        today = date.today().isoformat()
        if overdue:
            clauses.append(
                "(t.due_date IS NOT NULL AND t.due_date < ? AND t.status != 'done')"
            )
        else:
            clauses.append(
                "(t.due_date IS NULL OR t.due_date >= ? OR t.status = 'done')"
            )
        params.append(today)
    if query:
        clauses.append(
            "(t.title LIKE ? ESCAPE '\\' OR t.description LIKE ? ESCAPE '\\')"
        )
        pattern = _like_pattern(query)
        params.extend([pattern, pattern])
    query_sql = TASK_SELECT + " WHERE " + " AND ".join(clauses)
    query_sql += " " + SORT_ORDERS.get(sort, SORT_ORDERS[DEFAULT_SORT])

    conn = get_connection()
    try:
        rows = conn.execute(query_sql, params).fetchall()
    finally:
        conn.close()
    return [Task.from_row(row) for row in rows]


def get_task(task_id: int, owner_id: int) -> Task | None:
    """One task of this owner, or None when there is no such row.

    Another user's task looks exactly like a task that does not exist, so the
    API and the pages answer 404 without revealing that it is there.
    """
    conn = get_connection()
    try:
        row = conn.execute(
            TASK_SELECT + " WHERE t.id = ? AND t.owner_id = ?", (task_id, owner_id)
        ).fetchone()
    finally:
        conn.close()
    return Task.from_row(row) if row is not None else None


def create_task(
    title: str,
    description: str,
    status: str,
    priority: str,
    project_id: int | None,
    owner_id: int,
    due_date: str | None = None,
) -> int:
    """Insert a task for this owner and return the id the database gave it."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO tasks (title, description, status, priority, due_date,"
            " project_id, owner_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (title, description, status, priority, due_date, project_id, owner_id),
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
    project_id: int | None,
    owner_id: int,
    due_date: str | None = None,
) -> None:
    """Overwrite the editable fields of one task of this owner."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE tasks SET title = ?, description = ?, status = ?, priority = ?,"
            " due_date = ?, project_id = ? WHERE id = ? AND owner_id = ?",
            (
                title,
                description,
                status,
                priority,
                due_date,
                project_id,
                task_id,
                owner_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def delete_task(task_id: int, owner_id: int) -> None:
    """Remove one task of this owner."""
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM tasks WHERE id = ? AND owner_id = ?", (task_id, owner_id)
        )
        conn.commit()
    finally:
        conn.close()


def list_projects(owner_id: int) -> list[Project]:
    """This owner's projects with the number of tasks inside each of them."""
    query = PROJECT_SELECT + " WHERE p.owner_id = ? GROUP BY p.id ORDER BY p.id"
    conn = get_connection()
    try:
        rows = conn.execute(query, (owner_id,)).fetchall()
    finally:
        conn.close()
    return [Project.from_row(row) for row in rows]


def get_project(project_id: int, owner_id: int) -> Project | None:
    """One project of this owner, or None when there is no such row."""
    query = """
    SELECT p.id, p.title, p.description, p.created_at, p.owner_id,
           (SELECT COUNT(*) FROM tasks AS t WHERE t.project_id = p.id) AS task_count
    FROM projects AS p
    WHERE p.id = ? AND p.owner_id = ?
    """
    conn = get_connection()
    try:
        row = conn.execute(query, (project_id, owner_id)).fetchone()
    finally:
        conn.close()
    return Project.from_row(row) if row is not None else None


def create_project(title: str, description: str, owner_id: int) -> int:
    """Insert a project for this owner and return the id the database gave it."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO projects (title, description, owner_id) VALUES (?, ?, ?)",
            (title, description, owner_id),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def update_project(
    project_id: int, title: str, description: str, owner_id: int
) -> None:
    """Overwrite the editable fields of one project of this owner."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE projects SET title = ?, description = ?"
            " WHERE id = ? AND owner_id = ?",
            (title, description, project_id, owner_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_project(project_id: int, owner_id: int) -> None:
    """Remove one project of this owner; its tasks go with it by cascade."""
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM projects WHERE id = ? AND owner_id = ?",
            (project_id, owner_id),
        )
        conn.commit()
    finally:
        conn.close()


def list_project_tasks(project_id: int, owner_id: int) -> list[Task]:
    """The tasks of one project of this owner, the newest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            TASK_SELECT
            + " WHERE t.project_id = ? AND t.owner_id = ?"
            " ORDER BY t.created_at DESC, t.id DESC",
            (project_id, owner_id),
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
