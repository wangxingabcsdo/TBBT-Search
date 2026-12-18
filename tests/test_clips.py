from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_create_clip_video_file_missing(sample_data):
    response = client.post("/api/clips", json={"subtitle_id": 1})
    assert response.status_code == 404
    assert "file" in response.json()["detail"].lower() or "video" in response.json()["detail"].lower()


def test_create_clip_subtitle_not_found():
    response = client.post("/api/clips", json={"subtitle_id": 999})
    assert response.status_code == 404


def test_get_clip_not_found():
    response = client.get("/api/clips/999")
    assert response.status_code == 404
