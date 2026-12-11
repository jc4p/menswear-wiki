// Build-time data layer: the taxonomy JSON in ../data, typed after ../schema.py (the source of truth for its shape).
// Everything fails fast: a broken reference throws while building, so it never reaches a page.
import type { ImageMetadata } from "astro";
import type { Box, Framing, Point } from "./geometry";
import { toColour, toPx, within } from "./geometry";

// ---------- constants mirrored from schema.py ----------

export const SECTIONS = ["outerwear", "shirts", "trousers", "footwear", "tailoring"] as const; // nav order
export type Section = (typeof SECTIONS)[number];
export const SECTION_TITLES: Record<Section, string> = {
  outerwear: "Outerwear",
  shirts: "Shirts",
  trousers: "Trousers",
  footwear: "Footwear",
  tailoring: "Tailoring",
};

export const TYPES: Record<Section, Record<string, string>> = {
  outerwear: {
    "flight-jackets": "Flight jackets",
    "field-jackets": "Military & field jackets",
    "work-jackets": "Work jackets",
    "denim-jackets": "Denim jackets",
    "leather-jackets": "Leather & suede jackets",
    "country-jackets": "Country & waxed jackets",
    "casual-jackets": "Casual & sports jackets",
    "parkas-shells": "Parkas, shells & insulated",
    coats: "Coats",
  },
  tailoring: {
    suits: "Suits",
    jackets: "Blazers, jackets & waistcoats",
    evening: "Evening wear",
    "formal-day": "Formal day wear",
  },
  shirts: {
    "dress-shirts": "Dress shirts",
    "sport-shirts": "Oxford & sport shirts",
    "work-shirts": "Work, military & western shirts",
    "resort-shirts": "Camp-collar & resort shirts",
    polos: "Polos & rugby shirts",
    tees: "T-shirts & jersey tops",
    "sweats-knits": "Sweatshirts & sweaters",
  },
  trousers: {
    jeans: "Jeans",
    chinos: "Chinos",
    "work-trousers": "Work trousers & overalls",
    "military-trousers": "Military & cargo trousers",
    "tailored-trousers": "Tailored trousers",
    "statement-cuts": "Statement cuts",
    "sport-trousers": "Sport & outdoor trousers",
    shorts: "Shorts",
  },
  footwear: {
    loafers: "Loafers & moccasins",
    "lace-ups": "Dress & lace-up shoes",
    sneakers: "Sneakers",
    "dress-boots": "Chelsea, chukka & desert boots",
    "work-boots": "Work & biker boots",
    "outdoor-boots": "Outdoor & weather boots",
    "military-boots": "Military boots",
    "western-boots": "Western boots",
    sandals: "Sandals & espadrilles",
  },
};

export const FORMALITY_LABELS: Record<number, string> = { 1: "Rugged", 2: "Casual", 3: "Smart casual", 4: "Dressy", 5: "Formal" };

/** Third fact of the fact strip, per section: title, and the ordered scale stops when there is a scale. */
export const THIRD_FACT: Record<Section, { title: string; stops: string[] | null }> = {
  outerwear: { title: "Length", stops: ["waist", "hip", "thigh", "knee", "below-knee"] },
  tailoring: { title: "Front", stops: null },
  shirts: { title: "Collar", stops: null },
  trousers: { title: "Leg", stops: ["skinny-leg", "tapered-leg", "straight-leg", "wide-leg", "flared-leg"] },
  footwear: { title: "Height", stops: ["low", "ankle", "mid-calf", "calf", "knee"] },
};
export const SCALE_ALIASES: Record<string, string> = { "pegged-leg": "tapered-leg", "bootcut-leg": "flared-leg", "flared-hip-leg": "flared-leg" };

// ---------- types ----------

