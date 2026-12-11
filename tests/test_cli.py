import sys

import cli_search


def test_cli_export_withholds_unlicensed_direct_urls(monkeypatch, tmp_path):
    monkeypatch.setattr(
        cli_search,
        "search_archive",
        lambda title, rows: [{
            "title": title,
            "source": "Internet Archive",
            "identifier": "sample-item",
            "page": "https://archive.org/details/sample-item",
            "evidence": ["snippet says free"],
            "access_model": "possibly_free",
            "version_status": "unknown",
        }],
    )
    monkeypatch.setattr(
        cli_search,
        "get_public_files",
        lambda identifier: [{
            "name": "copyrighted-looking-file.mp4",
            "download_allowed": False,
        }],
    )
    output = tmp_path / "results.txt"
    monkeypatch.setattr(
        sys, "argv",
        ["cli_search.py", "Example Film", "--output", str(output)],
    )
    cli_search.main()
    text = output.read_text(encoding="utf-8")
    assert "https://archive.org/details/sample-item" in text
    assert "Direct URL withheld" in text
    assert "copyrighted-looking-file.mp4" in text
    assert "snippet says free" in text
