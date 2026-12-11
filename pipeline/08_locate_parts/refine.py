"""Second pass: tighten boxes on line/edge parts (welts, soles, collars, yokes, tongues, seams, overlays).

The first pass marks these well but boxes them loosely (a welt boxed as the whole forefoot). This asks Gemini again,
per garment, for tight boxes on just those placements, showing it the current boxes. Answers go to raw_refine/<id>.json;
locate.py build() applies them when they validate.

usage: uv run --with scipy python pipeline/08_locate_parts/refine.py [ids...] [--all] [--workers 12] [--redo]
"""

import argparse
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from google import genai
from google.genai import types
from pydantic import BaseModel

import locate
from locate import OUT, MODEL, png_bytes, line_path
from PIL import Image

EDGE = re.compile(r"welt(?!-.*pocket)|sole|selvedge|selvage|crease|yoke|tongue|overlay|suede|seam|stitch|piping|edge|binding|foxing|collar|placket|trim|"
                  r"rand|mudguard|toe-cap|counter|gusset|neckband|crew-neck|lacing|eyelet|band")


LAPEL = re.compile(r"lapel")


def targets(pos: dict, lapels: bool = False) -> list[dict]:
    out = []
    for c in pos["components"]:
        if c["status"] != "local" or c["id"].endswith("-pocket"):
            continue
        if (lapels and (LAPEL.search(c["id"]) or c["kind"] == "lapel")) or \
                (not lapels and (EDGE.search(c["id"]) or c["kind"] in ("sole", "collar"))):
            for p in c["placements"]:
                out.append({"id": c["id"], "label": c["label"], "view": p["view"], "view_name": p["view_name"],
                            "box": p["box"], "marker": p["marker"]})
    return out


class Fix(BaseModel):
    id: str
    view: int
    box_2d: list[int]  # [ymin, xmin, ymax, xmax]
    marker: list[int]  # [y, x]
    changed: bool


class Fixes(BaseModel):
    fixes: list[Fix]


PROMPT = """This is a technical flat drawing of a {name}. Coordinates are normalised 0-1000 in your native order:
box_2d = [ymin, xmin, ymax, xmax], marker = [y, x].

The page will show a close-up crop of each part below. Each entry gives the part, the view, and a marker point that
already sits on the part. Return a TIGHT box for the close-up, drawn fresh from the image (not a box around the whole
area the part touches):
- long line parts (welt, sole edge, midsole, seams, stitching, piping, trim, foxing, rand, band): box only the clearest
  short stretch of the part near the marker, a strip at most about a third of the part's full run, hugging the line
- soles seen from the side: only the sole band at the bottom, not the upper
- lapels: ONE lapel only (the clearest), from the notch, peak or shawl edge down to where it ends at the top button;
  hug its outer edge and the roll line, not the chest beside it
- compact pieces (collar, neckband, yoke, placket, tongue, overlay, counter, lacing): just that piece, not the body
  around it; tongue without the laces; lacing = laces and eyelets only
Put the marker on the part inside the box. Set changed = true.
Return one entry per input entry, same id and view.

Entries:
{entries}

Return JSON only."""


def ask(client, gid: str, pos: dict, tg: list[dict]) -> dict:
    g = json.loads(locate.garment_path(gid).read_text())
    entries = "\n".join(
        f"  - id={t['id']} ({t['label']}), view {t['view']} ({t['view_name']}): marker={[t['marker'][1], t['marker'][0]]}" for t in tg)
    line = Image.open(line_path(gid)).convert("RGB")
    t0 = time.time()
    resp = client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=png_bytes(line), mime_type="image/png"),
                  PROMPT.format(name=g["name"], entries=entries)],
        config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_level="high"),
                                           response_mime_type="application/json", response_schema=Fixes),
    )
    ans = Fixes.model_validate_json(resp.text)
    u = resp.usage_metadata
    return {"targets": tg, "fixes": ans.model_dump()["fixes"],
            "run": {"model": MODEL, "seconds": round(time.time() - t0, 1),
                    "usage": {"prompt": u.prompt_token_count, "output": u.candidates_token_count, "thinking": u.thoughts_token_count}}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--lapels", action="store_true", help="lapel-only pass, saved as raw_refine/<id>--lapel.json")
    args = ap.parse_args()
    ids = sorted(p.stem for p in OUT.glob("*.json")) if args.all else args.ids
    (OUT / "raw_refine").mkdir(exist_ok=True)
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def one(gid):
        outp = OUT / "raw_refine" / (f"{gid}--lapel.json" if args.lapels else f"{gid}.json")
        if outp.exists() and not args.redo:
            return
        raw = json.loads((OUT / "raw" / f"{gid}.json").read_text())
        locate.use_raw_images(gid, raw)
        pos = locate.build(gid, {**raw, "refine": None})  # first-pass placements only
        tg = targets(pos, args.lapels)
        if not tg:
            outp.unlink(missing_ok=True)  # an answer made on an older drawing must not be applied
            return
        for attempt in range(3):
            try:
                res = ask(client, gid, pos, tg)
                break
            except Exception as e:
                print(f"{gid}: attempt {attempt + 1} failed: {e!r}", flush=True)
                if attempt == 2:
                    raise
                time.sleep(5)
        outp.write_text(json.dumps(res, indent=1))
        print(f"{gid}: {len(tg)} targets, {sum(f['changed'] for f in res['fixes'])} changed, {res['run']['seconds']}s", flush=True)

    with ThreadPoolExecutor(args.workers) as ex:
        for f in [ex.submit(one, g) for g in ids]:
            try:
                f.result()
            except Exception as e:
                print(f"FAILED: {e!r}", flush=True)


if __name__ == "__main__":
    main()
