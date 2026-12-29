from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter

from app.core.config import settings
from app.core.models import File


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


def sign_in(client, email="a@example.com"):
    data = {"email": email, "password": "matkhau123"}
    client.post("/auth/register", json=data)
    token = client.post("/auth/login", json=data).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def image_bytes(image_format, size=(20, 20)):
    buffer = BytesIO()
    Image.new("RGB", size, "white").save(buffer, image_format)
    return buffer.getvalue()


def pdf_bytes(pages=1, password=None, algorithm=None):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    if password:
        writer.encrypt(password, algorithm=algorithm)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def upload(client, headers, data, name="anh.jpg"):
    return client.post("/files", files={"file": (name, data)}, headers=headers)


def stored(upload_dir):
    return list(upload_dir.glob("*")) if upload_dir.exists() else []


@pytest.mark.parametrize("data, mime", [
    (image_bytes("JPEG"), "image/jpeg"),
    (image_bytes("PNG"), "image/png"),
    (pdf_bytes(20), "application/pdf"),
])
def test_upload_and_download(auth_client, upload_dir, data, mime):
    headers = sign_in(auth_client)
    response = upload(auth_client, headers, data, name="../../etc/tài liệu.exe")
    assert response.status_code == 201
    body = response.json()
    assert body["type"] == mime  # theo nội dung, không theo đuôi .exe
    assert body["size"] == len(data)
    assert body["original_name"] == "tài liệu.exe"
    with auth_client.make_session() as db:
        record = db.get(File, body["id"])
    assert (upload_dir / record.path).read_bytes() == data
    assert "tài" not in record.path

    download = auth_client.get(f"/files/{body['id']}/content", headers=headers)
    assert download.content == data
    assert download.headers["content-type"] == mime
    assert download.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("data, status, code", [
    (b"", 400, "EMPTY_FILE"),
    (b"MZ day la file chay", 415, "UNSUPPORTED_TYPE"),
    (image_bytes("GIF"), 415, "UNSUPPORTED_TYPE"),
    (b"\xff\xd8\xff rac", 400, "CORRUPT_FILE"),
    (image_bytes("PNG", (200, 200))[:60], 400, "CORRUPT_FILE"),
    (b"%PDF-1.7 rac", 400, "CORRUPT_FILE"),
    (pdf_bytes(21), 400, "TOO_MANY_PAGES"),
    (pdf_bytes(1, password="x"), 400, "PDF_ENCRYPTED"),
])
def test_bad_files_are_rejected(auth_client, upload_dir, data, status, code):
    response = upload(auth_client, sign_in(auth_client), data)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert stored(upload_dir) == []


def test_image_too_many_pixels(auth_client, monkeypatch):
    monkeypatch.setattr(settings, "max_image_pixels", 100)
    response = upload(auth_client, sign_in(auth_client), image_bytes("PNG"))
    assert response.json()["code"] == "IMAGE_TOO_LARGE"


@pytest.mark.parametrize("extra, code", [
    (1, "FILE_TOO_LARGE"),        # vượt một chút: router chặn
    (200 * 1024, "HTTP_413"),     # vượt nhiều: chặn ngay khi đang nhận
])
def test_file_too_large(auth_client, upload_dir, monkeypatch, extra, code):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    response = upload(auth_client, sign_in(auth_client), b"x" * (1024 * 1024 + extra))
    assert response.status_code == 413
    assert response.json()["code"] == code
    assert response.json()["request_id"]
    assert stored(upload_dir) == []


def test_too_large_without_content_length(auth_client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)

    def chunks():
        yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a"\r\n\r\n'
        for _ in range(30):
            yield b"x" * (64 * 1024)
        yield b"\r\n--x--\r\n"

    response = auth_client.post(
        "/files", content=chunks(), headers={"Content-Type": "multipart/form-data; boundary=x"}
    )
    assert response.status_code == 413


def test_upload_requires_login(auth_client, upload_dir):
    assert upload(auth_client, {}, image_bytes("PNG")).status_code == 401
    assert stored(upload_dir) == []


def test_other_user_cannot_read_file(auth_client):
    owner = sign_in(auth_client)
    file_id = upload(auth_client, owner, image_bytes("PNG")).json()["id"]
    other = sign_in(auth_client, "b@example.com")
    assert auth_client.get(f"/files/{file_id}/content", headers=other).status_code == 404
    assert auth_client.get(f"/files/{file_id}/content").status_code == 401
    assert auth_client.get("/files/99999999999/content", headers=owner).status_code == 422
