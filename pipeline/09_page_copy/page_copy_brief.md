# Brief: write Field Guide page copy for a batch of garments

You write the page copy for menswear.wiki garment pages. One file per garment: `newdata/<id>.page.json`. You restate only what each garment's entry already says. Then you pass two checks, a script and a Gemini source check.

Paths: `NEW=$SCRATCH/newdata`; `REPO` is the repository root. Project data (READ-ONLY, never write there): `$REPO/data/`.

## Read first
- `$NEW/schema_additions.py`: every field, its word limit and comments; the slot vocabulary (`SLOTS`) and types (`TYPES`).
- Worked examples, all passing both checks: `$NEW/src/pages_a.py` (ma-1, penny-loafer) and `$NEW/src/pages_b.py` (navy-blazer, brooks-brothers-ocbd, army-khaki-chinos). Copy their voice and density.

## Per garment
1. `python3 $NEW/src/show.py <id>`: the full entry (summary, era, origin, components, variants, fashion_history, lookalikes, editorial).
2. `python3 $NEW/src/parts.py <id> <lookalike ids...>`: each component's status on the drawing:
   - **local**: drawn with a marker.
   - **global**: covers the whole garment, such as cloth, rise or leg shape.
   - **not_visible**: a listed alternative that isn't drawn.
3. Optionally look at the drawing (Read `data/illustrations/<id>.png`, or the colour one at `data/illustrations/colour/<id>.png`).
4. Write the garment into your batch module `$NEW/src/batch_<BATCH>.py`. Start it with `from pages_a import A, F, S, H, L, W`, then `PAGES = {}` and one `PAGES["<id>"] = {...}` per garment, same structure as the examples. Then run:
   - `python3 $NEW/src/write_pages.py batch_<BATCH>` (schema and word limits)
   - `cd $NEW && python3 check_page.py <your ids>` (numbers, ids, drawing status, swatches, outfit)
   Fix until clean.

## Rules
- **Restate, don't add.** Every fact, date, name, number, cause or recommendation must already be in that garment's entry. That includes the summary, era, origin, designed_for, temp_practical, editorial (lede/fit/wearing/keep/fine_to_change/no_longer), variants, fashion_history, often_confused_with and component descriptions. Opinions come only from the editorial fields. Keep hedges ("supposedly", "by one account", "often", "usually"). Don't merge two separate events into one.
- **Dates exactly as the data has them.** No decade turned into a year, and no year where the data gives a decade. If `era.confidence` is "disputed", write the era start year as "c. 1954" wherever it appears; the checker enforces this. If `era.end_year` is set, the garment did NOT run "to today": say what the data says (e.g. "spec cancelled in 2023").
- **Numbers:** any number not in the entry fails the check. Don't write °C; the site converts.
- **anatomy:** 2–6 parts, in display order, **only `local` parts**. Never `global` parts (cloth, rise, leg shape, pull-on): they get no marker or close-up. Prefer the parts that tell this garment apart over generic ones (button front, belt loops, centre zip). Use generic parts only to fill up when there are few distinctive ones. `label` ≤ 4 words, garment-specific. `note` ≤ 18 words of practical, entry-backed detail, not a copy of the generic component description when the entry says something more specific.
- **inside:** 0–3 parts that live inside or are hidden: linings, construction, a hidden fly. Any status.
- **fit_points:** 2–3 callouts ≤ 5 words, only what `editorial.fit` states. `component_id` must be a `local` part of this garment, or `None` (a free point).
- **wearing_slots:** 4–6 rows from `SLOTS[section]`, plus at most one garment-specific free slot. `works` ≤ 30 words and `avoid` ≤ 25 words, restating `editorial.wearing` (and fit/summary). Use `[[garment-id]]` links only to garments that exist.
- **outfit:** 2–3 other garment ids, taken only from this entry's `worn_with` or the `[[links]]` in `editorial.wearing`. Together with this garment they must make a whole outfit: a top or outer layer, a bottom and shoes. Suits count as outer + bottom. Pick the coherent "easy first outfit" the wearing text describes.
- **Hero openers** (15–35 words each):
  - `origin_short` compresses origin/era/lede.
  - `wear_short` compresses the summary's advice and wearing.
- **Rules and captions:**
  - `fit_rule`, `wearing_rule`, `buying_rule` ≤ 20 words each. `buying_rule` comes from keep / fine_to_change.
  - `formality_note` ≤ 12 words.
  - `weather_note` ≤ 14 words, from temp_practical.
  - `third_fact_note` ≤ 14 words. The value is derived per section: outerwear Length, tailoring Front (lapel + closure), shirts Collar, trousers Leg, footwear Height. Set `third_fact_value` (≤ 6 words) only when the components list alternatives (e.g. "Notch or peak lapels").
  - `era_note` ≤ 12 words.
