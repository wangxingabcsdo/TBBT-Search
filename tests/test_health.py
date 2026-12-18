from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "app_name" in data


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert "TBBT" in response.json()["message"]
