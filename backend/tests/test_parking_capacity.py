from app.core.models import User
from tests.helpers import sign_in


def test_full_lot_blocks_entry(auth_client):
    headers = sign_in(auth_client)
    with auth_client.make_session() as db:
        db.query(User).update({"role": "admin"})
        db.commit()

    def post(url, plate):
        return auth_client.post(url, json={"plate": plate}, headers=headers)

    base = {"free_minutes": 10, "block_minutes": 240, "price_per_block": 5000}
    auth_client.put("/parking/config", json={**base, "capacity": 1}, headers=headers)
    # client cũ không gửi capacity thì số chỗ giữ nguyên
    assert auth_client.put("/parking/config", json=base, headers=headers).json()["capacity"] == 1
    assert post("/parking/entry", "30A12345").status_code == 201
    assert post("/parking/entry", "30A12345").json()["code"] == "ALREADY_PARKED"
    assert post("/parking/entry", "59X112345").json()["code"] == "PARKING_FULL"
    assert auth_client.get("/parking/dashboard", headers=headers).json()["available_spaces"] == 0
    post("/parking/exit", "30A12345")
    assert post("/parking/entry", "59X112345").status_code == 201
