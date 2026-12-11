"""Promote new_components from garment files into data/components.json.

Each garment's new_components list is emptied and its component refs are rewritten through --rename.
If the same id is proposed twice, the first one wins and the others are reported.
Edit descriptions in components.json by hand afterwards if needed.

usage: uv run pipeline/03_research/merge_components.py [--rename old=new ...] [--dry-run]
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, for schema.py
from schema import DATA_DIR, Component, garment_paths, load_components


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rename", nargs="*", action="extend", default=[], help="old=new: drop the 'old' proposal and point refs at 'new'")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    rename = dict(r.split("=", 1) for r in args.rename)

    vocab = load_components()
    added: dict[str, tuple[Component, str]] = {}
    for path in garment_paths():
        g = json.loads(path.read_text())
        for raw in g["new_components"]:
            c = Component.model_validate(raw)
            if c.id in rename:
                print(f"  renamed  {c.id} -> {rename[c.id]}  ({path.stem})")
                continue
            if c.id in vocab:
                print(f"  exists   {c.id}  ({path.stem}) -- already in components.json, ref kept")
                continue
            if c.id in added:
                first, owner = added[c.id]
                same_kind = "same kind" if first.kind == c.kind else f"KIND CLASH {first.kind} vs {c.kind}"
                print(f"  dup      {c.id}  ({path.stem}) -- keeping {owner}'s version, {same_kind}")
                continue
            added[c.id] = (c, path.stem)
            print(f"  add      {c.kind:8} {c.id}  ({path.stem})")
        g["new_components"] = []
        for kind, ids in g["components"].items():
            g["components"][kind] = list(dict.fromkeys(rename.get(i, i) for i in ids))
        if not args.dry_run:
            write_json(path, g)

    missing_targets = set(rename.values()) - set(vocab) - set(added)
    assert not missing_targets, f"--rename targets that don't exist: {missing_targets}"

    merged = [c.model_dump(exclude_defaults=True) for c in vocab.values()]
    merged += [c.model_dump(exclude_defaults=True) for c, _ in added.values()]
    print(f"\n{len(vocab)} existing + {len(added)} new = {len(merged)} components")
    if not args.dry_run:
        (DATA_DIR / "components.json").write_text(
            "[\n" + ",\n".join("  " + json.dumps(c, ensure_ascii=False) for c in merged) + "\n]\n"
        )


if __name__ == "__main__":
    main()