type Sourced = { sources: string[]; confidence: string | null; note?: string | null };
export type ComponentKind = string;
export type Component = { id: string; kind: ComponentKind; label: string; aka?: string[]; description: string };
export type Swatch = { name: string; hex: string; from_drawing: boolean };
export type Variant = Sourced & { name: string; years: string; differences: string; short_name?: string | null; swatch?: Swatch[] };
export type FashionMoment = Sourced & { decades: string; scene: string; text: string; who?: string | null; short?: string | null };
export type Relation = { garment_id: string; relation: "predecessor" | "successor" | "derived_from" | "inspired" | "sibling"; note: string };
export type Confusion = Sourced & { garment_id: string; how_to_tell_apart: string; tell_short?: string | null; tell_component?: string | null };
export type AnatomyPick = { component_id: string; label: string; note: string };
/** `at`: a free spot for a point with no component, normalised 0-1000 of the line flat (as positions placements). */
export type FitPoint = { label: string; component_id?: string | null; at?: { view: number; point: Point } | null };
export type WearSlot = { slot: string; works: string; avoid?: string | null };
export type PageCopy = {
  short_name: string;
  card_line: string;
  hero_mode: "rings" | "signature";
  verdict?: string; // one line under the name, at most 10 words
  origin_short: string;
  wear_short: string;
  formality_note: string;
  weather_note: string;
  third_fact_value?: string | null;
  third_fact_note: string;
  era_note: string;
  fit_rule: string;
  wearing_rule: string;
  buying_rule: string;
  signature: string;
  anatomy: AnatomyPick[];
  inside: AnatomyPick[];
  fit_points: FitPoint[];
  wearing_slots: WearSlot[];
  outfit: string[];
  variants_tell?: string | null;
  timeline_origin: { years?: string | null; who?: string | null; short: string };
};
export type Editorial = { lede: string; fit: string; wearing: string; keep: string[]; fine_to_change: string[]; no_longer: string[]; page: PageCopy };

type GarmentFile = {
  id: string;
  name: string;
  aka: string[];
  category: string;
  type: string;
  lineage: string[];
  style_tags: string[];
  length: string;
  formality: 1 | 2 | 3 | 4 | 5;
  summary: string;
  era: Sourced & { start_year: number; end_year: number | null; text: string };
  origin: Sourced & { text: string };
  designed_for: Sourced & { text: string };
  temp_practical: { min_f: number; max_f: number; note: string };
  components: Record<string, string[]>;
  variants: Variant[];
  fashion_history: FashionMoment[];
  related: Relation[];
  worn_with: { garment_id: string; note: string }[];
  often_confused_with: Confusion[];
  notable_makers: string[];
  new_components: Component[];
  editorial: Editorial;
  sources: Source[];
};
export type Source = { key: string; kind: string; title: string; url: string };
export type Garment = GarmentFile & {
  section: Section;
  typeLabel: string;
  page: PageCopy;
  /** every component id the garment uses */
  componentIds: Set<string>;
};

// Illustrations
export type Placement = { view: number; view_name: string; box: Box; marker: Point; primary: boolean; crop: Box };
export type PartPosition = { id: string; kind: string; label: string; visible: boolean; status: "local" | "global" | "not_visible"; placements: Placement[] };
export type Tell = { feature: string; component_id: string | null; view: number; box: Box; marker: Point; crop: Box };
export type Positions = {
  framing: Framing;
  views: { index: number; name: string; box: Box }[];
  components: PartPosition[];
  lookalike_tells: { garment_id: string; tells: Tell[] }[];
};
type Sidecar = { garment_id: string; status: string; positions: Positions };
type Manifest = Record<string, { colour_size: [number, number]; line_size: [number, number]; hero: Box; top?: Box; line: Box; closeups: Record<string, Box> }>;

// Rules
export type AppliesTo = { sections: Section[]; components: string[]; garments: string[]; exclude: string[] };
type Rule = Sourced & { id: string; section: Section; applies_to: AppliesTo };
export type Check = Rule & { kind: "fit" | "quality"; instruction: string; good: string };
export type Alteration = Rule & { part: string; text: string };
export type Etiquette = Rule & { rule: string; why?: string | null };
export type AlterationLevel = "easy" | "at_cost" | "cannot";
export type Primer = Sourced & { section: Section; text: string };
export type Guide = Sourced & { id: string; title: string; components: string[]; body: string; drawings: string[] };

// ---------- loading ----------

const garmentFiles = import.meta.glob<GarmentFile>("../../../data/{outerwear,tailoring,shirts,trousers,footwear}/*.json", {
  eager: true,
  import: "default",
});
const componentList = (await import("../../../data/components.json")).default as Component[];
const sidecars = import.meta.glob<Sidecar>("../../../data/illustrations/*.json", { eager: true, import: "default" });
const manifest = (await import("../../derived/manifest.json")).default as unknown as Manifest;
const heroFiles = import.meta.glob<ImageMetadata>("../../derived/hero/*.png", { eager: true, import: "default" });
const topFiles = import.meta.glob<ImageMetadata>("../../derived/top/*.png", { eager: true, import: "default" });
const lineFiles = import.meta.glob<ImageMetadata>("../../derived/line/*.png", { eager: true, import: "default" });
const closeupFiles = import.meta.glob<ImageMetadata>("../../derived/closeup/*/*.png", { eager: true, import: "default" });

