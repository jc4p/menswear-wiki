"""Technical-flat illustrations with Nano Banana 3, drawn from each garment entry's own data.

Output: data/illustrations/<id>.png plus a sidecar data/illustrations/<id>.json:
  {"garment_id", "model", "draw_as", "edits": [...], "status": "draft" | "approved" | "needs-human", "notes"}
Earlier versions are kept in data/illustrations/_history/ so an edit can be undone.
Needs GEMINI_API_KEY in the environment (e.g. `uv run --env-file .env ...`).

usage:
  uv run pipeline/06_draw_flats/draw_flats.py gen [ids...] [--force] [--sample N] [--dry-run]   # default: every garment without a drawing
  uv run pipeline/06_draw_flats/draw_flats.py edit <id> "<what to fix>"                         # correct the current drawing
  uv run pipeline/06_draw_flats/draw_flats.py redo <id> "<draw_as note>"                         # fresh drawing with a new draw_as note
  uv run pipeline/06_draw_flats/draw_flats.py status <id> approved|needs-human ["<notes>"]
  uv run pipeline/06_draw_flats/draw_flats.py revert <id>                                        # restore the previous version
"""

import io
import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from google import genai
from google.genai import errors, types
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, for schema.py
from schema import DATA_DIR, garment_path, garment_paths, load_components

MODEL = "gemini-nano-banana-3"
OUT = DATA_DIR / "illustrations"
HISTORY = OUT / "_history"

STYLE = (
    "A technical fashion flat (CAD flat sketch) for a menswear reference book. Clean, uniform black outlines on a "
    "pure white background, stitching as fine dashed lines, no shading, no grey fills (the neck opening, any visible lining and "
    "hems stay white), no colour, no body or model, no mannequin, no text, no labels, no measurements, no logos or brand "
    "trademarks (no brand stitching designs, no branded tabs or patches; a listed logo is a small blank outline). "
    "No fold, crease or wrinkle marks anywhere: none at elbows, knees, waist, seat or crotch. Buttons are small "
    "solid black dots (large toggles or knot buttons may be outlined), never with numbers or letters on them; "
    "rivets and other hardware in black line only. Realistic men's proportions. Draw only features in the "
    "description; don't invent extra pockets, straps, trims, cuff tabs, pull loops, back yokes or back pleats. "
    "Show a contrast fabric or contrast colour as a light line hatch, consistently in every view where it appears. "
    "Where the description lists alternative versions of a part, draw only one."
)

VIEWS = {
    "footwear": (
        "Show one left shoe: the outside side profile (toe pointing left) and, beside it, the same shoe seen from "
        "directly above with the toe pointing up and the heel opening at the bottom; its outer side, and any "
        "outer-side buckles or straps, are on the viewer's left."
    ),
    "tailoring": (
        "Show the front view and the back view side by side, laid flat and symmetrical. Draw only the jacket or "
        "coat (or only the waistcoat, for a waistcoat): no trousers, shirt or tie, unless the note below says to "
        "include the trousers. No front darts unless the description lists darts. Tailored sleeves end in a small row of buttons at each cuff. A silk or contrast lapel facing is hatched on both lapels."
    ),
    "default": "Show the front view and the back view side by side, laid flat and symmetrical.",
}


def sidecar_path(gid: str) -> Path:
    return OUT / f"{gid}.json"


def load_sidecar(gid: str) -> dict:
    p = sidecar_path(gid)
    if p.exists():
        return json.loads(p.read_text())
    return {"garment_id": gid, "model": MODEL, "draw_as": "", "edits": [], "status": "draft", "notes": ""}


def save_sidecar(meta: dict) -> None:
    sidecar_path(meta["garment_id"]).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


