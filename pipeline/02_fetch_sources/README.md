# 02 Fetch sources

What: `zyte_fetch.py` fetches a page through the Zyte API and prints its readable text, for sites that block
direct fetches (Google Books, museums, newspapers, maker sites). `--books "<query>"` runs a Google Books
full-text search and prints citable snippet links. Every research agent in later stages used it as a tool.

- Inputs: a URL or a search query.
- Outputs: text on stdout. Agents saved cited pages as `data/_pages/` and `data/rules/_pages/` (not published).
- External service: Zyte API (paid). Needs `ZYTE_API_KEY` in the environment.

Run from the repo root: `uv run --env-file .env pipeline/02_fetch_sources/zyte_fetch.py "<url>"`.
