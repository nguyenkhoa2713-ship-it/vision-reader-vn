"""Mỗi API phải từ chối người chưa đăng nhập và người không phải chủ."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.models import User
from app.main import app
from app.modules.jobs import service
from tests.helpers import sign_in, upload_image


@pytest.fixture(autouse=True)
def no_queue(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(service, "enqueue", lambda *args: None)


@pytest.fixture
def owned(auth_client):
    headers = sign_in(auth_client)
    file_id = upload_image(auth_client, headers)
    job = auth_client.post("/jobs", json={"file_id": file_id, "type": "ocr"}, headers=headers).json()
    return {"headers": headers, "file_id": file_id, "job_id": job["id"]}


def calls(owned):
    job, file = owned["job_id"], owned["file_id"]
    return [
        ("GET", f"/files/{file}/content", None),
        ("POST", "/jobs", {"file_id": file, "type": "ocr"}),
        ("GET", f"/jobs/{job}", None),
        ("POST", f"/jobs/{job}/cancel", None),
        ("POST", f"/jobs/{job}/retry", None),
        ("DELETE", f"/results/{job}", None),
        ("GET", f"/jobs/{job}/export", None),
    ]


def test_anonymous_is_rejected(auth_client, owned):
    for method, url, body in calls(owned) + [("GET", "/results", None)]:
        assert auth_client.request(method, url, json=body).status_code == 401, (method, url)


def test_other_user_gets_404(auth_client, owned):
    other = sign_in(auth_client, "b@example.com")
    for method, url, body in calls(owned):
        response = auth_client.request(method, url, json=body, headers=other)
        assert response.status_code == 404, (method, url)
    assert auth_client.get("/results", headers=other).json()["total"] == 0
    # và dữ liệu của chủ không bị thay đổi
    mine = auth_client.get(f"/jobs/{owned['job_id']}", headers=owned["headers"]).json()
    assert mine["status"] == "pending"


def test_admin_can_view_but_not_delete(auth_client, owned):
    admin = sign_in(auth_client, "admin@example.com")
    with auth_client.make_session() as db:
        db.query(User).filter(User.email == "admin@example.com").update({"role": "admin"})
        db.commit()
    assert auth_client.get(f"/jobs/{owned['job_id']}", headers=admin).status_code == 200
    assert auth_client.delete(f"/results/{owned['job_id']}", headers=admin).status_code == 404


def test_locked_user_cannot_use_jobs(auth_client, owned):
    with auth_client.make_session() as db:
        db.query(User).update({"status": "locked"})
        db.commit()
    for method, url, body in calls(owned):
        response = auth_client.request(method, url, json=body, headers=owned["headers"])
        assert response.status_code == 403, (method, url)


def test_expired_token(auth_client):
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    token = jwt.encode({"sub": "1", "pv": "x", "jti": "x", "exp": past}, settings.jwt_secret, "HS256")
    response = auth_client.get("/results", headers={"Authorization": f"Bearer {token}"})
    assert response.json()["code"] == "INVALID_TOKEN"


def test_every_route_is_known():
    """Thêm API mới thì phải bổ sung kiểm tra quyền rồi mới sửa danh sách này."""
    paths = set(app.openapi()["paths"])
    assert paths == {
        "/health", "/ai/ask", "/webhook", "/api-keys", "/api-keys/{key_id}", "/ai/translate", "/ocr/table/{job_id}", "/ocr/seal/{job_id}", "/ocr/signature/{job_id}", "/auth/register", "/auth/login", "/auth/me", "/auth/change-password",
        "/auth/logout", "/auth/refresh", "/files", "/files/{file_id}/content", "/jobs", "/jobs/{job_id}",
        "/jobs/{job_id}/cancel", "/jobs/{job_id}/retry", "/results", "/results/{job_id}",
        "/ocr/digit", "/jobs/{job_id}/export", "/results/{result_id}/corrections",
        # kiểm tra quyền ở tests/test_p2.py
        "/files/video", "/admin/users", "/admin/users/{user_id}", "/admin/corrections",
        "/admin/corrections/{correction_id}/file", "/admin/corrections/{correction_id}/review",
        "/admin/stats", "/admin/errors",
        # bãi xe, kiểm tra quyền ở tests/test_parking.py
        "/parking/entry", "/parking/exit", "/parking/sessions", "/parking/sessions/{session_id}",
        "/parking/config", "/parking/dashboard",
        # kiểm tra quyền ở tests/test_parking_photos.py
        "/parking/sessions/{session_id}/photo/{side}",
        # kiểm tra quyền ở tests/test_parking_blocks.py
        "/parking/blocks", "/parking/blocks/{plate}",
        # kiểm tra quyền ở tests/test_parking_passes.py
        "/parking/passes", "/parking/passes/{plate}",
        # kiểm tra quyền ở tests/test_merged_features.py
        "/plate/validate", "/plate/recognize", "/ocr/extract",
    }
