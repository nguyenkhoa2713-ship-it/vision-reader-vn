from datetime import timedelta

from app.core.models import ParkingSession, User
from tests.helpers import sign_in


def test_parking_flow(auth_client):
    headers = sign_in(auth_client)
    assert auth_client.get("/parking/sessions").status_code == 401
    assert auth_client.get("/parking/sessions", headers=headers).status_code == 403
    with auth_client.make_session() as db:
        db.query(User).update({"role": "admin"})
        db.commit()

    def post(url, plate):
        return auth_client.post(url, json={"plate": plate}, headers=headers)

    first = post("/parking/entry", "30a-123.45").json()
    assert first["plate"] == "30A12345"
    assert post("/parking/entry", "30A12345").status_code == 409
    with auth_client.make_session() as db:  # lùi giờ vào 5 tiếng
        row = db.get(ParkingSession, first["id"])
        row.time_in -= timedelta(hours=5)
        db.commit()

    lost = post("/parking/exit", "30A12346").json()  # đọc sai biển khi ra
    assert lost["time_in"] is None and lost["fee"] is None
    fixed = auth_client.patch(f"/parking/sessions/{lost['id']}", json={"plate": "30A12345"}, headers=headers).json()
    assert (fixed["id"], fixed["fee"]) == (first["id"], 10000)  # 2 block 4 giờ
    assert auth_client.get("/parking/sessions?state=unmatched", headers=headers).json() == []

    config = {"free_minutes": 10, "block_minutes": 60, "price_per_block": 3000}
    assert auth_client.put("/parking/config", json=config, headers=headers).status_code == 200
    post("/parking/entry", "59X112345")
    assert post("/parking/exit", "59X112345").json()["fee"] == 0


def test_double_exit_and_delete_unmatched(auth_client):
    headers = sign_in(auth_client)
    with auth_client.make_session() as db:
        db.query(User).update({"role": "admin"})
        db.commit()

    def post(url, plate="30A12345"):
        return auth_client.post(url, json={"plate": plate}, headers=headers).json()

    first = post("/parking/entry")
    assert post("/parking/exit")["id"] == post("/parking/exit")["id"] == first["id"]
    lost = post("/parking/exit", "59X112345")
    assert post("/parking/exit", "59X112345")["id"] == lost["id"]
    url = "/parking/sessions"
    assert auth_client.delete(f"{url}/{first['id']}", headers=headers).status_code == 409
    assert auth_client.delete(f"{url}/{lost['id']}", headers=headers).status_code == 204
    assert auth_client.get(f"{url}?state=unmatched", headers=headers).json() == []
