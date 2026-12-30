from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from docx import Document

from app.core.config import settings
from app.core.models import User
from app.core.redis import get_redis
from app.main import app
from app.modules.jobs import service, tasks
from tests.conftest import POSTGRES_URL
from tests.helpers import sign_in, upload_image

USER = {"email": "a@example.com", "password": "matkhau123"}


@pytest.fixture(autouse=True)
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    sent = []
    monkeypatch.setattr(service, "enqueue", lambda *args: sent.append(args))
    return sent


def login(client):
    client.post("/auth/register", json=USER)
    return client.post("/auth/login", json=USER).json()


def refresh(client, token):
    return client.post("/auth/refresh", json={"refresh_token": token})


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def done_job(client, queue, headers):
    body = {"file_id": upload_image(client, headers), "type": "ocr"}
    job_id = client.post("/jobs", json=body, headers=headers).json()["id"]
    tasks.process(*queue[-1], client.make_session)
    return client.get(f"/jobs/{job_id}", headers=headers).json()


def end_grace():
    redis = app.dependency_overrides[get_redis]()
    for key in redis.keys("refresh_grace:*"):
        redis.delete(key)


def test_refresh_token_is_used_once(auth_client):
    first = login(auth_client)
    second = refresh(auth_client, first["refresh_token"]).json()
    assert auth_client.get("/auth/me", headers=bearer(second)).status_code == 200
    end_grace()
    assert refresh(auth_client, first["refresh_token"]).status_code == 401


def test_old_refresh_token_works_during_grace(auth_client):
    first = login(auth_client)
    refresh(auth_client, first["refresh_token"])  # trình duyệt không kịp lưu token mới
    again = refresh(auth_client, first["refresh_token"])
    assert again.status_code == 200
    assert refresh(auth_client, again.json()["refresh_token"]).status_code == 200


def test_logout_ends_grace(auth_client):
    first = login(auth_client)
    second = refresh(auth_client, first["refresh_token"]).json()
    auth_client.post("/auth/logout", headers=bearer(second))
    assert refresh(auth_client, first["refresh_token"]).status_code == 401


def test_logout_ends_session(auth_client):
    tokens = login(auth_client)
    auth_client.post("/auth/logout", headers=bearer(tokens))
    assert refresh(auth_client, tokens["refresh_token"]).status_code == 401


def test_change_password_ends_all_sessions(auth_client):
    one, two = login(auth_client), login(auth_client)
    body = {"old_password": USER["password"], "new_password": "matkhaumoi123"}
    auth_client.post("/auth/change-password", json=body, headers=bearer(one))
    assert refresh(auth_client, two["refresh_token"]).status_code == 401


def test_locked_user_cannot_refresh(auth_client):
    tokens = login(auth_client)
    with auth_client.make_session() as db:
        db.query(User).update({"status": "locked"})
        db.commit()
    assert refresh(auth_client, tokens["refresh_token"]).status_code == 403


def test_correct_search_export_delete(auth_client, queue):
    headers = sign_in(auth_client)
    job = done_job(auth_client, queue, headers)
    result = job["results"][0]
    url = f"/results/{result['id']}/corrections"

    other = sign_in(auth_client, "b@example.com")
    assert auth_client.post(url, json={"content": "x"}, headers=other).status_code == 404

    text = "Tiếng Việt đã sửa\x0c\nDòng hai"
    assert auth_client.post(url, json={"content": text}, headers=headers).status_code == 201
    saved = auth_client.get(f"/jobs/{job['id']}", headers=headers).json()["results"][0]
    assert (saved["content"], saved["corrected_content"]) == (result["content"], text)
    assert auth_client.get("/results?q=đã sửa", headers=headers).json()["total"] == 1

    txt = auth_client.get(f"/jobs/{job['id']}/export", headers=headers)
    assert txt.content.decode("utf-8-sig") == text
    docx = auth_client.get(f"/jobs/{job['id']}/export?format=docx", headers=headers)
    lines = [p.text for p in Document(BytesIO(docx.content)).paragraphs]
    assert lines == ["Tiếng Việt đã sửa", "Dòng hai"]

    assert auth_client.delete(f"/results/{job['id']}", headers=headers).status_code == 204


def test_cors(auth_client):
    preflight = {"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"}
    response = auth_client.options("/auth/login", headers=preflight)
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    response = auth_client.get("/auth/me", headers={"Origin": "http://la.example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_request_is_logged(auth_client, caplog):
    response = auth_client.get("/results?q=bi-mat")
    assert response.headers["x-request-id"] in caplog.text
    assert "GET /results -> 401" in caplog.text
    assert "bi-mat" not in "".join(r.getMessage() for r in caplog.records if r.name == "app")


@pytest.mark.skipif(not POSTGRES_URL, reason="khóa dòng chỉ có trên PostgreSQL")
def test_concurrent_submit_creates_one_job(auth_client):
    headers = sign_in(auth_client)
    body = {"file_id": upload_image(auth_client, headers), "type": "ocr"}
    with ThreadPoolExecutor(8) as pool:
        responses = list(pool.map(lambda _: auth_client.post("/jobs", json=body, headers=headers), range(8)))
    assert len({r.json()["id"] for r in responses}) == 1
