"""Re-cut every crop at the site's close-up shape (locate.crop_geometry / make_crop) and re-separate the anatomy
close-ups, from the current data/illustrations/<id>.json (work/pending_fix/<id>.json where present). No model calls.

Writes work/aspect_fix/<id>.json (whole sidecar) for every garment; these were copied over data/illustrations/<id>.json.

usage (from the repo root): uv run --with scipy python pipeline/08_locate_parts/aspect_fix.py [ids...]
"""

import json
import sys

ids_arg = sys.argv[1:]
sys.argv = sys.argv[:1]
import locate  # noqa: E402

DATA = locate.PROJECT / "data"
PENDING_FIX = locate.OUT / "pending_fix"
HERE = locate.OUT / "aspect_fix"

# Hand corrections (read off the drawings by eye): gid -> component -> [(view, box, marker, primary)].
HAND = {
    # the front drawcord (cord ends at the hem below the fly) and the back cord at the fishtail split; the
    # channel at the waist is a separate waist drawcord
    "m-65-fishtail-parka": {"drawcord-hem": [(0, [240, 895, 300, 960], [256, 925], True),
                                             (1, [703, 900, 753, 965], [728, 935], False)]},
}


def apply_hand(gid: str, pos: dict) -> None:
    names = {v["index"]: v["name"] for v in pos["views"]}
    for cid, pls in HAND.get(gid, {}).items():
        c = next(c for c in pos["components"] if c["id"] == cid)
        out = []
        for view, box, marker, primary in pls:
            vb = next(v["box"] for v in pos["views"] if v["index"] == view)
            assert locate.inside(marker, box) and locate.inside(box[:2], vb, 15) and locate.inside(box[2:], vb, 15), (gid, cid, box)
            out.append({"view": view, "view_name": names[view], "box": box, "marker": marker, "primary": primary,
                        "count_in_view": 1, "crop": box, "marked": True})
        c["placements"] = out


def anatomy(gid: str) -> set[str]:
    g = json.loads(locate.garment_path(gid).read_text())
    page = (g.get("editorial") or {}).get("page") or {}
    return {a["component_id"] for a in page.get("anatomy", [])}


def fix(gid: str) -> dict:
    src = PENDING_FIX / f"{gid}.json"
    side = json.loads((src if src.exists() else DATA / "illustrations" / f"{gid}.json").read_text())
    pos = side["positions"]
    locate.LINE_OVERRIDE[gid] = DATA / (pos.get("line_image") or f"illustrations/{gid}.png")
    locate.COLOUR_OVERRIDE[gid] = DATA / "illustrations" / "colour" / f"{gid}.png"
    apply_hand(gid, pos)
    fr = pos["framing"]
    mask = locate.colour_mask(gid) if fr["mapping"] == "identity" else locate.line_mask(gid)
    size = fr["colour_size"] if fr["mapping"] == "identity" else fr["line_size"]
    assert [mask.shape[1], mask.shape[0]] == size, (gid, mask.shape, size)
    cov = locate.Coverage(mask)

    comps = pos["components"]
    problems = [p for p in pos.get("problems", []) if not p.startswith("anatomy crops of")]
    cpls = [p for c in comps for p in c["placements"]]
    cnames = [c["id"] for c in comps for p in c["placements"]]
    locate.add_crops(cpls, cnames, cov, fr)
    clashes: list = []
    locate.separate_anatomy([c for c in comps if c["status"] == "local"], anatomy(gid), problems, clashes)
    locate.annotate_shared(cpls, cnames)
    looks = pos.get("lookalike_tells", [])
    tpls = [t for lk in looks for t in lk["tells"]]
    tnames = [f"{lk['garment_id']}/{t['feature']}" for lk in looks for t in lk["tells"]]
    locate.add_crops(tpls, tnames, cov, fr)
    locate.annotate_shared(tpls, tnames)
    for p in cpls + tpls:
        p.pop("_cands", None)
        if not p.get("crop_shared_with"):
            p.pop("crop_shared_with", None)
    pos["problems"] = problems
    (HERE / f"{gid}.json").write_text(json.dumps(side, indent=1) + "\n")
    return {"gid": gid, "clashes": clashes}


def main():
    HERE.mkdir(parents=True, exist_ok=True)
    ids = ids_arg or sorted(p.stem for p in (DATA / "illustrations").glob("*.json"))
    left = [r for r in map(fix, ids) if r["clashes"]]
    print(f"{len(ids)} garments written; anatomy pairs still coinciding: {sum(len(r['clashes']) for r in left)}")
    for r in left:
        print("  ", r["gid"], r["clashes"])


if __name__ == "__main__":
    main()
