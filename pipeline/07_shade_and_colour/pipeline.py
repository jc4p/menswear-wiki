"""Full shaded + colour run. Generates into work/ next to this file (white backgrounds); `cut` writes the transparent
cutouts to data/illustrations/shaded/ (graphite) and data/illustrations/colour/ (colour).
Needs GEMINI_API_KEY in the environment.

usage (from the repo root, `uv run --with scipy python pipeline/07_shade_and_colour/pipeline.py ...`):
  pipeline.py graphite [ids...] [--workers N] [--force]   # approved flat -> graphite B (white bg)
  pipeline.py colour   [ids...] [--workers N] [--force]   # graphite B -> colour (method 2), full specs only
  pipeline.py cut graphite|colour [ids...]                 # transparent cutouts
"""
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "pipeline" / "06_draw_flats")]  # schema.py, draw_flats.py
from google import genai
from google.genai import types

import draw_flats as df
from schema import garment_paths

STAGE = Path(__file__).parent
HERE = STAGE / "work"  # graphite/, colour/, history/
CUT_DIRS = {"graphite": ROOT / "data" / "illustrations" / "shaded", "colour": ROOT / "data" / "illustrations" / "colour"}
STYLE_WHITE = (STAGE / "STYLE_SHADED_WHITE.txt").read_text().strip()
ALL_IDS = sorted(p.stem for p in garment_paths())

RESTYLE = (
    "Redraw the attached technical flat as a hand-drawn fashion illustration in the style described below. It is the "
    "same garment: keep every construction detail exactly as drawn (every seam, pocket, flap, button, rivet, strap, "
    "collar, cuff, stitch line and panel, and their positions and counts), the same proportions and length, the same "
    "views in the same layout and orientation. Do not add or remove any feature. Only the rendering changes: keep the "
    "background pure white and add real tonal graphite shading, not just a few strokes.\n\n"
)
COLOUR = (
    "Colour the attached pencil illustration. Keep the drawing exactly as it is: every line, seam, detail, fold and "
    "graphite shading stays in place; nothing is added, removed or moved; the layout and the pure white background stay "
    "unchanged. Add only colour, as soft transparent washes under the pencil, so it still reads as a hand-drawn "
    "illustration, not a photo or 3D render. No text, labels, logos or lettering that isn't already in the drawing.\n"
    "Colour depth: give every named colour its true depth. Navy is a very dark blue (never slate, steel or denim blue); "
    "black is near-black (never mid grey); charcoal is very dark grey; dark brown is a deep chocolate brown (never tan, "
    "chestnut or caramel); olive drab is a dark muted olive (never sage); white is pure white (never cream). Raw or "
    "rigid denim is one even dark indigo with no fades or whiskers. Matte cloth (wool, flannel, melton, cotton, suede, "
    "nylon) stays matte: no glossy, leathery highlights. Anything the spec leaves uncoloured (unnamed linings, labels, "
    "patches) stays plain pale grey pencil.\n\n"
)
ASPECTS = {"16:9": 16 / 9, "4:3": 4 / 3, "3:2": 3 / 2, "3:4": 3 / 4, "1:1": 1.0}


def aspect_of(png: Path) -> str:
    from PIL import Image
    w, h = Image.open(png).size
    return min(ASPECTS, key=lambda k: abs(ASPECTS[k] - w / h))


def keep(path: Path) -> None:
    if path.exists():
        n = len(list((HERE / "history").glob(f"{path.parent.name}--{path.stem}--*.png")))
        shutil.copy(path, HERE / "history" / f"{path.parent.name}--{path.stem}--{n:02d}.png")


def graphite(client, gid: str, extra: str = "") -> Path:
    src = df.OUT / f"{gid}.png"
    img = types.Part.from_bytes(data=src.read_bytes(), mime_type="image/png")
    prompt = RESTYLE + STYLE_WHITE + " No logos or trademarks; buttons stay plain."
    if extra:
        prompt += f"\n\nImportant: {extra}"
    data = df.call(client, [img, prompt], aspect=aspect_of(src))
    out = HERE / "graphite" / f"{gid}.png"
    keep(out)
    out.write_bytes(data)
    return out


def colour(client, gid: str, extra: str = "") -> Path:
    spec = json.loads((STAGE / "COLOUR_SPECS_ALL.json").read_text())[gid]
    assert spec["status"] == "full" or spec.get("render") == "tonal-gaps", f"{gid}: spec is {spec['status']}"
    src = HERE / "graphite" / f"{gid}.png"
    img = types.Part.from_bytes(data=src.read_bytes(), mime_type="image/png")
    base = COLOUR
    if spec.get("render") == "tonal-gaps":
        base = base.replace(
            "Anything the spec leaves uncoloured (unnamed linings, labels, patches) stays plain pale grey pencil.",
            "Any part without its own colour in the spec (linings and insides seen at the neck or front opening, trims, "
            "facings, labels, patches) is tonal: the same hue as the fabric it attaches to, never left white or grey.",
        )
    prompt = f"{base}Colours: {spec['spec']}" + (f"\n\nImportant: {extra}" if extra else "")
    data = df.call(client, [img, prompt], aspect=aspect_of(src))
    out = HERE / "colour" / f"{gid}.png"
    keep(out)
    out.write_bytes(data)
    (HERE / "colour" / f"{gid}.prompt.txt").write_text(prompt)
    return out


def run(fn, ids, workers):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    fails = []

    def one(gid):
        try:
            return fn(client, gid)
        except Exception as e:  # keep the batch going; report at the end
            fails.append((gid, repr(e)[:200]))
            return None

    with ThreadPoolExecutor(workers) as ex:
        for p in ex.map(one, ids):
            if p:
                print(p, flush=True)
    for f in fails:
        print("FAIL", *f, flush=True)


def main():
    args = sys.argv[1:]
    mode = args.pop(0)
    for d in ("graphite", "colour", "history"):
        (HERE / d).mkdir(parents=True, exist_ok=True)
    workers = int(args[args.index("--workers") + 1]) if "--workers" in args else 12
    force = "--force" in args
    ids = [a for a in args if not a.startswith("--") and not a.isdigit() and a not in ("graphite", "colour")]
    if mode == "fix":
        fixes = json.loads(Path(args[0]).read_text())

        def redo(client, gid):
            f = fixes[gid]
            if f.get("origin") == "graphite":
                graphite(client, gid, f["fix"])
            return colour(client, gid, f["fix"])

        print(f"fix: {len(fixes)} to redo", flush=True)
        run(redo, list(fixes), workers)
        return
    if mode == "cut":
        from cutout import cutout
        which = args[0]
        for gid in ids or ALL_IDS:
            src = HERE / which / f"{gid}.png"
            if src.exists():
                CUT_DIRS[which].mkdir(parents=True, exist_ok=True)
                cutout(src).save(CUT_DIRS[which] / f"{gid}.png")
        print("cut done")
        return
    ids = ids or ALL_IDS
    if mode == "colour" and not ids:
        pass
    if mode == "colour" and not any(not a.startswith("--") for a in args):
        specs = json.loads((STAGE / "COLOUR_SPECS_ALL.json").read_text())
        ids = [i for i in ALL_IDS if specs[i]["status"] == "full"]
    if not force:
        ids = [i for i in ids if not (HERE / mode / f"{i}.png").exists()]
    print(f"{mode}: {len(ids)} to do", flush=True)
    run(graphite if mode == "graphite" else colour, ids, workers)


if __name__ == "__main__":
    main()
