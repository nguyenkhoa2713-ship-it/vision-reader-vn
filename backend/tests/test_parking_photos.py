"""Ảnh lúc xe vào và ra."""
import os
from datetime import datetime, timedelta, timezone
from io import BytesIO

import pytest
from PIL import Image

from app.core.config import settings
from app.core.models import ParkingSession
from app.modules.parking import photos
from tests.helpers import sign_in
from tests.test_dot_a import make_admin


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def picture(size=(2000, 1000)):
    buffer = BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return {"file": ("xe.png", buffer.getvalue(), "image/png")}


def gate(client, headers, action, plate="30A12345"):
    return client.post(f"/parking/{action}", json={"plate": plate}, headers=headers).json()


def put(client, headers, session_id, side, files=None):
    return client.put(f"/parking/sessions/{session_id}/photo/{side}", files=files or picture(), headers=headers)


def test_luu_va_xem_anh_vao_ra(auth_client):
    admin = make_admin(auth_client)
    row = gate(auth_client, admin, "entry")
    assert row["photos"] == []
    assert put(auth_client, admin, row["id"], "out").status_code == 409  # xe chưa ra
    assert put(auth_client, admin, row["id"], "in").status_code == 204
    assert put(auth_client, admin, row["id"], "in").status_code == 409  # không ghi đè
    assert gate(auth_client, admin, "exit")["photos"] == ["in"]
    assert put(auth_client, admin, row["id"], "out").status_code == 204
    got = auth_client.get(f"/parking/sessions/{row['id']}/photo/in", headers=admin)
    assert Image.open(BytesIO(got.content)).size == (1280, 640)


def test_tu_choi_tep_sai_luot_cu_va_nguoi_la(auth_client):
    admin = make_admin(auth_client)
    row = gate(auth_client, admin, "entry")
    url = f"/parking/sessions/{row['id']}/photo/in"
    bad = {"file": ("a.pdf", b"khong phai anh", "application/pdf")}
    assert put(auth_client, admin, row["id"], "in", bad).status_code == 415
    other = sign_in(auth_client, "b@example.com")
    assert auth_client.get(url, headers=other).status_code == 403
    assert put(auth_client, other, row["id"], "in").status_code == 403
    assert auth_client.get(url).status_code == 401
    with auth_client.make_session() as db:
        db.query(ParkingSession).one().time_in = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()
    assert put(auth_client, admin, row["id"], "in").status_code == 409


def test_anh_qua_han_bi_xoa(auth_client):
    admin = make_admin(auth_client)
    row = gate(auth_client, admin, "entry")
    put(auth_client, admin, row["id"], "in")
    path = photos.photo_path(row["id"], "in")
    old = path.stat().st_mtime - (settings.parking_photo_days + 1) * 86400
    os.utime(path, (old, old))
    assert auth_client.get("/parking/sessions", headers=admin).json()[0]["photos"] == []
    assert not path.exists()


def test_ghep_va_xoa_luot_le(auth_client):
    admin = make_admin(auth_client)
    entry = gate(auth_client, admin, "entry")
    stray = gate(auth_client, admin, "exit", "30A99999")
    put(auth_client, admin, stray["id"], "out")
    merged = auth_client.patch(f"/parking/sessions/{stray['id']}", json={"plate": "30A12345"}, headers=admin).json()
    assert (merged["id"], merged["photos"]) == (entry["id"], ["out"])
    other = gate(auth_client, admin, "exit", "30A88888")
    put(auth_client, admin, other["id"], "out")
    auth_client.delete(f"/parking/sessions/{other['id']}", headers=admin)
    assert not photos.photo_path(other["id"], "out").exists()


def test_tim_xe_dang_gui_theo_bien(auth_client):
    admin = make_admin(auth_client)
    row = gate(auth_client, admin, "entry")
    gate(auth_client, admin, "entry", "30A99999")
    found = auth_client.get("/parking/sessions?plate=30a-123.45", headers=admin).json()
    assert [item["id"] for item in found] == [row["id"]]
    assert auth_client.get("/parking/sessions?plate=51F00000", headers=admin).json() == []
