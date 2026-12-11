# 08 Locate parts

What: finds where each named part (and each lookalike tell) sits on the drawing, as normalised 0-1000 boxes,
markers and close-up crops shared by the line flat and the colour drawing.
1. `locate.py`: Gemini 4 Neon (high thinking, JSON schema) places every component per view; writes `work/<id>.json`
   plus a check sheet. It reuses saved answers in `work/raw/`, so `--sheets-only` rebuilds without model calls.
2. `refine.py` re-asks for tight boxes on line and edge parts (and `--lapels`); `mark.py` places parts listed in
   `marks.json` that the first pass left global; `alt.py` asks for other instances when two close-ups coincide.
3. `place_pending.py`: 9 parts added later, placed by eye (no model). `aspect_fix.py` re-cuts every crop at the
   site's 1.25:1 tile shape (no model). `debug_crop_rule.py` checks crops against the rule (offline).

- Inputs: `data/illustrations/<id>.png`, `data/illustrations/colour/<id>.png`, garment entries, `data/components.json`.
- Outputs: `work/`; the result was merged by a one-off data-move script (not kept) into `data/illustrations/<id>.json` as `positions`.
- External service: Google Gemini API (paid) for steps 1-2. Needs `GEMINI_API_KEY`. Run with `uv run --with scipy python ...`.
