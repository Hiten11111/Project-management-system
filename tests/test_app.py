import os
import tempfile
import pytest

_fd, _test_db = tempfile.mkstemp(suffix=".db")
os.close(_fd)
os.environ["WORKSPACE_DB_PATH"] = _test_db

from app import app  # noqa: E402
from db import init_db  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    if os.path.exists(_test_db):
        os.remove(_test_db)
    init_db()
    yield
    if os.path.exists(_test_db):
        os.remove(_test_db)


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_pages_render(client):
    for route in ("/", "/overview", "/projects", "/workspace", "/supervisor"):
        resp = client.get(route, follow_redirects=True)
        assert resp.status_code == 200


def test_project_and_task_crud(client):
    proj_resp = client.post(
        "/api/projects",
        json={
            "name": "EcoTrack",
            "category": "Sustainability",
            "description": "Campus energy tracker",
            "status": "draft",
        },
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.get_json()["id"]

    patch_proj = client.patch(f"/api/projects/{project_id}", json={"status": "approved"})
    assert patch_proj.status_code == 200
    assert patch_proj.get_json()["status"] == "approved"

    task_resp = client.post(
        "/api/tasks",
        json={"project_id": project_id, "title": "Write tests", "priority": "high"},
    )
    assert task_resp.status_code == 201
    task_id = task_resp.get_json()["id"]

    patch_resp = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["status"] == "done"

    del_resp = client.delete(f"/api/tasks/{task_id}")
    assert del_resp.status_code == 200

    del_proj = client.delete(f"/api/projects/{project_id}")
    assert del_proj.status_code == 200


def test_milestone_toggle(client):
    projects = client.get("/api/projects").get_json()
    project_id = projects[0]["id"]

    ms_resp = client.post(
        "/api/milestones",
        json={"project_id": project_id, "title": "Final Demo", "target_date": "2026-12-20"},
    )
    assert ms_resp.status_code == 201
    ms_id = ms_resp.get_json()["id"]

    toggle_resp = client.patch(f"/api/milestones/{ms_id}", json={"completed": True})
    assert toggle_resp.status_code == 200
    assert toggle_resp.get_json()["completed"] == 1


def test_supervisor_meetings_and_messages(client):
    sup_resp = client.patch("/api/supervisor", json={"status": "Away"})
    assert sup_resp.status_code == 200
    assert sup_resp.get_json()["status"] == "Away"

    meet_resp = client.post(
        "/api/meetings",
        json={"title": "Weekly Sync", "meeting_date": "2026-12-10", "meeting_time": "15:00"},
    )
    assert meet_resp.status_code == 201
    meet_id = meet_resp.get_json()["id"]

    done_resp = client.patch(f"/api/meetings/{meet_id}", json={"status": "completed"})
    assert done_resp.status_code == 200
    assert done_resp.get_json()["status"] == "completed"

    msg_resp = client.post(
        "/api/messages",
        json={"subject": "Status", "body": "All tests passing."},
    )
    assert msg_resp.status_code == 201
    assert msg_resp.get_json()["sender"] == "student"
