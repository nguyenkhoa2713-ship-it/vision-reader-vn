import os

os.environ.setdefault("JWT_SECRET", "secret-chi-dung-cho-test-0123456789abcdef")

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.core.models import File, User
from app.core.redis import get_redis
from app.main import app


@pytest.fixture
def auth_client():
    """Dùng SQLite và Redis giả, không đụng vào dữ liệu thật."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    User.__table__.create(engine)
    File.__table__.create(engine)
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
