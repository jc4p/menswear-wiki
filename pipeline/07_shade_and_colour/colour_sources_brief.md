# Colour-source research brief (batch A)

Read $SCRATCH/AGENT_RULES.md first. Do not write anywhere except the paths below.

## Task
Each garment below has a colour spec where some visible parts have NO colour in the data (the `missing` field in
$SCRATCH/coloursrc/a/specs_before.json). Find a sourced colour for each missing part.

Read the garment's data first for context (which version is drawn, makers, existing sources):
data/<section>/<id>.json  (sections: footwear, outerwear, shirts, tailoring, trousers).
The colour must fit the version the spec describes (e.g. the dark brown suede Chelsea, the brown-duck chore coat with
corduroy collar, black canvas high-top on white sole, the sage-green CWU-45/P).

## Acceptable sources (best first)
military specification (MIL-, AAF Spec, QMC drawings; e.g. via everyspec.com / ASSIST), museum record (Smithsonian,
IWM, NASM, V&A, Met, NAM, etc.), the maker's own product page or catalogue (e.g. Converse, Dr. Martens, Timberland,
Gloverall, Baracuta, Carhartt, Alpha, Buzz Rickson's/Real McCoy's repro specs are "maker" but repro -> flag),
the Scottish Register of Tartans, reputable publications (books via Google Books, major newspapers/magazines,
Heddels/Permanent Style-level writeups). Retailer blogs and forums are weak: you may record them but set
"strength": "weak".
A colour must be stated in words in the quote ("brown elastic", "black sole", "olive drab knit"). A photo is not a source.

## Fetching and saving page text (required)
Use WebSearch to find pages. Save the readable text of every page you cite:
  uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>" --max-chars 60000 > $SCRATCH/coloursrc/a/_pages/<key>.txt
(add --browser for JS-heavy pages; `uv run pipeline/02_fetch_sources/zyte_fetch.py --books "<query>"` searches Google Books full text).
PDFs (e.g. everyspec): download with curl into $SCRATCH/coloursrc/a/_pages/<key>.pdf and
extract text with `pdftotext -layout` (or python pypdf) into _pages/<key>.txt.
Keys: lowercase-kebab, prefix with something unique (e.g. "csa-" + short name) so they don't clash with other batches.

## Quotes
Each quote: one or two sentences copied EXACTLY from the saved _pages/<key>.txt. Before finishing, verify every quote
with  grep -F -- "<quote>" _pages/<key>.txt  (or a python `quote in text` check). If whitespace/line breaks in the
page text break the match, choose a shorter quote that matches exactly. Unverified quotes are deleted.

## Output
Write $SCRATCH/coloursrc/a/research/<garment_id>.json:
{
 "garment_id": "...",
 "findings": [
  {"part": "elastic side gussets", "colour": "dark brown",
   "field": "suggested data field to add it to, e.g. variants[1].differences (append) or editorial.keep (append) or summary",
   "text": "the plain sentence to add to that field, reader-facing, no ids/methodology",
   "source": {"key": "...", "kind": "spec|museum|maker|book|writeup|retailer|forum", "title": "...", "url": "...", "publisher": "..."},
   "quote": "verbatim", "page": "_pages/<key>.txt", "strength": "strong|ok|weak",
   "notes": "why it applies to the drawn version; any caveat (repro, one period only, etc.)"}
 ],
 "still_missing": [{"part": "...", "searched": "what you tried", "why": "why nothing reputable"}]
}
If sources disagree or vary by period, say so in notes and pick the one matching the drawn version.
Be honest: a part with no reputable colour statement goes in still_missing. Do not guess.

Reply in under 100 words: which parts found (colour + source kind), which still missing.
