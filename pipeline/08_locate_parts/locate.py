"""Locate each garment's named components (and lookalike tells) on its drawing with Gemini.

Writes work/<id>.json and work/sheets/<id>.png (raw model answers in work/raw/). Coordinates are normalised 0-1000, [x0, y0, x1, y1]
for boxes and [x, y] for markers, relative to the full image. The line flat (data/illustrations/<id>.png) and
the colour cut (data/illustrations/colour/<id>.png) share framing (identity mapping, checked by silhouette IoU),
so one coordinate set serves both.

Needs GEMINI_API_KEY in the environment.

usage (from the repo root): uv run --with scipy python pipeline/08_locate_parts/locate.py [ids...] [--all] [--workers 8] [--sheets-only]
"""

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel
from scipy import ndimage

PROJECT = Path(__file__).resolve().parents[2]  # repo root
sys.path.insert(0, str(PROJECT))
from schema import garment_path, garment_paths  # noqa: E402

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

OUT = Path(__file__).parent / "work"
SHEETS = OUT / "sheets"
LINE = PROJECT / "data" / "illustrations"
COLOUR = PROJECT / "data" / "illustrations" / "colour"
SECOND = OUT / "second"  # patched page files for the second move (staging only; skipped when absent)
MODEL = "gemini-4-neon"
SAMPLES = ["ma-1", "penny-loafer", "navy-blazer", "brooks-brothers-ocbd", "army-khaki-chinos"]
MIN_MARKER_GAP = 30  # 3% of width, in 0-1000 units
COLOUR_OVERRIDE: dict[str, Path] = {}  # gid -> replacement colour cutout matching a replacement line flat
LINE_OVERRIDE: dict[str, Path] = {}  # gid -> replacement line flat (e.g. a newly approved drawing not yet in data/)
BRIEF_OVERRIDE: dict[str, str] = {}


STAGED_COMPONENTS = OUT / "components_new.json"  # staging only; skipped when absent


def all_components() -> list[dict]:
    """data/components.json plus components staged for the next data move (needed for pending components)."""
    staged = json.loads(STAGED_COMPONENTS.read_text()) if STAGED_COMPONENTS.exists() else []
    return json.loads((PROJECT / "data" / "components.json").read_text()) + staged


def pending_components() -> dict:
    p = OUT / "pending_components.json"  # staging only; skipped when absent
    return json.loads(p.read_text()) if p.exists() else {}


def line_path(gid: str) -> Path:
    return LINE_OVERRIDE.get(gid, LINE / f"{gid}.png")


def colour_path(gid: str) -> Path:
    return COLOUR_OVERRIDE.get(gid, COLOUR / f"{gid}.png")


def use_raw_images(gid: str, raw: dict) -> None:
    """Keep using the drawings a saved answer was made on (raw or positions JSON)."""
    if "line_image" in raw:
        LINE_OVERRIDE[gid] = Path(raw["line_image"])
    if "colour_image" in raw:
        COLOUR_OVERRIDE[gid] = Path(raw["colour_image"])


# ---------- silhouettes and views ----------

def line_mask(gid: str) -> np.ndarray:
    a = np.array(Image.open(line_path(gid)).convert("L")) < 200
    return ndimage.binary_fill_holes(ndimage.binary_closing(a, iterations=3))


def colour_mask(gid: str) -> np.ndarray:
    return np.array(Image.open(colour_path(gid)))[:, :, 3] > 128


def regions(m: np.ndarray) -> list[list[int]]:
    """Separate drawings on the sheet: connected silhouettes (merged when close), left-to-right, as 0-1000 boxes."""
    h, w = m.shape
    lab, n = ndimage.label(ndimage.binary_dilation(m, iterations=12))
    boxes = []
    for sl in ndimage.find_objects(lab):
        ys, xs = sl
        if (ys.stop - ys.start) * (xs.stop - xs.start) < 0.01 * h * w:
            continue
        # views drawn <24px apart get bridged by the dilation: split at a clear vertical gap (>=10 empty columns)
        cols = m[ys, xs].sum(0)
        x_cuts, run = [], 0
        for i, c in enumerate(cols):
            run = run + 1 if c == 0 else 0
            if run == 10 and 0.2 < i / len(cols) < 0.8:
                x_cuts.append(xs.start + i - 5)
        for a, b in zip([xs.start, *x_cuts], [*x_cuts, xs.stop]):
            sub = m[ys, a:b]
            yy, xx = np.nonzero(sub)
            boxes.append([round((a + xx.min()) / w * 1000), round((ys.start + yy.min()) / h * 1000),
                          round((a + xx.max() + 1) / w * 1000), round((ys.start + yy.max() + 1) / h * 1000)])
    return sorted(boxes, key=lambda b: (b[0], b[1]))


