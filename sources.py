from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import quote

import requests

TIMEOUT = (4, 12)
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".avi", ".mov", ".mpeg", ".mpg", ".ogv", ".webm")
IRANIAN_CATALOG_DOMAINS = (
    "filimo.com", "filmnet.ir", "telewebion.com", "namasha.com",
    "cinemamarket.ir", "imvbox.com",
)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "MovieFinder/0.2 (+https://github.com/siasoltoon/MovieFinder)"})


def _kind(value: str | None) -> str:
    value = (value or "").lower()
    return {"movie": "movie", "tv": "series", "show": "series", "anime": "anime"}.get(value, "unknown")


def _result(source: str, title: str, page: str, *, year: Any = None,
            description: Any = "", kind: str = "unknown", identifier: str = "") -> dict[str, Any]:
    if isinstance(description, list):
        description = " ".join(str(x) for x in description)
    return {
        "identifier": identifier or page,
        "title": str(title or "Untitled"),
        "year": str(year)[:4] if year else None,
        "description": str(description or "")[:700],
        "page": page,
        "source": source,
        "kind": kind,
    }


def search_internet_archive(query: str, rows: int = 20) -> list[dict[str, Any]]:
    response = SESSION.get(
        "https://archive.org/advancedsearch.php",
        params={
            "q": f'title:({query}) AND mediatype:(movies)',
            "fl[]": ["identifier", "title", "year", "description"],
            "rows": max(1, min(rows, 30)), "page": 1, "output": "json",
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    docs = response.json().get("response", {}).get("docs", [])
    return [
        _result("Internet Archive", d.get("title") or d.get("identifier"),
                f"https://archive.org/details/{d['identifier']}", year=d.get("year"),
                description=d.get("description", ""), kind="unknown",
                identifier=d["identifier"])
        for d in docs if d.get("identifier")
    ]


def search_tvmaze(query: str, rows: int = 20) -> list[dict[str, Any]]:
    response = SESSION.get("https://api.tvmaze.com/search/shows",
                           params={"q": query}, timeout=TIMEOUT)
    response.raise_for_status()
    output = []
    for item in response.json()[:rows]:
        show = item.get("show") or {}
        title = show.get("name")
        if not title:
            continue
        premiered = show.get("premiered") or ""
        genres = show.get("genres") or []
        is_anime = "anime" in [g.lower() for g in genres] or (
            show.get("language") == "Japanese" and "animation" in [g.lower() for g in genres]
        )
        output.append(_result(
            "TVmaze", title, (show.get("url") or f"https://www.tvmaze.com/search?q={quote(title)}"),
            year=premiered[:4] or None, description=show.get("summary", ""),
            kind="anime" if is_anime else "series", identifier=f"tvmaze:{show.get('id')}",
        ))
    return output


def search_tmdb(query: str, rows: int = 20) -> list[dict[str, Any]]:
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key:
        return []
    response = SESSION.get(
        "https://api.themoviedb.org/3/search/multi",
        params={"api_key": api_key, "query": query, "include_adult": "false"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    output = []
    for item in response.json().get("results", [])[:rows]:
        media_type = item.get("media_type")
        if media_type not in {"movie", "tv"}:
            continue
        title = item.get("title") or item.get("name")
        if not title:
            continue
        date = item.get("release_date") or item.get("first_air_date") or ""
        output.append(_result(
            "TMDB", title, f"https://www.themoviedb.org/{media_type}/{item.get('id')}",
            year=date[:4] or None, description=item.get("overview", ""),
            kind=_kind(media_type), identifier=f"tmdb:{media_type}:{item.get('id')}",
        ))
    return output


def search_brave_web(query: str, rows: int = 20) -> list[dict[str, Any]]:
    """Optional web discovery for official catalogs, including Iranian services."""
    api_key = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    if not api_key:
        return []
    headers = {"Accept": "application/json", "X-Subscription-Token": api_key}
    domain_query = " OR ".join(f"site:{domain}" for domain in IRANIAN_CATALOG_DOMAINS)
    searches = [
        (f'"{query}" film OR series OR anime', "Web search"),
        (f'"{query}" ({domain_query})', "Iranian web catalogs"),
    ]
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for search_query, label in searches:
        response = SESSION.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": search_query, "count": min(rows, 20), "safesearch": "moderate"},
            headers=headers, timeout=TIMEOUT,
        )
        response.raise_for_status()
        for item in response.json().get("web", {}).get("results", []):
            url = item.get("url", "")
            if not url.startswith("https://") or url in seen:
                continue
            seen.add(url)
            output.append(_result(
                f"Brave {label}", item.get("title", "Web result"), url,
                description=item.get("description", ""), kind="unknown", identifier=url,
            ))
    return output[:rows * 2]


def search_all_sources(query: str, rows: int = 20) -> list[dict[str, Any]]:
    """Search available public catalogs concurrently; a failed provider won't block others."""
    providers = (search_internet_archive, search_tvmaze, search_tmdb, search_brave_web)
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        futures = {pool.submit(provider, query, rows): provider.__name__ for provider in providers}
        for future in as_completed(futures):
            try:
                results.extend(future.result())
            except (requests.RequestException, ValueError, KeyError, TypeError):
                continue

    unique: dict[tuple[str, str], dict[str, Any]] = {}
    for item in results:
        title_key = re.sub(r"[^a-z0-9\u0600-\u06ff]", "", item["title"].casefold())
        key = (title_key, str(item.get("year") or ""))
        unique.setdefault(key, item)
    return list(unique.values())[:max(1, min(rows * len(providers), 80))]
