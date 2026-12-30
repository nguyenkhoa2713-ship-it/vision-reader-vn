import pytest

from app.core.config import settings
from app.modules.jobs import service, tasks
from tests.helpers import sign_in, upload_image


@pytest.fixture(autouse=True)
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    sent = []
    monkeypatch.setattr(service, "enqueue", lambda *args: sent.append(args))
    return sent


def make_job(client, headers, task="ocr", file_id=None):
    file_id = file_id or upload_image(client, headers)
    return client.post("/jobs", json={"file_id": file_id, "type": task}, headers=headers).json()


def test_filter_and_paging(auth_client, queue):
    headers = sign_in(auth_client)
    make_job(auth_client, headers, "ocr")
    make_job(auth_client, headers, "plate")
    tasks.process(*queue[1], auth_client.make_session)

    def get(query=""):
        return auth_client.get(f"/results{query}", headers=headers).json()

    assert get()["total"] == 2
    assert get("?type=plate")["items"][0]["preview"] == "30A12345"
    assert get("?status=pending")["total"] == 1
    assert get("?q=30a123")["total"] == 1
    assert get("?q=%25")["total"] == 0  # % được hiểu là ký tự thường
    second = get("?page=2&page_size=1")
    assert (second["total"], len(second["items"])) == (2, 1)


def test_delete_keeps_shared_file_until_last_job(auth_client, tmp_path):
    headers = sign_in(auth_client)
    first = make_job(auth_client, headers, "ocr")
    second = make_job(auth_client, headers, "plate", first["file_id"])
    assert auth_client.delete(f"/results/{first['id']}", headers=headers).status_code == 204
    assert len(list(tmp_path.iterdir())) == 1
    assert auth_client.delete(f"/results/{second['id']}", headers=headers).status_code == 204
    assert list(tmp_path.iterdir()) == []
    assert auth_client.get("/results", headers=headers).json()["total"] == 0


def test_delete_running_job_discards_result(auth_client, queue):
    headers = sign_in(auth_client)
    job = make_job(auth_client, headers)
    auth_client.delete(f"/results/{job['id']}", headers=headers)
    tasks.process(*queue[0], auth_client.make_session)
    assert auth_client.get(f"/jobs/{job['id']}", headers=headers).status_code == 404


def test_preview_uses_latest_correction(auth_client, queue):
    headers = sign_in(auth_client)
    job = make_job(auth_client, headers)
    tasks.process(*queue[0], auth_client.make_session)
    result_id = auth_client.get(f"/jobs/{job['id']}", headers=headers).json()["results"][0]["id"]
    for content in ("sua lan 1", "sua lan 2 " + "x" * 200):
        auth_client.post(f"/results/{result_id}/corrections", json={"content": content}, headers=headers)

    preview = auth_client.get("/results", headers=headers).json()["items"][0]["preview"]
    assert preview == ("sua lan 2 " + "x" * 200)[:100]
