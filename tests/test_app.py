from fastapi.testclient import TestClient

import app as movie_app

client = TestClient(movie_app.app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "MovieFinder"}


def test_homepage_is_persian_rtl():
    response = client.get("/")
    assert response.status_code == 200
    assert 'lang="fa" dir="rtl"' in response.text
    assert "MovieFinder" in response.text


def test_search_endpoint_returns_results(monkeypatch):
    expected = [{"identifier": "sample-item", "title": "Sample Film", "year": 1999,
                 "description": "A test item", "page": "https://archive.org/details/sample-item"}]
    monkeypatch.setattr(movie_app, "search_archive", lambda query: expected)
    response = client.get("/api/search", params={"q": "Sample Film"})
    assert response.status_code == 200
    assert response.json()["results"] == expected


def test_search_rejects_too_short_query():
    response = client.get("/api/search", params={"q": "a"})
    assert response.status_code == 422


def test_files_endpoint_rejects_invalid_identifier():
    response = client.get("/api/item/invalid%2Fidentifier/files")
    assert response.status_code == 200
    assert response.json()["files"] == []
    assert response.json()["error"]
