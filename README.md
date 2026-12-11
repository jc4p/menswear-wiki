# menswear.wiki

The data, drawings, pipeline and site behind [menswear.wiki](https://menswear.wiki): a sourced reference to 221 classic menswear garments, what their details are for, and how to wear and buy them.

## What's here

| Path | What |
|---|---|
| `data/<section>/<id>.json` | 221 garments: outerwear 61, footwear 47, trousers 46, shirts 42, tailoring 25. Each has its history, construction details, variants, temperature range, fit, what it's worn with, lookalikes, makers and sources. |
| `data/components.json` | 622 construction details (collars, pockets, closures, welts…) that the garments link to. |
| `data/rules/` | 73 fit checks, 72 etiquette rules, alterations by section, 5 section primers, 9 detail guides, and 241 sources. |
| `data/illustrations/` | Three drawings per garment, 1344×756 transparent PNG: `<id>.png` (line flat), `shaded/<id>.png` (graphite), `colour/<id>.png`. `<id>.json` holds part positions for the markers and close-ups. |
| `schema.py` | Pydantic models for everything in `data/`. |
| `debug_validate.py` | Validates all data against the schema and cross-references: `uv run python debug_validate.py` |
| `pipeline/` | How the data and drawings were made, stage by stage. Each stage has its own README. |
| `site/` | The Astro site. |

Every factual claim in a garment file points to a source in its `sources` list, usually with a short supporting quote. Copies of the source pages were saved while checking quotes; they are third-party text and aren't included.

## The site

```sh
cd site
bun install
bun run dev      # local dev server
bun run build    # derive images, share cards, astro build, pagefind index
```

The site crops its hero and close-up images from the colour drawings. In production these come from 4× upscales (`site/scripts/upscale/`, needs a CUDA GPU). Without them, the build uses the original drawings.

## How it was made

- **Research:** Claude agents researched each garment against the schema (`pipeline/03_research`, `05_deepen_and_edit`), working from pages fetched with [Zyte](https://www.zyte.com/) (`02_fetch_sources`).
- **Checks:** claims were cross-checked with Gemini plus search grounding (`04_check`).
- **Drawings:** Google's Nano Banana image model drew the line flats from each garment's details. It then restyled each flat into the graphite and colour versions, kept pixel-aligned (`06`, `07`). Part positions were located and checked afterwards (`08`).
- **Images:** the published drawings are compressed with pngquant and oxipng (`12_compress_images`).

The pipeline scripts are kept as they were run, with paths cleaned up. Some paid stages need `GEMINI_API_KEY` or `ZYTE_API_KEY` in `.env`, run as `uv run --env-file .env …`.

## Licence

- Code: [MIT](LICENSE).
- Data and drawings (`data/`): [CC BY 4.0](LICENSE-DATA). Use them for anything, with credit to menswear.wiki and a link.
