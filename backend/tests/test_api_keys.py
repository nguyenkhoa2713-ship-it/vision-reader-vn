import pytest

from app.core.config import settings
from app.core.models import User
from app.modules.jobs import service
from tests.helpers import sign_in, upload_image


@pytest.fixture(autouse=True)
def no_queue(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(service, "enqueue", lambda *args: None)


def test_key_can_send_file_and_read_result_only(auth_client):
    owner = sign_in(auth_client)
    made = auth_client.post("/api-keys", json={"name": "web kho"}, headers=owner).json()
    key = {"X-API-Key": made["key"]}
    file_id = upload_image(auth_client, key)
    job = auth_client.post("/jobs", json={"file_id": file_id, "type": "ocr"}, headers=key)
    assert job.status_code == 201
    assert auth_client.get(f"/jobs/{job.json()['id']}", headers=key).status_code == 200
    for url in ("/results", "/api-keys", "/auth/me"):
        assert auth_client.get(url, headers=key).status_code == 401, url
    assert "key" not in auth_client.get("/api-keys", headers=owner).json()[0]
    assert auth_client.delete(f"/api-keys/{made['id']}", headers=owner).status_code == 204
    assert auth_client.get(f"/jobs/{job.json()['id']}", headers=key).json()["code"] == "INVALID_API_KEY"


def test_admin_key_has_no_admin_rights_and_password_change_revokes(auth_client):
    owner = sign_in(auth_client)
    file_id = upload_image(auth_client, owner)
    job_id = auth_client.post("/jobs", json={"file_id": file_id, "type": "ocr"}, headers=owner).json()["id"]
    admin = sign_in(auth_client, "admin@example.com")
    with auth_client.make_session() as db:
        db.query(User).filter(User.email == "admin@example.com").update({"role": "admin"})
        db.commit()
    key = {"X-API-Key": auth_client.post("/api-keys", json={"name": "a"}, headers=admin).json()["key"]}
    assert auth_client.get(f"/jobs/{job_id}", headers=key).status_code == 404
    auth_client.post("/auth/change-password", headers=admin,
                     json={"old_password": "matkhau123", "new_password": "matkhau456"})
    assert auth_client.get(f"/jobs/{job_id}", headers=key).status_code == 401
