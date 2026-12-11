"""Garment taxonomy schema. Garment JSON files in data/<category folder>/ must validate against `Garment`.

Also: data/data_gaps.json (`DataGaps`, internal, never shown to readers), data/illustrations/<id>.json (`IllustrationMeta`,
with part positions on the drawings), and the section rules in data/rules/ (`RULE_FILES`, `Guide`).
"""

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

DATA_DIR = Path(__file__).parent / "data"
RULES_DIR = DATA_DIR / "rules"
ILLUSTRATIONS_DIR = DATA_DIR / "illustrations"  # <id>.png line flat, <id>.json sidecar, colour/<id>.png colour drawing

Slug = str  # lowercase-kebab, e.g. "ma-1", "m-65-field-jacket"
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"

Category = Literal["jacket", "coat", "shirt", "trousers", "footwear", "tailoring"]
# tailoring = suits, sport coats, blazers, evening/formal-day coats and waistcoats. Tailored overcoats (Chesterfield, polo coat) are category "coat" with family "tailoring".
# Each category lives in its own data folder.
CATEGORY_DIRS = {"jacket": "outerwear", "coat": "outerwear", "shirt": "shirts", "trousers": "trousers", "footwear": "footwear", "tailoring": "tailoring"}
GARMENT_DIRS = sorted(set(CATEGORY_DIRS.values()))
Section = Literal["outerwear", "tailoring", "shirts", "trousers", "footwear"]  # = a garment data folder

# Garment.type: browse sub-category, fixed per section. section -> {slug: display label}
TYPES: dict[str, dict[str, str]] = {
    "outerwear": {
        "flight-jackets": "Flight jackets",
        "field-jackets": "Military & field jackets",
        "work-jackets": "Work jackets",
        "denim-jackets": "Denim jackets",
        "leather-jackets": "Leather & suede jackets",
        "country-jackets": "Country & waxed jackets",
        "casual-jackets": "Casual & sports jackets",
        "parkas-shells": "Parkas, shells & insulated",
        "coats": "Coats",
    },
    "tailoring": {
        "suits": "Suits",
        "jackets": "Blazers, jackets & waistcoats",
        "evening": "Evening wear",
        "formal-day": "Formal day wear",
    },
    "shirts": {
        "dress-shirts": "Dress shirts",
        "sport-shirts": "Oxford & sport shirts",
        "work-shirts": "Work, military & western shirts",
        "resort-shirts": "Camp-collar & resort shirts",
        "polos": "Polos & rugby shirts",
        "tees": "T-shirts & jersey tops",
        "sweats-knits": "Sweatshirts & sweaters",
    },
    "trousers": {
        "jeans": "Jeans",
        "chinos": "Chinos",
        "work-trousers": "Work trousers & overalls",
        "military-trousers": "Military & cargo trousers",
        "tailored-trousers": "Tailored trousers",
        "statement-cuts": "Statement cuts",
        "sport-trousers": "Sport & outdoor trousers",
        "shorts": "Shorts",
    },
    "footwear": {
        "loafers": "Loafers & moccasins",
        "lace-ups": "Dress & lace-up shoes",
        "sneakers": "Sneakers",
        "dress-boots": "Chelsea, chukka & desert boots",
        "work-boots": "Work & biker boots",
        "outdoor-boots": "Outdoor & weather boots",
        "military-boots": "Military boots",
        "western-boots": "Western boots",
        "sandals": "Sandals & espadrilles",
    },
}

