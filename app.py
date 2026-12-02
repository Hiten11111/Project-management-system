import os
from datetime import datetime
from flask import Flask, jsonify, redirect, render_template, request, url_for
from db import get_db, init_db

app = Flask(__name__)

VALID_TASK_STATUSES = {"todo", "in_progress", "review", "done"}
VALID_PRIORITIES = {"low", "medium", "high"}
VALID_MEETING_STATUSES = {"scheduled", "completed", "cancelled"}
VALID_PROJECT_STATUSES = {"in_review", "approved", "draft", "revision"}


def _row_to_dict(row):
    return dict(row) if row is not None else None


def _get_shared_context(conn):
    """Return shared sidebar counts, supervisor initials, greeting, and date."""
    project_count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    unread_count = conn.execute(
        "SELECT COUNT(*) FROM messages WHERE sender = 'supervisor' AND is_read = 0"
    ).fetchone()[0]
    supervisor = _row_to_dict(conn.execute("SELECT * FROM supervisors ORDER BY id ASC LIMIT 1").fetchone())
    sup_initials = "RP"
    if supervisor and supervisor.get("name"):
        parts = [p for p in supervisor["name"].replace("Dr.", "").strip().split() if p]
        if len(parts) >= 2:
            sup_initials = (parts[0][0] + parts[-1][0]).upper()
        elif parts:
            sup_initials = parts[0][:2].upper()

    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    today_label = datetime.now().strftime("%a, %b %-d")
    return {
        "project_count": project_count,
        "unread_count": unread_count,
        "supervisor": supervisor,
        "sup_initials": sup_initials,
        "greeting": greeting,
        "today_label": today_label,
    }


@app.route("/")
def index():
    return redirect(url_for("overview"))


@app.route("/overview")
def overview():
    with get_db() as conn:
        ctx = _get_shared_context(conn)
        projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()]
        recent_messages = [
            dict(r)
            for r in conn.execute("SELECT * FROM messages WHERE sender = 'supervisor' ORDER BY id DESC LIMIT 4").fetchall()
        ]

    total_projects = len(projects)
    in_progress_count = sum(1 for p in projects if p["status"] == "in_review")
    approved_count = sum(1 for p in projects if p["status"] == "approved")
    attention_count = sum(1 for p in projects if p["status"] in ("draft", "revision"))

    return render_template(
        "overview.html",
        active_page="overview",
        breadcrumb="Overview",
        projects=projects,
        recent_messages=recent_messages,
        kpi={
            "total": f"{total_projects:02d}",
            "in_progress": f"{in_progress_count:02d}",
            "approved": f"{approved_count:02d}",
            "attention": f"{attention_count:02d}",
        },
        **ctx,
    )


@app.route("/projects")
@app.route("/workspace")
def workspace():
    project_id_param = request.args.get("project_id", type=int)
    with get_db() as conn:
        ctx = _get_shared_context(conn)
        projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()]
        active_project = None
        if projects:
            if project_id_param:
                active_project = next((p for p in projects if p["id"] == project_id_param), projects[0])
            else:
                active_project = projects[0]

        tasks = []
        milestones = []
        if active_project:
            tasks = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM tasks WHERE project_id = ? ORDER BY id DESC",
                    (active_project["id"],),
                ).fetchall()
            ]
            milestones = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM milestones WHERE project_id = ? ORDER BY target_date ASC",
                    (active_project["id"],),
                ).fetchall()
            ]

    return render_template(
        "workspace.html",
        active_page="projects",
        breadcrumb="My projects",
        projects=projects,
        active_project=active_project,
        tasks=tasks,
        milestones=milestones,
        **ctx,
    )


@app.route("/supervisor")
def supervisor_page():
    with get_db() as conn:
        ctx = _get_shared_context(conn)
        meetings = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM meetings ORDER BY meeting_date ASC, meeting_time ASC"
            ).fetchall()
        ]
        messages = [
            dict(r)
            for r in conn.execute("SELECT * FROM messages ORDER BY id DESC").fetchall()
        ]

    return render_template(
        "supervisor.html",
        active_page="supervisor",
        breadcrumb="My supervisor",
        meetings=meetings,
        messages=messages,
        **ctx,
    )


# --- REST API Endpoints ---


@app.route("/api/projects", methods=["GET", "POST"])
def api_projects():
    if request.method == "GET":
        with get_db() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()]
        return jsonify(rows)

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Project title is required."}), 400

    category = (data.get("category") or "Web application").strip()
    description = (data.get("description") or "").strip()
    synopsis = (data.get("synopsis") or description).strip()
    department = (data.get("department") or "Computer Science").strip()
    status = data.get("status", "in_review")
    if status not in VALID_PROJECT_STATUSES:
        status = "in_review"
    due_date = (data.get("due_date") or "").strip()
    submitted_label = datetime.now().strftime("%b %-d")
    feedback_note = (data.get("feedback_note") or "").strip()

    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO projects (name, category, description, synopsis, department, feedback_note, status, due_date, submitted_label)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, category, description, synopsis, department, feedback_note, status, due_date, submitted_label),
        )
        project = _row_to_dict(
            conn.execute("SELECT * FROM projects WHERE id = ?", (cur.lastrowid,)).fetchone()
        )
    return jsonify(project), 201


