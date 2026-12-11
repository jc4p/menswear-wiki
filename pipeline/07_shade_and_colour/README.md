# 07 Shade and colour

What: each approved line flat becomes a graphite-shaded drawing, then a colour drawing, both pixel-aligned with it.
- `pipeline.py graphite`: restyles the flat with `STYLE_SHADED_WHITE.txt`. `pipeline.py colour`: colours the
  graphite from the garment's spec in `COLOUR_SPECS_ALL.json`. `pipeline.py cut`: transparent cutouts via `cutout.py`.
- Colour specs were written from each entry's own colour words (each spec's `sources` quote them); gaps were researched with
  `colour_sources_brief.md`. The final spec text and its sources are in each sidecar's `colour_spec`.
- Checks: `triples.py` stacks flat/graphite/colour; Claude agents judged each with `check_brief.md`; failures were
  re-rolled (`pipeline.py fix`), a few too-light colours darkened with `curves.py`, and a few late fixes made by
  marking up a drawing in red and running `apply_markup.py`.
- `shade.py` + `STYLE_SHADED.txt` are the 7-garment experiment that chose restyling the flat over redrawing it.

- Inputs: `data/illustrations/<id>.png`. Outputs: white-background graphite and colour in `work/` here; their
  transparent cutouts in `data/illustrations/shaded/<id>.png` and `data/illustrations/colour/<id>.png`.
- External service: Google Gemini API, `gemini-nano-banana-3` (paid). Needs `GEMINI_API_KEY`; cutout, curves and triples are offline.
