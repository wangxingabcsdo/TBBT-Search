from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_create_and_resolve_share(sample_data):
    response = client.post(
        "/api/share",
        json={"subtitle_id": 1, "context": {"padding_before": 1, "padding_after": 1}},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["short_code"]) == 8
    assert data["share_url"].startswith("/s/")

    resolve = client.get(data["share_url"])
    assert resolve.status_code == 200
    assert resolve.json()["subtitle_id"] == 1
    assert resolve.json()["context"]["padding_before"] == 1


def test_resolve_share_not_found():
    response = client.get("/s/invalid00")
    assert response.status_code == 404


def test_create_share_subtitle_not_found():
    response = client.post("/api/share", json={"subtitle_id": 999})
    assert response.status_code == 404
