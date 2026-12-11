"""Alternative placements for anatomy parts whose close-ups coincide (build reports "anatomy crops of A and B coincide").

For each such garment, asks Gemini for one alternative placement per clashing part: another instance (other side,
other view, another loop or button) or the specific spot that shows the part best, chosen to look clearly different
from the other anatomy parts' close-ups. Answers go to raw_refine/<id>--alt.json; build adds them as non-primary
placements and separate_anatomy switches a primary to one when that separates the pictures.

usage: uv run --with scipy python pipeline/08_locate_parts/alt.py [ids...] [--redo]   (default: every garment with a coinciding pair)
"""

import argparse
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

import locate
from locate import OUT, MODEL, png_bytes, line_path, Placement

CLASH = re.compile(r"anatomy crops of ([a-z0-9-]+) and ([a-z0-9-]+) coincide")


class Alt(BaseModel):
    id: str
    placement: Placement
    why: str


class Alts(BaseModel):
    alts: list[Alt]


PROMPT = """This is a technical flat drawing of a {name}. Coordinates are normalised 0-1000 in your native order:
box_2d = [ymin, xmin, ymax, xmax], marker = [y, x].

The sheet holds these views (box_2d):
{views}

The garment page shows a close-up crop for each of these parts. Their current boxes:
{current}

Some of these close-ups would show the same picture: {pairs}.
For each part named in those pairs, give ONE alternative placement whose close-up would look clearly different from
the close-ups of the other parts listed: another instance of the part (the other side, the other view, another loop
or button, the back of the collar) or the specific spot that shows this part best (e.g. a raglan seam where it meets
the neck rather than the whole sleeve). Keep it on the part itself: box_2d tight around that instance or spot, marker
on it, count_in_view as drawn, primary = false. why: one short phrase.

Return JSON only."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--redo", action="store_true")
    args = ap.parse_args()
    todo = {}
    for f in sorted(OUT.glob("*.json")):
        if f.name in ("marks.json", "pending_components.json"):
            continue
        d = json.loads(f.read_text())
        pairs = [m.groups() for p in d["problems"] for m in [CLASH.search(p)] if m]
        if pairs and (not args.ids or d["garment_id"] in args.ids):
            todo[d["garment_id"]] = (d, pairs)
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def one(gid):
        outp = OUT / "raw_refine" / f"{gid}--alt.json"
        if outp.exists() and not args.redo:
            return
        d, pairs = todo[gid]
        locate.use_raw_images(gid, d)
        g = json.loads(locate.garment_path(gid).read_text())
        an = locate.anatomy_ids(gid)
        current = []
        for c in d["components"]:
            if c["id"] in an:
                for p in c["placements"]:
                    b = p["box"]
                    current.append(f"  - {c['id']} ({c['label']}), view {p['view']} ({p['view_name']}): box_2d={[b[1], b[0], b[3], b[2]]}"
                                   + (" [close-up]" if p["primary"] else ""))
        prompt = PROMPT.format(name=g["name"], current="\n".join(current),
                               pairs="; ".join(f"{a} and {b}" for a, b in pairs),
                               views="\n".join(f"  view {v['index']} ({v['name']}): {[v['box'][1], v['box'][0], v['box'][3], v['box'][2]]}"
                                               for v in d["views"]))
        line = Image.open(line_path(gid)).convert("RGB")
        t0 = time.time()
        resp = client.models.generate_content(
            model=MODEL,
            contents=[types.Part.from_bytes(data=png_bytes(line), mime_type="image/png"), prompt],
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_level="high"),
                                               response_mime_type="application/json", response_schema=Alts),
        )
        ans = Alts.model_validate_json(resp.text).model_dump()["alts"]
        outp.write_text(json.dumps({"pairs": pairs, "alts": ans, "run": {"model": MODEL, "seconds": round(time.time() - t0, 1)}}, indent=1))
        print(f"{gid}: " + ", ".join(f"{a['id']} v{a['placement']['view']} ({a['why']})" for a in ans), flush=True)

    with ThreadPoolExecutor(10) as ex:
        for f in [ex.submit(one, g) for g in todo]:
            f.result()


if __name__ == "__main__":
    main()
