# MovieFinder

Lightweight movie, TV series and anime discovery project. The current repository contains an early, deliberately small starter implementation; it is not yet the final multi-source search engine.

## Current capabilities

- Persian right-to-left web interface powered by FastAPI.
- Basic title search against the Internet Archive public catalog.
- Listing video files exposed by an item's public metadata endpoint.
- Command-line search with TXT export for IDM-friendly link lists.
- Manual GitHub Actions workflow to run a search and publish its TXT output as a short-lived artifact.
- Health endpoint at `/health`.

## Legal and access boundaries

MovieFinder is intended to discover media that is publicly accessible and legally offered by its source. It does not bypass DRM, paywalls, authentication, or access controls, and it must not be used to obtain unauthorized copies of copyrighted works. A filename or tag such as `Uncut`, `Unrated`, or `Extended` is only metadata and does not prove that a release is complete or authentic.

## Run locally (Python 3.12 recommended)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

## Run a CLI search

```powershell
.\.venv\Scripts\python.exe cli_search.py "Night of the Living Dead" --output output/results.txt
```

## GitHub Actions search

1. Open the repository's **Actions** tab.
2. Select **MovieFinder search**.
3. Choose **Run workflow** and enter a title.
4. When the run finishes, download the `moviefinder-...` artifact from that run.

Artifacts are temporary and retained for seven days. GitHub-hosted Actions runners are ephemeral; they do not provide a persistent web server after a workflow ends.

## Automated checks

The `MovieFinder CI` workflow runs on pushes and pull requests targeting `main`. It compiles the Python modules and runs the API smoke tests with pytest.

## Temporary interactive web preview

1. Open **Actions** and select **Temporary MovieFinder web preview**.
2. Select **Run workflow** and choose a duration from 5 to 30 minutes.
3. Open the completed startup step or the workflow run summary to find the temporary `trycloudflare.com` URL.
4. Open the URL in a browser to test the current web interface. Cancel the workflow to stop it early.

**Security note:** this quick tunnel creates a public URL with no login. Anyone who has the URL can use the preview while it is running. Do not enter private information, and do not use this workflow with secrets or private data. The runner and public URL disappear when the workflow ends.

## Repository structure

```text
.
├── .github/workflows/search.yml
├── app.py
├── cli_search.py
├── requirements.txt
├── output/.gitkeep
└── README.md
```

## Planned development

1. Improve title matching and relevance ranking; distinguish movies, TV series, and anime.
2. Add more legal/public metadata catalogs and source adapters.
3. Add structured metadata (year, alternate titles, seasons/episodes, quality, codec, subtitles, and release tags) with source evidence.
4. Add result deduplication and safe link availability checks.
5. Add advanced filters and TXT/M3U exports.
6. Add automated tests, CI checks, and an explicitly temporary web-preview workflow for interactive testing.

The current Internet Archive integration is a prototype and may return incomplete or irrelevant catalog matches. No completeness or availability guarantee is made.