def describe(gid: str, vocab: dict) -> tuple[str, str]:
    g = json.loads(garment_path(gid).read_text())
    local = {c["id"]: c for c in g.get("new_components", [])}
    lines = []
    for kind, ids in g["components"].items():
        for cid in ids:
            c = local.get(cid) or vocab[cid].model_dump()
            lines.append(f"- {kind}: {c['label']}: {c['description']}")
    length = g["length"]
    if g["category"] != "footwear" and g["category"] != "trousers" and length in LENGTH_WORDS:
        length = f"{length} ({LENGTH_WORDS[length]})"
    desc = f"Garment: {g['name']}\n{g['summary']}\nLength: {length}\nDefining features:\n" + "\n".join(lines)
    return g["category"], desc


# Plain-words hem positions for clothing; the model ignores a bare "Length: knee".
LENGTH_WORDS = {
    "waist": "the hem stops at the waist",
    "hip": "the hem reaches the hips",
    "thigh": "the hem reaches mid-thigh: the sleeve cuffs end about three-quarters of the way down the coat",
    "knee": "a long coat to the knee: the sleeve cuffs end only about 60% of the way down the coat, with a long skirt below them",
    "below-knee": "a long coat below the knee: the sleeve cuffs end only about 55% of the way down the coat, with a long skirt below them",
    "mid-calf": "a very long coat to mid-calf: the sleeve cuffs end about halfway down the coat",
    "ankle": "a full-length coat nearly to the ankle: the sleeve cuffs end well above the middle of the coat",
}


# Long coats come out thigh-length on a wide canvas whatever the prompt says. For them we use a 4:3 canvas and send
# a crude proportion sketch: the fraction of the coat's height at which the sleeve cuffs end.
LONG_CUFF = {"knee": 0.60, "below-knee": 0.56, "mid-calf": 0.52, "ankle": 0.48}
LONG_ASPECT = "4:3"
SCALE_NOTE = (
    "The attached rough grey sketch is a proportion guide only: match its layout, the coat's overall length and "
    "where the sleeve cuffs end relative to the hem. Ignore its crude shapes; draw every detail from the description "
    "as a clean technical flat."
)


def long_cuff(gid: str) -> float | None:
    g = json.loads(garment_path(gid).read_text())
    # Coats only: a straight-hemmed sketch would mislead cutaways like the tailcoat or morning coat.
    return LONG_CUFF.get(g["length"]) if g["category"] == "coat" else None


def proportion_sketch(cuff: float, w: int = 1184, h: int = 888) -> bytes:
    """Two crude coat outlines (front and back) whose sleeves end at `cuff` of the coat's height."""
    im = Image.new("RGB", (w, h), "white")
    dr = ImageDraw.Draw(im)
    grey = (90, 90, 90)
    top, bot = 0.08 * h, 0.94 * h
    H = bot - top
    for cx in (w * 0.27, w * 0.73):
        sw, hem, shoulder = H * 0.23, H * 0.27, top + 0.05 * H
        dr.polygon([(cx - sw, shoulder), (cx + sw, shoulder), (cx + hem, bot), (cx - hem, bot)], outline=grey, width=4)
        for side in (-1, 1):
            sx, cy = cx + side * sw, top + cuff * H
            arm = [(sx, shoulder), (sx + side * 0.07 * H, cy), (sx + side * 0.005 * H, cy), (sx - side * 0.01 * H, top + 0.25 * H)]
            dr.line(arm, fill=grey, width=4)
        dr.line([(cx - 0.05 * H, top), (cx + 0.05 * H, top)], fill=grey, width=4)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def prompt_for(gid: str, vocab: dict, draw_as: str) -> str:
    category, desc = describe(gid, vocab)
    view = VIEWS[category if category in ("footwear", "tailoring") else "default"]
    return f"{STYLE} {view}\n{draw_as}\n\nDraw it accurately from this description:\n{desc}"


def call(client, contents, aspect: str | None = None) -> bytes:
    """generate_content with retries on rate limits and transient server errors only."""
    image_config = types.ImageConfig(aspect_ratio=aspect) if aspect else None
    config = types.GenerateContentConfig(response_modalities=["IMAGE"], image_config=image_config)
    for attempt in range(6):
        try:
            resp = client.models.generate_content(model=MODEL, contents=contents, config=config)
            return image_from(resp)
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or attempt == 5:
                raise
            time.sleep(10 * 2**attempt)
    raise AssertionError("unreachable")


