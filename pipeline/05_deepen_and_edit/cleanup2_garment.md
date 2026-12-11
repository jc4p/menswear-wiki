# Cleanup pass 2: fix one garment entry

The entry has been researched, deepened and given an editorial. Reviewers and the editorial writer logged problems with it. Fix them, and bring the entry up to the project rules below. Web search is allowed when you need a source; `uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>"` fetches pages that block you.

## Inputs
- Entry: `{path}` (edit this file only)
- Project root: the repository root; run every command from there. Read `schema.py` first, and `pipeline/05_deepen_and_edit/editorial_garment.md` for the editorial rules.
- Garment ids that exist: every file under `data/` except `components.json` and `data/gemini_checks/`.

## Problems logged for this entry
{notes}

## Rules
1. **Every factual claim needs a cited source. No "common knowledge".** For any claim whose note says common knowledge, uncited or unverified, and any variant, relation, confusion or worn_with item with an empty `sources` list that states a fact: find a source, or cut the claim. A `how_to_tell_apart` that only describes visible differences already sourced elsewhere in the entry may cite those sources.
2. **Fix each logged problem above that is about this entry**: correct it, source it, or cut it. If a problem is really in another entry, don't touch that file; mention it in your reply.
3. **worn_with**: give 3-6 items. Each is a garment from another category that is characteristically worn with this one (a look, not lineage), preferring ids that exist in `data/`. The `note` says who wore them together and when, and the item cites a source. Keep existing good items.
4. **notable_makers**: keep a maker only if a source in the entry names it as making this garment. Add a source if you can find one quickly; otherwise drop the maker.
5. **aka**: only other names for this type of garment. Remove model names and brand names that name one product, unless a source shows the brand name is used for the type in general.
6. **Plain words**: no "staple", "must-have", "iconic", "timeless", "essential", "cult", "legendary", "classic" as praise, or similar marketing words in our own voice. A quote attributed to a source may stay.
7. **Formats**: `decades` like "1960s", "1960s-1970s", "1968-1972"; variant `years` like "1950s-present". Fix malformed values such as "2012-2010s".
8. **Components**: you may swap a component id for a better-fitting existing one from `data/components.json`, or remove one nothing supports. Do NOT edit `data/components.json`. If a component's shared description is wrong or too narrow, write the fix as a few lines to `{fixes_dir}/{id}.md` (component id, what is wrong, suggested description).
9. **Sources**: at most 15, and every listed source must be cited somewhere.
10. **Editorial**: if you change or cut a fact that the editorial states, update the editorial to match (same rules: citations only in the lede, `[[id]]` links anywhere). Don't otherwise rewrite it.
11. Edit only `{path}`. Don't run `pipeline/03_research/merge_components.py`.
12. Run `uv run debug_validate.py {path}` until it ends `1/1 valid`.

- **Garments with no entry yet**: relations, confusions and worn_with items may point at ids that have no file (the site shows them as plain text). Keep them. A logged "X has no entry" is not a problem to fix here.

## Reply (under 120 words)
What you fixed, what you cut, the worn_with count, any problems that belong to other entries, and the validator's last line.
