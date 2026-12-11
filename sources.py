from __future__ import annotations

import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import quote, urlparse

import requests

from page_extractor import UnsafePageError, extract_page_metadata

TIMEOUT = (4, 12)
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".avi", ".mov", ".mpeg", ".mpg", ".ogv", ".webm")
IRANIAN_CATALOG_DOMAINS = (
    "filimo.com", "filmnet.ir", "telewebion.com", "namasha.com",
    "cinemamarket.ir", "imvbox.com",
)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "MovieFinder/0.3 (+https://github.com/siasoltoon/MovieFinder)"})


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
        "access_model": "unknown",
        "version_status": "unknown",
        "evidence": [],
    }


def _classify_web_result(url: str, title: str, description: str) -> dict[str, Any]:
    """Conservative labels based on search snippets; these are leads, not verification."""
    text = f"{title} {description} {url}".casefold()
    host = (urlparse(url).hostname or "").lower()
    evidence: list[str] = []
    def contains_phrase(phrases: tuple[str, ...]) -> bool:
        for phrase in phrases:
            if re.fullmatch(r"[a-z0-9][a-z0-9 '\-]*", phrase):
                if re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text):
                    return True
            elif phrase in text:
                return True
        return False

    paid = ("subscription", "subscribe", "premium", "rent", "buy", "اشتراک", "خرید اشتراک", "خرید")
    free = ("free", "free with ads", "watch free", "رایگان", "تماشای رایگان")
    if contains_phrase(paid):
        access = "subscription_or_paid"
        evidence.append("search result contains a payment/subscription phrase")
    elif contains_phrase(free):
        access = "possibly_free"
        evidence.append("search result claims free access; licence is not verified")
    else:
        access = "unknown"
    uncensored = ("uncut", "unrated", "extended cut", "director's cut", "without censorship", "بدون سانسور")
    censored = ("censored", "edited version", "سانسور شده", "نسخه سانسور")
    if contains_phrase(uncensored):
        version = "uncensored_claim"
        evidence.append("search result claims an uncut/uncensored edition; file/runtime is not verified")
    elif contains_phrase(censored):
        version = "censored_claim"
        evidence.append("search result claims an edited/censored edition")
    else:
        version = "unknown"
    return {
        "access_model": access,
        "version_status": version,
        "classification_confidence": "low" if evidence else "none",
        "evidence": evidence,
        "site": host,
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


def _web_queries(query: str) -> list[tuple[str, str]]:
    """Broad, title-specific discovery queries; no manually maintained site directory required."""
    return [
        (f'"{query}" where to watch streaming availability', "Global availability"),
        (f'"{query}" official streaming rent buy free legal', "Legal viewing options"),
        (f'"{query}" فیلم سریال تماشا آنلاین پخش قانونی', "Persian web discovery"),
        (f'"{query}" public domain creative commons download', "Public-domain and open-licence sources"),
        (f'"{query}" uncut unrated extended edition runtime', "Release/version information"),
    ]


def search_brave_web(query: str, rows: int = 20) -> list[dict[str, Any]]:
    """Discover pages across the indexed public web; Brave API key is optional."""
    api_key = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    if not api_key:
        return []
    headers = {"Accept": "application/json", "X-Subscription-Token": api_key}
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for search_query, label in _web_queries(query):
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
            title = item.get("title", "Web result")
            description = item.get("description", "")
            normalized = _result(
                f"Web discovery — {label}", title, url,
                description=description, kind="unknown", identifier=url,
            )
            normalized.update(_classify_web_result(url, title, description))
            output.append(normalized)
    return output[:rows * len(_web_queries(query))]


def search_all_sources(query: str, rows: int = 20) -> list[dict[str, Any]]:
    """Search metadata catalogs and broad web discovery concurrently; isolate provider failures."""
    providers = (search_internet_archive, search_tvmaze, search_tmdb, search_brave_web)
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        futures = {pool.submit(provider, query, rows): provider.__name__ for provider in providers}
        for future in as_completed(futures):
            try:
                results.extend(future.result())
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                logging.warning("MovieFinder provider %s failed: %s", futures[future], exc)

    unique: dict[tuple[str, str, str], dict[str, Any]] = {}
    for item in results:
        title_key = re.sub(r"[^a-z0-9\u0600-\u06ff]", "", item["title"].casefold())
        key = (title_key, str(item.get("year") or ""), item.get("site", item["source"]))
        unique.setdefault(key, item)
    ordered = list(unique.values())[:max(1, min(rows * 8, 120))]
    web_items = [item for item in ordered if str(item.get("source", "")).startswith("Web discovery")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(extract_page_metadata, item["page"]): item for item in web_items[:6]}
        for future in as_completed(futures):
            item = futures[future]
            try:
                metadata = future.result()
                item.update(metadata)
                if metadata.get("technical_specs"):
                    item.setdefault("evidence", []).append(
                        "technical attributes extracted from publicly accessible page text"
                    )
            except (requests.RequestException, UnsafePageError, ValueError, OSError) as exc:
                item["extraction_status"] = "unavailable"
                item["extraction_note"] = str(exc)[:180]
    return ordered


def provider_status() -> dict[str, str]:
    return {
        "Internet Archive": "enabled",
        "TVmaze": "enabled",
        "TMDB": "enabled" if os.getenv("TMDB_API_KEY", "").strip() else "needs_api_key",
        "Brave web discovery": "enabled" if os.getenv("BRAVE_SEARCH_API_KEY", "").strip() else "needs_api_key",
    }
