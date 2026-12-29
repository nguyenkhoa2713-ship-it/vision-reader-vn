from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.config import settings
from app.core.redis import get_redis
from app.main import app
from app.modules.jobs import engines, service, tasks
from tests.helpers import sign_in, upload_image


@pytest.fixture(autouse=True)
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    sent = []
    monkeypatch.setattr(service, "enqueue", lambda *args: sent.append(args))
    return sent


def test_pdf_not_allowed_for_plate(auth_client):
    headers = sign_in(auth_client)
    writer, buffer = PdfWriter(), BytesIO()
    writer.add_blank_page(width=200, height=200)
    writer.write(buffer)
    file = auth_client.post("/files", files={"file": ("a.pdf", buffer.getvalue())}, headers=headers).json()
    response = auth_client.post("/jobs", json={"file_id": file["id"], "type": "plate"}, headers=headers)
    assert response.json()["code"] == "UNSUPPORTED_TYPE"


@pytest.mark.parametrize("error, code", [
    (engines.ModelError("MODEL_NOT_AVAILABLE"), "MODEL_NOT_AVAILABLE"),
    (RuntimeError("het bo nho"), "PROCESSING_ERROR"),
])
def test_model_failure(auth_client, queue, monkeypatch, error, code):
    def broken(*args):
        raise error

    monkeypatch.setattr(engines, "run", broken)
    headers = sign_in(auth_client)
    body = {"file_id": upload_image(auth_client, headers), "type": "ocr"}
    job_id = auth_client.post("/jobs", json=body, headers=headers).json()["id"]
    tasks.process(*queue[0], auth_client.make_session)
    job = auth_client.get(f"/jobs/{job_id}", headers=headers).json()
    assert (job["status"], job["error_code"], job["results"]) == ("failed", code, [])


def test_nothing_found_is_not_an_error(auth_client, queue, monkeypatch):
    monkeypatch.setattr(engines, "run", lambda *args: ("fake", []))
    headers = sign_in(auth_client)
    body = {"file_id": upload_image(auth_client, headers), "type": "plate"}
    job_id = auth_client.post("/jobs", json=body, headers=headers).json()["id"]
    tasks.process(*queue[0], auth_client.make_session)
    job = auth_client.get(f"/jobs/{job_id}", headers=headers).json()
    assert job["status"] == "done" and job["note"]


def test_redis_down(auth_client):
    class Broken:
        def __getattr__(self, name):
            def fail(*args, **kwargs):
                raise RedisConnectionError

            return fail

    app.dependency_overrides[get_redis] = lambda: Broken()
    response = auth_client.post("/auth/login", json={"email": "a@example.com", "password": "matkhau123"})
    assert response.status_code == 503


def test_blank_drawing(auth_client):
    buffer = BytesIO()
    Image.new("RGBA", (200, 200), (0, 0, 0, 0)).save(buffer, "PNG")
    response = auth_client.post("/ocr/digit", files={"file": ("a.png", buffer.getvalue())})
    assert response.json()["code"] == "EMPTY_DRAWING"
