# MovieFinder

Lightweight Persian (RTL) movie, series and anime discovery. The goal is to search the indexed public web automatically for each title, not require the user to maintain a list of websites.

## How discovery works

For each title, MovieFinder runs several title-specific web searches through the configured web search provider. Queries cover global streaming availability, official viewing/rental options, Persian-language pages, public-domain/open-licence sources, and release/version information. Results from any indexed domain can appear; Iranian services are examples, not an allowlist or a manually maintained source catalogue.

Current metadata providers:
- **Internet Archive** — public catalogue and exposed file metadata.
- **TVmaze** — public TV/show catalogue.
- **TMDB** — optional metadata provider; configure `TMDB_API_KEY`.
- **Brave Search** — optional broad web discovery provider; configure `BRAVE_SEARCH_API_KEY`.

The six highest-ranked web pages per search are optionally fetched with short timeouts and a 1 MB response cap. The extractor reads HTML title/description, Open Graph fields, JSON-LD metadata, and simple technical hints (resolution, codec, file size, language, subtitles, and edition). It checks each host's `robots.txt` before fetching and rejects private/local IP destinations, unsafe redirects, non-HTML content, and oversized pages. Extraction is best-effort; unavailable pages remain listed as source links.

The web discovery result includes cautious labels:
- Access model: `possibly_free`, `subscription_or_paid`, or `unknown`.
- Version claim: `uncensored_claim`, `censored_claim`, or `unknown`.
- Evidence text explaining which snippet terms triggered the label.

These are discovery hints, not verified facts. A search snippet cannot prove a site is free, that a file is actually uncensored, or that a download is authorized. The user must be shown the source page and evidence. Direct media-file URLs are currently extracted only from Internet Archive public metadata when an explicit allowlisted open licence/public-domain marker is present (CC0, Public Domain Mark, CC BY, or CC BY-SA). Items without a recognized licence can still be inspected, but their direct file URLs are withheld.

## Important limits

No search engine indexes every website or every page. Some sites block crawlers, require login, are not indexed, or expose catalog data only through licensed partner APIs. MovieFinder therefore searches broadly across the configured provider's public index; it cannot truthfully promise “all websites”.

The project does not bypass login, subscriptions, DRM, paywalls, geographic restrictions, or other access controls. It only provides direct file URLs where the source exposes them publicly and lawfully. A page saying “free” is not proof of permission to download or redistribute copyrighted content. Uncut/Unrated/Extended tags are claims until independently verified against reliable edition/runtime metadata.

## Run locally (Python 3.12 recommended)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

Optional environment variables (never commit their values):

```powershell
$env:TMDB_API_KEY="your-tmdb-key"
$env:BRAVE_SEARCH_API_KEY="your-brave-search-key"
```

## CLI and GitHub Actions

```powershell
.\.venv\Scripts\python.exe cli_search.py "The Matrix" --output output/results.txt
```

GitHub Actions can run batch search and upload a TXT artifact. A separate temporary preview workflow is for short-lived interactive testing; its public URL is accessible to anyone who has it and disappears when the job ends. Do not enter private data.

## Project handoff

Read [PROJECT_STATUS.md](PROJECT_STATUS.md) first when continuing in a new ChatGPT conversation. [CHANGELOG.md](CHANGELOG.md) records milestone changes. Update both after every meaningful implementation milestone.