def framing(gid: str) -> dict:
    """How line-flat coordinates map onto the colour image. Positions are stored in the line-flat frame.

    identity: same size and silhouette IoU > 0.97. Otherwise per_view_affine: each view's line silhouette box is
    stretched onto the matching colour silhouette box (x' = sx*x + tx, y' = sy*y + ty, all 0-1000 normalised);
    warped_iou checks the fit."""
    a, b = line_mask(gid), colour_mask(gid)
    out = {"line_size": list(Image.open(line_path(gid)).size), "colour_size": list(Image.open(colour_path(gid)).size)}
    if a.shape == b.shape:
        iou = float((a & b).sum() / (a | b).sum())
        if iou > 0.97:
            return out | {"mapping": "identity", "silhouette_iou": round(iou, 4)}
    lr, cr = regions(a), regions(b)
    assert len(lr) == len(cr), f"{gid}: {len(lr)} line views vs {len(cr)} colour views, cannot map"
    views = []
    warped = np.zeros_like(b)
    H, W = b.shape
    for l, c in zip(lr, cr):
        sx, sy = (c[2] - c[0]) / (l[2] - l[0]), (c[3] - c[1]) / (l[3] - l[1])
        views.append({"line_box": l, "colour_box": c, "sx": round(sx, 4), "sy": round(sy, 4),
                      "tx": round(c[0] - sx * l[0], 2), "ty": round(c[1] - sy * l[1], 2)})
        ah, aw = a.shape
        crop = a[round(l[1] * ah / 1000):round(l[3] * ah / 1000), round(l[0] * aw / 1000):round(l[2] * aw / 1000)]
        x0, y0, x1, y1 = round(c[0] * W / 1000), round(c[1] * H / 1000), round(c[2] * W / 1000), round(c[3] * H / 1000)
        warped[y0:y1, x0:x1] |= np.array(Image.fromarray(crop).resize((x1 - x0, y1 - y0), Image.NEAREST))
    iou = float((warped & b).sum() / (warped | b).sum())
    return out | {"mapping": "per_view_affine", "warped_iou": round(iou, 4), "views": views}


def to_colour(fr: dict, x: float, y: float) -> tuple[float, float]:
    if fr["mapping"] == "identity":
        return x, y
    v = min(fr["views"], key=lambda v: 0 if v["line_box"][0] <= x <= v["line_box"][2] else min(abs(x - v["line_box"][0]), abs(x - v["line_box"][2])))
    return v["sx"] * x + v["tx"], v["sy"] * y + v["ty"]


def view_regions(gid: str) -> list[list[int]]:
    return regions(line_mask(gid))


# ---------- prompt ----------

class Placement(BaseModel):
    view: int  # index into the view list
    box_2d: list[int]  # [ymin, xmin, ymax, xmax], 0-1000 (Gemini's native order)
    marker: list[int]  # [y, x], 0-1000
    primary: bool  # the best single placement for a close-up crop
    count_in_view: int  # how many instances of this part appear in this view (pair of pockets = 2)


class CompOut(BaseModel):
    id: str
    status: Literal["local", "global", "not_visible"]
    reason: str
    placements: list[Placement]


class TellOut(BaseModel):
    feature: str  # short label, e.g. "knit rib collar"
    component_id: str  # matching component id from the list, or ""
    view: int
    box_2d: list[int]
    marker: list[int]


class LookalikeOut(BaseModel):
    garment_id: str
    tells: list[TellOut]


class ViewOut(BaseModel):
    index: int
    name: str  # front, back, side (outer), side (inner), top, sole, ...


class Answer(BaseModel):
    views: list[ViewOut]
    components: list[CompOut]
    lookalikes: list[LookalikeOut]


PROMPT = """You are annotating a technical flat drawing of one garment for a menswear reference: {name}.
{images}
All coordinates refer to image 1, normalised 0-1000, in your native order: box_2d = [ymin, xmin, ymax, xmax],
marker = [y, x].

The sheet holds {nviews} separate view(s) of the garment. Their regions (box_2d) are:
{views}
Name each view (e.g. front, back, side (outer), side (inner), top, sole, three-quarter).

Artist brief for this drawing: {brief}

COMPONENTS. The reference lists the parts below. Some are alternatives that this particular drawing does not show
(e.g. a variant pocket style); mark those not_visible. Do not guess a position for a part you cannot see.
{components}

For each component (same ids, same order) give:
- status: "local" if it is a part with a place on the drawing (a pocket, a collar, a heel);
  "global" if it is a property of the whole garment (fabric, cloth, an overall cut such as straight leg or high rise,
  construction throughout); give it one placement on a representative spot of the main view where the property is
  best seen, with a box around that spot (not the whole garment);
  "not_visible" if this drawing does not show it (placements = []).
  Alternatives of the same kind (e.g. two fabrics, two lapel styles): mark only the one this drawing actually shows.
  If the drawing cannot tell alternatives apart (e.g. two similar wool cloths), mark the first listed one as global and
  the others not_visible with reason "indistinguishable from <id> on this drawing".
- reason: one short phrase on what you see (or why not visible).
- placements: one per view in which the part is drawn. box_2d tight around the part in that view. If the part appears
  more than once in a view (a pair of hip pockets, two cuffs), box the single clearest instance and set count_in_view.
  marker: a point ON the part itself (inside its box), where a small ring would sit to label it; not on empty
  background. Distinct parts must get distinct marker points. primary = true on exactly one placement: the best view for
  a close-up of that part.

LOOKALIKES. Readers confuse this garment with others. For each, the text says how to tell them apart. Locate, on THIS
drawing, the feature(s) of this garment that the tell is about (e.g. "look at the collar" -> box this garment's collar).
One tell per distinct feature named (at most 3). Skip features this drawing cannot show: fabric content, cloth
weight or weave, colour-only differences, labels, patches, things inside the garment. Only shapes and parts that a reader
could point at on the drawing count. If none is drawable, return tells = [].
{lookalikes}

Return JSON only."""


def component_table(g: dict, comps: dict) -> list[dict]:
    extra = {c["id"]: c for c in g.get("new_components", [])}
    out = []
    for kind, ids in g["components"].items():
        for cid in ids:
            c = comps.get(cid) or extra.get(cid)
            assert c, f"{g['id']}: unknown component {cid}"
            out.append({"id": cid, "kind": kind, "label": c["label"], "description": c["description"]})
    # components queued for the garment in staging but not yet in data/
    pending = pending_components().get(g["id"], [])
    for cid in pending:
        if cid not in {o["id"] for o in out}:
            c = comps[cid]
            out.append({"id": cid, "kind": c["kind"], "label": c["label"], "description": c["description"], "pending": True})
    return out


def composite_white(gid: str) -> Image.Image:
    im = Image.open(colour_path(gid)).convert("RGBA")
    bg = Image.new("RGBA", im.size, "white")
    return Image.alpha_composite(bg, im).convert("RGB")


