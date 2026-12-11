"""Ask Gemini (with Google Search grounding) to research each garment's weak claims.

Output is advisory: data/gemini_checks/<id>.json. Claude deepen agents read it as leads and must open
every URL themselves before citing it. Nothing here edits garment entries.

Needs GEMINI_API_KEY in the environment (e.g. `uv run --env-file .env ...`).

usage: uv run pipeline/04_check/gemini_check.py [ids...] [--model gemini-4-neon] [--thinking medium] [--workers 6] [--dry-run]
       (default ids: every garment with weak claims that has no check file yet)
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, for schema.py
from schema import DATA_DIR, Garment, garment_path, garment_paths
from weak_claims import weak_claims

OUT_DIR = DATA_DIR / "gemini_checks"

PROMPT = """You are fact-checking one entry in a public menswear reference (garment: {name}).
Below are claims that currently rest on weak evidence: blogs, forums, retailer copy, or nothing.
For EACH claim, search for canonical, evergreen sources: museum collection records (Met, V&A, FIT,
Imperial War Museums, Smithsonian, National Museum of the USAF), books (Google Books / Internet Archive),
period catalogs/newspapers/magazines, patents, military specs (EverySpec), maker archives.
Reputable writeups (Heddels, Ivy Style, Put This On, Permanent Style) are acceptable as secondary.

Return ONLY a JSON array, one object per claim, in the same order:
{{
  "field": "<field exactly as given>",
  "verdict": "supported" | "contradicted" | "disputed" | "no_better_source",
  "finding": "<1-3 sentences: what the best sources say, naming them>",
  "suggested_text": "<corrected claim text, or null if unchanged>",
  "evidence": [{{"title": "...", "url": "<exact page url>", "kind": "spec|archive|museum|maker|book|writeup|forum|retailer", "says": "<short quote or paraphrase>"}}]
}}
Only list evidence you actually found via search. Prefer 1-3 strong sources over many weak ones.

CLAIMS:
{claims}
"""


def load_key() -> str:
    return os.environ["GEMINI_API_KEY"]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def resolve_redirect(url: str) -> str:
    """Grounding URLs are vertexaisearch redirects; return the real target (or the input if it won't resolve)."""
    opener = urllib.request.build_opener(NoRedirect)
    try:
        opener.open(urllib.request.Request(url, method="HEAD"), timeout=15)
    except urllib.error.HTTPError as e:
        return e.headers.get("Location") or url
    except (urllib.error.URLError, TimeoutError):
        return url
    return url


def parse_json_array(text: str) -> list:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    start, end = text.find("["), text.rfind("]")
    data = json.loads(text[start : end + 1])
    assert isinstance(data, list), "expected a JSON array"
    return data


def check(client, garment_id: str, model: str, thinking: str) -> dict:
    g = Garment.model_validate(json.loads(garment_path(garment_id).read_text()))
    claims = weak_claims(g)
    prompt = PROMPT.format(name=g.name, claims=json.dumps(claims, indent=2, ensure_ascii=False))
    t0 = time.time()
    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            thinking_config=types.ThinkingConfig(thinking_level=thinking),
        ),
    )
    results = parse_json_array(resp.text)
    for r in results:
        for e in r.get("evidence") or []:
            if "grounding-api-redirect" in e.get("url", ""):
                e["url"] = resolve_redirect(e["url"])
    gm = resp.candidates[0].grounding_metadata
    grounded = []
    for chunk in (gm.grounding_chunks or []) if gm else []:
        if chunk.web:
            grounded.append({"title": chunk.web.title, "url": resolve_redirect(chunk.web.uri)})
    usage = resp.usage_metadata
    return {
        "garment_id": garment_id,
        "model": model,
        "thinking_level": thinking,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seconds": round(time.time() - t0, 1),
        "usage": {"prompt": usage.prompt_token_count, "output": usage.candidates_token_count, "thinking": usage.thoughts_token_count},
        "search_queries": list(gm.web_search_queries or []) if gm else [],
        "grounded_pages": grounded,
        "claims_checked": len(claims),
        "results": results,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--model", default="gemini-4-neon")
    ap.add_argument("--thinking", default="medium", choices=["low", "medium", "high"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--dry-run", action="store_true", help="print the worklist sizes, call nothing")
    args = ap.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    ids = args.ids
    if not ids:
        for path in garment_paths():
            g = Garment.model_validate(json.loads(path.read_text()))
            if weak_claims(g) and not (OUT_DIR / f"{g.id}.json").exists():
                ids.append(g.id)
    print(f"{len(ids)} garments: {', '.join(ids)}")
    if args.dry_run:
        return

    client = genai.Client(api_key=load_key())

    def run(gid: str):
        result = check(client, gid, args.model, args.thinking)
        (OUT_DIR / f"{gid}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        verdicts = [r.get("verdict") for r in result["results"]]
        print(f"  {gid}: {result['claims_checked']} claims -> {verdicts} ({result['seconds']}s, {len(result['grounded_pages'])} pages)", flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        for fut in [pool.submit(run, gid) for gid in ids]:
            fut.result()


if __name__ == "__main__":
    main()
