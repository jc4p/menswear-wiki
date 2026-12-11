# Editorial pass: {id}

You are writing the reading layer for one garment on menswear.wiki, a free, sourced reference to classic menswear. The entry is `{path}`. Read it in full, plus `schema.py` (the `Editorial` class) and `data/components.json` for the parts it uses. Read the entries it links to (`related`, `worn_with`, `often_confused_with`) so your comparisons are right.

Add one `"editorial"` object to the entry, just before `"drafted_by"`. Change nothing else in the file.

## The fields

**`lede`**: 2 or 3 short paragraphs, separated by a blank line (`\n\n`), about 120–200 words in all. This is the page's opening: who made it, why, how it travelled, and why it still matters, told as a story rather than a list.
- Use only claims this entry already makes and sources. Put `[^source-key]` straight after each claim, using the keys in the entry's `sources`. Use several keys together if needed, like `[^a][^b]`.
- No new facts, dates, names or numbers. If the entry marks something as disputed or anecdotal, say so in the prose ("by one account", "the story goes", "sources disagree on the year").
- Don't open with the garment's name or with "The X is". Start with the moment, the people or the problem it solved.

**`fit`**: one paragraph on how it should fit a modern wearer, for example where the shoulder sits, length against the hip or hand, rise, break, or toe shape and heel height for shoes. This is practical opinion, so no citations. Where the original fit differs from today's, say which you mean.

**`wearing`**: one or two paragraphs on what to wear it with and where it works today: occasions, seasons, the line between dressed-up and dressed-down. Link other entries as `[[garment-id]]`, using ids from this entry's `worn_with`, `related` or `often_confused_with` or any other existing file in `data/`. Prefer ids that exist. A link to a garment we don't have yet is fine, but use it sparingly.

**Buying one today.** Almost nobody buys a to-spec original or a reproduction. They buy a modern version with some twists. These three lists help them judge one. Each item is a short phrase or one sentence, 2–5 items per list.
- `keep`: what a modern version must keep to still be this garment. These are its defining features, tied to the components.
- `fine_to_change`: twists that leave it the same garment, such as different cloth or colour, a slimmer cut, a different lining or modern hardware.
- `no_longer`: changes that turn it into something else. Name that thing and link it where we have it, e.g. "a fold-down collar makes it closer to a [[b-15-flight-jacket]]". Use `[]` if nothing obvious applies.

Set `"written_by": "claude-opus-5-5"` and `"written": "2026-12-10"`.

## Rules
- Voice: plain, confident, warm, like a knowledgeable friend. No marketing words (iconic, timeless, elevated, must-have, staple, effortless), no "whether you're…", and no second-person sermonising. Short sentences. British or American spelling, but match the entry.
- `fit`, `wearing` and the three lists are opinion. Don't put historical facts in them; history belongs in the lede, with citations. Don't cite anything outside the lede: the validator rejects `[^key]` anywhere else.
- No brand recommendations and no prices. You may mention a maker only if the entry's own text names it.
- Respect what the entry says the garment *is*. Don't contradict its components, variants or confusions.
- Shoes: talk about trouser width and break, sock and no-sock, and the leather or suede choice, not "layering".

## Finish
Run `uv run debug_validate.py {path}`. It must end `1/1 valid`. Fix any error, such as an unknown `[^key]` or a missing citation in the lede. Warnings about `[[id]]` links to missing entries are fine if you meant them.

Report in under 120 words:
- the validator line
- the lede's first sentence
- anything in the entry you thought was wrong or thin while writing. Don't fix it; just name it.