def png_bytes(im: Image.Image) -> bytes:
    import io
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def ask(client, gid: str, comps: dict) -> tuple[dict, dict]:
    g = json.loads(garment_path(gid).read_text())
    meta = json.loads((LINE / f"{gid}.json").read_text())
    table = component_table(g, comps)
    views = view_regions(gid)
    brief = BRIEF_OVERRIDE.get(gid) or " ".join(x for x in [meta.get("draw_as", ""), *meta.get("edits", [])] if x) or "(none)"
    same_frame = framing(gid)["mapping"] == "identity"
    images = ("Image 1 is the black line drawing. Image 2 is the same drawing coloured, with identical framing (same pixel grid)."
              if same_frame else "The image is the black line drawing.")
    prompt = PROMPT.format(
        images=images, name=g["name"], nviews=len(views),
        views="\n".join(f"  view {i}: {[b[1], b[0], b[3], b[2]]}" for i, b in enumerate(views)),
        brief=brief,
        components="\n".join(f"  - {c['id']} ({c['kind']}): {c['label']}. {c['description']}" for c in table),
        lookalikes="\n".join(f"  - {x['garment_id']}: {x['how_to_tell_apart']}" for x in g.get("often_confused_with", [])) or "  (none)",
    )
    line = Image.open(line_path(gid)).convert("RGB")
    t0 = time.time()
    resp = client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=png_bytes(line), mime_type="image/png"),
                  *([types.Part.from_bytes(data=png_bytes(composite_white(gid)), mime_type="image/png")] if same_frame else []),
                  prompt],
        config=types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_level="high"),
            response_mime_type="application/json",
            response_schema=Answer,
        ),
    )
    ans = Answer.model_validate_json(resp.text)
    u = resp.usage_metadata
    run = {"model": MODEL, "thinking_level": "high", "seconds": round(time.time() - t0, 1),
           "usage": {"prompt": u.prompt_token_count, "output": u.candidates_token_count, "thinking": u.thoughts_token_count}}
    return {"g": g, "table": table, "views": views, "answer": ans.model_dump(), "run": run,
            "line_image": str(line_path(gid)), "colour_image": str(colour_path(gid)), "brief": brief}, run


# ---------- convert + validate ----------

def yx_box(b: list[int]) -> list[int]:
    ymin, xmin, ymax, xmax = b
    return [xmin, ymin, xmax, ymax]


def inside(p, b, tol=0) -> bool:
    return b[0] - tol <= p[0] <= b[2] + tol and b[1] - tol <= p[1] <= b[3] + tol


def apply_refine(comps_out: list, refine: dict, views: list, problems: list) -> None:
    """Swap in second-pass tight boxes for line/edge parts when they validate; keep the first-pass box alongside."""
    fixes = {(f["id"], f["view"]): f for f in refine["fixes"]}
    for c in comps_out:
        for p in c["placements"]:
            f = fixes.get((c["id"], p["view"]))
            if not f or not f["changed"]:
                continue
            box, marker = yx_box(f["box_2d"]), [f["marker"][1], f["marker"][0]]
            ok = (len(f["box_2d"]) == 4 and all(0 <= v <= 1000 for v in box) and box[0] < box[2] and box[1] < box[3]
                  and inside(marker, box) and inside(box[:2], views[p["view"]], 15) and inside(box[2:], views[p["view"]], 15))
            area = lambda b: (b[2] - b[0]) * (b[3] - b[1])
            if ok and (area(box) <= 1.3 * area(p["box"]) or area(box) <= 5000):  # tighten, or small growth on tiny parts
                p["box_first_pass"], p["box"], p["marker"], p["refined"] = p["box"], box, marker, True
            else:
                problems.append(f"{c['id']}: refined box rejected {box} (kept first pass {p['box']})")


def apply_marks(comps_out: list, marks: dict, views: list, names: dict, problems: list) -> None:
    """Targeted placements from mark.py override the first pass (status, reason, placements)."""
    by_id = {c["id"]: c for c in comps_out}
    for m in marks["marks"]:
        c = by_id.get(m["id"])
        if c is None:
            problems.append(f"{m['id']}: marked but not a component of this garment")
            continue
        pls = []
        for p in m["placements"]:
            box, marker = yx_box(p["box_2d"]), [p["marker"][1], p["marker"][0]]
            ok = (len(p["box_2d"]) == 4 and all(0 <= v <= 1000 for v in box) and box[0] < box[2] and box[1] < box[3]
                  and inside(marker, box) and 0 <= p["view"] < len(views)
                  and inside(box[:2], views[p["view"]], 15) and inside(box[2:], views[p["view"]], 15))
            if not ok:
                problems.append(f"{m['id']}: marked placement rejected {box} {marker}")
                continue
            pls.append({"view": p["view"], "view_name": names.get(p["view"], ""), "box": box, "marker": marker,
                        "primary": p["primary"], "count_in_view": p["count_in_view"], "marked": True})
        if not pls:
            continue
        if sum(p["primary"] for p in pls) != 1:
            for k, p in enumerate(pls):
                p["primary"] = k == next((j for j, q in enumerate(pls) if q["primary"]), 0)
        c.update(status=m["status"], reason=m["reason"], placements=pls, visible=True)
        problems[:] = [x for x in problems if not x.startswith(f"{m['id']}: missing from answer")]


MATERIAL_KINDS = {"fabric", "pattern", "lining", "construction"}


