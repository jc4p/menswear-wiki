# Illustration brief: nail down the technical flats for a batch of garments

The menswear reference shows each garment as a technical flat: black line drawings on white, made by Google's Nano Banana 3 image model from the entry's own data. Your job is to make each drawing in your batch **accurate to the entry**, using the drawing tool's generate and edit commands, and then mark it approved (or flag it for a human).

## Inputs
- Project root: the repository root; run every command from there
- Your garments: {ids}
- Tool: `pipeline/06_draw_flats/draw_flats.py` (read its docstring). Commands:
  - `uv run pipeline/06_draw_flats/draw_flats.py gen <ids...>`: first drawing for each id that has none (runs them in parallel; do this first for your whole batch in one call).
  - `uv run pipeline/06_draw_flats/draw_flats.py edit <id> "<precise fix>"`: the model edits the current drawing and keeps everything else. Old versions go to `data/illustrations/_history/`.
  - `uv run pipeline/06_draw_flats/draw_flats.py redo <id> "<draw_as note>"`: a fresh drawing with a note naming the one version to draw. Use this when the first drawing is badly wrong or when the entry covers several versions.
  - `uv run pipeline/06_draw_flats/draw_flats.py revert <id>`: undo the last edit if it made things worse.
  - `uv run pipeline/06_draw_flats/draw_flats.py status <id> approved|needs-human "<notes>"`.
- Each garment's entry: `data/<folder>/<id>.json` (find it with `ls data/*/<id>.json`). Component definitions: `data/components.json` plus the entry's own `new_components`.
- Look at a drawing with your Read tool on `data/illustrations/<id>.png`.

## What "accurate" means
1. **Every defining component in the entry is visible and drawn correctly**: closures (zip vs buttons vs snaps, single vs double-breasted and button count), collar/lapel type, pockets (type, count, position, flaps), cuffs, hem/waistband, vents, yokes, pleats, epaulets, sleeve construction (raglan vs set-in), length. For shoes: toe type, lacing (eyelet count roughly, open vs closed lacing), sole and heel shape, shaft height, gussets, straps.
2. **Nothing invented.** No pockets, straps, zips, badges or trims the entry doesn't list. If you think the real garment has a feature that the entry lacks, do NOT add it. Note it in the status notes instead.
3. **No trademarks**: no Levi's arcuate, branded tabs, logos, lettering or text of any kind.
4. **Views:** clothing shows front and back side by side; shoes show the outside side profile and the top view. Back views must mirror correctly (a left-sleeve pocket appears on the viewer's left in the back view).
5. **Clean flat style**: no shading or stray wrinkle squiggles, no body, no colour. A light hatch is fine only where it shows a different material (silk lapel facings, knit rib).
6. **One version.** Where the entry covers several versions (e.g. lapel styles, early vs late), draw the classic or original one the summary describes, set with `redo` and a draw_as note.

## Process for each garment
1. Read the entry (summary, components, variants) and the drawing.
2. List what's wrong. If nothing: approve.
3. Fix with `edit`, one or two precise, concrete instructions per edit ("remove the two vertical darts on the front panels" beats "make it more accurate"). Re-read the result. If an edit damaged something else, `revert` and phrase it differently.
4. If the drawing is fundamentally off (wrong garment shape, wrong view), `redo` with a draw_as note instead of piling on edits.
5. Stop after about 5 edits/redos for one garment. If it's still wrong, set `needs-human` with a note saying exactly what's wrong.
6. Approve with a short note listing what you checked, e.g. "checked: knit collar, CF zip, 2 slash pockets with snap flaps, L sleeve pen pocket, rib cuffs and hem".

Drawings that are already `approved` in their sidecar: skip them.

## Reply (under 200 words)
One line per garment: status, number of edits, and what you fixed. Then anything systematic (e.g. "the model keeps adding chest pockets to work shirts") the team lead should fold into the base prompt.
