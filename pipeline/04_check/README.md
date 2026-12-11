# 04 Check weak claims

What: `weak_claims.py` lists the claims in an entry that rest on weak evidence (anecdotal or disputed
confidence, only forum/retailer sources, or unsourced fashion history). `gemini_check.py` sends those claims
to Gemini 4 Neon (medium thinking) with Google Search grounding and saves verdicts and evidence URLs as leads.
Nothing here edits garment entries; the deepen agents in stage 05 had to open every URL themselves.

- Inputs: `data/<section>/<id>.json`.
- Outputs: `data/gemini_checks/<id>.json`.
- External service: Google Gemini API (paid). Needs `GEMINI_API_KEY` in the environment.

`uv run pipeline/04_check/weak_claims.py [ids...]` (offline)
`uv run --env-file .env pipeline/04_check/gemini_check.py [ids...] [--dry-run]`