def resolve_indistinguishable(comps_out: list) -> None:
    """Alternatives the drawing cannot tell apart: the first pass kept one and marked the rest not_visible. Undo the guess:
    every member gets the kept one's placement and ambiguous_with = the others. Material kinds become global (listed,
    not ringed); others (e.g. button vs zip fly under a fly shield) keep their ring at the shared spot."""
    by_id = {c["id"]: c for c in comps_out}
    groups: dict[str, set] = {}
    for c in comps_out:
        m = re.match(r"indistinguishable from ([a-z0-9-]+)", c["reason"].lower())
        if c["status"] == "not_visible" and m and m.group(1) in by_id and by_id[m.group(1)]["placements"]:
            groups.setdefault(m.group(1), {m.group(1)}).add(c["id"])
    for kept, members in groups.items():
        k = by_id[kept]
        for cid in members:
            c = by_id[cid]
            c["ambiguous_with"] = sorted(members - {cid})
            if cid != kept:
                c["placements"] = [dict(p) for p in k["placements"]]
                c["visible"] = True
                c["status"] = k["status"]
            if c["kind"] in MATERIAL_KINDS:
                c["status"] = "global"
            c["reason"] = f"drawing cannot tell {' / '.join(sorted(members))} apart"


SITE_ASPECT = 1.25  # site close-up tiles are w:h 1.25 (site/scripts/derive-images.ts CLOSEUP_ASPECT)
SITE_MIN_W = 0.16  # ...and at least 16% of the colour image wide
CROP_MAX_GROW = 2.0  # a long part's crop is at most 2x (linear) the crop fitted to its short side
CROP_PAD = 0.15  # pad the box by 15% of its size on each side
CROP_DUP_IOU = 0.75
CROP_MIN_GARMENT = 0.55  # at least 55% of a crop must be garment (cutout alpha)
CROP_CENTRE_BAND = 0.35  # marker within +-35% of the crop centre on each axis (the middle 70%)
CROP_SEARCH_GARMENT = 0.58  # search target, a little above the rule so pixel rounding never drops a crop below 55%
ANATOMY_DISTINCT_IOU = 0.4  # two anatomy close-ups overlapping more than this read as the same picture
ANATOMY_SEARCH_IOU = 0.37  # separate below this, so the site's pixel rounding never pushes a pair over the rule


