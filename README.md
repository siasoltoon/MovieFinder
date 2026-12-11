# MovieFinder

Lightweight Persian (RTL) multi-source discovery for movies, TV series and anime. Built with FastAPI and Python, with a focus on low-resource computers.

## Search providers

- **Internet Archive** — public catalog search and public video-file metadata where exposed.
- **TVmaze** — public TV/show catalog search.
- **TMDB** — optional metadata search; configure \`TMDB_API_KEY\`.
- **Brave Search** — optional web discovery; configure \`BRAVE_SEARCH_API_KEY\`. Queries include known Iranian catalog domains: Filimo, Filmnet, Telewebion, Namasha, CinemaMarket and IMVBox, alongside general web results.

Provider failures are isolated. Providers requiring credentials are skipped when their environment variable is absent.

## Scope and access rules

MovieFinder searches public catalogs and publicly accessible pages. It is not a universal crawler and cannot guarantee that every website or title will be found. A domain being included in web search does not imply an official integration, partnership, or guaranteed indexing. Add new services through isolated source adapters and respect each service's terms.

The project does not bypass login, subscriptions, DRM, paywalls, geographic restrictions, or other access controls. Direct file URLs are shown only when the source exposes them publicly and lawfully. A filename/tag such as \`Uncut\`, \`Unrated\`, or \`Extended\` is not proof that a release is complete or authentic.

## Run locally (Python 3.12 recommended)

\`\`\`powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
\`\`\`

Open \`http://127.0.0.1:8000\`.

Optional environment variables (never commit their values):

\`\`\`powershell
$env:TMDB_API_KEY="your-tmdb-key"
$env:BRAVE_SEARCH_API_KEY="your-brave-search-key"
\`\`\`

## CLI search and TXT export

\`\`\`powershell
.\\.venv\\Scripts\\python.exe cli_search.py "The Matrix" --output output/results.txt
\`\`\`

The TXT file includes catalog result pages from all configured providers. Publicly exposed direct video-file URLs are included only for Internet Archive items.

## GitHub Actions

- **MovieFinder CI** runs compilation and automated tests on pushes and pull requests to \`main\`.
- **MovieFinder search** runs a batch search and uploads a TXT artifact (retained for seven days).
- **Temporary MovieFinder web preview** runs a temporary public tunnel for interactive testing. Anyone with the URL can access it while running; do not enter private data. The runner and URL disappear when the workflow ends.

For TMDB/Brave in Actions, add \`TMDB_API_KEY\` and/or \`BRAVE_SEARCH_API_KEY\` as repository Actions secrets and pass them through workflow \`env\`. Do not store keys in source files.

## Project handoff and progress tracking

**Always read [PROJECT_STATUS.md](PROJECT_STATUS.md) first** when continuing work in a new ChatGPT conversation. It records the implementation state, last verified tests, priorities, and exact continuation instructions. [CHANGELOG.md](CHANGELOG.md) records milestone changes. Update both after each meaningful milestone.

## Roadmap

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the detailed, current roadmap. The current build is an early multi-source prototype, not a finished product. Remaining work includes stronger title matching and ranking, movie/series/anime filters, seasons and episodes, quality/codec/subtitle metadata, evidence-based release tags, safe link checks, robust TXT/M3U export, history, security and persistent hosting.
