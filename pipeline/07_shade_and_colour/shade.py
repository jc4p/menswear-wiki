"""Shaded-illustration experiment (7 garments): A = draw shaded from the description, B = restyle the approved flat.
B won and became pipeline.py. Writes into work/r<round>/. Needs GEMINI_API_KEY in the environment.

usage: python shade.py <round> [A|B|AB] [ids...]
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "pipeline" / "06_draw_flats")]  # schema.py, draw_flats.py
from google import genai
from google.genai import types

import draw_flats as df
from schema import load_components

HERE = Path(__file__).parent
IDS = ["chore-coat", "ma-1", "sport-coat", "levis-501xx", "trench-coat", "penny-loafer", "oxford-shoe"]

STYLE_SHADED = (HERE / os.environ.get("SHADED_STYLE", "STYLE_SHADED.txt")).read_text().strip()
WHITE = "WHITE" in os.environ.get("SHADED_STYLE", "")

RESTYLE = (
    "Redraw the attached technical flat as a hand-drawn fashion illustration in the style described below. It is the "
    "same garment: keep every construction detail exactly as drawn (every seam, pocket, flap, button, rivet, strap, "
    "collar, cuff, stitch line and panel, and their positions and counts), the same proportions and length, the same "
    "views in the same layout and orientation. Do not add or remove any feature. Only the rendering changes: replace the "
    "white background with warm cream paper and add real tonal graphite shading, not just a few strokes.\n\n"
)

ACCURACY = (
    "Draw every listed feature visibly (in each view where it would show), and only those; don't invent extra pockets, straps, trims, cuff tabs, pull loops, back "
    "yokes or back pleats. No logos or brand trademarks (no brand stitching designs, no branded tabs or patches; a "
    "listed logo is a small blank outline). Buttons are plain, never with numbers or letters on them. Realistic men's "
    "proportions. Where the description lists alternative versions of a part, draw only one, and show the garment "
    "only once per view."
)


def aspect_of(png: Path) -> str:
    from PIL import Image
    w, h = Image.open(png).size
    return {(1344, 756): "16:9", (1152, 864): "4:3", (1184, 888): "4:3"}.get((w, h), "16:9")


def gen_a(client, vocab, gid):
    meta = df.load_sidecar(gid)
    category, desc = df.describe(gid, vocab)
    view = df.VIEWS[category if category in ("footwear", "tailoring") else "default"]
    prompt = f"{STYLE_SHADED} {ACCURACY} {view}\n{meta['draw_as']}\n\nDraw it accurately from this description:\n{desc}"
    cuff = df.long_cuff(gid)
    if cuff is None:
        return df.call(client, prompt, aspect="4:3" if category == "footwear" and aspect_of(df.OUT / f"{gid}.png") == "4:3" else "16:9"), prompt
    sketch = types.Part.from_bytes(data=df.proportion_sketch(cuff), mime_type="image/png")
    note = df.SCALE_NOTE.replace("as a clean technical flat", "in the illustration style above")
    return df.call(client, [f"{prompt}\n\n{note}", sketch], aspect=df.LONG_ASPECT), prompt


def gen_b(client, vocab, gid):
    src = df.OUT / f"{gid}.png"
    img = types.Part.from_bytes(data=src.read_bytes(), mime_type="image/png")
    restyle = RESTYLE.replace("replace the white background with warm cream paper and add", "keep the background pure white and add") if WHITE else RESTYLE
    prompt = restyle + STYLE_SHADED + " No logos or trademarks; buttons stay plain."
    return df.call(client, [img, prompt], aspect=aspect_of(src)), prompt


def main():
    rnd, *rest = sys.argv[1:]
    which = rest[0] if rest and rest[0] in ("A", "B", "AB") else "AB"
    ids = [a for a in rest if a not in ("A", "B", "AB")] or IDS
    out = HERE / "work" / f"r{rnd}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "STYLE.txt").write_text(STYLE_SHADED + "\n")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    vocab = load_components()
    jobs = [(gid, ap) for gid in ids for ap in which]

    def run(job):
        gid, ap = job
        data, prompt = (gen_a if ap == "A" else gen_b)(client, vocab, gid)
        p = out / f"{gid}-{ap}.png"
        p.write_bytes(data)
        (out / f"{gid}-{ap}.prompt.txt").write_text(prompt)
        return p

    with ThreadPoolExecutor(6) as ex:
        for p in ex.map(run, jobs):
            print(p, flush=True)


if __name__ == "__main__":
    main()
