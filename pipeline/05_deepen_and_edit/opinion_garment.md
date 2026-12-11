# Opinionated pass: one garment

Read `{path}` as an editor with real taste in menswear, and rewrite its editorial so it says what you actually think. Edit this file only.

The editorial today is careful and neutral: it lists options without saying which are good. Readers come to it to find out how to wear the garment well. Give them a point of view.

## What to rewrite
`summary`, and in `editorial`: `fit`, `wearing`, `keep`, `fine_to_change` and `no_longer`. Leave `lede` alone except to fix something plainly wrong.

## Voice
- Say what works and what doesn't, and why, in plain words. "Wear it with X. Y looks wrong because Z." Not "it can be worn with X or Y".
- Cut hedges and filler: "can", "may", "some prefer", "it depends", "a matter of taste", "is a common combination". Cut advice that applies to every garment ("make sure it fits well").
- Take positions on the things that matter for this garment: the one or two details that make it look right, the most common way people get it wrong, the colour or cloth that's the best starting point, what it pairs best with, where it's the wrong choice.
- Deliberate modern choices are legitimate. An oversized, cropped, slim or recoloured version is a choice, not a mistake. Have opinions about how to do those well, not about whether they're allowed. The opinion is about looking good, not about being faithful to a spec.
- No brand or product picks. Talk about cut, cloth, colour, details and pairings, so nothing goes stale.
- Keep it short. A strong paragraph beats a long one. `fit` and `wearing` are each one or two short paragraphs.

## Rules that still apply
- Opinion needs no source. New historical or factual claims do, so don't add any: history stays in the sourced fields and the lede.
- `[[id]]` links to other garments (ids from files under `data/`, except components.json and gemini_checks). No `[^...]` citations outside the lede.
- No marketing words (staple, iconic, timeless, must-have, essential, cult, legendary, classic as praise).
- Set `editorial.written` to today's date. Run `uv run debug_validate.py {path}` until it ends `1/1 valid`.

## Then edit the data with the same eye
After the editorial, go through the rest of the entry as an editor and act on what you find:
- **Cut trivia** a reader wouldn't care about: prices, style numbers, sales figures, novel or music-video anecdotes, minor name-drops. Keep anything that explains what the garment is, how it changed, or who made it matter.
- **Fix what's clearly wrong**: a "variant" that isn't really a variant, makers in `notable_makers` that don't belong or that nothing in the entry mentions, aliases that are too narrow or name one product, a component that is a flaw rather than a feature.
- **Misleading variant years**: if a variant's `years` start "2020s" only because its source is recent (its note says so) and the version is clearly older, set `years` to "start undated-present" and leave the note.
- Don't add new facts. If a cut leaves a source cited nowhere, remove that source. Keep relations, confusions and worn_with that help a reader; cut ones that don't.
- If you change a fact the lede states, fix the lede to match.

## Reply (under 120 words)
The three strongest opinions you added, one line each. Then what you cut or fixed in the data, and anything that looks wrong but you left alone.
