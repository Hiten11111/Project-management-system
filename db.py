import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workspace.db")


def get_db_path() -> str:
    """Return the configured SQLite database path."""
    if os.environ.get("WORKSPACE_DB_PATH"):
        return os.environ["WORKSPACE_DB_PATH"]
    if os.environ.get("VERCEL"):
        return "/tmp/workspace.db"
    return DEFAULT_DB_PATH


@contextmanager
def get_db():
    """Yield a SQLite connection with row_factory and foreign keys enabled."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create database tables if they do not exist and seed initial data if empty."""
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS supervisors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                title TEXT NOT NULL,
                department TEXT NOT NULL,
                email TEXT NOT NULL,
                office TEXT NOT NULL,
                office_hours TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Available',
                bio TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Web application',
                description TEXT NOT NULL DEFAULT '',
                synopsis TEXT NOT NULL DEFAULT '',
                department TEXT NOT NULL DEFAULT 'Computer Science',
                feedback_note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'in_review',
                due_date TEXT NOT NULL DEFAULT '',
                submitted_label TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'todo',
                priority TEXT NOT NULL DEFAULT 'medium',
                due_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS milestones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                target_date TEXT NOT NULL DEFAULT '',
                completed INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supervisor_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                meeting_date TEXT NOT NULL,
                meeting_time TEXT NOT NULL,
                location TEXT NOT NULL DEFAULT 'Online / Zoom',
                notes TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'scheduled',
                FOREIGN KEY (supervisor_id) REFERENCES supervisors(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supervisor_id INTEGER NOT NULL,
                sender TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (supervisor_id) REFERENCES supervisors(id) ON DELETE CASCADE
            );
            """
        )

        # Ensure new columns exist if upgrading an older DB
        cols = {r[1] for r in conn.execute("PRAGMA table_info(projects)").fetchall()}
        migrations = {
            "category": "ALTER TABLE projects ADD COLUMN category TEXT NOT NULL DEFAULT 'Web application'",
            "synopsis": "ALTER TABLE projects ADD COLUMN synopsis TEXT NOT NULL DEFAULT ''",
            "department": "ALTER TABLE projects ADD COLUMN department TEXT NOT NULL DEFAULT 'Computer Science'",
            "feedback_note": "ALTER TABLE projects ADD COLUMN feedback_note TEXT NOT NULL DEFAULT ''",
            "submitted_label": "ALTER TABLE projects ADD COLUMN submitted_label TEXT NOT NULL DEFAULT ''",
        }
        for col_name, stmt in migrations.items():
            if col_name not in cols:
                conn.execute(stmt)

        count = conn.execute("SELECT COUNT(*) FROM supervisors").fetchone()[0]
        if count == 0:
            _seed_data(conn)


def _seed_data(conn: sqlite3.Connection) -> None:
    """Populate realistic initial records matching the Project Management System workspace."""
    today = date.today()

    cur = conn.execute(
        """
        INSERT INTO supervisors (name, title, department, email, office, office_hours, status, bio)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Dr. Rohan Patel",
            "Associate Professor & Project Supervisor",
            "Computer Science",
            "rohan.patel@university.edu",
            "Block B, Room 314",
            "Tue & Thu, 2:00 PM – 4:30 PM",
            "Available",
            "Advising undergraduate and capstone software engineering projects in web platforms, accessibility, and collaborative learning tools.",
        ),
    )
    supervisor_id = cur.lastrowid

    p1 = conn.execute(
        """
        INSERT INTO projects (name, category, description, synopsis, department, feedback_note, status, due_date, submitted_label)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "CampusConnect — A smarter campus, together",
            "Web application",
            "A centralized campus community platform that brings announcements, student groups, events and essential campus services together in one easy-to-use space.",
            "CampusConnect unifies fragmented university portals into a single accessible hub. Core modules include verified student club directories, RSVP-enabled event calendars, department notices, and an interactive campus services directory.",
            "Computer Science",
            "Promising direction. Please include a short accessibility plan in your next iteration.",
            "in_review",
            (today + timedelta(days=30)).isoformat(),
            "Oct 11",
        ),
    ).lastrowid

    p2 = conn.execute(
        """
        INSERT INTO projects (name, category, description, synopsis, department, feedback_note, status, due_date, submitted_label)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "StudyCircle — Peer learning, made simple",
            "Education",
            "A peer-learning platform that matches students into focused study circles based on courses, goals and availability.",
            "StudyCircle pairs students enrolled in overlapping courses into small, goal-oriented study groups. Includes shared session agendas, resource links, and lightweight progress check-ins.",
            "Computer Science",
            "Approved. Well-scoped, clearly presented objectives.",
            "approved",
            (today + timedelta(days=45)).isoformat(),
            "Oct 11",
        ),
    ).lastrowid

    tasks = [
        (p1, "Draft accessibility & WCAG checklist", "Document keyboard navigation and contrast targets.", "in_progress", "high", (today + timedelta(days=3)).isoformat()),
        (p1, "Build student groups directory API", "CRUD endpoints and search filters for campus clubs.", "done", "medium", (today - timedelta(days=1)).isoformat()),
        (p1, "Design event RSVP card layout", "Responsive card grid for upcoming campus events.", "todo", "medium", (today + timedelta(days=6)).isoformat()),
        (p2, "Implement course matching algorithm", "Match students by course code and time availability.", "done", "high", (today - timedelta(days=2)).isoformat()),
        (p2, "Prepare final supervisor demo", "Walk through live study group creation and session notes.", "review", "medium", (today + timedelta(days=5)).isoformat()),
    ]
    conn.executemany(
        "INSERT INTO tasks (project_id, title, description, status, priority, due_date) VALUES (?, ?, ?, ?, ?, ?)",
        tasks,
    )

    milestones = [
        (p1, "Synopsis Submitted", "Oct 11", 1),
        (p1, "Accessibility Plan Review", (today + timedelta(days=5)).isoformat(), 0),
        (p2, "Synopsis Approved", "Oct 11", 1),
        (p2, "Beta Pilot Launch", (today + timedelta(days=14)).isoformat(), 0),
    ]
    conn.executemany(
        "INSERT INTO milestones (project_id, title, target_date, completed) VALUES (?, ?, ?, ?)",
        milestones,
    )

    meetings = [
        (
            supervisor_id,
            "CampusConnect Accessibility Plan Review",
            (today + timedelta(days=2)).isoformat(),
            "14:30",
            "Block B, Room 314",
            "Discuss keyboard navigation and screen-reader support for the events feed.",
            "scheduled",
        ),
        (
            supervisor_id,
            "StudyCircle Milestone Check-in",
            (today + timedelta(days=7)).isoformat(),
            "15:00",
            "Online / Zoom",
            "Review peer matching pilot results.",
            "scheduled",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO meetings (supervisor_id, title, meeting_date, meeting_time, location, notes, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        meetings,
    )

    messages = [
        (
            supervisor_id,
            "supervisor",
            "CampusConnect synopsis feedback",
            "Promising direction. Please include a short accessibility plan in your next iteration.",
            0,
        ),
        (
            supervisor_id,
            "supervisor",
            "StudyCircle synopsis approved",
            "Approved. Well-scoped, clearly presented objectives.",
            1,
        ),
        (
            supervisor_id,
            "student",
            "Re: CampusConnect accessibility plan",
            "Thank you Dr. Patel! I am drafting the WCAG checklist and will share the updated synopsis before Thursday.",
            1,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO messages (supervisor_id, sender, subject, body, is_read)
        VALUES (?, ?, ?, ?, ?)
        """,
        messages,
    )
