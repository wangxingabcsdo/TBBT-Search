from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_search_english(sample_data):
    response = client.get("/api/search?q=Leonard&lang=en")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["results"][0]["matched_lang"] == "en"


def test_search_chinese(sample_data):
    response = client.get("/api/search?q=宇宙&lang=zh")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["results"][0]["matched_lang"] == "zh"


def test_search_both(sample_data):
    response = client.get("/api/search?q=universe")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1


def test_search_empty(sample_data):
    response = client.get("/api/search?q=notfound")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["results"] == []


def test_search_validation():
    response = client.get("/api/search?q=")
    assert response.status_code == 422