@app.route("/api/projects/<int:project_id>", methods=["GET", "PATCH", "DELETE"])
def api_project_detail(project_id: int):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Project not found."}), 404

        if request.method == "GET":
            return jsonify(dict(existing))

        if request.method == "DELETE":
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            return jsonify({"deleted": True, "id": project_id})

        data = request.get_json(silent=True) or {}
        name = (data.get("name") if "name" in data else existing["name"]).strip()
        if not name:
            return jsonify({"error": "Project title cannot be empty."}), 400
        category = (data.get("category") if "category" in data else existing["category"]).strip()
        description = (data.get("description") if "description" in data else existing["description"]).strip()
        synopsis = (data.get("synopsis") if "synopsis" in data else existing["synopsis"]).strip()
        department = (data.get("department") if "department" in data else existing["department"]).strip()
        status = data.get("status", existing["status"])
        if status not in VALID_PROJECT_STATUSES:
            return jsonify({"error": "Invalid project status."}), 400

        conn.execute(
            """
            UPDATE projects
            SET name = ?, category = ?, description = ?, synopsis = ?, department = ?, status = ?
            WHERE id = ?
            """,
            (name, category, description, synopsis, department, status, project_id),
        )
        updated = _row_to_dict(conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone())
    return jsonify(updated)


@app.route("/api/tasks", methods=["GET", "POST"])
def api_tasks():
    if request.method == "GET":
        project_id = request.args.get("project_id", type=int)
        with get_db() as conn:
            if project_id:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM tasks WHERE project_id = ? ORDER BY id DESC", (project_id,)
                    ).fetchall()
                ]
            else:
                rows = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()]
        return jsonify(rows)

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    project_id = data.get("project_id")
    if not title or not project_id:
        return jsonify({"error": "Task title and project_id are required."}), 400

    status = data.get("status", "todo")
    if status not in VALID_TASK_STATUSES:
        status = "todo"
    priority = data.get("priority", "medium")
    if priority not in VALID_PRIORITIES:
        priority = "medium"

    description = (data.get("description") or "").strip()
    due_date = (data.get("due_date") or "").strip()

    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO tasks (project_id, title, description, status, priority, due_date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (int(project_id), title, description, status, priority, due_date),
        )
        task = _row_to_dict(
            conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
        )
    return jsonify(task), 201


@app.route("/api/tasks/<int:task_id>", methods=["PATCH", "DELETE"])
def api_task_detail(task_id: int):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Task not found."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return jsonify({"deleted": True, "id": task_id})

        data = request.get_json(silent=True) or {}
        title = (data.get("title") if "title" in data else existing["title"]).strip()
        if not title:
            return jsonify({"error": "Task title cannot be empty."}), 400

        description = (data.get("description") if "description" in data else existing["description"]).strip()
        status = data.get("status", existing["status"])
        if status not in VALID_TASK_STATUSES:
            return jsonify({"error": "Invalid task status."}), 400

        priority = data.get("priority", existing["priority"])
        if priority not in VALID_PRIORITIES:
            return jsonify({"error": "Invalid task priority."}), 400

        due_date = (data.get("due_date") if "due_date" in data else existing["due_date"]).strip()

        conn.execute(
            """
            UPDATE tasks
            SET title = ?, description = ?, status = ?, priority = ?, due_date = ?
            WHERE id = ?
            """,
            (title, description, status, priority, due_date, task_id),
        )
        updated = _row_to_dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())
    return jsonify(updated)


@app.route("/api/milestones", methods=["POST"])
def api_create_milestone():
    data = request.get_json(silent=True) or {}
    project_id = data.get("project_id")
    title = (data.get("title") or "").strip()
    if not project_id or not title:
        return jsonify({"error": "Milestone title and project_id are required."}), 400
    target_date = (data.get("target_date") or "").strip()

    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO milestones (project_id, title, target_date, completed) VALUES (?, ?, ?, 0)",
            (int(project_id), title, target_date),
        )
        milestone = _row_to_dict(
            conn.execute("SELECT * FROM milestones WHERE id = ?", (cur.lastrowid,)).fetchone()
        )
    return jsonify(milestone), 201


