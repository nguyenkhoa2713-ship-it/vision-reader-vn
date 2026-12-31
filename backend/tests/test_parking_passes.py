"""Vé tháng ở bãi xe."""
from datetime import datetime, timedelta, timezone

from app.core.models import ParkingSession
from tests.helpers import sign_in
from tests.test_dot_a import make_admin

VIETNAM = timezone(timedelta(hours=7))


def stay(client, headers, hours, pass_days=None):
    """Cho xe vào cách đây `hours` giờ rồi cho ra; pass_days = (ngày đầu, ngày cuối) so với hôm nay."""
    if pass_days:
        today = datetime.now(VIETNAM).date()
        start, end = (str(today + timedelta(days=d)) for d in pass_days)
        body = {"plate": "30A-123.45", "owner": "An", "start_date": start, "end_date": end}
        assert client.put("/parking/passes", json=body, headers=headers).status_code == 200
    client.post("/parking/entry", json={"plate": "30A12345"}, headers=headers)
    with client.make_session() as db:
        db.query(ParkingSession).one().time_in = datetime.now(timezone.utc) - timedelta(hours=hours)
        db.commit()
    return client.post("/parking/exit", json={"plate": "30A12345"}, headers=headers).json()["fee"]


def test_con_han_thi_khong_tinh_tien(auth_client):
    assert stay(auth_client, make_admin(auth_client), 48, (-10, 10)) == 0


def test_ve_da_het_han_truoc_khi_vao_thi_tinh_du(auth_client):
    assert stay(auth_client, make_admin(auth_client), 3, (-40, -10)) == 5000


def test_ve_het_han_giua_chung_chi_tinh_phan_sau(auth_client):
    # gửi 72 giờ, vé hết hạn cuối ngày hôm kia: chỉ tính từ 0 giờ hôm qua
    fee = stay(auth_client, make_admin(auth_client), 72, (-10, -2))
    now = datetime.now(VIETNAM)
    hours_after = 24 + now.hour + now.minute / 60
    assert 0 < fee <= (int(hours_after // 4) + 1) * 5000 < 18 * 5000


def test_ngay_sai_va_quyen(auth_client):
    admin = make_admin(auth_client)
    body = {"plate": "30A12345", "start_date": "2026-02-01", "end_date": "2026-01-01"}
    assert auth_client.put("/parking/passes", json=body, headers=admin).status_code == 422
    assert auth_client.delete("/parking/passes/30A12345", headers=admin).status_code == 404
    other = sign_in(auth_client, "b@example.com")
    assert auth_client.get("/parking/passes", headers=other).status_code == 403
