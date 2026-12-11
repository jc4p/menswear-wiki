# Fit/alteration/etiquette rule research: brief for each research agent

Project: menswear.wiki, a free reference to 217 classic menswear garments. Garment pages inherit reusable sourced rules: in-store checks, what a tailor/cobbler can fix, and wearing/care etiquette. You are filling specific gaps the first research pass could not source.

## Where to write
- The repository is READ-ONLY. Never write there.
- newdata/rules/ is READ-ONLY for you too.
- Write ONLY: `$SCRATCH/fitrules/_work/<tag>.json` (your draft) and `$SCRATCH/fitrules/_pages/<source-key>.txt` (page text).

## Read first
- `newdata/rules/checks.json`, `alterations.json`, `etiquette.json`: the exact shape and tone of existing rules. Don't duplicate them.
- `newdata/rules/sources.json`: existing source keys. Reuse a key only for the SAME url (then `cp newdata/rules/_pages/<key>.txt fitrules/_pages/` and re-include the source record in your draft). New keys must not clash.
- `newdata/rules/_ref/components_by_kind.txt` (exact component ids) and `_ref/garments.txt` (garment ids + their components).
- `newdata/rules/GAPS.md`: why each item was unsourced last time (what was already tried).
(paths relative to $SCRATCH/)

## Sources
- Every rule needs a page you actually fetched this session, with a SHORT VERBATIM quote (one or two sentences, copied exactly from the saved text, including curly quotes/apostrophes as they appear in the file). Never paraphrase inside `quote`.
- Good: makers' own technical/care/repair pages, tailors' and cobblers' own pages, regulations and official dress codes (navy uniform regs, Royal Ascot, Debrett's), books (Google Books snippets OK), museums, textile research (e.g. Cotton Incorporated), reputable publications (Permanent Style, Put This On, Die Workwear, Heddels, Gentleman's Gazette, The Rake, Esquire, GQ, Ivy Style, The Black Tie Guide).
- Weak: retailer blogs, forums. If an item only has retailer/forum support, DO NOT stage it as a rule; put it in `unsourced` with the best URLs and quotes you found.
- confidence: primary (maker's own technical/care/repair page, regulation, book by a tailor/shoemaker), secondary (reputable publication), disputed (sources disagree; `note` says who says what, e.g. "Gentleman's Gazette allows X; Proper Cloth says Y."). Don't use anecdotal; such items go to `unsourced`.

## How to fetch and save
- Find pages with WebSearch. Fetch and save with:
  `uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>" --max-chars 60000 > $SCRATCH/fitrules/_pages/<key>.txt`
  Add `--browser` for JS-heavy pages (if the plain fetch has no article text). `uv run pipeline/02_fetch_sources/zyte_fetch.py --books "<query>"` gives Google Books full-text snippets; save that output as the page for a book source (kind "book", url = the books.google link it prints).
- Copy quotes FROM the saved file (grep it), not from WebFetch summaries: WebFetch paraphrases.
- Do not guess URLs or cite pages you did not save.

## Draft shape: `_work/<tag>.json`
```json
{
  "sources": [{"key": "kebab-key", "kind": "maker|writeup|book|spec|archive|museum|retailer|forum", "title": "...", "url": "https://...", "publisher": "..."}],
  "checks": [{
    "id": "kebab-id", "section": "tailoring", "kind": "fit|quality",
    "instruction": "<=25 words, imperative, what to do in the shop",
    "good": "<=30 words: what good looks like, what a bad result means",
    "applies_to": {"sections": [], "components": [], "garments": [], "exclude": []},
    "sources": ["key"], "confidence": "secondary", "note": null,
    "evidence": [{"source": "key", "quote": "verbatim"}]
  }],
  "alterations": {"easy": [ALT], "at_cost": [ALT], "cannot": [ALT]},
  "etiquette": [{
    "id": "...", "section": "...", "rule": "<=30 words", "why": "<=30 words or null",
    "applies_to": {...}, "sources": [...], "confidence": "...", "note": null, "evidence": [...]
  }],
  "unsourced": [{"item": "what was wanted", "best_found": [{"url": "...", "kind": "retailer|forum|...", "quote": "..."}], "why_not": "one line"}]
}
```
ALT = `{"id": "<section>-<kebab-part>", "section": "...", "part": "Short part name", "text": "<=25 words", "applies_to": {...}, "sources": [...], "confidence": "...", "note": null, "evidence": [...]}`

applies_to meaning: a garment gets the rule if it is in `garments`, OR it is in one of `sections` AND (components empty OR it uses at least one listed component); never if in `exclude`. Use exact ids only. Never invent ids. `sources` must equal the set of evidence sources.

## Wording
Plain, direct, reader-facing. Calm and principle-based ("usually", "most tailors", "the convention is"), never absolutist or forum-voiced. Explain why when the source does. No ids, no methodology, no em dashes, no marketing tone. Don't imply a classic garment is dead or a relic.

## Before finishing
Run `python3 $SCRATCH/fitrules/verify.py $SCRATCH/fitrules/_work/<tag>.json` and fix every error (it checks quotes by exact match, ids, shapes). Then reply in under 120 words: rules staged, items left unsourced.
