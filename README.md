# Course "Python in Industrial Environment"

## Lab #4

**Author:** Wu Yong  
**Group:** MiKN  
**Instructor:** Kiryl Atrokhau  
**Topic:** Task tracker  
**Level:** satisfactory  
**Application:** not deployed yet  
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
  pages to list, view and delete projects (`/projects`)
- Pages to create, view, edit and delete a task
- Validation: the title is required; an unknown `status` or `priority` falls
  back to a default instead of breaking the page
- A friendly 404 page instead of the default JSON error body
- A JSON API under `/api` with `GET`, `POST`, `PUT`, `PATCH` and `DELETE`, a
  `201` with a `Location` header, `204` for deletes, and `404` / `422` errors
  returned as JSON

## JSON API

The same data is available under `/api`. The interactive documentation opens at
`/docs`, and every request can be executed from that page.

| Method | Address | What it does |
| --- | --- | --- |
| GET | `/api/tasks` | all tasks; `?status=todo` and `?project_id=1` narrow the list |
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

`pip install -r requirements.txt` installs:

| Package | Version |
| --- | --- |
| fastapi | 0.165.2 |
| uvicorn[standard] | 0.56.0 |
| jinja2 | 3.1.6 |
| python-multipart | 0.0.34 |

## Deployment

Not deployed yet. The service will be published on a free hosting plan at the
"good" level, and this section will then list the address, the hosting, the
build and start commands and the known limitations.
