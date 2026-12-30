import cv2
import numpy as np
import pytest

from app.core.config import settings
from app.core.models import User
from app.modules.jobs import service, tasks
from app.modules.jobs.types import Detection
from tests.helpers import sign_in


@pytest.fixture(autouse=True)
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "up"))
    sent = []
    monkeypatch.setattr(service, "enqueue", lambda *args: sent.append(args))
    return sent


def make_video(path, seconds):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 5, (64, 64))
    for _ in range(seconds * 5):
        writer.write(np.zeros((64, 64, 3), np.uint8))
    writer.release()
    return path


def upload(client, headers, path):
    return client.post("/files/video", files={"file": ("v.mp4", path.read_bytes())}, headers=headers)


def test_video_and_correction_review(auth_client, queue, tmp_path):
    user = sign_in(auth_client)
    other = sign_in(auth_client, "b@example.com")
    admin = sign_in(auth_client, "admin@example.com")
    with auth_client.make_session() as db:
        db.query(User).filter(User.email == "admin@example.com").update({"role": "admin"})
        db.commit()

    assert upload(auth_client, user, make_video(tmp_path / "long.mp4", 62)).json()["code"] == "VIDEO_TOO_LONG"
    file_id = upload(auth_client, user, make_video(tmp_path / "ok.mp4", 4)).json()["id"]
    body = {"file_id": file_id, "type": "ocr"}
    assert auth_client.post("/jobs", json=body, headers=user).status_code == 400
    job = auth_client.post("/jobs", json={**body, "type": "plate"}, headers=user).json()
    tasks.process(*queue[0], auth_client.make_session)
    result = auth_client.get(f"/jobs/{job['id']}", headers=user).json()["results"][0]

    url = f"/results/{result['id']}/corrections"
    assert auth_client.post(url, json={"content": "x"}, headers=other).status_code == 404
    auth_client.post(url, json={"content": "30A1"}, headers=user)
    fix = auth_client.post(url, json={"content": "30A99999"}, headers=user).json()
    assert auth_client.get("/admin/corrections", headers=user).status_code == 403
    assert auth_client.get("/admin/corrections", headers=admin).json()["total"] == 1
    assert auth_client.get(f"/admin/corrections/{fix['id']}/file", headers=admin).status_code == 200
    review = f"/admin/corrections/{fix['id']}/review"
    assert auth_client.post(review, json={"status": "approved"}, headers=admin).status_code == 200
    assert auth_client.post(review, json={"status": "rejected"}, headers=admin).status_code == 409
    seen = auth_client.get(f"/jobs/{job['id']}", headers=user).json()["results"][0]
    assert (seen["corrected_content"], seen["review_status"]) == ("30A99999", "approved")

    me = auth_client.get("/auth/me", headers=admin).json()["id"]
    lock = {"status": "locked"}
    assert auth_client.patch(f"/admin/users/{me}", json=lock, headers=admin).status_code == 400
    assert auth_client.patch("/admin/users/1", json=lock, headers=admin).status_code == 200
    assert auth_client.get("/auth/me", headers=user).status_code == 403
    assert auth_client.get("/admin/stats", headers=admin).json()["users"] == 3


def test_video_keeps_best_reading(tmp_path, monkeypatch):
    from app.modules.plate import engine

    scores = iter([0.4, 0.9])
    monkeypatch.setattr(engine, "read_plates", lambda gray, limit: [Detection("30A12345", next(scores))])
    _, found = engine.run_video(make_video(tmp_path / "v.mp4", 4))
    assert [(d.confidence, d.time_seconds) for d in found] == [(0.9, 2.0)]


@pytest.mark.parametrize("method,url,body", [
    ("GET", "/admin/users", None),
    ("PATCH", "/admin/users/1", {"role": "admin"}),
    ("GET", "/admin/corrections", None),
    ("GET", "/admin/corrections/1/file", None),
    ("POST", "/admin/corrections/1/review", {"status": "approved"}),
    ("GET", "/admin/stats", None),
    ("GET", "/admin/errors", None),
])
def test_admin_routes_are_protected(auth_client, method, url, body):
    assert auth_client.request(method, url, json=body).status_code == 401
    user = sign_in(auth_client)
    assert auth_client.request(method, url, json=body, headers=user).status_code == 403


def test_new_user_routes_need_login(auth_client):
    assert auth_client.post("/results/1/corrections", json={"content": "x"}).status_code == 401
    assert auth_client.post("/files/video", files={"file": ("v.mp4", b"x")}).status_code == 401
