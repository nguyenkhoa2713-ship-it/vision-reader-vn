import os

os.environ["MODEL_MODE"] = "fake"
os.environ.setdefault("JWT_SECRET", "secret-chi-dung-cho-test-0123456789abcdef")

import fakeredis
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.db import Base, get_db
from app.core.redis import get_redis
from app.main import app


# Đặt biến này để test trên PostgreSQL thật (chạy cả migration). Không đặt thì dùng SQLite.
POSTGRES_URL = os.environ.get("TEST_DATABASE_URL")


def postgres_engine(monkeypatch):
    # fixture xóa sạch database, nên chỉ chấp nhận tên kết thúc bằng _test
    assert make_url(POSTGRES_URL).database.endswith("_test"), "Tên database phải kết thúc bằng _test"
    engine = create_engine(POSTGRES_URL)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    monkeypatch.setattr(settings, "database_url", POSTGRES_URL)
    command.upgrade(Config("alembic.ini"), "head")
    return engine


@pytest.fixture
def auth_client(monkeypatch):
    """Redis giả và database riêng cho test, không đụng vào dữ liệu thật."""
    if POSTGRES_URL:
        engine = postgres_engine(monkeypatch)
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
    make_session = sessionmaker(engine, expire_on_commit=False)
    redis = fakeredis.FakeRedis(decode_responses=True)

    def test_db():
        with make_session() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[get_redis] = lambda: redis
    client = TestClient(app)
    client.make_session = make_session
    yield client
    app.dependency_overrides.clear()
    engine.dispose()
