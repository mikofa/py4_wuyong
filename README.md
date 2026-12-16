# Course "Python in Industrial Environment"

## Lab #4

**Author:** Wu Yong  
**Group:** MiKN  
**Instructor:** Kiryl Atrokhau  
**Topic:** Task tracker  
**Level:** excellent  
**Application:** https://py4-wuyong-1.onrender.com  
**Repository:** https://github.com/mikofa/py4_wuyong

## What is implemented

- FastAPI application split into modules: `app/main.py` (the routes),
  `app/db.py` (SQLite access), `app/models.py` (the `Task` structure)
- Jinja2 templates with a shared `app/templates/base.html` layout and one
  stylesheet in `app/static/`
- SQLite storage: the tables are created on startup, and demo records are added
  only when a table is empty, so the database always rebuilds itself
- Two related tables: `projects` and `tasks` with a one-to-many relation, so a
  task may belong to one project, and the project list counts the tasks of each
  project
- Deleting a project deletes its tasks with it: foreign keys are switched on for
  every connection (`PRAGMA foreign_keys = ON`) and the reference uses
  `ON DELETE CASCADE`, so no task is left pointing at a missing project
- Pages to list tasks with a status filter (`/`, `/?status=todo`, ...), and
  pages to list, view, edit and delete projects (`/projects`)
- Projects can be edited (title and description) from `/projects/{id}/edit`;
  the form keeps the values when the title is empty and answers `422`, and a
  project of another account answers `404`
- Search: the task list and `GET /api/tasks` accept `?q=`, which matches the
  title or the description case-insensitively, can be combined with the status
  and project filters, and treats `%` and `_` as plain characters
- Sorting: the task list and `GET /api/tasks` accept `?sort=`, with the values
  `newest` (default), `oldest` and `priority` (high, medium, low). Every value
  maps to a fixed ORDER BY through a whitelist in `app/db.py`; an unknown value
  falls back to `newest` on the page and answers `422` in the API
- Due dates: a task may carry an optional `due_date` written as `YYYY-MM-DD`.
  The date input on the task form and `POST` / `PUT` / `PATCH` on the API accept
  it; a malformed or impossible date is a `422`. An overdue task (due before
  today and not `done`) is marked "Overdue" on the task list, the project page
  and the task page. The `All` list leaves overdue tasks out and the **Overdue**
  tab lists them; the `To do`, `In progress` and `Done` tabs keep all tasks of
  their status, overdue or not
- Pages to create, view, edit and delete a task
- Validation: the title is required; an unknown `status` or `priority` falls
  back to a default instead of breaking the page
- A friendly 404 page instead of the default JSON error body
- A JSON API under `/api` with `GET`, `POST`, `PUT`, `PATCH` and `DELETE`, a
  `201` with a `Location` header, `204` for deletes, and `404` / `422` errors
  returned as JSON
- Accounts: registration, sign in and sign out. The password is stored only as
  a salted PBKDF2 hash (`app/auth.py`), never as it was typed
- Registration asks for the password twice and requires at least 8 characters;
  the sign-in form is unchanged and the demo account keeps working
- Every page needs a session; without one the login page opens instead
- Each account sees and changes only its own projects and tasks. Every query is
  filtered by the owner, and another user's record answers `404`, exactly like a
  record that does not exist, so an id cannot be probed for
- A pytest suite of 62 tests (`tests/`), run with `pytest` from the project root

## JSON API

The same data is available under `/api`. The interactive documentation opens at
`/docs`, and every request can be executed from that page.

| Method | Address | What it does |
| --- | --- | --- |
| GET | `/api/tasks` | all tasks; `?status=todo`, `?project_id=1`, `?q=readme` and `?sort=priority` narrow and order the list |
| POST | `/api/tasks` | create a task, answers `201` with a `Location` header |
| GET | `/api/tasks/{id}` | one task, `404` when the id is unknown |
| PUT | `/api/tasks/{id}` | replace the whole task |
| PATCH | `/api/tasks/{id}` | change only the fields that the request sends |
| DELETE | `/api/tasks/{id}` | answers `204`, `404` when the id is unknown |
| GET | `/api/projects` | all projects together with their task count |
| POST | `/api/projects` | create a project, answers `201` |
| GET | `/api/projects/{id}` | one project, `404` when the id is unknown |
| DELETE | `/api/projects/{id}` | answers `204`; the tasks inside are deleted too |

