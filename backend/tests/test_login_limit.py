USER = {"email": "a@example.com", "password": "matkhau123"}
WRONG = {**USER, "password": "saimatkhau"}


def test_forwarded_header_cannot_dodge_the_limit(auth_client):
    auth_client.post("/auth/register", json=USER)
    codes = [
        auth_client.post("/auth/login", json=WRONG,
                         headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code
        for i in range(6)
    ]
    assert codes == [401] * 5 + [429]


def test_register_limited_per_ip(auth_client):
    for i in range(20):
        data = {"email": f"u{i}@example.com", "password": "mat-khau-123"}
        assert auth_client.post("/auth/register", json=data).status_code == 201
    data = {"email": "u20@example.com", "password": "mat-khau-123"}
    assert auth_client.post("/auth/register", json=data).json()["code"] == "TOO_MANY_ATTEMPTS"
