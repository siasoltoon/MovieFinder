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


def test_web_result_classification_is_conservative():
    result = sources._classify_web_result(
        "https://example.test/title",
        "Example uncut edition",
        "Watch free online",
    )
    assert result["access_model"] == "possibly_free"
    assert result["version_status"] == "uncensored_claim"
    assert len(result["evidence"]) == 2


def test_unknown_web_result_is_not_assumed_free_or_uncensored():
    result = sources._classify_web_result(
        "https://example.test/title", "Example", "Details about the film"
    )
    assert result["access_model"] == "unknown"
    assert result["version_status"] == "unknown"


def test_web_discovery_searches_broad_web_not_only_fixed_domains():
    queries = sources._web_queries("The Matrix")
    assert len(queries) >= 4
    assert any("where to watch" in query for query, _ in queries)
    assert any("فیلم" in query for query, _ in queries)
    assert all("site:" not in query for query, _ in queries)


def test_classifier_uses_word_boundaries_for_english_terms():
    result = sources._classify_web_result(
        "https://example.test/buyer-guide",
        "Freezer buying guide",
        "A buyer discusses a premium-free product",
    )
    assert result["access_model"] == "unknown"
    assert result["version_status"] == "unknown"
    assert result["classification_confidence"] == "none"


def test_classifier_marks_snippet_evidence_as_low_confidence():
    result = sources._classify_web_result(
        "https://example.test/title",
        "Watch free online",
        "Uncut edition",
    )
    assert result["access_model"] == "possibly_free"
    assert result["version_status"] == "uncensored_claim"
    assert result["classification_confidence"] == "low"
