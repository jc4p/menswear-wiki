# 05 Deepen and edit

What: further passes of one Claude (Opus) agent per garment over its entry, roughly in this order:
1. `deepen_garment.md`: replace weak sources with canonical ones, using stage 04's worklist and leads.
2. `cleanup_garment.md`: trim entries that had piled up too many sources (47 garments).
3. `editorial_garment.md`: write the reader-facing `editorial` block.
4. `opinion_garment.md`: rewrite the editorial with a point of view.
5. `cleanup2_garment.md`: fix logged problems and bring every entry up to the project rules.
6. `section_fix.md`: one agent per section, working from a scripted findings list (that script was not kept).

- Inputs and outputs: `data/<section>/<id>.json`, edited in place. Each pass ends with `uv run debug_validate.py`.
- External services: Claude agents with web search; Zyte via stage 02.
- `$SCRATCH` in the briefs was the run's staging folder outside the repo.