def iou(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def garment_mask(gid: str) -> np.ndarray:
    """Garment pixels in the line-flat frame: the colour cutout's alpha when framing is identity, else the line silhouette."""
    return colour_mask(gid) if framing(gid)["mapping"] == "identity" else line_mask(gid)


class Coverage:
    """Fraction of garment pixels in any rectangle, via a summed-area table."""

    def __init__(self, mask: np.ndarray):
        self.H, self.W = mask.shape
        self.sat = np.pad(mask.astype(np.int64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))

    def frac(self, x0, y0, x1, y1) -> float:
        x0, y0 = int(max(0, x0)), int(max(0, y0))
        x1, y1 = int(min(self.W, x1)), int(min(self.H, y1))
        if x1 <= x0 or y1 <= y0:
            return 0.0
        s = self.sat
        return float(s[y1, x1] - s[y0, x1] - s[y1, x0] + s[y0, x0]) / ((x1 - x0) * (y1 - y0))


def crop_geometry(fr: dict, view: int) -> tuple[float, float, tuple, tuple]:
    """Crop shape, in line-flat normalised units, that comes out as the site's close-up tile on the colour drawing:
    (w/h ratio, minimum width, allowed x range, allowed y range). The site grows every crop to SITE_ASPECT with a
    minimum width of SITE_MIN_W of the colour image and shifts it inside the image (site/scripts/derive-images.ts
    toAspect); cutting crops that way here makes that step a no-op, so the rules below hold for what the page shows."""
    cw, ch = fr["colour_size"]
    if fr["mapping"] == "identity":
        sx = sy = 1.0
        tx = ty = 0.0
    else:
        v = fr["views"][view]
        sx, sy, tx, ty = v["sx"], v["sy"], v["tx"], v["ty"]
    ratio = SITE_ASPECT * sy * ch / (sx * cw)
    xr = (max(0.0, -tx / sx), min(1000.0, (1000 - tx) / sx))
    yr = (max(0.0, -ty / sy), min(1000.0, (1000 - ty) / sy))
    return ratio, SITE_MIN_W * 1000 / sx, xr, yr


def make_crop(box, marker, cov: Coverage, geom) -> tuple[list[int], float, list]:
    """Crops at the site's tile shape (crop_geometry). Base size: the box padded 15%, grown to the tile shape, but for a
    long part at most CROP_MAX_GROW x the crop fitted to its short side (then centred on the marker); never below the
    site's minimum width. Searched at three scales and at positions that keep the part's centre (the marker, for a
    part longer than the crop) in the middle 70% and the whole box inside when it fits. Among crops with >= 55%
    garment pixels, take the one whose centre is closest to the part's centre (slight preference for the larger
    scale); if none reaches 55%, the one with the most garment. Also returns every passing candidate, best first, for
    separate_anatomy to nudge with."""
    ratio, min_w, (xlo, xhi), (ylo, yhi) = geom
    W, H = cov.W, cov.H
    x0, y0, x1, y1 = box
    bcx, bcy = (x0 + x1) / 2, (y0 + y1) / 2
    pw, ph = max(1.0, (x1 - x0) * (1 + 2 * CROP_PAD)), max(1.0, (y1 - y0) * (1 + 2 * CROP_PAD))
    fit_w, narrow_w = max(pw, ph * ratio), min(pw, ph * ratio)
    max_w = min(xhi - xlo, (yhi - ylo) * ratio)
    w0 = min(max(min(fit_w, CROP_MAX_GROW * narrow_w), min_w), max_w)

    def span(c, lo, hi, mk, a_lo, a_hi):
        ctr = (lo + hi) / 2 if hi - lo <= c else mk  # the part's centre, or the marker for a part longer than the crop
        band = (CROP_CENTRE_BAND - 0.03) * c  # middle band, with a margin for rounding
        a, b = ctr - band, ctr + band
        if hi - lo <= c:  # whole box inside, if it fits
            a2, b2 = max(a, hi - c / 2), min(b, lo + c / 2)
            if a2 <= b2:
                a, b = a2, b2
        a, b = max(a, a_lo + c / 2), min(b, a_hi - c / 2)  # inside the image
        return (a, b) if a <= b else (min(max(mk, a_lo + c / 2), a_hi - c / 2),) * 2

    cands, seen = [], set()
    for scale in (1.0, 0.85, 0.7):
        w = min(max(w0 * scale, min_w), max_w)
        if w in seen:
            continue
        seen.add(w)
        h = w / ratio
        ax, bx = span(w, x0, x1, marker[0], xlo, xhi)
        ay, by = span(h, y0, y1, marker[1], ylo, yhi)
        for cx in np.linspace(ax, bx, 15):
            for cy in np.linspace(ay, by, 15):
                crop = [round(cx - w / 2), round(cy - h / 2), round(cx + w / 2), round(cy + h / 2)]
                f = cov.frac(crop[0] * W / 1000, crop[1] * H / 1000, crop[2] * W / 1000, crop[3] * H / 1000)
                off = float(np.hypot((cx - bcx) / w, (cy - bcy) / h)) + 0.15 * (1 - scale)
                cands.append(((0, off) if f >= CROP_SEARCH_GARMENT else (1, -f), crop, round(f, 3)))
    cands.sort(key=lambda c: c[0])
    best = cands[0]
    return best[1], best[2], [(c[1], c[2]) for c in cands if c[0][0] == 0]


def apply_alts(comps_out: list, alts: dict, views: list, names: dict, problems: list) -> None:
    """Extra (non-primary) placements from alt.py: another instance of a part, so its anatomy close-up can differ
    from a neighbour's. separate_anatomy decides whether to use them."""
    by_id = {c["id"]: c for c in comps_out}
    for a in alts["alts"]:
        c = by_id.get(a["id"])
        p = a["placement"]
        box, marker = yx_box(p["box_2d"]), [p["marker"][1], p["marker"][0]]
        ok = (c is not None and all(0 <= v <= 1000 for v in box) and box[0] < box[2] and box[1] < box[3] and inside(marker, box)
              and 0 <= p["view"] < len(views) and inside(box[:2], views[p["view"]], 15) and inside(box[2:], views[p["view"]], 15))
        if not ok:
            problems.append(f"{a['id']}: alternative placement rejected {box}")
            continue
        c["placements"].append({"view": p["view"], "view_name": names.get(p["view"], ""), "box": box, "marker": marker,
                                "primary": False, "count_in_view": p["count_in_view"], "alt": True})


def anatomy_ids(gid: str) -> set[str]:
    """Components the garment page shows as anatomy close-ups (patched page file wins over data/)."""
    patched = SECOND / f"{gid}.page.json"
    page = json.loads(patched.read_text())["page"] if patched.exists() else (json.loads(garment_path(gid).read_text()).get("editorial") or {}).get("page", {})
    return {a["component_id"] for a in page.get("anatomy", [])}


def add_crops(pls: list[dict], names: list[str], cov: Coverage, fr: dict) -> None:
    for p in pls:
        p["crop"], p["crop_garment"], p["_cands"] = make_crop(p["box"], p["marker"], cov, crop_geometry(fr, p["view"]))


def annotate_shared(pls: list[dict], names: list[str]) -> None:
    for p in pls:
        p.pop("crop_shared_with", None)
    for i in range(len(pls)):
        for j in range(len(pls)):
            if i != j and pls[i]["view"] == pls[j]["view"] and names[i] != names[j] and iou(pls[i]["crop"], pls[j]["crop"]) > CROP_DUP_IOU:
                pls[i].setdefault("crop_shared_with", []).append(names[j])


def separate_anatomy(comps_out: list, anatomy: set[str], problems: list, clashes: list) -> None:
    """Two anatomy close-ups on one page must not show the same picture. Choose one placement per anatomy part (any
    placement whose crop passes the garment rule, including alternatives from alt.py) so that as few pairs as possible
    coincide, then as few primaries as possible change. Pairs that still coincide are reported."""
    import itertools
    comps = [c for c in comps_out if c["id"] in anatomy and c["placements"]]
    if len(comps) < 2:
        return

    def clash(p, q):
        return p["view"] == q["view"] and iou(p["crop"], q["crop"]) > ANATOMY_SEARCH_IOU

    options = []
    for c in comps:
        cur = next(p for p in c["placements"] if p["primary"])
        opts = [cur] + [p for p in c["placements"] if p is not cur and p["crop_garment"] >= CROP_SEARCH_GARMENT]
        options.append(opts)
    best, best_key = None, None
    total = 1
    for o in options:
        total *= len(o)
    combos = itertools.product(*options) if total <= 20000 else [tuple(o[0] for o in options)]
    for combo in combos:
        n_clash = sum(clash(combo[i], combo[j]) for i in range(len(combo)) for j in range(i + 1, len(combo)))
        n_moved = sum(not p["primary"] for p in combo)
        n_thin = sum(p["crop_garment"] < CROP_SEARCH_GARMENT for p in combo)  # prefer a placement whose crop passes
        key = (n_clash, n_thin, n_moved, -sum(p["crop_garment"] for p in combo))
        if best_key is None or key < best_key:
            best_key, best = key, combo
    for c, chosen in zip(comps, best):
        if chosen["primary"]:
            continue
        others = [x["id"] for x, q in zip(comps, best) if x is not c]
        for p in c["placements"]:
            p["primary"] = p is chosen
        chosen["primary_reason"] = "anatomy close-up distinct from " + ", ".join(others)
    best = list(best)
    for i in range(len(comps)):  # still coinciding: slide one crop to another passing position (make_crop candidates)
        for j in range(i + 1, len(comps)):
            if not clash(best[i], best[j]):
                continue
            for k in (j, i):
                p = best[k]
                rest = [q for n, q in enumerate(best) if n != k]
                for crop, f in p.get("_cands", []):
                    trial = dict(p, crop=crop)
                    if not any(clash(trial, q) for q in rest):
                        p["crop"], p["crop_garment"] = crop, f
                        break
                if not clash(best[i], best[j]):
                    break
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            if clash(best[i], best[j]):
                problems.append(f"anatomy crops of {comps[i]['id']} and {comps[j]['id']} coincide and neither has another placement")
                clashes.append((comps[i]["id"], comps[j]["id"]))


def build(gid: str, raw: dict) -> dict:
    ans, views, table = raw["answer"], raw["views"], list(raw["table"])
    for cid in pending_components().get(gid, []):  # queued after the first pass
        if cid not in {t["id"] for t in table}:
            c = next(x for x in all_components() if x["id"] == cid)
            table.append({"id": cid, "kind": c["kind"], "label": c["label"], "description": c["description"], "pending": True})
    names = {v["index"]: v["name"] for v in ans["views"]}
    view_out = [{"index": i, "name": names.get(i, f"view {i}"), "box": b} for i, b in enumerate(views)]
    problems = []

    def place(p, who):
        box, marker = yx_box(p["box_2d"]), [p["marker"][1], p["marker"][0]]
        if len(p["box_2d"]) != 4 or len(p["marker"]) != 2:
            problems.append(f"{who}: malformed coords")
        if not all(0 <= v <= 1000 for v in box) or box[0] >= box[2] or box[1] >= box[3]:
            problems.append(f"{who}: box outside image or inverted {box}")
        if not inside(marker, box):
            problems.append(f"{who}: marker {marker} outside its box {box}")
        if not 0 <= p["view"] < len(views):
            problems.append(f"{who}: bad view index {p['view']}")
        elif not (inside(box[:2], views[p["view"]], 15) and inside(box[2:], views[p["view"]], 15)):
            problems.append(f"{who}: box {box} spills out of view {p['view']} {views[p['view']]}")
        return box, marker

    by_id = {c["id"]: c for c in ans["components"]}
    comps_out = []
    for c in table:
        a = by_id.get(c["id"])
        if a is None:
            problems.append(f"{c['id']}: missing from answer")
            a = {"status": "not_visible", "reason": "missing from model answer", "placements": []}
        pls = []
        for p in a["placements"]:
            box, marker = place(p, c["id"])
            pls.append({"view": p["view"], "view_name": names.get(p["view"], ""), "box": box, "marker": marker,
                        "primary": p["primary"], "count_in_view": p["count_in_view"]})
        if a["status"] != "not_visible" and not pls:
            problems.append(f"{c['id']}: {a['status']} but no placements")
        if pls and sum(p["primary"] for p in pls) != 1:
            problems.append(f"{c['id']}: {sum(p['primary'] for p in pls)} primary placements (fixed: first kept)")
            for k, p in enumerate(pls):
                p["primary"] = k == next((j for j, q in enumerate(pls) if q["primary"]), 0)
        comps_out.append({"id": c["id"], "kind": c["kind"], "label": c["label"], "visible": bool(pls) and a["status"] != "not_visible",
                          "status": a["status"], "reason": a["reason"], "placements": pls,
                          **({"pending_component": True} if c.get("pending") else {})})
    for extra in set(by_id) - {c["id"] for c in table}:
        problems.append(f"{extra}: answered but not a component of this garment (dropped)")

    refine = raw.get("refine", "load")
    if refine == "load":
        rp = OUT / "raw_refine" / f"{gid}.json"
        refine = json.loads(rp.read_text()) if rp.exists() else None
    if refine:
        apply_refine(comps_out, refine, views, problems)
    lp = OUT / "raw_refine" / f"{gid}--lapel.json"
    if raw.get("refine", "load") == "load" and lp.exists():
        apply_refine(comps_out, json.loads(lp.read_text()), views, problems)
    resolve_indistinguishable(comps_out)
    mp = OUT / "raw_refine" / f"{gid}--mark.json"
    if raw.get("refine", "load") == "load" and mp.exists():
        apply_marks(comps_out, json.loads(mp.read_text()), views, names, problems)

    # duplicate markers: different components sharing (almost) the same point in the same view
    pts = [(c["id"], p["view"], p["marker"]) for c in comps_out for p in c["placements"]]
    amb = {c["id"]: set(c.get("ambiguous_with", [])) for c in comps_out}
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            (a, va, pa), (b, vb, pb) = pts[i], pts[j]
            if b in amb.get(a, ()):  # alternatives the drawing can't tell apart share a placement on purpose
                continue
            if va == vb and np.hypot(pa[0] - pb[0], pa[1] - pb[1]) < MIN_MARKER_GAP:
                problems.append(f"markers of {a} and {b} within 3% in view {va}")

    looks = []
    for lk in ans["lookalikes"]:
        tells = []
        for t in lk["tells"]:
            box, marker = place(t, f"tell {lk['garment_id']}/{t['feature']}")
            tells.append({"feature": t["feature"], "component_id": t["component_id"] or None, "view": t["view"],
                          "view_name": names.get(t["view"], ""), "box": box, "marker": marker})
        looks.append({"garment_id": lk["garment_id"], "tells": tells})
    wanted = {x["garment_id"] for x in raw["g"].get("often_confused_with", [])}
    if wanted != {x["garment_id"] for x in looks}:
        problems.append(f"lookalikes mismatch: wanted {sorted(wanted)}, got {sorted(x['garment_id'] for x in looks)}")

    size = Image.open(line_path(gid)).size
    ap_ = OUT / "raw_refine" / f"{gid}--alt.json"
    if raw.get("refine", "load") == "load" and ap_.exists():
        apply_alts(comps_out, json.loads(ap_.read_text()), views, names, problems)
    cov, fr = Coverage(garment_mask(gid)), framing(gid)
    cpls, cnames = [p for c in comps_out for p in c["placements"]], [c["id"] for c in comps_out for p in c["placements"]]
    add_crops(cpls, cnames, cov, fr)
    clashes: list = []
    separate_anatomy(comps_out, anatomy_ids(gid), problems, clashes)
    annotate_shared(cpls, cnames)
    tpls = [t for lk in looks for t in lk["tells"]]
    tnames = [f"{lk['garment_id']}/{t['feature']}" for lk in looks for t in lk["tells"]]
    add_crops(tpls, tnames, cov, fr)
    annotate_shared(tpls, tnames)
    for p in cpls + tpls:
        p.pop("_cands", None)

    return {"garment_id": gid, "line_image": raw.get("line_image", str(LINE / f"{gid}.png")),
            "colour_image": str(colour_path(gid)), "coords": "normalised 0-1000 of the line flat; box/crop [x0, y0, x1, y1], marker [x, y]",
            "framing": framing(gid), "views": view_out, "components": comps_out, "lookalike_tells": looks,
            "problems": problems, "run": raw["run"]}


# ---------- contact sheet ----------

PALETTE = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#008080", "#f032e6", "#9a6324", "#800000",
           "#808000", "#000075", "#469990", "#e6a700", "#a9a9a9"]


