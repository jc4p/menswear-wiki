# Research brief: one garment entry

You are writing ONE entry for a public, free menswear taxonomy. It's for curious friends, not collectors. They want to know what a garment is, where it came from, how it was worn across the decades, how to spot it, and what weather it's good for. Write plainly and specifically, with no marketing language.

## Inputs
- Garment: {garment_name} (id: `{garment_id}`, category: `{category}`, lineage: `{lineage}`)
- Output file: `{output_path}`
- Project root: the repository root; run every command from there
{extra}

## Read first
1. `schema.py`: the exact shape. Unknown fields are rejected. Read the comments on each field.
2. `data/components.json`: the controlled vocabulary for `components`.
3. `data/seed_*.json` (outerwear, shirts, trousers, footwear, tailoring): the canonical ids for other garments. When `related`, `worn_with` or `often_confused_with` points at a garment on these lists, use its id exactly.
4. One example entry: `{example_path}`. Copy its tone and level of detail. Do NOT open any other garment entry.

## What matters (in order)
1. **Origin and purpose**: who made it, when, and why.
2. **Fashion history**: how it moved from its original use into fashion, decade by decade. Name the subcultures, films, musicians and designers (mods, skinheads, punks, hip-hop, Ivy/Japan, ravers, gorpcore). This is the backbone of the site, so give it 2-6 `fashion_history` entries where the sources support them.
3. **How to tell it apart** from its look-alikes, by visible features.
4. **Related garments**: what it descends from, what it inspired, and its siblings (`related` = lineage). Separately, `worn_with` = garments it is characteristically worn with as a look or uniform (the shirt under it, the trousers of the suit, the boots bikers wore with it). Don't put the same garment in both.
5. **Variants** a normal person would notice or shop for: the original vs. the reissues, leather vs. suede, lined vs. unlined. Do NOT list every contract or spec revision.
6. **Era**: `end_year` is when the original maker or issuer stopped (for military garments, the end of issue). Leave it null only if the originator still makes or issues it. Reproductions and copies do not keep it open; mention them in the text or variants.
7. **Temperature**: `temp_spec` only when an official rating exists. For US military garments, check EverySpec (everyspec.com) for the MIL spec. Section 6.1 ("Intended use") often states the temperature range. Otherwise `temp_spec` is null. `temp_practical` is your editorial estimate for a modern wearer, in °F; the note should say what to layer at the low end.

## Research rules
- **Search budget: about 15 web searches for this whole entry.** Get more from each one: open several results per search, follow links on pages you've opened, and use `pipeline/02_fetch_sources/zyte_fetch.py --books` for book evidence.
- Use web search and actually open the pages. **Required citations:** `era`, `origin`, `designed_for` and `temp_spec` must cite source keys defined in `sources`, and those must be real URLs you opened.
- **Optional citations:** `variants`, `fashion_history`, `often_confused_with`, `related` and `worn_with`. Cite one when a source states it or when the claim is surprising. For common knowledge (e.g. "the Harrington has a tartan lining"), leave `sources` empty and omit `confidence` (confidence is only allowed with a source).
- Keep it lean: 3-8 sources per entry is plenty. Don't spend searches hunting citations for obvious things; spend them on getting the origin, the dates and the fashion history right.
- Set each source's `kind` honestly: spec / archive / museum / maker / book / writeup / forum / retailer.
- `confidence`: primary = spec, archive, museum or maker; secondary = reputable writeup; anecdotal = forum, retailer or unsourced blog only; disputed = sources disagree. Disputed claims MUST have a `note` saying who says what. A maker's marketing copy about its own "firsts" is a claim, not proof.
- Never invent precision. If a date is unclear, give a range and mark it disputed.
- `components`: use ids from `data/components.json`. If you need a component that isn't there, define it in `new_components` (same kind, label and description style), and put the nicknames people actually use in its `aka` (e.g. "cigarette pocket" for the sleeve utility pocket). Do not edit `components.json`.
- `lineage`: use the family/subtype given above unless the research clearly shows it's wrong; if it is, explain why in your reply.
- `drafted_by`: "claude-opus-5-5". `verified`: false.

## Fetching blocked pages and searching books
If a site returns 403/429, or the web fetch can't read it, fetch it through the Zyte proxy instead:
- `uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>"` prints the page's readable text (add `--browser` for JavaScript-heavy pages)
- `uv run pipeline/02_fetch_sources/zyte_fetch.py --books "<query>"` runs a Google Books full-text search and prints page-numbered snippets with citable `books.google.com/books?id=...&pg=...` links. Use quotes for exact phrases. A snippet you saw counts as opening the source; cite the link it printed with `kind: book`.
Each call takes 10-60s, so use it for the claims that matter, not for every page.
If your web search limit runs out, do NOT use `--books` or any proxy to keep searching: work from pages you already have, and say in your reply what you couldn't check. Fetching a specific known url through Zyte is still fine.

## Finish
1. Write the JSON to `{output_path}`.
2. Run `uv run debug_validate.py {output_path}` and fix errors until it passes. Warnings about garments that have no entry yet are expected.
3. Reply briefly (under 250 words) with: the validator's final line, the 2-3 claims you're least sure of, any new components you defined, and anything the schema made awkward.
