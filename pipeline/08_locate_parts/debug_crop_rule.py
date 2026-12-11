"""Check every crop against the crop rule and render anatomy crops for a few garments.

Rule: at least 55% garment pixels (colour cutout alpha, mapped into the colour frame) and centred on its own part
(the part's centre, or the marker for a part longer than the crop, within the middle 70% on both axes). Also counts anatomy pairs that still share a picture.
All checks run on the close-up as the site cuts it (site/scripts/derive-images.ts: toPx on the colour drawing, then
toAspect 1.25 with min width 16%); also reports how far the site moves a crop edge (0-2 px = the site step is a no-op).

usage: uv run --with scipy python pipeline/08_locate_parts/debug_crop_rule.py [--render id ...]
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import locate  # noqa: E402

MIN_GARMENT = 0.55
CENTRE_BAND = (0.15, 0.85)


def to_aspect(b, aspect, W, H, min_w=0):
    """Port of site/src/lib/geometry.ts toAspect (pixel box)."""
    w, h = max(b[2] - b[0], min_w), b[3] - b[1]
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    if w > W:
        w, h = W, W / aspect
    if h > H:
        h, w = H, H * aspect
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    x0 = min(max(0, round(cx - w / 2)), round(W - w))
    y0 = min(max(0, round(cy - h / 2)), round(H - h))
    return [x0, y0, x0 + round(w), y0 + round(h)]


def affine(fr: dict, view: int):
    if fr["mapping"] == "identity":
        return 1.0, 1.0, 0.0, 0.0
    v = fr["views"][view]
    return v["sx"], v["sy"], v["tx"], v["ty"]


def site_cut(fr: dict, view: int, crop: list) -> tuple[list, list, int]:
    """(pixel box on the colour drawing, the same box back in line-flat normalised units, largest edge shift in px)."""
    W, H = fr["colour_size"]
    sx, sy, tx, ty = affine(fr, view)
    c = [sx * crop[0] + tx, sy * crop[1] + ty, sx * crop[2] + tx, sy * crop[3] + ty]
    px = [round(c[0] / 1000 * W), round(c[1] / 1000 * H), round(c[2] / 1000 * W), round(c[3] / 1000 * H)]
    b = to_aspect(px, locate.SITE_ASPECT, W, H, round(W * locate.SITE_MIN_W))
    line = [(b[0] * 1000 / W - tx) / sx, (b[1] * 1000 / H - ty) / sy, (b[2] * 1000 / W - tx) / sx, (b[3] * 1000 / H - ty) / sy]
    return b, line, max(abs(a - q) for a, q in zip(b, px))


def garment_fraction(gid: str, fr: dict, view: int, crop: list) -> float:
    m = locate.colour_mask(gid)
    b, _, _ = site_cut(fr, view, crop)
    sub = m[b[1]:b[3], b[0]:b[2]]
    return float(sub.mean()) if sub.size else 0.0


def data_anatomy(gid: str) -> set[str]:
    page = (json.loads(locate.garment_path(gid).read_text()).get("editorial") or {}).get("page") or {}
    return {a["component_id"] for a in page.get("anatomy", [])}


def centred(crop: list, marker: list, box: list) -> bool:
    """The part's centre (or, on an axis where the part is longer than the crop, the marker) in the middle 70%."""
    w, h = crop[2] - crop[0], crop[3] - crop[1]
    cx = (box[0] + box[2]) / 2 if box[2] - box[0] <= w else marker[0]
    cy = (box[1] + box[3]) / 2 if box[3] - box[1] <= h else marker[1]
    fx = (cx - crop[0]) / w
    fy = (cy - crop[1]) / h
    return CENTRE_BAND[0] <= fx <= CENTRE_BAND[1] and CENTRE_BAND[0] <= fy <= CENTRE_BAND[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", nargs="*", default=[])
    ap.add_argument("--dir", type=Path, help="check data/illustrations-style sidecars here (positions nested, data/ images)")
    args = ap.parse_args()
    n = fail_g = fail_c = fail_any = max_shift = 0
    fails, anat_pairs = [], []
    for f in sorted((args.dir or locate.OUT).glob("*.json")):
        if f.name in ("marks.json", "pending_components.json"):
            continue
        d = json.loads(f.read_text())
        if "positions" in d:  # sidecar: positions nested, located on the data/ images
            gid, d = d["garment_id"], d["positions"]
            locate.LINE_OVERRIDE[gid] = locate.PROJECT / "data" / (d.get("line_image") or f"illustrations/{gid}.png")
            locate.COLOUR_OVERRIDE[gid] = locate.PROJECT / "data" / "illustrations" / "colour" / f"{gid}.png"
        else:
            gid = d["garment_id"]
            locate.use_raw_images(gid, d)
        fr = d["framing"]
        an = data_anatomy(gid) if args.dir else locate.anatomy_ids(gid)
        for c in d["components"]:
            if c["status"] == "global":
                continue
            for p in c["placements"]:
                n += 1
                g = garment_fraction(gid, fr, p["view"], p["crop"])
                _, site_line, shift = site_cut(fr, p["view"], p["crop"])
                max_shift = max(max_shift, shift)
                ok_g, ok_c = g >= MIN_GARMENT, centred(site_line, p["marker"], p["box"])
                fail_g += not ok_g
                fail_c += not ok_c
                if not (ok_g and ok_c):
                    fail_any += 1
                    fails.append((gid, c["id"], p["view"], round(g, 2), ok_c, p["primary"] and c["id"] in an))
        prim = [(c["id"], p) for c in d["components"] for p in c["placements"] if p["primary"] and c["id"] in an]
        for i in range(len(prim)):
            for j in range(i + 1, len(prim)):
                (a, pa), (b, pb) = prim[i], prim[j]
                if pa["view"] == pb["view"] and locate.iou(site_cut(fr, pa["view"], pa["crop"])[0],
                                                           site_cut(fr, pb["view"], pb["crop"])[0]) > locate.ANATOMY_DISTINCT_IOU:
                    anat_pairs.append((gid, a, b))
    print(f"local placements {n}: fail garment>=55% {fail_g}, fail centred {fail_c}, fail either {fail_any}; "
          f"anatomy crops failing {sum(x[5] for x in fails)}; anatomy pairs sharing a picture {len(anat_pairs)}; "
          f"largest site re-cut shift {max_shift} px")
    for x in fails:
        if x[5]:
            print("  anatomy fail:", *x[:5])
    for x in anat_pairs:
        print("  shared anatomy pair:", *x)

    if args.render:
        tiles = []
        for gid in args.render:
            d = json.loads((locate.OUT / f"{gid}.json").read_text())
            fr = d["framing"]
            col = Image.open(locate.colour_path(gid)).convert("RGBA")
            bg = Image.new("RGBA", col.size, (244, 242, 238, 255))
            col = Image.alpha_composite(bg, col).convert("RGB")
            W, H = col.size
            an = locate.anatomy_ids(gid)
            for c in d["components"]:
                if c["id"] not in an:
                    continue
                for p in c["placements"]:
                    if not p["primary"]:
                        continue
                    b = locate.map_box(fr, p["crop"])
                    t = col.crop((round(b[0] * W / 1000), round(b[1] * H / 1000), round(b[2] * W / 1000), round(b[3] * H / 1000)))
                    t = t.resize((max(1, round(t.width * 200 / t.height)), 200))
                    g = garment_fraction(gid, fr, p["view"], p["crop"])
                    tile = Image.new("RGB", (max(t.width, 150), 236), "white")
                    tile.paste(t, (0, 0))
                    td = ImageDraw.Draw(tile)
                    td.text((2, 204), f"{gid[:16]}:{c['id'][:18]}", fill="black", font=locate.font(11))
                    td.text((2, 219), f"garment {g:.0%} v{p['view']}{' centred' if centred(p['crop'], p['marker'], p['box']) else ' OFF-CENTRE'}",
                            fill="black" if g >= MIN_GARMENT else "red", font=locate.font(11))
                    tiles.append(tile)
        cols = 6
        rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
        out = Image.new("RGB", (cols * 330, 246 * len(rows)), "white")
        for r, row in enumerate(rows):
            x = 0
            for t in row:
                out.paste(t, (x, r * 246))
                x += t.width + 10
        path = locate.OUT / "anatomy_crops_check.png"
        out.save(path)
        print("rendered", path)


if __name__ == "__main__":
    main()
