import sources


def test_tvmaze_result_is_normalized(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return [{"show": {"id": 10, "name": "Example", "url": "https://www.tvmaze.com/shows/10",
                              "premiered": "2020-01-01", "genres": ["Drama"], "language": "English",
                              "summary": "<p>Example summary</p>"}}]
    monkeypatch.setattr(sources.SESSION, "get", lambda *a, **k: Response())
    result = sources.search_tvmaze("Example")
    assert result[0]["title"] == "Example"
    assert result[0]["year"] == "2020"
    assert result[0]["source"] == "TVmaze"
    assert result[0]["kind"] == "series"


def test_tmdb_is_optional_without_api_key(monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    assert sources.search_tmdb("Example") == []


def test_brave_is_optional_without_api_key(monkeypatch):
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)
    assert sources.search_brave_web("Example") == []


def test_iranian_catalog_domains_are_configured():
    assert "filimo.com" in sources.IRANIAN_CATALOG_DOMAINS
    assert "filmnet.ir" in sources.IRANIAN_CATALOG_DOMAINS
    assert "telewebion.com" in sources.IRANIAN_CATALOG_DOMAINS
