# Cleanup brief: tighten one garment entry

This entry has been through research and a deep dive, and has piled up too many sources. Make it lean without losing anything important. **No web searching:** work only from the entry itself and the pages it already cites. You may re-open a cited url (directly, or through `uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>"` if it blocks you) to check what it says.

## Inputs
- Entry: `{entry_path}` (edit it in place)
- Project root: the repository root; run every command from there
- Read `schema.py` first.
{extra}

## Do
1. **Trim sources to about 10-12.** For each claim, keep the strongest source(s): spec, museum, archive, book or maker > reputable writeup > forum or retailer. Drop a source when a stronger one already backs the same claim. Never leave a required citation (era, origin, designed_for, temp_spec) empty. Optional citations (variants, fashion_history, often_confused_with, related) can drop to no source if the claim is common knowledge, and then `confidence` must be removed too.
2. **Cut low-value claims.** Delete variants or fashion moments that are thin AND unimportant, rather than keeping them for completeness. The aim is 3-5 variants and 3-6 fashion moments.
3. **Tighten notes.** Notes should say who says what in 1-3 sentences. Cut process chatter ("I couldn't open...", "page returned 403").
4. Check that `summary`, `era.text` and the notes still agree with each other after your edits.
5. Run `uv run debug_validate.py {entry_path}` until it passes with no "listed but never cited" warnings.

## Reply (under 150 words)
Source count before and after, what you cut, and the validator's final line.
