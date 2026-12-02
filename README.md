# ScholarSpace — Workspace, Overview & My Supervisor

A full-stack **Python (Flask) + SQLite** web application for managing academic or capstone projects, tracking tasks and milestones in a Workspace, viewing live progress in Overview, and collaborating with your Supervisor.

## Features
- **Overview (`/overview`)**: Live KPI metrics (task completion %, active tasks, milestones, scheduled check-ins), active workspaces, supervisor snapshot, milestone timeline, and recent feedback.
- **Workspace (`/workspace`)**: Multi-project switcher, Kanban Board & List views, search & priority filtering, task creation/status updates/deletion, and interactive milestone tracking.
- **My Supervisor (`/supervisor`)**: Editable advisor profile & office hours, meeting scheduler (mark completed/cancelled/remove), and feedback/message thread with unread indicators.
- **SQLite Persistence**: Automatically initializes `workspace.db` with realistic seed data on first run.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000` in your browser.

## Running Tests

```bash
pytest -v
```
