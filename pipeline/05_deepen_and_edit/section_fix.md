# Post-cleanup fix pass: {SECTION}

Work in the repository root. You own ONLY the files in `data/{SECTION}/`. Never edit files in other sections, never edit `data/components.json`, never run `pipeline/03_research/merge_components.py`.

A per-garment cleanup pass just finished. A script then scanned all entries. Your findings list is at
`$SCRATCH/pp_{SECTION}.txt`. The pre-cleanup backup of every file is under `$SCRATCH/bak/data/`.

## Project rules (unchanged)
- Every factual claim needs a cited source; no "common knowledge". Max 15 sources per entry, every source cited.
- Dangling links (ids with no entry yet) are fine and must be kept.
- Plain words in our own voice: no staple, must-have, iconic, timeless, cult, legendary, "classic" as praise (quotes and source titles are fine).
- `worn_with`: items from other categories, each sourced. Don't point at made-up generic ids like `jeans`, `suit-jacket`, `band-tee`, `suit-trousers`: use an existing entry if the source fits (levis-501xx for generic jeans, with a note saying the source only says jeans), otherwise cut the item.
- If you change a fact that the `editorial` repeats, update the editorial to match.
- Validate each file you change with `uv run debug_validate.py data/{SECTION}/<id>.json` until it ends "1/1 valid".

## What to do, by finding type
1. **[unsourced link items]**: source the item (sources already in the entry, or the other garment's entry) or cut it.
2. **[removed links whose target HAS entry and the reverse side has it sourced]**: the cleanup cut a link from this entry, but the other entry keeps the same link with a source. Restore it here when you can cite a source for it (reuse the other entry's source if the 15 cap allows; otherwise you may drop a weaker source only if nothing else then loses its citation). If you can't fit a source, leave it cut and say so.
3. **[removed links whose target has NO entry]**: restore the link if a source supports it (check the backup for the old text and sources); these were cut only because the target had no entry, which is not a reason. Otherwise leave it.
4. **[nonstandard years/decades]**: fix values that aren't real ranges: "present" alone, "unclear-present", "modern", "pre-1953", "19th century-present", "1960s-70s"-style abbreviations (write "1960s-1970s"), trailing commentary ("; peak 1930s", "(reissued)", "Storm Rider name from 1953") which moves into the text/note. Use the dates the entry's sources support; if a start date is genuinely unknown, use the earliest dated source and say so in a note. Qualifiers like "late 1950s-1960s" or "c.1969" may stay if the source is that precise.
5. **[century->1900s conversions]**: the cleanup may have turned "19th century-present" into "1900s-present", which moves the start a century too late. For each listed entry, compare against the backup and fix any value where the 19th century became the 1900s without a source for the later date. (This list is a rough heuristic; most entries listed will be fine.)
6. **Logged notes** at the bottom of your findings file: act on the ones about files in your section.

## Reply
Under 150 words: per garment, what you changed; anything you couldn't fix and why.