export const checkList = (await import("../../../data/rules/checks.json")).default as unknown as Check[];
export const etiquetteList = (await import("../../../data/rules/etiquette.json")).default as unknown as Etiquette[];
export const alterationTree = (await import("../../../data/rules/alterations.json")).default as unknown as Record<Section, Record<AlterationLevel, Alteration[]>>;
const primerList = (await import("../../../data/rules/primers.json")).default as unknown as Primer[];
const guideFiles = import.meta.glob<Guide>("../../../data/rules/guides/*.json", { eager: true, import: "default" });

const fileName = (path: string) => path.split("/").at(-1)!.replace(/\.\w+$/, "");

export const garments: Garment[] = Object.entries(garmentFiles)
  .map(([path, g]) => {
    const section = path.split("/").at(-2) as Section;
    const typeLabel = TYPES[section][g.type];
    if (!typeLabel) throw new Error(`${g.id}: type ${g.type} is not a ${section} type`);
    if (!g.editorial?.page) throw new Error(`${g.id}: no editorial.page`);
    const componentIds = new Set(Object.values(g.components).flat());
    return { ...g, section, typeLabel, page: g.editorial.page, componentIds };
  })
  .sort((a, b) => a.name.localeCompare(b.name));

export const garmentById = new Map(garments.map((g) => [g.id, g]));
export function garment(id: string): Garment {
  const g = garmentById.get(id);
  if (!g) throw new Error(`no garment ${id}`);
  return g;
}

export const components = new Map<string, Component>(componentList.map((c) => [c.id, c]));
for (const g of garments) for (const c of g.new_components) if (!components.has(c.id)) components.set(c.id, c);

// ---------- urls ----------

export const SITE = "https://menswear.wiki";
/** "/outerwear/ma-1/" -> "https://menswear.wiki/outerwear/ma-1/" */
export const absUrl = (path: string) => new URL(path, SITE).href;
export const sectionUrl = (s: Section) => `/${s}/`;
export const typeUrl = (s: Section, type: string) => `/${s}/#${type}`;
export const garmentUrl = (g: Garment) => `/${g.section}/${g.id}/`;
export const guideUrl = (id: string) => `/guides/${id}/`;
/** Share image of a page path: "/outerwear/ma-1/" -> "/og/outerwear/ma-1.png", "/" -> "/og/index.png" */
export const ogImagePath = (path: string) => `/og/${path.replace(/^\/|\/$/g, "").replace(/^404(\.html)?$/, "") || "index"}.png`; // the 404 page shares the home image

// ---------- browsing ----------

/** Garments of one type, oldest first (the order used for previous/next). */
export function garmentsOfType(section: Section, type: string): Garment[] {
  return garments
    .filter((g) => g.section === section && g.type === type)
    .sort((a, b) => a.era.start_year - b.era.start_year || a.name.localeCompare(b.name));
}

export function garmentsOfSection(section: Section): Garment[] {
  return garments.filter((g) => g.section === section);
}

export function prevNext(g: Garment): { prev: Garment | null; next: Garment | null } {
  const list = garmentsOfType(g.section, g.type);
  const i = list.indexOf(g);
  return { prev: list[i - 1] ?? null, next: list[i + 1] ?? null };
}

/** "Since the 1950s": era start at decade level, never an end. */
export const sinceDecade = (g: Garment) => `Since the ${Math.floor(g.era.start_year / 10) * 10}s`;

// ---------- illustrations ----------

export type Illustration = {
  positions: Positions;
  colourSize: [number, number];
  lineSize: [number, number];
  heroBox: Box;
  lineBox: Box;
  hero: ImageMetadata; // colour, front view (the side view for footwear)
  top: ImageMetadata | null; // colour, top view; footwear only
  line: ImageMetadata; // line art, front view
  closeups: Map<string, ImageMetadata>; // colour close-up per local part
};

const illustrationCache = new Map<string, Illustration>();
export function illustration(id: string): Illustration {
  const hit = illustrationCache.get(id);
  if (hit) return hit;
  const side = sidecars[`../../../data/illustrations/${id}.json`];
  const m = manifest[id];
  if (!side?.positions || !m) throw new Error(`${id}: no illustration positions or derived images (run scripts/derive-images.ts)`);
  const hero = heroFiles[`../../derived/hero/${id}.png`];
  const line = lineFiles[`../../derived/line/${id}.png`];
  if (!hero || !line) throw new Error(`${id}: derived hero/line image missing`);
  const top = m.top ? topFiles[`../../derived/top/${id}.png`] : null;
  if (top === undefined) throw new Error(`${id}: derived top image missing`);
  const closeups = new Map<string, ImageMetadata>();
  for (const c of Object.keys(m.closeups)) {
    const img = closeupFiles[`../../derived/closeup/${id}/${c}.png`];
    if (!img) throw new Error(`${id}: close-up ${c} missing`);
    closeups.set(c, img);
  }
  const ill = { positions: side.positions, colourSize: m.colour_size, lineSize: m.line_size, heroBox: m.hero, lineBox: m.line, hero, top, line, closeups };
  illustrationCache.set(id, ill);
  return ill;
}

