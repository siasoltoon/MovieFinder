import pytest

import page_extractor as extractor


class FakeResponse:
    def __init__(self, *, status=200, headers=None, body=b""):
        self.status_code = status
        self.headers = headers or {"Content-Type": "text/html; charset=utf-8"}
        self.body = body
        self.closed = False
        self.encoding = "utf-8"

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("http error")

    def iter_content(self, chunk_size):
        yield self.body

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


def public_dns(monkeypatch):
    monkeypatch.setattr(
        extractor.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(None, None, None, None, ("93.184.216.34", 0))],
    )


def test_rejects_local_and_private_addresses(monkeypatch):
    with pytest.raises(extractor.UnsafePageError):
        extractor._validate_public_url("http://127.0.0.1/admin")
    with pytest.raises(extractor.UnsafePageError):
        extractor._validate_public_url("http://localhost/")
    monkeypatch.setattr(
        extractor.socket, "getaddrinfo",
        lambda *args, **kwargs: [(None, None, None, None, ("10.0.0.4", 0))],
    )
    with pytest.raises(extractor.UnsafePageError):
        extractor._validate_public_url("https://internal.example/")


def test_extracts_title_description_jsonld_and_technical_hints(monkeypatch):
    public_dns(monkeypatch)
    html = b"""<html><head><title>Example Film</title>
    <meta property="og:description" content="A public description">
    <script type="application/ld+json">{"@type":"Movie","name":"Example Film","datePublished":"2022-01-01","duration":"PT2H"}</script>
    </head><body>1080p x265 1.4 GB soft-sub English</body></html>"""
    session = FakeSession([FakeResponse(status=404), FakeResponse(body=html)])
    result = extractor.extract_page_metadata("https://example.com/movie", session=session)
    assert result["page_title"] == "Example Film"
    assert result["page_description"] == "A public description"
    assert result["metadata"]["datePublished"] == "2022-01-01"
    assert result["technical_specs"]["resolution"] == "1080p"
    assert result["technical_specs"]["codec"] == "x265"
    assert result["extraction_status"] == "ok"
    assert session.calls[1][1]["allow_redirects"] is False


def test_rejects_redirect_to_private_ip(monkeypatch):
    public_dns(monkeypatch)
    session = FakeSession([FakeResponse(status=404), FakeResponse(status=302, headers={"Location": "http://127.0.0.1/private"})])
    with pytest.raises(extractor.UnsafePageError):
        extractor.extract_page_metadata("https://example.com/start", session=session)
    assert len(session.calls) == 2


def test_rejects_non_html_content(monkeypatch):
    public_dns(monkeypatch)
    session = FakeSession([FakeResponse(status=404), FakeResponse(headers={"Content-Type": "application/octet-stream"})])
    with pytest.raises(extractor.UnsafePageError):
        extractor.extract_page_metadata("https://example.com/file", session=session)


def test_rejects_oversized_content(monkeypatch):
    public_dns(monkeypatch)
    body = b"x" * (extractor.MAX_BYTES + 1)
    session = FakeSession([FakeResponse(status=404), FakeResponse(body=body)])
    with pytest.raises(extractor.UnsafePageError):
        extractor.extract_page_metadata("https://example.com/large", session=session)


def test_respects_robots_txt_disallow_rules(monkeypatch):
    public_dns(monkeypatch)
    robots = b"User-agent: *\\nDisallow: /blocked\\n"
    session = FakeSession([
        FakeResponse(status=200, headers={"Content-Type": "text/plain"}, body=robots)
    ])
    with pytest.raises(extractor.UnsafePageError, match="robots.txt"):
        extractor.extract_page_metadata("https://example.com/blocked/page", session=session)
    assert len(session.calls) == 1