@app.route("/api/milestones/<int:milestone_id>", methods=["PATCH", "DELETE"])
def api_milestone_detail(milestone_id: int):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM milestones WHERE id = ?", (milestone_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Milestone not found."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM milestones WHERE id = ?", (milestone_id,))
            return jsonify({"deleted": True, "id": milestone_id})

        data = request.get_json(silent=True) or {}
        completed = int(bool(data.get("completed", not existing["completed"])))
        conn.execute("UPDATE milestones SET completed = ? WHERE id = ?", (completed, milestone_id))
        updated = _row_to_dict(
            conn.execute("SELECT * FROM milestones WHERE id = ?", (milestone_id,)).fetchone()
        )
    return jsonify(updated)


@app.route("/api/supervisor", methods=["GET", "PATCH"])
def api_supervisor():
    with get_db() as conn:
        supervisor = conn.execute("SELECT * FROM supervisors ORDER BY id ASC LIMIT 1").fetchone()
        if not supervisor:
            return jsonify({"error": "No supervisor configured."}), 404

        if request.method == "GET":
            return jsonify(dict(supervisor))

        data = request.get_json(silent=True) or {}
        fields = ["name", "title", "department", "email", "office", "office_hours", "status", "bio"]
        values = [
            (data.get(f) if f in data else supervisor[f]).strip()
            for f in fields
        ]
        if not values[0]:
            return jsonify({"error": "Supervisor name is required."}), 400

        conn.execute(
            """
            UPDATE supervisors
            SET name = ?, title = ?, department = ?, email = ?, office = ?, office_hours = ?, status = ?, bio = ?
            WHERE id = ?
            """,
            (*values, supervisor["id"]),
        )
        updated = _row_to_dict(
            conn.execute("SELECT * FROM supervisors WHERE id = ?", (supervisor["id"],)).fetchone()
        )
    return jsonify(updated)


@app.route("/api/meetings", methods=["GET", "POST"])
def api_meetings():
    if request.method == "GET":
        with get_db() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM meetings ORDER BY meeting_date ASC, meeting_time ASC"
                ).fetchall()
            ]
        return jsonify(rows)

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    meeting_date = (data.get("meeting_date") or "").strip()
    meeting_time = (data.get("meeting_time") or "").strip()
    if not title or not meeting_date or not meeting_time:
        return jsonify({"error": "Title, date, and time are required."}), 400

    location = (data.get("location") or "Online / Zoom").strip()
    notes = (data.get("notes") or "").strip()

    with get_db() as conn:
        sup = conn.execute("SELECT id FROM supervisors ORDER BY id ASC LIMIT 1").fetchone()
        if not sup:
            return jsonify({"error": "No supervisor found."}), 404
        cur = conn.execute(
            """
            INSERT INTO meetings (supervisor_id, title, meeting_date, meeting_time, location, notes, status)
            VALUES (?, ?, ?, ?, ?, ?, 'scheduled')
            """,
            (sup["id"], title, meeting_date, meeting_time, location, notes),
        )
        meeting = _row_to_dict(
            conn.execute("SELECT * FROM meetings WHERE id = ?", (cur.lastrowid,)).fetchone()
        )
    return jsonify(meeting), 201


@app.route("/api/meetings/<int:meeting_id>", methods=["PATCH", "DELETE"])
def api_meeting_detail(meeting_id: int):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Meeting not found."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
            return jsonify({"deleted": True, "id": meeting_id})

        data = request.get_json(silent=True) or {}
        status = data.get("status", existing["status"])
        if status not in VALID_MEETING_STATUSES:
            return jsonify({"error": "Invalid meeting status."}), 400
        notes = (data.get("notes") if "notes" in data else existing["notes"]).strip()

        conn.execute(
            "UPDATE meetings SET status = ?, notes = ? WHERE id = ?",
            (status, notes, meeting_id),
        )
        updated = _row_to_dict(conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone())
    return jsonify(updated)


@app.route("/api/messages", methods=["GET", "POST"])
def api_messages():
    if request.method == "GET":
        with get_db() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM messages ORDER BY id DESC").fetchall()]
        return jsonify(rows)

    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "").strip()
    body = (data.get("body") or "").strip()
    sender = data.get("sender", "student")
    if sender not in {"student", "supervisor"}:
        sender = "student"

    if not subject or not body:
        return jsonify({"error": "Subject and message body are required."}), 400

    with get_db() as conn:
        sup = conn.execute("SELECT id FROM supervisors ORDER BY id ASC LIMIT 1").fetchone()
        if not sup:
            return jsonify({"error": "No supervisor found."}), 404
        is_read = 1 if sender == "student" else 0
        cur = conn.execute(
            """
            INSERT INTO messages (supervisor_id, sender, subject, body, is_read)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sup["id"], sender, subject, body, is_read),
        )
        msg = _row_to_dict(
            conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
        )
    return jsonify(msg), 201


@app.route("/api/messages/<int:message_id>/read", methods=["PATCH"])
def api_message_read(message_id: int):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Message not found."}), 404
        conn.execute("UPDATE messages SET is_read = 1 WHERE id = ?", (message_id,))
        updated = _row_to_dict(conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone())
    return jsonify(updated)


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="127.0.0.1", port=port)
