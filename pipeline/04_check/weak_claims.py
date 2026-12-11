"""List the claims in a garment entry that rest on weak evidence.

Weak = confidence anecdotal or disputed, OR every cited source is a forum/retailer,
OR a fashion_history entry with no source at all.

usage: uv run pipeline/04_check/weak_claims.py [ids...]      (default: all garments; prints a count per garment)
       uv run pipeline/04_check/weak_claims.py ma-1          (prints the claims for one garment)
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, for schema.py
from schema import Garment, garment_path, garment_paths

WEAK_KINDS = {"forum", "retailer"}


def weak_claims(g: Garment) -> list[dict]:
    kind = {s.key: s.kind for s in g.sources}
    items = [("era", g.era), ("origin", g.origin), ("designed_for", g.designed_for)]
    if g.temp_spec:
        items.append(("temp_spec", g.temp_spec))
    items += [(f"variants[{i}] {v.name}", v) for i, v in enumerate(g.variants)]
    items += [(f"fashion_history[{i}] {f.decades} {f.scene}", f) for i, f in enumerate(g.fashion_history)]
    items += [(f"often_confused_with[{i}] {c.garment_id}", c) for i, c in enumerate(g.often_confused_with)]

    out = []
    for field, item in items:
        reasons = []
        if item.confidence in ("anecdotal", "disputed"):
            reasons.append(item.confidence)
        if item.sources and all(kind[k] in WEAK_KINDS for k in item.sources):
            reasons.append("only forum/retailer sources")
        if not item.sources and field.startswith("fashion_history"):
            reasons.append("unsourced fashion history")
        if reasons:
            text = getattr(item, "text", None) or getattr(item, "differences", None) or getattr(item, "how_to_tell_apart", "")
            out.append({
                "field": field,
                "reasons": reasons,
                "text": text,
                "note": item.note,
                "sources": [f"{k} ({kind[k]})" for k in item.sources],
            })
    return out


def main():
    ids = sys.argv[1:]
    paths = [garment_path(i) for i in ids] or garment_paths()
    for path in paths:
        g = Garment.model_validate(json.loads(path.read_text()))
        claims = weak_claims(g)
        if len(paths) == 1:
            print(json.dumps(claims, indent=2, ensure_ascii=False))
        else:
            print(f"{len(claims):3} weak  {'(deepened) ' if g.deepened else ''}{g.id}")


if __name__ == "__main__":
    main()