/** A placement of a part in the front view (view 0): the primary one if it is there. */
export function frontPlacement(ill: Illustration, componentId: string): Placement | null {
  const c = ill.positions.components.find((c) => c.id === componentId);
  if (!c) return null;
  return c.placements.find((p) => p.view === 0 && p.primary) ?? c.placements.find((p) => p.view === 0) ?? null;
}

/** Normalised line-flat point in the front view -> fractions (0-1) of the hero (colour) image. */
export function onHero(ill: Illustration, pt: Point): Point {
  const [x, y] = toColour(ill.positions.framing, 0, pt);
  return within([(x / 1000) * ill.colourSize[0], (y / 1000) * ill.colourSize[1]], ill.heroBox);
}

/** Normalised line-flat point in the front view -> fractions (0-1) of the front line image. */
export function onLine(ill: Illustration, pt: Point): Point {
  return within([(pt[0] / 1000) * ill.lineSize[0], (pt[1] / 1000) * ill.lineSize[1]], ill.lineBox);
}

/** Normalised line-flat box in the front view -> fractions of the front line image. */
export function boxOnLine(ill: Illustration, b: Box): Box {
  const px = toPx(b, ill.lineSize);
  const [x0, y0] = within([px[0], px[1]], ill.lineBox);
  const [x1, y1] = within([px[2], px[3]], ill.lineBox);
  return [x0, y0, x1, y1];
}

// ---------- rules ----------

export const primers = new Map(primerList.map((p) => [p.section, p]));
export const guides: Guide[] = Object.values(guideFiles).sort((a, b) => a.title.localeCompare(b.title));
export const guideById = new Map(guides.map((g) => [g.id, g]));

/** Short link label of a guide: "pockets" -> "Pockets guide". */
export const guideLabel = (gd: Guide) => `${gd.id[0].toUpperCase()}${gd.id.slice(1).replaceAll("-", " ")} guide`;

/** The guide that explains a component, if any. */
export function guideFor(componentId: string): Guide | null {
  return guides.find((gd) => gd.components.includes(componentId)) ?? null;
}

export function applies(a: AppliesTo, g: Garment): boolean {
  if (a.exclude.includes(g.id)) return false;
  if (a.garments.includes(g.id)) return true;
  return a.sections.includes(g.section) && (a.components.length === 0 || a.components.some((c) => g.componentIds.has(c)));
}

/** Most specific first: named garments, then component rules, then section-wide ones. */
const specificity = (a: AppliesTo, g: Garment) => (a.garments.includes(g.id) ? 0 : a.components.length ? 1 : 2);
function forGarment<T extends Rule>(rules: T[], g: Garment): T[] {
  return rules
    .map((r, i) => ({ r, i }))
    .filter(({ r }) => applies(r.applies_to, g))
    .sort((a, b) => specificity(a.r.applies_to, g) - specificity(b.r.applies_to, g) || a.i - b.i)
    .map(({ r }) => r);
}

export type GarmentRules = {
  checks: Check[];
  etiquette: Etiquette[];
  alterations: Record<AlterationLevel, Alteration[]>;
};
export function rulesFor(g: Garment): GarmentRules {
  const checks = forGarment(checkList, g);
  const etiquette = forGarment(etiquetteList, g);
  const tree = alterationTree[g.section];
  const alterations = { easy: forGarment(tree.easy, g), at_cost: forGarment(tree.at_cost, g), cannot: forGarment(tree.cannot, g) };
  return { checks, etiquette, alterations };
}

// ---------- text ----------

const escapeHtml = (t: string) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Remove [^source-key] citation marks (sources aren't shown inline). */
export const stripCites = (t: string) => t.replace(/\s*\[\^[a-z0-9-]+\]/g, "");

/** Running-text name of a garment the dataset doesn't have yet, from its id:
 * "og-108-wool-field-shirt" -> "OG-108 wool field shirt", "barong-tagalog" -> "barong tagalog". */
export function nameFromId(id: string): string {
  const parts = id.split("-");
  const out: string[] = [];
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    if (/^[a-z]{1,3}$/.test(p) && /\d/.test(parts[i + 1] ?? "")) out.push(`${p.toUpperCase()}-${parts[++i].toUpperCase()}`);
    else out.push(/\d/.test(p) ? p.toUpperCase() : p);
  }
  return out.join(" ");
}

