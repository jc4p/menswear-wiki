# 06 Draw flats

What: `draw_flats.py` draws a black-and-white technical flat of each garment with Nano Banana 3, from the
entry's own data (summary, length, component descriptions). Long coats get a crude proportion sketch so the
sleeve-to-hem ratio comes out right. Claude agents then reviewed batches against the entry
(`review_flats.md`), fixing drawings with `edit`/`redo` until they could mark them `approved`.

- Inputs: `data/<section>/<id>.json`, `data/components.json`.
- Outputs: `data/illustrations/<id>.png` and its sidecar `<id>.json` (draw_as, edits, status, notes).
  Earlier versions go to `data/illustrations/_history/` (not published).
- External service: Google Gemini API, image model `gemini-nano-banana-3` (paid). Needs `GEMINI_API_KEY`.

`uv run --env-file .env pipeline/06_draw_flats/draw_flats.py gen [ids...] [--dry-run]`