Status codes: `200` for a successful read or update, `201` for a created
record, `204` for a successful delete, `404` for an unknown id and `422` for a
body that does not pass validation. Errors are JSON: `{"detail": "..."}`.

A task body may include `due_date` (`"YYYY-MM-DD"` or `null`). `PATCH` keeps the
current date unless the field is sent, and an explicit `null` clears it; `PUT`
replaces the whole task, so a `PUT` without the field clears the date as well.
The seed demo tasks get their dates relative to the day the database is created,
so one of them is always late and shows the "Overdue" mark.

Authentication: the API shares the session cookie with the site, so there is
no second token to manage. Sign in at `/login` in the browser and then use
`/docs` or `/api/...` from the same browser; without a valid session every
`/api` address answers `401` with `{"detail": "Not authenticated"}`.

## Running on your computer

Python 3.12 on Windows. The commands below work in `cmd`; the PowerShell
variants are given after them.

```
git clone https://github.com/mikofa/py4_wuyong
cd py4_wuyong
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
uvicorn app.main:app --reload
```

In PowerShell the activation command is `.\venv\Scripts\Activate.ps1`. If
PowerShell refuses to run the script, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` once in that
window.

Open <http://127.0.0.1:8000>. The database file `tasks.db` is created on the
first start and five demo tasks are added; the file is listed in `.gitignore`
and is not part of the repository. To start from an empty database, stop the
server, delete `tasks.db` and start it again.

Sign in with the demo account **demo / demo123** (it holds demo data only), or
create your own account at `/register`.

The session cookie is signed with `SECRET_KEY`. When the variable is not set, a
random key is generated for the running process, so nothing secret is stored in
the repository; sessions then end when the process restarts. To keep sessions
across restarts, set the variable:

```powershell
$env:SECRET_KEY = "a long random string"
```

On the hosted service it is set in the Render dashboard (see Deployment).

`pip install -r requirements.txt` installs:

| Package | Version |
| --- | --- |
| fastapi | 0.165.2 |
| uvicorn[standard] | 0.56.0 |
| jinja2 | 3.1.6 |
| python-multipart | 0.0.34 |
| itsdangerous | 2.2.0 |
| pytest | 9.2.0 |
| httpx | 0.29.0 |

## Tests

Run the suite from the project root, inside the activated virtual environment:

```
pytest
```

62 tests, all passing. Every test gets its own empty database in a temporary
directory: `tests/conftest.py` points `DB_PATH` there, so `pytest` never opens
or changes the `tasks.db` of the project folder. The suite covers the four CRUD
operations, the `404` and `422` answers, access without a session, another
user's record, registration with a name that is taken, the search and sorting
on the page and in the API, and editing a project.

## Deployment

- Hosting: [Render](https://render.com), **Free** instance, no card required
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Python version: `3.12`, pinned in `.python-version`. Render's own default is
  newer, and the pinned dependencies may not have wheels for it yet.
- Environment variables: `SECRET_KEY` — a long random string, set in the
  dashboard. Without it a random key is generated at startup and every restart
  signs everyone out.
- Application address: https://py4-wuyong-1.onrender.com

Known limitations of the free instance:

- The service sleeps after 15 minutes without requests. The first request
  afterwards takes about a minute while it starts again.
- The filesystem is ephemeral. The SQLite file is lost on every restart, spin
  down and deploy. The application creates the tables and the five demo tasks
  on startup, so the service always comes back with the demo data, but records
  added through the site do not survive a restart.
- Render may restart a free service at any time. Free instances are not meant
  for production use.
