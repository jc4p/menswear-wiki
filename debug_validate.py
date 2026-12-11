"""Validate the data: garments (schema, source refs, component refs, page copy), illustration sidecars and positions,
data gaps, and the section rules.

usage: uv run debug_validate.py [files...]   (default: every garment, then illustrations, data gaps and rules;
with files given, only those garments are checked)
"""

import json
import re
import sys
from pathlib import Path

from PIL import Image
from pydantic import TypeAdapter, ValidationError

from schema import (
    CATEGORY_DIRS, CITE_MARK, DATA_DIR, GARMENT_LINK, ILLUSTRATIONS_DIR, MAX_FREE_SLOTS, RULE_FILES, RULES_DIR, SLOTS,
    Garment, Guide, IllustrationMeta, garment_path, garment_paths, load_components, load_data_gaps,
)


def check(path: Path, vocab: dict, existing: set[str]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    try:
        g = Garment.model_validate(json.loads(path.read_text()))
    except ValidationError as e:
        return [str(e)], []

    if path.stem != g.id:
        errors.append(f"filename {path.stem!r} != id {g.id!r}")
    if path.parent.name != CATEGORY_DIRS[g.category]:
        errors.append(f"category {g.category!r} belongs in data/{CATEGORY_DIRS[g.category]}/, not {path.parent.name}/")

    source_keys = {s.key for s in g.sources}
    if len(source_keys) != len(g.sources):
        errors.append("duplicate source keys")
    cited = g.cited_keys()
    for missing in sorted(cited - source_keys):
        errors.append(f"cites unknown source {missing!r}")
    for unused in sorted(source_keys - cited):
        warnings.append(f"source {unused!r} listed but never cited")

    local = {c.id: c for c in g.new_components}
    for clash in sorted(set(local) & set(vocab)):
        errors.append(f"new_components redefines existing component {clash!r}")
    known = vocab | local
    for kind, ids in g.components.model_dump().items():
        for cid in ids:
            if cid not in known:
                errors.append(f"components.{kind}: unknown component {cid!r} (add to new_components)")
            elif known[cid].kind != kind:
                errors.append(f"components.{kind}: {cid!r} is a {known[cid].kind}, not a {kind}")

    existing = existing | {path.stem}
    for c in g.often_confused_with:
        if c.garment_id not in existing:
            warnings.append(f"often_confused_with {c.garment_id!r} has no entry yet")
    for r in g.related:
        if r.garment_id not in existing:
            warnings.append(f"related {r.garment_id!r} has no entry yet")
    for w in g.worn_with:
        if w.garment_id not in existing:
            warnings.append(f"worn_with {w.garment_id!r} has no entry yet")
    for dup in sorted({w.garment_id for w in g.worn_with} & {r.garment_id for r in g.related}):
        errors.append(f"{dup!r} is in both related and worn_with; pick one")
    if g.editorial:
        if not CITE_MARK.search(g.editorial.lede):
            errors.append("editorial.lede cites nothing; mark each sourced claim with [^source-key]")
        for t in g.editorial.texts()[1:]:
            for k in CITE_MARK.findall(t):
                errors.append(f"[^{k}] outside editorial.lede; only the lede carries citations")
        page_texts = set(g.editorial.page.texts()) if g.editorial.page else set()
        for t in g.editorial.texts():
            for gid in GARMENT_LINK.findall(t):
                if gid not in existing:
                    if t in page_texts:
                        errors.append(f"page copy links [[{gid}]], which has no entry")
                    else:
                        warnings.append(f"editorial links [[{gid}]], which has no entry yet")
        if g.editorial.page:
            errors += check_page(g, known, existing)
    return errors, warnings


def check_page(g: Garment, known: dict, existing: set[str]) -> list[str]:
    errors = []
    page = g.editorial.page
    mine = {cid for ids in g.components.model_dump().values() for cid in ids}
    for where, cid in [("anatomy", a.component_id) for a in page.anatomy] + [("inside", a.component_id) for a in page.inside] + [
        ("fit_points", f.component_id) for f in page.fit_points if f.component_id
    ]:
        if cid not in mine:
            errors.append(f"page.{where}: {cid!r} is not in this garment's components")
    for gid in page.outfit:
        if gid not in existing or gid == g.id:
            errors.append(f"page.outfit: {gid!r} is not another garment")
    free = [s.slot for s in page.wearing_slots if s.slot not in SLOTS[g.section]]
    if len(free) > MAX_FREE_SLOTS:
        errors.append(f"page.wearing_slots: {len(free)} free slots {free}, max {MAX_FREE_SLOTS}")
    for c in g.often_confused_with:
        if c.tell_component and c.tell_component not in known and c.tell_component not in other_new_components(c.garment_id, existing):
            errors.append(f"often_confused_with {c.garment_id!r}: unknown tell_component {c.tell_component!r}")
    return errors


def other_new_components(gid: str, existing: set[str]) -> set[str]:
    if gid not in existing:
        return set()
    return {c["id"] for c in json.loads(garment_path(gid).read_text()).get("new_components", [])}


def check_illustration(path: Path, garments: dict[str, Garment], vocab: dict) -> list[str]:
    errors = []
    try:
        meta = IllustrationMeta.model_validate(json.loads(path.read_text()))
    except ValidationError as e:
        return [str(e)]
    gid = meta.garment_id
    if path.stem != gid:
        errors.append(f"filename {path.stem!r} != garment_id {gid!r}")
    if gid not in garments:
        return errors + [f"no garment {gid!r}"]
    line = ILLUSTRATIONS_DIR / f"{gid}.png"
    colour = ILLUSTRATIONS_DIR / "colour" / f"{gid}.png"
    for p in (line, colour):
        if not p.exists():
            errors.append(f"missing {p.relative_to(DATA_DIR)}")
    pos = meta.positions
    if not pos:
        return errors
    located_on = DATA_DIR / pos.line_image if pos.line_image else line
    if not located_on.exists():
        errors.append(f"positions.line_image {pos.line_image!r} does not exist")
    elif list(Image.open(located_on).size) != pos.framing.line_size:
        errors.append(f"positions were located on a {pos.framing.line_size} flat, {located_on.name} is {list(Image.open(located_on).size)}")
    if colour.exists() and list(Image.open(colour).size) != pos.framing.colour_size:
        errors.append(f"colour drawing is {list(Image.open(colour).size)}, positions framing says {pos.framing.colour_size}")
    g = garments[gid]
    local = {c.id: c for c in g.new_components}
    known = vocab | local
    mine = {cid: kind for kind, ids in g.components.model_dump().items() for cid in ids}
    placed = {c.id for c in pos.components}
    for cid in sorted(set(mine) - placed):
        errors.append(f"positions: component {cid!r} not located")
    for cid in sorted(placed - set(mine)):
        errors.append(f"positions: {cid!r} is not in the garment's components")
    views = {v.index for v in pos.views}
    for c in pos.components:
        if c.id in mine and c.kind != mine[c.id]:
            errors.append(f"positions: {c.id!r} kind {c.kind!r} != {mine[c.id]!r}")
        if c.status == "local" and not c.placements:
            errors.append(f"positions: local part {c.id!r} has no placement")
        for p in c.placements:
            if p.view not in views:
                errors.append(f"positions: {c.id!r} placed in unknown view {p.view}")
    for t in pos.lookalike_tells:
        for tell in t.tells:
            if tell.component_id and tell.component_id not in known and tell.component_id not in vocab:
                errors.append(f"positions: tell for {t.garment_id!r} names unknown component {tell.component_id!r}")
    if g.editorial and g.editorial.page:
        status = {c.id: c.status for c in pos.components}
        for a in g.editorial.page.anatomy:
            if status.get(a.component_id) != "local":
                errors.append(f"page.anatomy {a.component_id!r} is {status.get(a.component_id)!r} on the drawing, not local")
        boxes = {v.index: v.box for v in pos.views}
        for i, f in enumerate(g.editorial.page.fit_points):
            at = getattr(f, "at", None)  # optional free spot, used when there is no component_id
            if at is None:
                continue
            if at.view not in boxes:
                errors.append(f"page.fit_points[{i}] at.view {at.view} is not a view of the drawing")
                continue
            x0, y0, x1, y1 = boxes[at.view]
            x, y = at.point
            slack = 20  # 2% of the 0-1000 frame, same tolerance as the site build
            if not (x0 - slack <= x <= x1 + slack and y0 - slack <= y <= y1 + slack):
                errors.append(f"page.fit_points[{i}] at {at.point} is outside view {at.view} box {boxes[at.view]}")
    return errors


def check_rules(vocab: dict, garment_ids: set[str]) -> list[str]:
    errors = []
    loaded = {}
    for name, typ in RULE_FILES.items():
        try:
            loaded[name] = TypeAdapter(typ).validate_python(json.loads((RULES_DIR / f"{name}.json").read_text()))
        except ValidationError as e:
            errors.append(f"rules/{name}.json: {e}")
    guides = []
    for p in sorted((RULES_DIR / "guides").glob("*.json")):
        try:
            gd = Guide.model_validate(json.loads(p.read_text()))
        except ValidationError as e:
            errors.append(f"rules/guides/{p.name}: {e}")
            continue
        if gd.id != p.stem:
            errors.append(f"rules/guides/{p.name}: id {gd.id!r} != filename")
        guides.append(gd)
    if errors:
        return errors

    keys = [s.key for s in loaded["sources"]]
    if len(keys) != len(set(keys)):
        errors.append("rules/sources.json: duplicate keys")
    keys = set(keys)
    alterations = [a for levels in loaded["alterations"].values() for lst in levels.values() for a in lst]
    for sec, levels in loaded["alterations"].items():
        for a in (a for lst in levels.values() for a in lst):
            if a.section != sec:
                errors.append(f"alteration {a.id!r} is filed under {sec} but says {a.section}")
    rules = [("check", r) for r in loaded["checks"]] + [("alteration", r) for r in alterations] + [
        ("etiquette", r) for r in loaded["etiquette"]] + [("primer", r) for r in loaded["primers"]] + [("guide", r) for r in guides]
    ids = [(kind, r.id) for kind, r in rules if kind != "primer"]
    for dup in sorted({x for x in ids if ids.count(x) > 1}):
        errors.append(f"duplicate {dup[0]} id {dup[1]!r}")
    pages = {}
    # the saved source pages are third-party text and stay out of the public repo; without them, skip the quote check
    have_pages = (RULES_DIR / "_pages").is_dir()
    if not have_pages:
        print("rules: data/rules/_pages not present, skipping quote-vs-page check")
    for kind, r in rules:
        name = f"{kind} {getattr(r, 'id', getattr(r, 'section', ''))!r}"
        for k in r.sources:
            if k not in keys:
                errors.append(f"{name}: unknown source {k!r}")
        for ev in r.evidence if have_pages else []:
            page = RULES_DIR / "_pages" / f"{ev.source}.txt"
            if not page.exists():
                errors.append(f"{name}: no saved page _pages/{ev.source}.txt")
                continue
            pages.setdefault(ev.source, norm(page.read_text()))
            if norm(ev.quote) not in pages[ev.source]:
                errors.append(f"{name}: quote not found in _pages/{ev.source}.txt: {ev.quote[:70]!r}")
        applies = getattr(r, "applies_to", None)
        comps = (applies.components if applies else []) + (r.components if kind == "guide" else [])
        for cid in comps:
            if cid not in vocab:
                errors.append(f"{name}: unknown component {cid!r}")
        for gid in (applies.garments + applies.exclude) if applies else []:
            if gid not in garment_ids:
                errors.append(f"{name}: unknown garment {gid!r}")
    return errors


def norm(s: str) -> str:
    """Same normalisation the rules were verified with: whitespace and curly quotes."""
    s = s.replace(" ", " ").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def check_data_gaps(garment_ids: set[str]) -> list[str]:
    try:
        gaps = load_data_gaps()
    except ValidationError as e:
        return [f"data_gaps.json: {e}"]
    return [f"data_gaps.json: unknown garment {gid!r}" for gid in gaps if gid not in garment_ids]


def report(name: str, errors: list[str], warnings: list[str] = ()) -> bool:
    print(f"[{'FAIL' if errors else 'ok'}] {name}")
    for e in errors:
        print(f"    ERROR {e}")
    for w in warnings:
        print(f"    warn  {w}")
    return bool(errors)


def main():
    vocab = load_components()
    every = garment_paths()
    existing = {p.stem for p in every}
    paths = [Path(p) for p in sys.argv[1:]] or every
    assert paths, "no garment files found"
    failed = sum(report(p.name, *check(p, vocab, existing)) for p in paths)
    print(f"\n{len(paths) - failed}/{len(paths)} garments valid")
    if sys.argv[1:]:
        sys.exit(1 if failed else 0)

    garments = {p.stem: Garment.model_validate(json.loads(p.read_text())) for p in every}
    ill = sorted(ILLUSTRATIONS_DIR.glob("*.json"))
    ill_failed = sum(report(f"illustrations/{p.name}", check_illustration(p, garments, vocab)) for p in ill)
    for gid in sorted(set(garments) - {p.stem for p in ill}):
        ill_failed += report(f"illustrations/{gid}.json", ["missing sidecar"])
    print(f"\n{len(ill) - ill_failed}/{len(ill)} illustrations valid")

    other = report("data_gaps.json", check_data_gaps(existing)) + report("rules/", check_rules(vocab, existing))
    sys.exit(1 if failed or ill_failed or other else 0)


if __name__ == "__main__":
    main()
