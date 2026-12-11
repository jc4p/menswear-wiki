# Research brief: sourced reference rules for menswear.wiki

menswear.wiki is a free reference to 217 classic menswear garments. We are adding reusable "rules" that garment pages inherit through their components: in-store checks, what a tailor/cobbler can fix, "in practice" etiquette, short component guides, and one primer per section.

Project (READ-ONLY, never write there): the repository root
Write ONLY under: $SCRATCH/newdata/rules/

Reference files:
- _ref/components_by_kind.txt — every component id, its kind, how many garments use it (and which), and its description. Use these exact ids in applies_to.
- _ref/garments.txt — section, garment id, category, flat component list for all 217 garments.

## Hard rules
1. Every factual claim needs a real source you actually fetched in this session. No "common knowledge". If you cannot source a rule, drop it and list it under "gaps" in your draft.
2. Good sources: tailoring/shoemaking manuals and books (Google Books snippets are OK), maker/brand technical or care pages (Alden, Crockett & Jones, Allen Edmonds, Barbour, Alpha Industries, Brooks Brothers, Proper Cloth, Anderson & Sheppard, Henry Poole...), reputable menswear publications (Permanent Style, Put This On, Die, Workwear!, Heddels, Gentleman's Gazette, The Rake, Esquire, GQ, Ivy Style, Styleforum only as last resort = confidence "anecdotal"), cobbler/tailor trade sites.
3. For every source record: key (lowercase-kebab), kind (one of: spec, archive, museum, maker, book, writeup, forum, retailer), title, url, publisher, and per rule a SHORT VERBATIM quote (one or two sentences, copied exactly from the fetched text) that supports the rule. Do not paraphrase inside the quote field.
4. Save the readable text of every page you cite to `_pages/<source-key>.txt` (overwrite OK). The lead will grep your quotes against these files; any quote not found verbatim will be deleted along with its rule.
5. Wording: plain, direct, reader-facing. Calm and principle-based ("usually", "most tailors", "the convention is"), never absolutist ("never ever", "a relic", "always wrong"), never forum-opinion style. Explain why when the source does. No em dashes needed; avoid marketing tone.
6. confidence per rule: primary (maker's own technical/care page, spec, book by a tailor/shoemaker), secondary (reputable publication), anecdotal (forum/retailer copy only), disputed (sources disagree; then add a `note` saying who says what).

## How to fetch
- `uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>" --max-chars 30000 > $SCRATCH/newdata/rules/_pages/<key>.txt` (works through bot blocks; add `--browser` for JS-heavy sites).
- `uv run pipeline/02_fetch_sources/zyte_fetch.py --books "<query>"` gives Google Books full-text snippets (cite the book with kind "book" and the books.google URL the tool prints).
- Plain `curl -sL` is fine for sites that allow it. Use the WebSearch tool to find pages. Do not guess URLs and cite them unfetched.

## Output: write `_drafts/<your-section>.json`
```json
{
  "section": "tailoring",
  "sources": [{"key": "...", "kind": "maker", "title": "...", "url": "https://...", "publisher": "..."}],
  "checks": [{
     "id": "jacket-shoulder-arms-raised",
     "applies_to": {"components": ["natural-shoulder", "padded-shoulder"], "sections": ["tailoring"]},
     "kind": "fit" | "quality",
     "instruction": "<=25 words, imperative, what to do in the shop",
     "good": "<=30 words, what good looks like / what a bad result means",
     "sources": ["key"], "confidence": "secondary", "note": null,
     "evidence": [{"source": "key", "quote": "verbatim"}]
  }],
  "alterations": {"easy": [ALT], "at_cost": [ALT], "cannot": [ALT]},   // ALT = {"part": "Sleeve length", "note": "<=20 words", "applies_to": {...}, "sources", "confidence", "evidence"}
  "etiquette": [{"id", "applies_to", "rule": "<=30 words", "why": "<=30 words or null", "sources", "confidence", "note", "evidence"}],
  "guides": [{"id", "title", "components": ["ids, in comparison order"], "body": "150-250 words", "drawings": ["one line each: what the comparison drawing shows"], "sources", "confidence", "evidence"}],
  "primer": {"section": "...", "text": "~100 words: how to think about this category", "sources", "evidence"},
  "gaps": ["rule you wanted but could not source, and why"]
}
```
applies_to: `components` = exact component ids from _ref/components_by_kind.txt; `sections` = any of outerwear, tailoring, shirts, trousers, footwear (use when the rule is category-wide). Either list may be empty but not both.

Priority sample garments (make sure the rules reach them through their components or section): ma-1 (outerwear), penny-loafer (footwear), navy-blazer (tailoring), brooks-brothers-ocbd (shirts), army-khaki-chinos (trousers).

Budget: aim for quality over count. Stop when your section's list is covered; don't pad.

## ROUND 2: etiquette top-up (care and wearing rules)
Output file: `_drafts/etiq2_<your-tag>.json` = `{"sources": [...same shape...], "etiquette": [ {"id", "section", "rule" (<=30 words), "why" (<=30 words or null), "applies_to", "sources", "confidence", "note", "evidence"} ], "gaps": [...]}`.
applies_to is now `{"sections": [...], "components": [...], "garments": [...], "exclude": [...]}` with this meaning: a garment gets the rule if it is in `garments`, OR it is in one of `sections` AND (components is empty OR it uses at least one listed component); never if in `exclude`. So `sections` is required unless you list garments explicitly; components narrow inside those sections.
Existing rules are in etiquette.json (read it; don't duplicate them). Source keys must not clash with existing keys in sources.json unless it is the same URL. Same verification: every quote must be found verbatim in `_pages/<key>.txt`; run a check yourself before finishing.
Care rules count: washing, drying, storing, re-proofing, wearing conventions. Prefer maker care pages (they are "primary").
