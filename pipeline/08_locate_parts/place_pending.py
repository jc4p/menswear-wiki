"""Hand placement (no model calls) of the 9 batch-2 parts that were pending_component on data/illustrations/<id>.json.

Boxes and markers were read off gridded copies of the line flats by eye; crops come from locate.make_crop on
the data/ images. Writes work/pending_fix/<id>.json (whole sidecar, positions updated), read by aspect_fix.py.

usage (from the repo root): uv run --with scipy python pipeline/08_locate_parts/place_pending.py
"""

import json
import sys

sys.argv = sys.argv[:1]
import locate  # noqa: E402

DATA = locate.PROJECT / "data" / "illustrations"
HERE = locate.OUT / "pending_fix"

# gid -> (component id, status, reason, view, box [x0,y0,x1,y1], marker [x,y])
PLACE = {
    "breton-shirt": ("breton-stripes", "global", "Narrow horizontal stripes drawn round the body and sleeves in both views",
                     0, [170, 380, 370, 560], [270, 470]),
    "aloha-shirt": ("aloha-print", "global", "Hibiscus and monstera-leaf print drawn over the whole shirt in both views",
                    0, [135, 520, 245, 715], [190, 620]),
    "jungle-boot": ("leather-foot-fabric-shaft", "local", "Black leather foot and counter meeting the olive duck shaft on the side view",
                    0, [270, 540, 640, 790], [520, 648]),
    "leisure-suit": ("wide-lapels", "local", "Large collar and lapels spreading across the chest on the jacket front",
                     0, [110, 160, 265, 400], [135, 250]),
    "mickey-mouse-boot": ("bulbous-upper", "local", "Thick rounded rubber toe and forefoot, much bulkier than the foot, on the side view",
                          0, [100, 590, 320, 830], [165, 740]),
    "pendleton-board-shirt": ("boxy-cut", "global", "Straight side seams with no waist shaping; the body hangs square to an untucked hem",
                              0, [120, 600, 260, 830], [190, 720]),
    "teddy-boy-suit": ("fingertip-length-jacket", "global", "Jacket hem falls well below the sleeve ends, past the seat",
                       0, [40, 640, 330, 890], [225, 876]),
    "zoot-suit": ("fingertip-length-jacket", "global", "Jacket hem falls well below the sleeve ends, past the seat",
                  0, [40, 640, 330, 885], [225, 875]),
    "wellington-boot": ("stovepipe-shaft", "local", "Tall plain tube shaft with no laces or opening, on the side view",
                        0, [320, 90, 525, 640], [420, 350]),
}


def main():
    HERE.mkdir(parents=True, exist_ok=True)
    for gid, (cid, status, reason, view, box, marker) in PLACE.items():
        locate.LINE_OVERRIDE[gid] = DATA / f"{gid}.png"
        locate.COLOUR_OVERRIDE[gid] = DATA / "colour" / f"{gid}.png"
        side = json.loads((DATA / f"{gid}.json").read_text())
        pos = side["positions"]
        vb = next(v for v in pos["views"] if v["index"] == view)
        assert locate.inside(box[:2], vb["box"], 15) and locate.inside(box[2:], vb["box"], 15), (gid, box, vb)
        assert locate.inside(marker, box), (gid, marker, box)
        cov = locate.Coverage(locate.garment_mask(gid))
        crop, frac = locate.make_crop(box, marker, cov)
        c = next(c for c in pos["components"] if c["id"] == cid)
        assert c.get("pending_component"), (gid, cid)
        c.pop("pending_component")
        c.update(visible=True, status=status, reason=reason, placements=[{
            "view": view, "view_name": vb["name"], "box": box, "marker": marker, "primary": True, "count_in_view": 1,
            "crop": crop, "crop_garment": frac}])
        (HERE / f"{gid}.json").write_text(json.dumps(side, indent=1) + "\n")
        print(f"{gid}: {cid} {status} crop {crop} garment {frac}")


if __name__ == "__main__":
    main()
