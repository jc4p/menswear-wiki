# 09 Page copy

What: Claude (Opus) agents, in section batches, wrote the short page copy for each garment (hero lines, anatomy
picks, fit points, wearing slots, outfit, lookalike tells), following `page_copy_brief.md`. The rule is to
restate only what the entry already says. A deterministic checker tested numbers, ids, drawing status and word
limits, and a Gemini 4 Neon source check flagged anything the entry did not support.

- Inputs: garment entries, `data/illustrations/<id>.json` positions (which parts are drawn), the colour drawings.
- Outputs: `editorial.page` in `data/<section>/<id>.json`, and `data/data_gaps.json`.
- External services: Claude agents; Google Gemini API (paid) for the source check.
- Only the brief survives here. The staging tools it names (`check_page.py`, `neon_check.py`, `write_pages.py`,
  `schema_additions.py`) were written against a staging schema that was later merged into `schema.py`.
