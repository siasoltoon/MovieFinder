from __future__ import annotations

import ipaddress
import json
import re
import socket
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import requests

TIMEOUT = (3.05, 7)
MAX_BYTES = 1_000_000
MAX_REDIRECTS = 3
USER_AGENT = "MovieFinder/0.4 (+https://github.com/siasoltoon/MovieFinder)"


class UnsafePageError(ValueError):
    """The URL or response is not safe/suitable for public-page extraction."""


def _validate_public_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafePageError("Only absolute HTTP(S) URLs are accepted.")
    if parsed.username or parsed.password:
        raise UnsafePageError("URLs containing credentials are rejected.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".localhost"):
        raise UnsafePageError("Local hostnames are not allowed.")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            records = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80),
                                         type=socket.SOCK_STREAM)
        except OSError as exc:
            raise UnsafePageError("Hostname could not be resolved.") from exc
        addresses = []
        for record in records:
            try:
                addresses.append(ipaddress.ip_address(record[4][0].split("%", 1)[0]))
            except ValueError as exc:
                raise UnsafePageError("Invalid DNS address.") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise UnsafePageError("Non-public or reserved IP addresses are not allowed.")
    return url


class _MetadataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.description = ""
        self.og_title = ""
        self.json_ld: list[dict] = []
        self.text_parts: list[str] = []
        self._in_title = False
        self._in_script = False
        self._script_type = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        if tag.lower() == "title":
            self._in_title = True
        elif tag.lower() == "meta":
            key = (values.get("name") or values.get("property") or "").lower()
            content = values.get("content", "").strip()
            if key in {"description", "og:description", "twitter:description"} and content and not self.description:
                self.description = content[:1000]
            if key == "og:title" and content:
                self.og_title = content[:300]
        elif tag.lower() == "script" and values.get("type", "").lower() == "application/ld+json":
            self._in_script = True
            self._script_type = "json"

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False
        elif tag.lower() == "script":
            self._in_script = False
            self._script_type = ""

    def handle_data(self, data: str) -> None:
        value = data.strip()
        if not value:
            return
        if self._in_title:
            self.title_parts.append(value)
        if self._in_script and self._script_type == "json":
            try:
                parsed = json.loads(data)
                candidates = parsed if isinstance(parsed, list) else [parsed]
                self.json_ld.extend(item for item in candidates if isinstance(item, dict))
            except (json.JSONDecodeError, TypeError):
                pass
        elif not self._in_script:
            self.text_parts.append(value)


def _flatten_json_ld(items: list[dict]) -> dict:
    output: dict = {}
    pending = list(items)
    while pending:
        item = pending.pop(0)
        if "@graph" in item and isinstance(item["@graph"], list):
            pending.extend(x for x in item["@graph"] if isinstance(x, dict))
        for key in ("name", "description", "datePublished", "dateCreated",
                    "duration", "contentRating", "encodingFormat", "inLanguage"):
            if key in item and key not in output:
                output[key] = item[key]
        if "video" in item and isinstance(item["video"], dict):
            pending.append(item["video"])
    return output


def _extract_technical_specs(text: str) -> dict:
    sample = text[:12000]
    patterns = {
        "resolution": r"(?i)\b(2160p|1440p|1080p|720p|576p|480p|4k|uhd)\b",
        "codec": r"(?i)\b(x265|h\.265|hevc|x264|h\.264|av1|vp9)\b",
        "size": r"(?i)\b(\d+(?:\.\d+)?\s*(?:gb|gib|mb|mib))\b",
        "subtitle": r"(?i)\b(soft.?sub|hard.?sub|hardsub|subtitle(?:s)?| زیرنویس)\b",
        "language": r"(?i)\b(persian|farsi|english|japanese|korean|dubbed|زبان فارسی)\b",
        "edition": r"(?i)\b(uncut|unrated|extended(?: edition)?|director.?s cut|theatrical)\b",
    }
    found = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, sample)
        if match:
            found[key] = match.group(1) if match.lastindex else match.group(0)
    return found


def _robots_allow(url: str, client: requests.Session) -> bool:
    parsed = urlparse(url)
    robots_url = parsed.scheme + "://" + parsed.netloc + "/robots.txt"
    _validate_public_url(robots_url)
    response = client.get(
        robots_url, headers={"User-Agent": USER_AGENT, "Accept": "text/plain"},
        timeout=TIMEOUT, allow_redirects=False, stream=True,
    )
    try:
        if response.status_code == 404:
            return True
        if response.status_code != 200:
            return False
        chunks = []
        total = 0
        for chunk in response.iter_content(8192):
            if not chunk:
                continue
            total += len(chunk)
            if total > 128_000:
                return False
            chunks.append(chunk)
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(b"".join(chunks).decode("utf-8", errors="replace").splitlines())
        return parser.can_fetch(USER_AGENT, url)
    finally:
        response.close()

def extract_page_metadata(url: str, *, session: requests.Session | None = None) -> dict:
    """Fetch a small public HTML page without following unvalidated redirects."""
    client = session or requests.Session()
    current = _validate_public_url(url)
    response = None
    try:
        for hop in range(MAX_REDIRECTS + 1):
            _validate_public_url(current)
            if not _robots_allow(current, client):
                raise UnsafePageError("robots.txt does not allow this page to be fetched.")
            response = client.get(
                current, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
                timeout=TIMEOUT, allow_redirects=False, stream=True,
            )
            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("Location")
                response.close()
                if not location or hop >= MAX_REDIRECTS:
                    raise UnsafePageError("Redirect limit reached or Location missing.")
                current = urljoin(current, location)
                continue
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                raise UnsafePageError("Only HTML pages are supported.")
            length = response.headers.get("Content-Length")
            if length and int(length) > MAX_BYTES:
                raise UnsafePageError("Page exceeds the extraction size limit.")
            chunks = []
            total = 0
            for chunk in response.iter_content(16384):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_BYTES:
                    raise UnsafePageError("Page exceeds the extraction size limit.")
                chunks.append(chunk)
            encoding = response.encoding or "utf-8"
            html = b"".join(chunks).decode(encoding, errors="replace")
            parser = _MetadataParser()
            parser.feed(html)
            json_ld = _flatten_json_ld(parser.json_ld)
            title = parser.og_title or " ".join(parser.title_parts).strip() or json_ld.get("name", "")
            description = parser.description or str(json_ld.get("description", ""))
            text = " ".join(parser.text_parts)
            return {
                "page_title": str(title)[:300],
                "page_description": str(description)[:1000],
                "metadata": json_ld,
                "technical_specs": _extract_technical_specs(text + " " + html[:12000]),
                "fetched_url": current,
                "extraction_status": "ok",
            }
        raise UnsafePageError("Redirect limit reached.")
    finally:
        if response is not None:
            response.close()
