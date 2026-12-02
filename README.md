# Project Management System

A full-stack **Python (Flask) + SQLite** web application for students and researchers to manage project synopses, track tasks and milestones, and collaborate with their academic supervisor.

## Features

- **Overview (`/overview`)**
  - Live KPI cards (*All Time*, *In the Pipeline*, *Milestone Reached*, *Need Your Attention*).
  - Searchable & filterable project cards with status badges (*In review*, *Approved*, *Draft*, *Needs revision*), supervisor feedback callouts, and an interactive **View synopsis** modal.
- **My Projects (`/projects` & `/workspace`)**
  - Project switcher, **Kanban Board** & **List** views, task search & priority filtering, task CRUD (`/api/tasks`), and interactive milestone checklists (`/api/milestones`).
- **My Supervisor (`/supervisor`)**
  - Editable supervisor profile & office hours (`/api/supervisor`), meeting scheduler (`/api/meetings`), and student–supervisor feedback thread with unread indicators (`/api/messages`).
- **SQLite Persistence**
  - Automatically initializes and seeds `workspace.db` on first run (uses `/tmp/workspace.db` when deployed on Vercel).

## Tech Stack

- **Backend:** Python 3, Flask, Gunicorn
- **Database:** SQLite3
- **Frontend:** Jinja2 templates, modern CSS Grid/Flexbox, native `<dialog>` modals, vanilla JavaScript
- **Testing:** `pytest`

## Quick Start (Local)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Running Tests

```bash
python -m pytest -v
```

## Deployment

- **Render:** Connect the repository as a **Blueprint** — `render.yaml` configures `pip install -r requirements.txt` and `gunicorn app:app`.
- **Vercel:** Configured via `vercel.json` (`@vercel/python` routing to `app.py`).
