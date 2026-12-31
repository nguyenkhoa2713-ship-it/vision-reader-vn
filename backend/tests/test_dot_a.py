"""Các ca còn thiếu của đợt A: nhận biển nhanh, dashboard bãi xe, trích xuất."""
from io import BytesIO

from PIL import Image

from app.core.models import File, Job, User
from app.modules.jobs.types import Detection
from app.modules.plate import engine
from tests.helpers import sign_in


def png_bytes():
    buffer = BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, "PNG")
    return buffer.getvalue()


def make_admin(client, email="a@example.com"):
    headers = sign_in(client, email)
    with client.make_session() as db:
        db.query(User).filter_by(email=email).one().role = "admin"
        db.commit()
    return headers


def test_nhan_bien_nhanh_tra_bien_va_anh_cat(auth_client, monkeypatch):
    found = Detection(content="51F12345", confidence=0.9, bbox=[1, 1, 10, 5])
    monkeypatch.setattr(engine, "run", lambda path: ("model-thu", [found]))
    headers = sign_in(auth_client)
    response = auth_client.post("/plate/recognize?include_crop=true", headers=headers,
                                files={"file": ("a.png", png_bytes())})
    assert response.status_code == 200, response.text
    item = response.json()["items"][0]
    assert (item["plate"], item["valid_format"]) == ("51F12345", True)
    assert item["crop_base64"].startswith("data:image/jpeg;base64,")


def test_nhan_bien_nhanh_tu_choi_file_khong_phai_anh(auth_client):
    response = auth_client.post("/plate/recognize", headers=sign_in(auth_client),
                                files={"file": ("a.png", b"khong phai anh")})
    assert response.status_code == 415


def test_dashboard_dem_xe_vao_ra(auth_client):
    headers = make_admin(auth_client)
    for action, plate in [("entry", "30A11111"), ("entry", "30A22222"), ("exit", "30A11111"), ("exit", "30A33333")]:
        assert auth_client.post(f"/parking/{action}", json={"plate": plate}, headers=headers).status_code < 300
    data = auth_client.get("/parking/dashboard", headers=headers).json()
    assert (data["open_count"], data["unmatched_count"]) == (1, 1)
    assert (data["entries_today"], data["exits_today"], data["revenue_today"]) == (2, 2, 0)


def test_khong_trich_xuat_cong_viec_chua_xong(auth_client):
    headers = sign_in(auth_client)
    with auth_client.make_session() as db:
        user = db.query(User).filter_by(email="a@example.com").one()
        file = File(user_id=user.id, path="f.png", original_name="f.png", type="image/png", size=1)
        db.add(file)
        db.flush()
        job = Job(user_id=user.id, file_id=file.id, type="ocr", status="processing")
        db.add(job)
        db.commit()
        job_id = job.id
    response = auth_client.post("/ocr/extract", json={"job_id": job_id, "doc_type": "invoice"}, headers=headers)
    assert (response.status_code, response.json()["code"]) == (409, "JOB_NOT_READY")
