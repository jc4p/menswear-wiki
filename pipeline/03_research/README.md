# 03 Research

What: one Claude (Opus) agent per seed garment filled `schema.py`'s `Garment` model from web research,
following `research_garment.md` (the template; `{...}` fields are filled per garment). Agents could propose
new parts as `new_components`; `merge_components.py` then promoted them into the shared vocabulary.

- Inputs: `data/seed_*.json`, `schema.py`, `data/components.json`.
- Outputs: `data/<section>/<id>.json`, updated `data/components.json`.
- External services: Claude agents with web search; Zyte via stage 02.
- Check: `uv run debug_validate.py data/<section>/<id>.json` (stays at the repo root).

`uv run pipeline/03_research/merge_components.py [--rename old=new ...] [--dry-run]`
