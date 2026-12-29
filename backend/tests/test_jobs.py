from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.core.models import Job
from app.modules.jobs import service, tasks
from tests.helpers import sign_in, upload_image


@pytest.fixture(autouse=True)
def queue(tmp_path, monkeypatch):
    """Không dùng Redis thật: ghi lại tin nhắn để test tự chạy worker."""
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    sent = []
    monkeypatch.setattr(service, "enqueue", lambda *args: sent.append(args))
    return sent


def create(client, headers, file_id, task="ocr"):
    return client.post("/jobs", json={"file_id": file_id, "type": task}, headers=headers)


def test_job_runs_to_done(auth_client, queue):
    headers = sign_in(auth_client)
    job = create(auth_client, headers, upload_image(auth_client, headers)).json()
    assert job["status"] == "pending"
    tasks.process(*queue[0], auth_client.make_session)
    done = auth_client.get(f"/jobs/{job['id']}", headers=headers).json()
    assert done["status"] == "done"
    assert done["results"][0]["model_version_id"]


def test_double_submit_returns_same_job(auth_client, queue):
    headers = sign_in(auth_client)
    file_id = upload_image(auth_client, headers)
    first = create(auth_client, headers, file_id)
    second = create(auth_client, headers, file_id)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["id"] == second.json()["id"]
    assert len(queue) == 1


def test_cancel_then_retry(auth_client, queue):
    headers = sign_in(auth_client)
    job_id = create(auth_client, headers, upload_image(auth_client, headers)).json()["id"]
    assert auth_client.post(f"/jobs/{job_id}/retry", headers=headers).status_code == 409
    assert auth_client.post(f"/jobs/{job_id}/cancel", headers=headers).status_code == 200
    assert auth_client.post(f"/jobs/{job_id}/cancel", headers=headers).status_code == 409
    tasks.process(*queue[0], auth_client.make_session)  # tin nhắn cũ không được chạy
    assert auth_client.get(f"/jobs/{job_id}", headers=headers).json()["status"] == "cancelled"
    assert auth_client.post(f"/jobs/{job_id}/retry", headers=headers).json()["status"] == "pending"
    tasks.process(*queue[1], auth_client.make_session)
    assert auth_client.get(f"/jobs/{job_id}", headers=headers).json()["status"] == "done"


def test_stuck_job_becomes_failed(auth_client):
    headers = sign_in(auth_client)
    job_id = create(auth_client, headers, upload_image(auth_client, headers)).json()["id"]
    with auth_client.make_session() as db:
        job = db.get(Job, job_id)
        job.status = "processing"
        job.updated_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()
    body = auth_client.get(f"/jobs/{job_id}", headers=headers).json()
    assert (body["status"], body["error_code"]) == ("failed", "TIMEOUT")


def test_queue_down(auth_client, monkeypatch):
    def broken(*args):
        raise ConnectionError

    monkeypatch.setattr(service, "enqueue", broken)
    headers = sign_in(auth_client)
    assert create(auth_client, headers, upload_image(auth_client, headers)).status_code == 503
    with auth_client.make_session() as db:
        assert db.query(Job).one().status == "failed"
