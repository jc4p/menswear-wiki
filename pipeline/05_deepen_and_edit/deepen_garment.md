# Deep-dive brief: strengthen one garment entry

A first-pass agent already wrote this entry. Some of its claims rest on blog posts, forums, retailer copy or nothing at all. Your job is to replace those with **canonical, evergreen sources**, or to correct or cut the claims that don't hold up. This is the pass that turns "we found it on a blog" into reference-grade data.

## Inputs
- Garment entry: `{entry_path}` (edit it in place)
- Project root: the repository root; run every command from there
- Your worklist: run `uv run pipeline/04_check/weak_claims.py {garment_id}`

- Gemini's leads: `data/gemini_checks/{garment_id}.json`. A Gemini model with Google Search already researched these same claims, giving a verdict, a finding, suggested text and evidence urls for each.

Read `schema.py`, the entry and Gemini's leads before starting.

## Using Gemini's leads
They're a head start, not evidence. Gemini can misread pages, merge sources, or describe pages it never really saw.
- Open every Gemini url yourself before citing it, and check that the page actually says what Gemini claims.
- Treat a "contradicted" verdict as the highest priority. Confirm it from the page, or reject it.
- Search beyond Gemini's leads when they're weak (mostly maker or retailer pages).
- In your reply, note where Gemini was right, where it was wrong, and where you went further.

## Where canonical sources live (try these before blogs)
- **Museum collection records**: The Met (metmuseum.org/art/collection), V&A (collections.vam.ac.uk), The Museum at FIT, Imperial War Museums (iwm.org.uk/collections), Smithsonian NMAH and Air and Space, the National Museum of the US Air Force, the National WWII Museum, the Kyoto Costume Institute, MoMu. An object record with a date and maker beats any writeup.
- **Books**: search Google Books (via `pipeline/02_fetch_sources/zyte_fetch.py --books`, see below) and Internet Archive (archive.org full-text search) for the claim. Good targets: *Vintage Menswear* (Gunn & Luckett), Alan Flusser's books, Rin Tanaka's books, *Take Ivy*, *Ametora* (W. David Marx), Richard Barnes' *Mods!*, and Nick Knight's *Skinhead*. A page or snippet you actually saw counts. Cite it with the url of that view.
- **Period sources**: old catalogs (Sears, Montgomery Ward, L.L.Bean on archive.org), newspapers (Chronicling America, Google News Archive), magazines (LIFE on Google Books, Vogue archive snippets) and film stills or credits for film claims.
- **Patents**: Google Patents, for "invented by / patented in" claims.
- **Specs and government records**: EverySpec, DLA, National Archives catalog.
- **Maker archives**: the maker's own archive or history pages. These are primary for what the maker did, but only a claim for "first" or "invented" boasts.
- **Reputable writeups** (Heddels, Ivy Style, Put This On, Die Workwear, Permanent Style, Gentleman's Gazette) are fine to keep as secondary. Upgrade only where something better exists.

## Fetching blocked pages and searching books
If a site returns 403/429, or the web fetch can't read it, fetch it through the Zyte proxy instead:
- `uv run pipeline/02_fetch_sources/zyte_fetch.py "<url>"` prints the page's readable text (add `--browser` for JavaScript-heavy pages)
- `uv run pipeline/02_fetch_sources/zyte_fetch.py --books "<query>"` runs a Google Books full-text search and prints page-numbered snippets with citable `books.google.com/books?id=...&pg=...` links. Use quotes for exact phrases. A snippet you saw counts as opening the source; cite the link it printed with `kind: book`.
Each call takes 10-60s, so use it for the claims that matter, not for every page.
If your web search limit runs out, do NOT use `--books` or any proxy to keep searching: work from pages you already have, and say in your reply what you couldn't check. Fetching a specific known url through Zyte is still fine.

## For each claim on the worklist, pick one outcome
- **upgraded**: you found a better source. Add it, set confidence honestly, and drop a weak source the new one makes redundant.
- **corrected**: better sources say something different. Fix the text and say what changed in the note.
- **still disputed**: real sources really do disagree. Make the note say precisely who says what.
- **cut**: it's unsupported AND not important. Delete it. Don't keep thin claims just to fill space.
- **unchanged**: nothing better exists and the claim is worth keeping as is.

## Rules
- Don't add new claims beyond what's needed to fix the worklist. Exception: if you find a clearly important, well-sourced fashion moment that's missing, you may add ONE.
- Every source you add must be a page you actually opened. If a site blocks you (403/429), move on; don't cite what you couldn't read.
- Keep the total around 3-10 sources. Remove sources that are no longer cited.
- Set `"deepened": true`.
- Run `uv run debug_validate.py {entry_path}` and fix errors until it passes.

## Reply (under 250 words)
List each worklist claim with its outcome (upgraded / corrected / still disputed / cut / unchanged) and the source that decided it. Then give the validator's final line.
