import pytest
from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.core.models import File, User
from app.main import app
from app.modules.auth.deps import get_owned, require_admin

USER = {"email": "a@example.com", "password": "matkhau123"}


def login(client, data=USER):
    return client.post("/auth/login", json=data)


def header(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_register_login_logout(auth_client):
    assert auth_client.post("/auth/register", json=USER).status_code == 201
    assert auth_client.post("/auth/register", json=USER).json()["code"] == "EMAIL_EXISTS"
    token = header(login(auth_client))
    assert auth_client.get("/auth/me", headers=token).json()["role"] == "user"
    assert auth_client.post("/auth/logout", headers=token).status_code == 204
    assert auth_client.get("/auth/me", headers=token).status_code == 401


def test_change_password_revokes_old_token(auth_client):
    auth_client.post("/auth/register", json=USER)
    token = header(login(auth_client))
    body = {"old_password": USER["password"], "new_password": "matkhaumoi123"}
    assert auth_client.post("/auth/change-password", json=body, headers=token).status_code == 204
    assert auth_client.get("/auth/me", headers=token).status_code == 401
    assert login(auth_client).status_code == 401


def test_too_many_wrong_passwords(auth_client):
    auth_client.post("/auth/register", json=USER)
    wrong = {**USER, "password": "saimatkhau"}
    assert [login(auth_client, wrong).status_code for _ in range(5)] == [401] * 5
    assert login(auth_client).status_code == 429


def test_locked_account_rejected_on_next_request(auth_client):
    auth_client.post("/auth/register", json=USER)
    token = header(login(auth_client))
    with auth_client.make_session() as db:
        db.query(User).update({"status": "locked"})
        db.commit()
    assert auth_client.get("/auth/me", headers=token).status_code == 403


def test_require_admin():
    with pytest.raises(AppError):
        require_admin(User(role="user"))
    assert require_admin(User(role="admin")).role == "admin"


def test_other_ip_cannot_lock_owner(auth_client):
    auth_client.post("/auth/register", json=USER)
    attacker = TestClient(app, client=("10.0.0.9", 5000))
    wrong = {**USER, "password": "saimatkhau"}
    assert [login(attacker, wrong).status_code for _ in range(6)][-1] == 429
    assert login(auth_client).status_code == 200


def test_ip_limit_across_emails(auth_client):
    codes = [login(auth_client, {**USER, "email": f"u{i}@example.com"}).status_code for i in range(21)]
    assert codes == [401] * 20 + [429]


def test_get_owned(auth_client):
    with auth_client.make_session() as db:
        File.__table__.create(db.get_bind())
        owner, other = User(email="o@x.com", password_hash="x"), User(email="k@x.com", password_hash="x")
        db.add_all([owner, other])
        db.commit()
        file = File(user_id=owner.id, path="p", original_name="a.png", type="image/png", size=1)
        db.add(file)
        db.commit()
        assert get_owned(db, File, file.id, owner) is file
        with pytest.raises(AppError):
            get_owned(db, File, file.id, other)
