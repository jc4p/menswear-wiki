"""Targeted pass: locate named parts the first pass left global or missed (marks.json: garment -> [{id, status, hint}]).

Answers go to raw_refine/<id>--mark.json; locate.py build() applies them last, so they override the first pass and the
indistinguishable-alternatives rule. Pending components (pending_components.json) can be marked too.

usage: uv run --with scipy python pipeline/08_locate_parts/mark.py [ids...] [--redo]   (default: every garment in marks.json)
"""

import argparse
import json
import os
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor

from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

import locate
from locate import OUT, MODEL, png_bytes, line_path, Placement


class Mark(BaseModel):
    id: str
    reason: str
    placements: list[Placement]


class Marks(BaseModel):
    marks: list[Mark]


PROMPT = """This is a technical flat drawing of a {name}. Coordinates are normalised 0-1000 in your native order:
box_2d = [ymin, xmin, ymax, xmax], marker = [y, x].

The sheet holds these views (box_2d):
{views}

Locate each part below. It is drawn on this sheet as a distinct region; the hint says where. For every view in which it
shows, give one placement: box_2d tight around the region (if the part appears more than once in a view, box the
clearest instance and set count_in_view), a marker on the part inside the box, and primary = true on exactly one
placement (the best view for a close-up). reason: one short phrase on what you see.

Parts:
{parts}

Return JSON only."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--redo", action="store_true")
    args = ap.parse_args()
    marks = json.loads((Path(__file__).parent / "marks.json").read_text())
    ids = args.ids or list(marks)
    comps = {c["id"]: c for c in locate.all_components()}
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def one(gid):
        outp = OUT / "raw_refine" / f"{gid}--mark.json"
        if outp.exists() and not args.redo:
            return
        raw = json.loads((OUT / "raw" / f"{gid}.json").read_text())
        locate.use_raw_images(gid, raw)
        g = json.loads(locate.garment_path(gid).read_text())
        views = raw["views"]
        parts = "\n".join(f"  - id={m['id']} ({comps[m['id']]['label']}: {comps[m['id']]['description']}) Hint: {m['hint']}"
                          for m in marks[gid])
        prompt = PROMPT.format(name=g["name"], parts=parts,
                               views="\n".join(f"  view {i}: {[b[1], b[0], b[3], b[2]]}" for i, b in enumerate(views)))
        line = Image.open(line_path(gid)).convert("RGB")
        same = locate.framing(gid)["mapping"] == "identity"
        t0 = time.time()
        resp = client.models.generate_content(
            model=MODEL,
            contents=[types.Part.from_bytes(data=png_bytes(line), mime_type="image/png"),
                      *([types.Part.from_bytes(data=png_bytes(locate.composite_white(gid)), mime_type="image/png"),
                         "Image 2 is the same drawing coloured, identical framing; coordinates refer to image 1."] if same else []),
                      prompt],
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_level="high"),
                                               response_mime_type="application/json", response_schema=Marks),
        )
        ans = Marks.model_validate_json(resp.text).model_dump()["marks"]
        status = {m["id"]: m["status"] for m in marks[gid]}
        for a in ans:
            a["status"] = status[a["id"]]
        outp.write_text(json.dumps({"marks": ans, "run": {"model": MODEL, "seconds": round(time.time() - t0, 1)}}, indent=1))
        print(f"{gid}: " + ", ".join(f"{a['id']} {len(a['placements'])} placements" for a in ans), flush=True)

    with ThreadPoolExecutor(8) as ex:
        for f in [ex.submit(one, g) for g in ids]:
            f.result()


if __name__ == "__main__":
    main()
