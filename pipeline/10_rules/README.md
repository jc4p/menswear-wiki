# 10 Rules

What: the reusable rules that garment pages inherit through their parts: in-store checks, what a tailor or
cobbler can fix, etiquette, short part guides and one primer per section. Claude (Opus) research agents worked
one section each from `rules_brief.md`; a second round filled the gaps from `fit_rules_brief.md`. Every rule
carries a verbatim quote from a saved source page; quotes that did not match the saved page were dropped.

- Inputs: `data/components.json`, garment entries, fetched pages (stage 02).
- Outputs: `data/rules/{checks,alterations,etiquette,primers,sources}.json`, `data/rules/guides/`, and the saved
  page text in `data/rules/_pages/` (not published).
- External services: Claude agents with web search; Zyte via stage 02.
- Check: `uv run debug_validate.py` re-checks every quote against `data/rules/_pages/`.
- Only the briefs survive here; the scripts that merged the section drafts were one-off staging scripts.
