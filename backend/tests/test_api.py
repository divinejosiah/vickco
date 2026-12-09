import os
import uuid

os.environ.setdefault("DATABASE_URL", f"sqlite:///./test-{uuid.uuid4()}.db")
os.environ["CHURCH_CAMERA_PERMISSION_GRANTED"] = "false"

from fastapi.testclient import TestClient

from app.detection import AnonymousTracker
from app.main import app


def test_health_and_status_are_available_without_camera_or_model():
    with TestClient(app) as client:
        assert client.get("/api/health").json()["ok"] is True
        status = client.get("/api/detection/status")
        assert status.status_code == 200
        assert status.json()["running"] is False


def test_live_camera_requires_explicit_permission():
    with TestClient(app) as client:
        response = client.post(
            "/api/detection/start",
            json={"source": "live", "permission_confirmed": False},
        )
        assert response.status_code == 403


def test_live_camera_also_requires_server_side_permission(monkeypatch):
    monkeypatch.setenv("CHURCH_CAMERA_PERMISSION_GRANTED", "false")
    with TestClient(app) as client:
        response = client.post(
            "/api/detection/start",
            json={"source": "live", "permission_confirmed": True},
        )
        assert response.status_code == 403


def test_tracker_reuses_recent_centroid_without_double_counting():
    tracker = AnonymousTracker(max_distance=50)
    tracker.update([(0, 0, 20, 20)])
    tracker.update([])
    tracker.update([(10, 0, 30, 20)])
    assert tracker.unique_estimate == 1