# Garment page constants (rendering hints for the site; the data doesn't depend on them).
# Third fact in the page's fact strip, per section: (title, source, ordered scale stops or None)
THIRD_FACT = {
    "outerwear": ("Length", "length", ["waist", "hip", "thigh", "knee", "below-knee"]),
    "tailoring": ("Front", "components.lapel+closure", None),
    "shirts": ("Collar", "components.collar", None),
    "trousers": ("Leg", "components.leg", ["skinny-leg", "tapered-leg", "straight-leg", "wide-leg", "flared-leg"]),
    "footwear": ("Height", "length", ["low", "ankle", "mid-calf", "calf", "knee"]),
}
SCALE_ALIASES = {"pegged-leg": "tapered-leg", "bootcut-leg": "flared-leg", "flared-hip-leg": "flared-leg"}  # knee-overhang: no scale
FORMALITY_LABELS = {1: "Rugged", 2: "Casual", 3: "Smart casual", 4: "Dressy", 5: "Formal"}
# Slot vocabulary for the page's Wear-it-with table
SLOTS: dict[str, list[str]] = {
    "outerwear": ["Underneath", "Trousers", "Shoes", "Colour"],
    "tailoring": ["Shirt & tie", "Trousers", "Shoes", "Colour", "Occasion"],
    "shirts": ["Over it", "Trousers", "Shoes", "Colour", "Tucked or not"],
    "trousers": ["Up top", "Shoes", "Length & break", "Colour", "Belt or braces"],
    "footwear": ["Trousers", "Up top", "Socks", "Colour", "Sole"],
}
MAX_FREE_SLOTS = 1  # one garment-specific row allowed besides SLOTS[section]
# Outfit strip slot of each section; suits fill outer + bottom
OUTFIT_SLOT = {"outerwear": "outer", "tailoring": "outer", "shirts": "top", "trousers": "bottom", "footwear": "shoes"}
# Where the garment came from (lineage[0]). Not the same as how it's worn now -- that's style_tags.
Family = Literal["military", "workwear", "moto", "sport", "outdoor", "western", "country", "tailoring", "fashion"]
# How/where it's worn as fashion. Many-to-many.
StyleTag = Literal[
    "americana", "workwear", "military", "ivy", "preppy", "mod", "skinhead", "punk", "rock", "biker",
    "hip-hop", "streetwear", "skate", "rave", "britpop", "grunge", "gorpcore", "western", "country",
    "heritage", "minimalist", "tailored", "sportswear", "y2k", "resort", "surf", "rockabilly", "chicano", "cholo",
    "swing", "casuals", "rude-boy", "teddy-boy", "hippie", "glam", "disco", "northern-soul", "new-wave", "nu-metal", "indie", "emo",
]
# Jackets/shirts: where the hem falls on the body. Trousers: where the leg ends (knee = plus-fours, ankle = cropped/ankle-length, full = to the shoe).
# Footwear: shaft height. low = below the ankle bone (shoes, sneakers); ankle = up to ~7" (chukka, Chelsea, 6" work boot, 8-eye Dr. Martens, high-top sneaker); mid-calf = ~8-10" (jump, service and logger boots); calf = ~11-14" (engineer, cowboy); knee = riding/Wellington.
Length = Literal["cropped", "waist", "hip", "thigh", "knee", "below-knee", "ankle", "full", "low", "mid-calf", "calf"]
# waistband = rise, pleats, belt loops, adjusters; leg = leg shape (trousers)
# pattern = a woven/knitted/printed pattern that defines the garment (buffalo check, gingham, hoops); the cloth itself goes in fabric
# Footwear: construction = how the sole is attached (Goodyear welt, Blake, stitchdown, vulcanized, cemented); sole = outsole material/tread;
# heel = heel shape/height; toe = toe shape and toe treatment (cap toe, moc toe, wingtip); lacing = lacing system and hardware (derby/oxford lacing, speed hooks);
# upper = how the upper is cut (plain vamp, apron, side gussets, pull tabs). Leathers and canvas go in fabric, broguing/perforation in detail.
# Tailoring: lapel = lapel style (notch, peak, shawl, none) and gorge/width details; vent = rear vents (centre, side, none);
# shoulder = shoulder construction (natural, roped, spalla camicia, padded). Buttoning stance (3-roll-2, 6x2 DB) goes in closure; canvassing/structure in construction.
ComponentKind = Literal["collar", "closure", "pocket", "lining", "fabric", "pattern", "cuff", "hem", "waistband", "leg", "construction", "sole", "heel", "toe", "lacing", "upper", "lapel", "vent", "shoulder", "detail"]
SourceKind = Literal["spec", "archive", "museum", "maker", "book", "writeup", "forum", "retailer"]
# How solid a sourced claim is:
#   primary   = spec document, museum/archive record, maker's own archive
#   secondary = reputable writeup (Heddels, Wikipedia, AoM...) citing or consistent with primary
#   anecdotal = only forums / retailer copy / single unsourced blog
#   disputed  = sources disagree; `note` must say who says what
Confidence = Literal["primary", "secondary", "anecdotal", "disputed"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def words(s: str) -> int:
    return len(re.sub(r"\*\*|\[\[|\]\]", "", s).split())


def limit(n: int, lo: int = 1):
    """Field validator factory: word count between lo and n (None passes)."""
    def check(v):
        if v is None:
            return v
        w = words(v)
        assert lo <= w <= n, f"{w} words, limit {lo}-{n}: {v!r}"
        return v
    return check


def bold_lead(v: str | None) -> str | None:
    """'**lead** rest': one bold lead at the start."""
    assert v is None or re.fullmatch(r"\*\*[^*]+\*\*[^*]*", v), f"must start with one **bold lead**: {v!r}"
    return v


class Sourced(Strict):
    sources: list[Slug] = Field(min_length=1)
    confidence: Confidence
    note: str | None = None

    @model_validator(mode="after")
    def disputed_needs_note(self):
        assert self.confidence != "disputed" or self.note, "disputed claims need a note saying who says what"
        return self


class LightlySourced(Strict):
    """Sources optional. With no sources it's editorial, so there's no confidence to claim."""
    sources: list[Slug] = []
    confidence: Confidence | None = None
    note: str | None = None

    @model_validator(mode="after")
    def confidence_matches_sources(self):
        assert self.confidence is None or self.sources, "confidence needs at least one cited source"
        assert self.confidence != "disputed" or self.note, "disputed claims need a note saying who says what"
        return self


class Source(Strict):
    key: Slug = Field(pattern=SLUG_PATTERN)
    kind: SourceKind
    title: str
    url: HttpUrl


class Fact(Sourced):
    text: str


class Era(Sourced):
    start_year: int
    end_year: int | None  # when the original maker/issuer stopped (e.g. end of military issue); None only if the originator still makes/issues it. Reproductions don't keep it open: mention them in text/variants.
    text: str


class SpecTemp(Sourced):
    """Officially specified temperature range (military zones etc). Must be sourced."""
    min_f: int | None  # None for open-ended ratings like "below +14°F"
    max_f: int | None  # None for open-ended ratings like "above +68°F" (hot weather)
    label: str  # e.g. "USAF intermediate zone"

    @model_validator(mode="after")
    def ordered(self):
        assert self.min_f is not None or self.max_f is not None, "give min_f, max_f or both"
        assert self.min_f is None or self.max_f is None or self.min_f < self.max_f, "min_f must be below max_f"
        return self


class PracticalTemp(Strict):
    """Editorial comfort range for a modern wearer layering normally. Opinion, not sourced."""
    min_f: int
    max_f: int
    note: str

    @model_validator(mode="after")
    def ordered(self):
        assert self.min_f < self.max_f, "min_f must be below max_f"
        return self


class Components(Strict):
    collar: list[Slug] = []
    closure: list[Slug] = []
    pocket: list[Slug] = []
    lining: list[Slug] = []
    fabric: list[Slug] = []
    pattern: list[Slug] = []
    cuff: list[Slug] = []
    hem: list[Slug] = []
    waistband: list[Slug] = []
    leg: list[Slug] = []
    construction: list[Slug] = []
    sole: list[Slug] = []
    heel: list[Slug] = []
    toe: list[Slug] = []
    lacing: list[Slug] = []
    upper: list[Slug] = []
    lapel: list[Slug] = []
    vent: list[Slug] = []
    shoulder: list[Slug] = []
    detail: list[Slug] = []


class Component(Strict):
    id: Slug = Field(pattern=SLUG_PATTERN)
    kind: ComponentKind
    label: str
    aka: list[str] = []  # nicknames people search for, e.g. "cigarette pocket"
    description: str


class Swatch(Strict):
    name: str  # colour name as the variant text gives it ("sage green")
    hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    from_drawing: bool  # True = sampled from the colour drawing (version matches the drawn colourway); False = picked for a named colour the drawing doesn't show


class Variant(LightlySourced):
    """A version a normal person would notice or shop for -- not every contract revision."""
    name: str
    years: str
    differences: str
    # page copy, restating this row only
    short_name: str | None = None  # <= 3 words, only when name is longer
    swatch: list[Swatch] = Field(default=[], max_length=4)  # ONLY when the data names the colours AND colour defines the version

    _n = field_validator("short_name")(limit(3))


class FashionMoment(LightlySourced):
    """When and where it was worn as fashion, e.g. 1960s mods in the UK, 1990s ravers."""
    decades: str  # "1980s", "1960s-70s"
    scene: str  # subculture, movement, film, designer
    text: str
    # page copy, restating this row only
    who: str | None = None  # <= 5 words: "US college students"
    short: str | None = None  # <= 16 words, retells only this row's text

    _w = field_validator("who")(limit(5))
    _s = field_validator("short")(limit(16))


class Relation(Strict):
    garment_id: Slug = Field(pattern=SLUG_PATTERN)  # may point at a garment not yet written
    relation: Literal["predecessor", "successor", "derived_from", "inspired", "sibling"]
    note: str
    sources: list[Slug] = []  # optional; cite when the note makes a factual claim


class WornWith(LightlySourced):
    """A garment from ANOTHER category this one is characteristically worn with (a look, not lineage):
    engineer boots with a double rider jacket, the stroller with cashmere-stripe trousers.
    Lineage (descends from, inspired, sibling) goes in `related`, not here."""
    garment_id: Slug = Field(pattern=SLUG_PATTERN)  # may point at a garment not yet written
    note: str  # who wore them together, when (e.g. "1950s bikers", "standard morning dress")


class Confusion(LightlySourced):
    garment_id: Slug = Field(pattern=SLUG_PATTERN)  # may point at a garment not yet written
    how_to_tell_apart: str  # visible features
    # page copy, restating how_to_tell_apart
    tell_short: str | None = None  # <= 14 words, "**lead** rest"
    tell_component: Slug | None = Field(default=None, pattern=SLUG_PATTERN)  # component of the OTHER garment to circle; None = not locatable

    _t = field_validator("tell_short")(limit(14))
    _b = field_validator("tell_short")(bold_lead)


CITE_MARK = re.compile(r"\[\^([a-z0-9][a-z0-9-]*)\]")  # [^source-key] in editorial text
GARMENT_LINK = re.compile(r"\[\[([a-z0-9][a-z0-9-]*)\]\]")  # [[garment-id]] in editorial text


class AnatomyPick(Strict):
    component_id: Slug = Field(pattern=SLUG_PATTERN)  # must be in this garment's components and drawn
    label: str  # garment-specific title, <= 4 words: "Slotted penny strap"
    note: str  # <= 18 words; practical, restates entry or component text only

    _l = field_validator("label")(limit(4))
    _n = field_validator("note")(limit(18))


class FitSpot(Strict):
    """Where a fit note sits on the line flat when no part anchors it. Normalised 0-1000 of <id>.png, inside views[view].box."""
    view: int
    point: list[int] = Field(min_length=2, max_length=2)  # [x, y]

    @field_validator("point")
    @classmethod
    def in_range(cls, v):
        assert all(0 <= c <= 1000 for c in v), f"point {v} outside 0-1000"
        return v


class FitPoint(Strict):
    label: str  # <= 5 words: "Heel lifts only a little"; only what editorial.fit states
    component_id: Slug | None = Field(default=None, pattern=SLUG_PATTERN)  # anchor on a located part
    at: FitSpot | None = None  # or a free spot on the drawing; neither = not placed

    _l = field_validator("label")(limit(5))

    @model_validator(mode="after")
    def one_anchor(self):
        assert not (self.component_id and self.at), "fit point has both component_id and at"
        return self


class WearSlot(Strict):
    slot: str  # from SLOTS[section], or one free garment-specific slot (<= 2 words)
    works: str  # <= 30 words, [[links]] allowed; restates editorial.wearing
    avoid: str | None = None  # <= 25 words

    _s = field_validator("slot")(limit(3))
    _w = field_validator("works")(limit(30))
    _a = field_validator("avoid")(limit(25))


class TimelineOrigin(Strict):
    """Row 0 of the timeline. Years come from era.start_year/end_year at render time unless `years` is given
    (when the origin text dates the beginning earlier than the era, e.g. penny loafer 'c. 1930' vs era 1936)."""
    years: str | None = None  # <= 3 words, numbers must be in the entry
    who: str | None = None  # <= 5 words; None when the entry names no one (the design omits the cell)
    short: str  # <= 16 words

    _w = field_validator("who")(limit(5))
    _s = field_validator("short")(limit(16))


class PageCopy(Strict):
    """Garment page copy (Editorial.page). Restates the entry; asserts nothing new."""
    short_name: str  # garment-level name for tight spots (aliases dropped, data casing)
    card_line: str  # <= 12 words: one line under the garment on section/search cards, restating the summary
    hero_mode: Literal["rings", "signature"]  # rings: the signature's defining features are 'local' parts with markers;
    #   signature: they are global or undrawn (shape, cut, cloth, an untaken tab), so the hero leans on the signature line
    origin_short: str  # hero "Where it came from", 15-35 words, retells origin/era/lede only
    wear_short: str  # hero "How to wear it", 15-35 words, restates summary/wearing
    formality_note: str  # <= 12 words
    weather_note: str  # <= 14 words; follows the derived °C range
    third_fact_value: str | None = None  # <= 6 words; only when components list alternatives (navy blazer DB/SB)
    third_fact_note: str  # <= 14 words
    era_note: str  # <= 12 words: where and when it began (data's wording, decade is fine) and that it's still worn; never an end
    fit_rule: str  # <= 20 words
    wearing_rule: str  # <= 20 words
    buying_rule: str  # <= 20 words
    signature: str  # <= 12 words, "**lead** rest": the 'this page' lookalike card
    verdict: str | None = None  # <= 10 words: the hero verdict, restating the entry
    anatomy: list[AnatomyPick] = Field(min_length=2, max_length=6)  # 'local' parts only (illustration positions): each gets a hero marker and a close-up
    inside: list[AnatomyPick] = Field(default=[], max_length=3)  # linings, construction, hidden parts; no marker
    fit_points: list[FitPoint] = Field(min_length=2, max_length=3)
    wearing_slots: list[WearSlot] = Field(min_length=4, max_length=6)
    outfit: list[Slug] = Field(min_length=1, max_length=3)  # other garments, existing ids, from worn_with or wearing links; shorter only with a data gap
    variants_tell: str | None = None  # <= 20 words
    timeline_origin: TimelineOrigin
    written_by: str  # model id, e.g. "claude-opus-5-5"
    written: str  # ISO date

    _o = field_validator("origin_short", "wear_short")(limit(35, 15))
    _f = field_validator("formality_note", "era_note", "signature")(limit(12))
    _c = field_validator("card_line")(limit(12, 5))
    _w = field_validator("weather_note", "third_fact_note")(limit(14))
    _t = field_validator("third_fact_value")(limit(6))
    _r = field_validator("fit_rule", "wearing_rule", "buying_rule", "variants_tell")(limit(20))
    _b = field_validator("signature")(bold_lead)
    _v = field_validator("verdict")(limit(10))

    @model_validator(mode="after")
    def no_duplicate_parts(self):
        ids = [a.component_id for a in self.anatomy + self.inside]
        assert len(ids) == len(set(ids)), "a component appears twice in anatomy/inside"
        return self

    def texts(self) -> list[str]:
        t = [self.card_line, self.origin_short, self.wear_short, self.formality_note, self.weather_note, self.verdict, self.third_fact_value,
             self.third_fact_note, self.era_note, self.fit_rule, self.wearing_rule, self.buying_rule, self.signature,
             self.variants_tell, self.timeline_origin.short]
        t += [x for a in self.anatomy + self.inside for x in (a.label, a.note)]
        t += [f.label for f in self.fit_points]
        t += [x for s in self.wearing_slots for x in (s.slot, s.works, s.avoid)]
        return [x for x in t if x]


class Editorial(Strict):
    """Model-written reading layer, shown on the site as editorial.

    `lede` only retells claims this entry already sources, with [^source-key] after each one. Everything else is
    practical opinion for a modern wearer and asserts no new history. [[garment-id]] links another entry.
    """
    lede: str  # 2-3 short paragraphs separated by a blank line
    fit: str
    wearing: str  # what to wear it with and where it works today
    keep: list[str] = Field(min_length=1)  # what a modern version must keep to still be this garment
    fine_to_change: list[str] = []  # modern twists that don't change what it is
    no_longer: list[str] = []  # changes that turn it into a different garment
    written_by: str  # model id, e.g. "claude-opus-5-5"
    written: str  # ISO date
    page: PageCopy | None = None  # garment page copy

    def texts(self) -> list[str]:
        return [self.lede, self.fit, self.wearing, *self.keep, *self.fine_to_change, *self.no_longer, *(self.page.texts() if self.page else [])]


class Garment(Strict):
    id: Slug = Field(pattern=SLUG_PATTERN)
    name: str
    aka: list[str] = []
    category: Category
    type: str  # browse sub-category: a key of TYPES[section], e.g. "flight-jackets"
    lineage: list[Slug] = Field(min_length=1, max_length=2)  # [Family, subtype], e.g. ["military", "flight"]
    style_tags: list[StyleTag] = Field(min_length=1)
    length: Length
    formality: Literal[1, 2, 3, 4, 5]  # 1 = rugged/athletic, 3 = smart casual, 5 = formal
    summary: str  # 1-2 plain sentences, no marketing
    era: Era
    origin: Fact  # who made/issued it, where, why
    spec_id: str | None = None  # e.g. "MIL-J-8279" for military garments
    designed_for: Fact  # original intended use
    temp_spec: SpecTemp | None  # None when no official rating exists (most civilian garments)
    temp_practical: PracticalTemp
    components: Components
    variants: list[Variant] = []
    fashion_history: list[FashionMoment] = []
    related: list[Relation] = []
    worn_with: list[WornWith] = []
    often_confused_with: list[Confusion] = []
    notable_makers: list[str] = []  # original makers + well-known current ones
    sources: list[Source] = Field(min_length=1)
    new_components: list[Component] = []  # components not yet in data/components.json
    editorial: Editorial | None = None
    drafted_by: str  # "hand" or model id, e.g. "claude-opus-5-5"
    deepened: bool = False  # a deep-dive pass has tried to replace weak sources with canonical ones
    verified: bool = False

    @model_validator(mode="after")
    def lineage_starts_with_family(self):
        families = Family.__args__
        assert self.lineage[0] in families, f"lineage[0] must be one of {families}, got {self.lineage[0]!r}"
        return self

    @model_validator(mode="after")
    def type_in_section(self):
        types = TYPES[self.section]
        assert self.type in types, f"type must be one of {list(types)} for {self.section}, got {self.type!r}"
        return self

    @property
    def section(self) -> str:
        return CATEGORY_DIRS[self.category]

    def cited_keys(self) -> set[str]:
        sourced = [self.era, self.origin, self.designed_for, *self.variants, *self.fashion_history, *self.often_confused_with, *self.related, *self.worn_with]
        if self.temp_spec:
            sourced.append(self.temp_spec)
        keys = {k for item in sourced for k in item.sources}
        if self.editorial:
            keys |= set(CITE_MARK.findall(self.editorial.lede))
        return keys


def garment_paths() -> list[Path]:
    return sorted(p for d in GARMENT_DIRS for p in (DATA_DIR / d).glob("*.json"))


def garment_path(garment_id: str) -> Path:
    matches = [DATA_DIR / d / f"{garment_id}.json" for d in GARMENT_DIRS if (DATA_DIR / d / f"{garment_id}.json").exists()]
    assert len(matches) == 1, f"expected exactly one file for {garment_id!r}, found {matches}"
    return matches[0]


def load_components() -> dict[str, Component]:
    raw = json.loads((DATA_DIR / "components.json").read_text())
    comps = [Component.model_validate(c) for c in raw]
    ids = [c.id for c in comps]
    assert len(ids) == len(set(ids)), "duplicate component ids in components.json"
    return {c.id: c for c in comps}


# ---------- Data gaps (data/data_gaps.json): internal, never shown to readers ----------

class DataGap(Strict):
    """Something a garment page needs that the dataset lacks.
    missing_component: a defining feature with no component in components.json / this garment's list.
    undrawn_part: a defining component the drawing doesn't mark (status global or not_visible), so it has no marker.
    missing_pairing: a garment the outfit needs that isn't in the dataset or the entry's pairings.
    unsourced_claim: a statement in the entry with no source quote; find one or soften it."""
    kind: Literal["missing_component", "undrawn_part", "missing_pairing", "unsourced_claim"]
    what: str  # <= 8 words, e.g. "bootcut leg", "shorts or linen trousers"
    detail: str | None = None  # <= 25 words

    _w = field_validator("what")(limit(8))
    _d = field_validator("detail")(limit(25))


DataGaps = dict[Slug, list[DataGap]]  # garment id -> gaps; garments with none are left out


def load_data_gaps() -> dict[str, list[DataGap]]:
    raw = json.loads((DATA_DIR / "data_gaps.json").read_text())
    return {gid: [DataGap.model_validate(x) for x in gaps] for gid, gaps in raw.items()}


# ---------- Illustration sidecars (data/illustrations/<id>.json) and part positions ----------
# Coordinates are normalised 0-1000 of the line flat (<id>.png). Box/crop [x0, y0, x1, y1], marker [x, y].
# The colour drawing (colour/<id>.png) shares the line flat's pixel grid unless framing.mapping says otherwise.

Box = list[int]  # [x0, y0, x1, y1]
Point = list[int]  # [x, y]


class AffineView(Strict):
    line_box: Box
    colour_box: Box
    sx: float
    sy: float
    tx: float
    ty: float


class Framing(Strict):
    """How the colour drawing maps onto the line flat."""
    line_size: list[int]  # [w, h] px of the line flat the positions were located on
    colour_size: list[int]
    mapping: Literal["identity", "per_view_affine"]  # per_view_affine: x' = sx*x + tx, y' = sy*y + ty per view
    silhouette_iou: float | None = None  # identity only
    warped_iou: float | None = None  # per_view_affine only
    views: list[AffineView] = []  # per_view_affine only


class View(Strict):
    index: int
    name: str  # "front", "back", "side (outer)", "top", ...
    box: Box


class Placement(Strict):
    view: int
    view_name: str
    box: Box
    marker: Point
    primary: bool  # the one to crop a close-up from
    count_in_view: int  # instances of the part in this view; only one is boxed
    crop: Box  # close-up rectangle for the page (derived from box, padded)
    crop_shared_with: list[str] = []  # neighbours whose crops are near-identical
    refined: bool = False  # a second pass tightened the box
    box_first_pass: Box | None = None
    marked: bool = False  # located by the mark pass (a defining part drawn as a distinct region), overriding the first pass
    alt: bool = False  # an alternative instance asked for so anatomy close-ups don't coincide
    primary_reason: str | None = None  # why the primary placement was moved off the first-pass choice
    crop_garment: float | None = None  # fraction of the crop covered by the garment (crop rule: >= 0.55)


class PartPosition(Strict):
    id: Slug = Field(pattern=SLUG_PATTERN)  # component id in this garment's components
    kind: ComponentKind
    label: str
    visible: bool
    status: Literal["local", "global", "not_visible"]  # local = ring it; global = whole-garment trait (list, don't ring)
    reason: str
    placements: list[Placement] = []
    ambiguous_with: list[Slug] = []  # alternatives the drawing can't tell apart; they share one placement
    pending_component: bool = False  # not settled: located ahead of approval, or added to the garment but not located yet (no placements)


class Tell(Strict):
    feature: str
    component_id: Slug | None  # component of the lookalike, or None
    view: int
    view_name: str
    box: Box
    marker: Point
    crop: Box
    crop_shared_with: list[str] = []
    crop_garment: float | None = None  # fraction of the crop covered by the garment


class LookalikeTells(Strict):
    garment_id: Slug = Field(pattern=SLUG_PATTERN)  # an often_confused_with entry (may not be written yet)
    tells: list[Tell] = []  # where on THIS drawing the difference shows; empty = nothing drawable


class LocateRun(Strict):
    model: str
    thinking_level: str
    seconds: float
    usage: dict[str, int]


class Positions(Strict):
    """Part positions on the drawings, located by a model on the line flat."""
    line_image: str | None = None  # override, relative to data/: only when located on a flat other than illustrations/<id>.png
    coords: str
    framing: Framing
    views: list[View] = Field(min_length=1)
    components: list[PartPosition]
    lookalike_tells: list[LookalikeTells] = []
    problems: list[str] = []
    run: LocateRun


class ColourSpecSource(Strict):
    field: str  # where the colour is stated: a garment field ("variants[0].differences"), "components.json:<id>", or an outside source
    quote: str
    source: Slug | None = None  # outside source key, when the colour comes from outside the entry
    title: str | None = None
    url: HttpUrl | None = None


class ColourSpec(Strict):
    """How the colour drawing was coloured, and where each colour comes from. Provenance only, never rendered."""
    spec: str
    sources: list[ColourSpecSource] = []


class IllustrationMeta(Strict):
    """Sidecar of data/illustrations/<id>.png, written by draw_flats.py; `positions` added at the data move."""
    garment_id: Slug = Field(pattern=SLUG_PATTERN)
    model: str
    draw_as: str  # extra drawing note on top of the garment's own data
    edits: list[str] = []
    status: Literal["draft", "approved", "needs-human"]
    notes: str = ""
    positions: Positions | None = None
    colour_spec: ColourSpec | None = None  # provenance of colour/<id>.png, never rendered


def illustration_paths() -> list[Path]:
    return sorted(ILLUSTRATIONS_DIR.glob("*.json"))


# ---------- Section rules (data/rules/) ----------
# Every rule cites sources from rules/sources.json and carries verbatim evidence quotes,
# each checkable against the saved page text in rules/_pages/<source-key>.txt.

class RuleSource(Strict):
    key: Slug = Field(pattern=SLUG_PATTERN)
    kind: SourceKind
    title: str
    url: HttpUrl
    publisher: str


class Evidence(Strict):
    source: Slug  # a key in the rule's sources
    quote: str  # verbatim from rules/_pages/<source>.txt


class AppliesTo(Strict):
    """A garment gets the rule if it is in `garments`, OR it is in one of `sections` AND (components is empty OR it uses
    at least one listed component); never if in `exclude`."""
    sections: list[Section] = []
    components: list[Slug] = []
    garments: list[Slug] = []
    exclude: list[Slug] = []

    @model_validator(mode="after")
    def targets_something(self):
        assert self.sections or self.garments, "give sections or garments"
        return self


class RuleBase(Sourced):
    evidence: list[Evidence] = Field(min_length=1)

    @model_validator(mode="after")
    def evidence_from_cited_sources(self):
        stray = {e.source for e in self.evidence} - set(self.sources)
        assert not stray, f"evidence from sources the rule doesn't cite: {sorted(stray)}"
        return self


class Check(RuleBase):
    """How to check fit or quality in the shop."""
    id: Slug = Field(pattern=SLUG_PATTERN)
    section: Section
    kind: Literal["fit", "quality"]
    instruction: str
    good: str  # what a good result looks like
    applies_to: AppliesTo


class Alteration(RuleBase):
    id: Slug = Field(pattern=SLUG_PATTERN)
    section: Section
    part: str
    text: str
    applies_to: AppliesTo


AlterationLevel = Literal["easy", "at_cost", "cannot"]
Alterations = dict[Section, dict[AlterationLevel, list[Alteration]]]


class Etiquette(RuleBase):
    """Wearing conventions and care."""
    id: Slug = Field(pattern=SLUG_PATTERN)
    section: Section
    rule: str
    why: str | None = None
    applies_to: AppliesTo


class Primer(RuleBase):
    """Section intro."""
    section: Section
    text: str


class Guide(RuleBase):
    """Explainer for a family of components (rules/guides/<id>.json)."""
    id: Slug = Field(pattern=SLUG_PATTERN)
    title: str
    components: list[Slug] = Field(min_length=1)
    body: str
    drawings: list[str] = []  # briefs for explainer drawings, not yet drawn


GUIDE_DRAWINGS_DIR = RULES_DIR / "guides" / "drawings"  # <guide>/<n>.png + captions.json


class GuideDrawing(Strict):
    """One explainer drawing: guides/drawings/<guide>/<n>.png."""
    guide: Slug = Field(pattern=SLUG_PATTERN)
    n: int = Field(ge=1)
    caption: str


def load_guide_drawings() -> list[GuideDrawing]:
    items = [GuideDrawing.model_validate(x) for x in json.loads((GUIDE_DRAWINGS_DIR / "captions.json").read_text())]
    for d in items:
        assert (GUIDE_DRAWINGS_DIR / d.guide / f"{d.n}.png").exists(), f"missing drawing {d.guide}/{d.n}.png"
    return items

RULE_FILES = {  # rules/<name>.json -> type of the whole file
    "sources": list[RuleSource],
    "checks": list[Check],
    "alterations": Alterations,
    "etiquette": list[Etiquette],
    "primers": list[Primer],
}