def font(size):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


LEGEND_W = 420


def draw_items(im: Image.Image, items: list[tuple], title: str) -> Image.Image:
    """items: (number, legend text, colour, box or None, marker). Boxes thin, numbered tags at markers, text in a legend."""
    im = im.convert("RGB").copy()
    w, h = im.size
    d = ImageDraw.Draw(im)
    tagf = font(13)
    for num, _, col, box, marker in items:
        if box is not None:
            d.rectangle([box[0] * w / 1000, box[1] * h / 1000, box[2] * w / 1000, box[3] * h / 1000], outline=col, width=2)
    for num, _, col, box, marker in items:
        mx, my = marker[0] * w / 1000, marker[1] * h / 1000
        d.ellipse([mx - 8, my - 8, mx + 8, my + 8], outline=col, width=3)
        tx, ty = mx + 7, my - 24
        tw = d.textlength(str(num), font=tagf)
        d.rounded_rectangle([tx, ty, tx + tw + 8, ty + 17], radius=4, fill=col)
        d.text((tx + 4, ty + 1), str(num), fill="white", font=tagf)
    head_h = 36
    out = Image.new("RGB", (w + LEGEND_W, h + head_h), "white")
    hd = ImageDraw.Draw(out)
    hd.rectangle([0, 0, w + LEGEND_W, head_h], fill="#222")
    hd.text((10, 7), title, fill="white", font=font(18))
    out.paste(im, (0, head_h))
    lf = font(14)
    seen, y = set(), head_h + 10
    for num, text, col, _, _ in items:
        if (num, text) in seen:
            continue
        seen.add((num, text))
        hd.rounded_rectangle([w + 8, y, w + 34, y + 18], radius=4, fill=col)
        hd.text((w + 12, y + 1), str(num), fill="white", font=font(13))
        lines = wrap(text, 44)
        for k, ln in enumerate(lines):
            hd.text((w + 40, y + 1 + 18 * k), ln, fill="#222", font=lf)
        y += 18 * len(lines) + 4
    return out