/** Page copy to HTML: escapes, then [[garment-id]] -> link with the garment's name, **bold** -> <strong>.
 * An unknown garment id throws, so a broken link fails the build. `missing: "text"` instead writes the name of a
 * garment the dataset doesn't have yet as plain text (editorial lists name a few such garments). */
export function md(text: string, opts: { links?: boolean; missing?: "throw" | "text" } = {}): string {
  const links = opts.links ?? true;
  return escapeHtml(stripCites(text))
    // a plural "s" written after the link ("[[penny-loafer]]s") goes inside it
    .replace(/\[\[([a-z0-9-]+)\]\](s\b)?/g, (_, id: string, s = "") => {
      const g = garmentById.get(id);
      if (!g) {
        if (opts.missing === "text") return escapeHtml(nameFromId(id)) + s;
        throw new Error(`unresolved link [[${id}]] in: ${text}`);
      }
      // "Brogue (Wingtip)" + s reads "Brogues", not "Brogue (Wingtip)s"
      const name = s ? g.name.replace(/\s*\([^)]*\)$/, "") + s : g.name;
      return links ? `<a href="${garmentUrl(g)}">${escapeHtml(name)}</a>` : escapeHtml(name);
    })
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

/** Page copy to Markdown for the .md version of a page: [[garment-id]] -> [Name](absolute URL); **bold** stays.
 * Same rules as md(): an unknown id throws unless `missing: "text"`. */
export function markdown(text: string, opts: { missing?: "throw" | "text" } = {}): string {
  return stripCites(text).replace(/\[\[([a-z0-9-]+)\]\](s\b)?/g, (_, id: string, s = "") => {
    const g = garmentById.get(id);
    if (!g) {
      if (opts.missing === "text") return nameFromId(id) + s;
      throw new Error(`unresolved link [[${id}]] in: ${text}`);
    }
    const name = s ? g.name.replace(/\s*\([^)]*\)$/, "") + s : g.name;
    return `[${name}](${absUrl(garmentUrl(g))})`;
  });
}

/** Plain text: no links, no bold marks, no citations. */
export function plain(text: string): string {
  return stripCites(text)
    .replace(/\[\[([a-z0-9-]+)\]\](s\b)?/g, (_, id: string, s = "") => {
      const name = garmentById.get(id)?.name ?? nameFromId(id);
      return s ? name.replace(/\s*\([^)]*\)$/, "") + s : name;
    })
    .replace(/\*\*([^*]+)\*\*/g, "$1");
}

export const paragraphs = (t: string) => t.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);

/** Split prose into sentences (keeps abbreviations like "c." and initials attached reasonably). */
export function sentences(t: string): string[] {
  return t.match(/[^.!?]+(?:[.!?]+(?=\s+[A-Z"'‘“(]|\s*$)|$)/g)?.map((s) => s.trim()).filter(Boolean) ?? [t];
}

/** "1960s-1990s" -> [1960, 1999]; "1980s" -> [1980, 1989]; "1960s-70s" -> [1960, 1979]; "1936" -> [1936, 1936] */
export function decadeSpan(s: string): [number, number] {
  const full = [...s.matchAll(/(\d{4})(s?)/g)];
  if (!full.length) throw new Error(`no year in ${s}`);
  const start = Number(full[0][1]);
  let end = Number(full.at(-1)![1]) + (full.at(-1)![2] ? 9 : 0);
  const short = s.match(/[-–]\s*(\d{2})(s?)\b(?!\d)/);
  if (full.length === 1 && short) end = Math.floor(start / 100) * 100 + Number(short[1]) + (short[2] ? 9 : 0);
  if (/present|today|now/i.test(s)) end = new Date().getFullYear();
  return [start, Math.max(start, end)];
}

/** Hyphenated ranges read with an en dash: "1960s-1990s" -> "1960s–1990s". */
export const dash = (s: string) => s.replace(/(\d)\s*-\s*(\d|present)/g, "$1–$2");

export const fToC = (f: number) => Math.round(((f - 32) * 5) / 9);
/** Typographic minus for negative numbers. */
export const num = (n: number) => (n < 0 ? `−${-n}` : `${n}`);
