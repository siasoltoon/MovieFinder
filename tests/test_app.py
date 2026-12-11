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
    response = client.get("/api/item/bad!identifier/files")
    assert response.status_code == 200
    assert response.json()["files"] == []
    assert response.json()["error"]


class MetadataResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_archive_download_links_require_an_open_license(monkeypatch):
    metadata = {
        "metadata": {"licenseurl": "https://creativecommons.org/licenses/by/4.0/"},
        "files": [
            {"name": "allowed.mp4", "size": "100", "format": "MPEG4"},
            {"name": "second-licensed-file.mkv", "size": "200", "format": "Matroska"},
        ],
    }
    monkeypatch.setattr(movie_app.SESSION, "get", lambda *args, **kwargs: MetadataResponse(metadata))
    files = movie_app.get_public_files("public-item")
    assert files[0]["download_allowed"] is True
    assert files[0]["url"].startswith("https://archive.org/download/")
    assert files[1]["download_allowed"] is True


def test_archive_files_without_license_do_not_expose_direct_urls(monkeypatch):
    metadata = {
        "metadata": {},
        "files": [{"name": "unknown-rights.mp4", "size": "100", "format": "MPEG4"}],
    }
    monkeypatch.setattr(movie_app.SESSION, "get", lambda *args, **kwargs: MetadataResponse(metadata))
    files = movie_app.get_public_files("public-item")
    assert files[0]["download_allowed"] is False
    assert "url" not in files[0]


def test_noncommercial_creative_commons_does_not_get_direct_link(monkeypatch):
    metadata = {
        "metadata": {"licenseurl": "https://creativecommons.org/licenses/by-nc-sa/4.0/"},
        "files": [{"name": "restricted.mp4", "size": "100", "format": "MPEG4"}],
    }
    monkeypatch.setattr(movie_app.SESSION, "get", lambda *args, **kwargs: MetadataResponse(metadata))
    files = movie_app.get_public_files("public-item")
    assert files[0]["download_allowed"] is False
    assert "url" not in files[0]


def test_search_api_reports_provider_configuration(monkeypatch):
    monkeypatch.setattr(movie_app, "search_archive", lambda query: [])
    monkeypatch.setattr(movie_app, "provider_status", lambda: {"Brave web discovery": "needs_api_key"})
    response = client.get("/api/search", params={"q": "Example"})
    assert response.json()["providers"]["Brave web discovery"] == "needs_api_key"
