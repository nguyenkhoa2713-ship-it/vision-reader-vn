"""Danh sách chặn ở cổng bãi xe."""
from tests.helpers import sign_in
from tests.test_dot_a import make_admin


def test_bien_bi_chan_khong_vao_duoc_cho_den_khi_go_chan(auth_client):
    headers = make_admin(auth_client)
    added = auth_client.put("/parking/blocks", json={"plate": "30a-123.45", "reason": "Nợ phí"}, headers=headers)
    assert added.json()["plate"] == "30A12345"
    denied = auth_client.post("/parking/entry", json={"plate": "30A12345"}, headers=headers)
    assert (denied.status_code, denied.json()["code"]) == (403, "PLATE_BLOCKED")
    assert "Nợ phí" in denied.json()["message"]
    assert auth_client.delete("/parking/blocks/30A12345", headers=headers).status_code == 204
    assert auth_client.post("/parking/entry", json={"plate": "30A12345"}, headers=headers).status_code == 201


def test_xe_bi_chan_khi_dang_gui_van_ra_duoc(auth_client):
    headers = make_admin(auth_client)
    auth_client.post("/parking/entry", json={"plate": "30A12345"}, headers=headers)
    auth_client.put("/parking/blocks", json={"plate": "30A12345"}, headers=headers)
    assert auth_client.post("/parking/exit", json={"plate": "30A12345"}, headers=headers).status_code == 200


def test_nguoi_dung_thuong_khong_xem_duoc_danh_sach_chan(auth_client):
    assert auth_client.get("/parking/blocks", headers=sign_in(auth_client)).status_code == 403