def wrap(text: str, n: int) -> list[str]:
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return out + [line]


def crop_strip(colour: Image.Image, pos: dict, items: list[tuple], width: int) -> Image.Image:
    """Thumbnails of every primary crop on the colour image, as the page would show them."""
    W, H = colour.size
    th = 150
    tiles = []
    for num, text, col, p in items:
        b = map_box(pos["framing"], p["crop"])
        c = colour.crop((round(b[0] * W / 1000), round(b[1] * H / 1000), round(b[2] * W / 1000), round(b[3] * H / 1000)))
        c = c.resize((max(1, round(c.width * th / c.height)), th))
        if c.width > 2 * th:
            c = c.resize((2 * th, round(c.height * 2 * th / c.width)))
        tile = Image.new("RGB", (max(c.width, 120), th + 22), "white")
        tile.paste(c, (0, 0))
        td = ImageDraw.Draw(tile)
        td.rectangle([0, 0, c.width - 1, c.height - 1], outline=col, width=2)
        td.text((2, th + 3), f"{num} {text}"[:max(12, tile.width // 8)], fill=col, font=font(12))
        tiles.append(tile)
    rows, row, x = [], [], 0
    for t in tiles:
        if row and x + t.width + 8 > width:
            rows.append(row)
            row, x = [], 0
        row.append(t)
        x += t.width + 8
    if row:
        rows.append(row)
    out = Image.new("RGB", (width, 36 + sum(max(t.height for t in r) + 8 for r in rows)), "white")
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, width, 36], fill="#222")
    d.text((10, 7), f"{pos['garment_id']}  primary crops (colour) and tell crops", fill="white", font=font(18))
    y = 44
    for r in rows:
        x = 8
        for t in r:
            out.paste(t, (x, y))
            x += t.width + 8
        y += max(t.height for t in r) + 8
    return out


def map_box(fr: dict, b: list) -> list:
    x0, y0 = to_colour(fr, b[0], b[1])
    x1, y1 = to_colour(fr, b[2], b[3])
    return [x0, y0, x1, y1]


def sheet(gid: str, pos: dict) -> Path:
    comp_items, crop_items, k = [], [], 0
    for c in pos["components"]:
        if not c["visible"]:
            continue
        k += 1
        col = PALETTE[(k - 1) % len(PALETTE)]
        glob_ = c["status"] == "global"
        for p in c["placements"]:
            extra = (" (pending)" if c.get("pending_component") else "") + (" (global)" if glob_ else "") + (" x" + str(p["count_in_view"]) if p["count_in_view"] > 1 else "") \
                + (" [refined]" if p.get("refined") else "") \
                + (f" (can't tell from {', '.join(c['ambiguous_with'])})" if c.get("ambiguous_with") else "")
            comp_items.append((k, f"{c['id']}{extra}", col, None if glob_ else p["box"], p["marker"]))
            if p["primary"] and not glob_:
                crop_items.append((k, c["id"], col, p))
    tell_items, t_n = [], 0
    for i, lk in enumerate(pos["lookalike_tells"]):
        col = PALETTE[i % len(PALETTE)]
        for t in lk["tells"]:
            t_n += 1
            tell_items.append((f"T{t_n}", f"vs {lk['garment_id']}: {t['feature']}", col, t["box"], t["marker"]))
            crop_items.append((f"T{t_n}", f"vs {lk['garment_id']}", col, t))
    view_items = [(f"V{v['index']}", f"view {v['index']}: {v['name']}", "#888888", v["box"],
                   [(v["box"][0] + v["box"][2]) / 2, v["box"][1]]) for v in pos["views"]]
    line = Image.open(pos["line_image"])
    colour = composite_white(gid)
    fr = pos["framing"]
    panels = [draw_items(line, comp_items, f"{gid}  components on line flat"),
              draw_items(colour, [(n, t, c, None if b is None else map_box(fr, b), list(to_colour(fr, *m))) for n, t, c, b, m in comp_items],
                         f"{gid}  components on colour (mapping: {fr['mapping']})"),
              draw_items(line, tell_items + view_items, f"{gid}  lookalike tells + view regions")]
    w = panels[0].width
    panels = [p if p.width == w else p.resize((w, round(p.height * w / p.width))) for p in panels]
    panels.append(crop_strip(colour, pos, crop_items, w))
    hidden = [f"{c['id']}: {c['reason']}" for c in pos["components"] if not c["visible"]]
    probs = pos["problems"]
    f = font(16)
    lines = ["NOT VISIBLE: " + ("; ".join(hidden) or "none")] + ["PROBLEM: " + p for p in probs]
    # wrap
    wrapped = []
    for ln in lines:
        while len(ln) > w // 9:
            cut = ln.rfind(" ", 0, w // 9)
            cut = cut if cut > 0 else w // 9
            wrapped.append(ln[:cut])
            ln = "    " + ln[cut:].lstrip()
        wrapped.append(ln)
    foot = Image.new("RGB", (w, 22 * len(wrapped) + 12), "white")
    fd = ImageDraw.Draw(foot)
    for i, ln in enumerate(wrapped):
        fd.text((10, 6 + 22 * i), ln, fill="#b00" if ln.startswith("PROBLEM") else "#333", font=f)
    out = Image.new("RGB", (w, sum(p.height for p in panels) + foot.height), "white")
    y = 0
    for p in panels + [foot]:
        out.paste(p, (0, y))
        y += p.height
    path = SHEETS / f"{gid}.png"
    out.save(path)
    return path


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--sheets-only", action="store_true", help="rebuild json+sheets from saved raw answers")
    ap.add_argument("--redo", action="store_true", help="re-ask even if a raw answer exists")
    ap.add_argument("--line", type=Path, help="replacement line flat (single id only)")
    ap.add_argument("--colour", type=Path, help="replacement colour cutout matching --line (single id only)")
    ap.add_argument("--brief", help="replacement artist brief (single id only)")
    args = ap.parse_args()
    if args.line or args.colour or args.brief:
        assert len(args.ids) == 1, "--line/--colour/--brief need exactly one id"
        if args.line:
            LINE_OVERRIDE[args.ids[0]] = args.line
        if args.colour:
            COLOUR_OVERRIDE[args.ids[0]] = args.colour
        if args.brief:
            BRIEF_OVERRIDE[args.ids[0]] = args.brief
    ids = [p.stem for p in garment_paths()] if args.all else (args.ids or SAMPLES)
    SHEETS.mkdir(parents=True, exist_ok=True)
    (OUT / "raw").mkdir(exist_ok=True)
    comps = {c["id"]: c for c in all_components()}
    client = None if args.sheets_only else genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def one(gid):
        rawp = OUT / "raw" / f"{gid}.json"
        if not args.sheets_only and (args.redo or not rawp.exists()):
            for attempt in range(3):
                try:
                    raw, run = ask(client, gid, comps)
                    break
                except Exception as e:  # API hiccups / malformed JSON: retry, then give up loudly
                    print(f"{gid}: attempt {attempt + 1} failed: {e!r}", flush=True)
                    if attempt == 2:
                        raise
                    time.sleep(5)
            rawp.write_text(json.dumps(raw, indent=1))
        raw = json.loads(rawp.read_text())
        use_raw_images(gid, raw)
        pos = build(gid, raw)
        (OUT / f"{gid}.json").write_text(json.dumps(pos, indent=1))
        sheet(gid, pos)
        vis = sum(c["visible"] for c in pos["components"])
        print(f"{gid}: {vis}/{len(pos['components'])} visible, {len(pos['problems'])} problems, "
              f"{pos['framing']['mapping']} iou {pos['framing'].get('silhouette_iou', pos['framing'].get('warped_iou'))}, {raw['run']['seconds']}s", flush=True)
        return gid

    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(one, g) for g in ids]
        for f in futs:
            try:
                f.result()
            except Exception as e:
                print(f"FAILED: {e!r}", flush=True)


if __name__ == "__main__":
    main()