- **signature** ≤ 12 words, "**bold lead** rest": what identifies this garment on its own lookalike card.
- **timeline_origin:** `who` ≤ 5 words, `short` ≤ 16 words. Years default to era start/end. Add `"years"` only when the origin text dates the beginning differently (e.g. "c. 1930"), and use the data's wording.
- **fashion_history:** one `H(who ≤ 5 words, short ≤ 16 words)` per data row, same order. Retell only that row.
- **variants:** one entry per data variant, same order: `{"short_name": ..., "swatch": [...]}`.
  - `short_name` (≤ 3 words) only when the data name is longer than 3 words; else `None`.
  - **Swatches only where the variant's own text names the colour AND colour is what defines that version** (not for every variant that mentions a colour). Use `W(name, hex, from_drawing)`. `name` must appear in the variant's name or differences.
  - When the version matches the drawn colourway, sample the hex: `python3 $NEW/sample_colours.py <id>` lists the drawing's colour buckets. Take the matching bucket's hex with `from_drawing=True`; the checker verifies it's in the drawing.
  - Otherwise pick a plain hex for the named colour with `from_drawing=False`.
  - No version pictures.
- **often_confused_with:** one `L(garment_id, tell_short, tell_component)` per data entry, same order.
  - `tell_short` ≤ 14 words starting with one `**bold lead**`, and describes the OTHER garment.
  - `tell_component` is a `local` part of the OTHER garment to circle, or `None` when the tell is cloth, length or colour, or the target isn't in the dataset.
- **type:** from `$NEW/type_map.json` (already assigned; use it as is).
- If something genuinely can't be grounded or fitted (too few local parts, no valid outfit, a contradiction in the data), write the best valid version and say so in a `"notes"` string on the garment (`PAGES[id]["notes"] = "..."`). Report it.

## Then the Gemini source check
`cd $NEW && $REPO/.venv/bin/python neon_check.py <your ids>`. This is Gemini 4 Neon at medium thinking; it writes `neon/<id>.json` and prints flagged items with a suggested fix.
- For each flag: if it's right, fix the text in your module, rerun `write_pages.py` and `check_page.py`, then rerun `neon_check.py` on just those ids.
- If the flag is wrong (the entry does state it), you may keep your text. Record why in that garment's `notes` ("neon flagged X; entry states it in <field>").
- Stop after 3 neon rounds. List anything still flagged.

## Report (your final message, under 150 words)
- Ids passing both checks.
- Ids still failing either check, and why.
- Ids with `notes` that need a human, one line each.

No other files. Don't edit the shared scripts, the examples or other batches' modules.

## Added after the first run (owner rules)
- **card_line** (in `page`): 5–12 words, the one line under the garment on section and search cards. Restate the summary only.
- **short_name** (in `page`): don't write it. `write_pages.py` injects it from `src/short_names.py`, which drops aliases in brackets or after " / " and keeps the data's casing.
- **Garment-name casing:** write a garment's name in copy exactly as its data `name` field has it, link it as `[[id]]`, or make it all lowercase if it's a generic mention.
  - `check_page.py` errors on mixed casing such as "Chelsea boot", or "Navy blazer" mid-sentence.
  - It prints `link?` lines for plain lowercase mentions of other garments in wearing slots. If the text means that specific garment, make it `[[id]]`. Leave genuinely generic mentions lowercase.
- **neon_check.py changes:** it now checks card_line too. It counts any field of the entry as support, including designed_for and worn_with.

## Added in round 3 (owner rules, 2026-12-10)
- **Era is de-emphasised and never ends.** The page's era fact renders "Since the <decade>" from era.start_year, with no end year.
  - `era_note` (≤ 12 words) says where and when the garment began, in the data's wording (a decade is fine), and that it is still worn or made, if the entry supports that.
  - Never headline an end such as "spec cancelled in 2023". check_page.py errors if the end year appears in era_note. Dated end events can stay in the timeline and fashion_history.
- **Dates are worded as the data words them.** The old "c." rule is gone.
  - A specific dated record (an ad, patent, order or launch) keeps its exact date, with no "c.".
  - Where the data gives a decade, use the decade. "The 1950s" passes the checker when it matches the era start's decade.
  - Keep "c." or "about" only where the entry itself hedges.
  - Restore any date you dropped or mangled to satisfy the old rule.
- **Timeline `who`** may be None when the entry names no one.
- **hero_mode** (in `page`, required) takes one of two values:
  - `"rings"` when the defining features in the signature are `local` parts with markers.
  - `"signature"` when they are global or undrawn (leg shape, cut, cloth, a listed but undrawn tab), so the hero leans on the signature line. In that case the signature must name those defining features from the data.
- **Data gaps** go in `PAGES[id]["data_gaps"] = [{"kind": "missing_component" | "undrawn_part" | "missing_pairing", "what": "...", "detail": "..."}]`. Don't put them in notes.
  - When the pairings can't make a full outfit, shorten the outfit (never force an outer-limit pairing) and add a missing_pairing gap.
  - For a "signature" garment, log its unmarked defining features: missing_component if no component exists, undrawn_part if the component is global or not_visible.
  - src/data_gaps.py already holds central entries for breton-shirt, wellington-boot, levis-517, dior-homme-skinny, drainpipe-trousers, navy-issue-t-shirt and waistcoat, and batch_fw2 holds espadrille's. Don't duplicate those.