def image_from(resp) -> bytes:
    for part in resp.candidates[0].content.parts:
        if part.inline_data:
            return part.inline_data.data
    raise RuntimeError(f"no image returned: {resp.text}")


def keep_history(gid: str) -> None:
    src = OUT / f"{gid}.png"
    if src.exists():
        HISTORY.mkdir(parents=True, exist_ok=True)
        n = len(list(HISTORY.glob(f"{gid}--*.png")))
        shutil.copy(src, HISTORY / f"{gid}--{n:02d}.png")


def generate(client, gid: str, vocab: dict, draw_as: str | None = None) -> str:
    meta = load_sidecar(gid)
    if draw_as is not None:
        meta["draw_as"] = draw_as
    prompt = prompt_for(gid, vocab, meta["draw_as"])
    cuff = long_cuff(gid)
    if cuff is None:
        data = call(client, prompt)
    else:
        sketch = types.Part.from_bytes(data=proportion_sketch(cuff), mime_type="image/png")
        data = call(client, [f"{prompt}\n\n{SCALE_NOTE}", sketch], aspect=LONG_ASPECT)
    keep_history(gid)
    (OUT / f"{gid}.png").write_bytes(data)
    meta.update(model=MODEL, edits=[], status="draft")
    save_sidecar(meta)
    return str(OUT / f"{gid}.png")


def edit(client, gid: str, fix: str) -> str:
    src = OUT / f"{gid}.png"
    assert src.exists(), f"no drawing for {gid} yet"
    img = types.Part.from_bytes(data=src.read_bytes(), mime_type="image/png")
    prompt = f"Edit this technical fashion flat. Keep the same style, layout and everything else. Fix: {fix}"
    data = call(client, [img, prompt], aspect=LONG_ASPECT if long_cuff(gid) else None)
    keep_history(gid)
    src.write_bytes(data)
    meta = load_sidecar(gid)
    meta["edits"].append(fix)
    meta["status"] = "draft"
    save_sidecar(meta)
    return str(src)


def main():
    args = sys.argv[1:]
    assert args, __doc__
    mode, rest = args[0], args[1:]
    OUT.mkdir(parents=True, exist_ok=True)

    if mode == "status":
        gid, status, *notes = rest
        assert status in ("approved", "needs-human", "draft"), status
        meta = load_sidecar(gid)
        meta["status"] = status
        if notes:
            meta["notes"] = notes[0]
        save_sidecar(meta)
        print(f"{gid}: {status}")
        return
    if mode == "revert":
        (gid,) = rest
        versions = sorted(HISTORY.glob(f"{gid}--*.png"))
        assert versions, f"no history for {gid}"
        shutil.copy(versions[-1], OUT / f"{gid}.png")
        versions[-1].unlink()
        meta = load_sidecar(gid)
        if meta["edits"]:
            meta["edits"].pop()
        save_sidecar(meta)
        print(f"{gid}: reverted to {versions[-1].name}")
        return

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    vocab = load_components()
    if mode == "edit":
        gid, fix = rest
        print(edit(client, gid, fix))
    elif mode == "redo":
        gid, draw_as = rest
        print(generate(client, gid, vocab, draw_as))
    elif mode == "gen":
        force = "--force" in rest
        dry = "--dry-run" in rest
        sample = int(rest[rest.index("--sample") + 1]) if "--sample" in rest else None
        ids = [a for a in rest if not a.startswith("--") and not a.isdigit()]
        ids = ids or [p.stem for p in garment_paths()]
        if not force:
            ids = [i for i in ids if not (OUT / f"{i}.png").exists()]
        ids = ids[:sample] if sample else ids
        if dry:
            print(f"{len(ids)} to draw: {ids[:10]}...")
            print(prompt_for(ids[0], vocab, load_sidecar(ids[0])["draw_as"]))
            return
        with ThreadPoolExecutor(4) as ex:
            for path in ex.map(lambda gid: generate(client, gid, vocab), ids):
                print(path)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
