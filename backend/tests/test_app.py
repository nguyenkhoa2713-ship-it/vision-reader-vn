from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_error_format():
    response = client.get("/khong-co")
    assert response.status_code == 404
    assert set(response.json()) == {"code", "message", "request_id"}


def test_docs_available():
    assert client.get("/openapi.json").status_code == 200
