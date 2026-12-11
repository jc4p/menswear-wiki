// Everything the garment page shows, derived from one garment's data. The page components only lay it out.
import type { ImageMetadata } from "astro";
import type { Box, Point } from "./geometry";
import {
  FORMALITY_LABELS,
  SCALE_ALIASES,
  THIRD_FACT,
  components,
  dash,
  decadeSpan,
  fToC,
  frontPlacement,
  garment,
  garmentById,
  garmentUrl,
  guideFor,
  guideLabel,
  guideUrl,
  illustration,
  markdown,
  md,
  nameFromId,
  num,
  onHero,
  onLine,
  boxOnLine,
  paragraphs,
  plain,
  prevNext,
  rulesFor,
  sentences,
  sinceDecade,
  stripCites,
  typeUrl,
  type Garment,
} from "./data";

const NOW = new Date().getFullYear();

// ---------- scales ----------

export type Scale =
  | { kind: "segments"; n: number; active: number[]; labels: [string, string, string]; bold: number }
  | { kind: "range"; lo: number; hi: number; a: number; b: number; ticks: { v: number; label: string }[]; mark: { v: number; label: string } | null };

export type Fact = { label: string; value: string; caption: string; scale: Scale | null; light?: boolean };

const stopLabel = (s: string) => {
  const t = s.replace(/-leg$/, "").replaceAll("-", " ");
  return t[0].toUpperCase() + t.slice(1);
};

function stopsScale(stops: string[], i: number): Scale {
  const last = stops.length - 1;
  const ends: [string, string, string] = [stopLabel(stops[0]), i > 0 && i < last ? stopLabel(stops[i]) : "", stopLabel(stops[last])];
  return { kind: "segments", n: stops.length, active: [i], labels: ends, bold: i === 0 ? 0 : i === last ? 2 : 1 };
}

export function facts(g: Garment): Fact[] {
  const p = g.page;
  const f = g.formality;
  const formality: Fact = {
    label: "Formality",
    value: FORMALITY_LABELS[f],
    caption: p.formality_note,
    scale: { kind: "segments", n: 5, active: Array.from({ length: f }, (_, i) => i), labels: ["Casual", `${f} of 5`, "Formal"], bold: 1 },
  };

  const { min_f, max_f } = g.temp_practical;
  const lo = Math.min(0, Math.floor(min_f / 10) * 10);
  const hi = Math.max(100, Math.ceil(max_f / 10) * 10);
  const weather: Fact = {
    label: "Weather",
    value: `${num(min_f)}–${num(max_f)}°F`,
    caption: `About ${num(fToC(min_f))} to ${num(fToC(max_f))}°C. ${temps(p.weather_note)}`,
    scale: {
      kind: "range",
      lo,
      hi,
      a: min_f,
      b: max_f,
      ticks: [
        { v: lo, label: `${num(lo)}°` },
        { v: 60, label: "60°" },
        { v: hi, label: `${num(hi)}°F` },
      ],
      mark: { v: 32, label: "32°" },
    },
  };

  const tf = THIRD_FACT[g.section];
  let third: Fact;
  const label = (id: string | undefined) => (id ? components.get(id)?.label : undefined);
  if (g.section === "outerwear" || g.section === "footwear") {
    const i = tf.stops!.indexOf(g.length);
    third = { label: tf.title, value: p.third_fact_value ?? stopLabel(g.length), caption: p.third_fact_note, scale: i >= 0 ? stopsScale(tf.stops!, i) : null };
  } else if (g.section === "trousers") {
    const leg = g.components.leg?.[0];
    const i = leg ? tf.stops!.indexOf(SCALE_ALIASES[leg] ?? leg) : -1;
    const value = p.third_fact_value ?? label(leg) ?? "";
    third = { label: tf.title, value, caption: p.third_fact_note, scale: i >= 0 ? stopsScale(tf.stops!, i) : null };
  } else if (g.section === "tailoring") {
    // no lapel or closure in the data (teddy-boy-suit): fall back to the collar
    let parts = [label(g.components.lapel?.[0]), label(g.components.closure?.[0])].filter(Boolean);
    if (!parts.length) parts = [label(g.components.collar?.[0])].filter(Boolean);
    third = { label: tf.title, value: p.third_fact_value ?? parts.join(", "), caption: p.third_fact_note, scale: null };
  } else {
    third = { label: tf.title, value: p.third_fact_value ?? label(g.components.collar?.[0]) ?? "", caption: p.third_fact_note, scale: null };
  }
  if (!third.value) throw new Error(`${g.id}: no value for the ${tf.title} fact`);

  const era: Fact = { label: "Era", value: sinceDecade(g), caption: p.era_note, scale: null, light: true };
  return [formality, weather, third, era];
}

// ---------- page model ----------

export type Ring = { n: number; x: number; y: number; label: string; note: string };
export type Tile = { image: ImageMetadata; label: string; note: string; guide: { href: string; label: string } | null };
export type Callout = { label: string; x: number; y: number };
export type OutfitItem = { name: string; href: string | null; image: ImageMetadata; scale: number; slot: string };
export type TimelineRow = { years: string; span: [number, number]; who: string | null; what: string };
export type Lookalike = {
  name: string;
  href: string | null;
  tag: string;
  this: boolean;
  image: ImageMetadata;
  ellipse: Box | null; // fractions of the image
  tell: string; // html
};
export type ShortLookalike = { name: string; tell: string };

// Rough relative heights of each kind of garment in the outfit band, so a boot isn't as tall as a coat.
const OUTFIT_HEIGHT: Record<string, number> = { jacket: 330, coat: 400, tailoring: 360, shirt: 338, trousers: 408, footwear: 200 };
const OUTFIT_MAX_W = 318; // 318 and shirt 338, not round numbers: 320/340 image URLs got 404s cached at the edge (2026-12-11)

const RELATION_TAGS: Record<string, string> = {
  predecessor: "The one it replaced",
  successor: "Its successor",
  derived_from: "Where it comes from",
  inspired: "Inspired by it",
  sibling: "Its sibling",
};

/** Comparison key: lowercase letters and digits only, plural s dropped ("MA-1" = "MA1", "chukkas" = "chukka"). */
const key = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "").replace(/s$/, "");

/** A model code's key with any "19" year prefix dropped, so "M-1965" and "M65" match. */
const codeKey = (w: string) => key(w).replace(/^([a-z]*)19(\d\d)/, "$1$2");

/**
 * Up to two other names worth knowing. Drops spec strings (with commas) and names that restate the garment's own:
 * its words or model code ("MA1", "M65 pants", "Lee Riders" for Lee 101 Riders), and plural or spelling twins of
 * one already kept. When the name leads with a model code, that code is trimmed from an alias: "MA-1 bomber jacket" -> "bomber jacket".
 */
function alsoCalled(name: string, aka: string[]): string[] {
  const paren = name.match(/^(.*?)\s*\((.+)\)$/);
  const base = paren ? paren[1] : name;
  const words = base.split(/\s+/);
  const codes = new Set(words.filter((w) => /\d/.test(w)).map(codeKey));
  const out: string[] = [];
  for (let a of [...(paren ? [paren[2]] : []), ...aka]) {
    if (a.includes(",")) continue;
    const ws = a.split(/\s+/);
    if (ws.length > 2 && /\d/.test(words[0]) && codeKey(ws[0]) === codeKey(words[0])) a = ws.slice(1).join(" ");
    else if (ws.some((w) => codes.has(codeKey(w)))) continue;
    else if (ws.length > 1 && key(ws[0]) === key(words[0])) continue; // the name again with a word swapped or added
    if (key(base).includes(key(a)) || out.some((o) => key(o) === key(a))) continue;
    out.push(a);
  }
  return out.slice(0, 2);
}

/** Temperatures in prose: "45-55 °F" -> "45–55°F". */
const temps = (s: string) => s.replace(/(\d)\s*-\s*(\d)/g, "$1–$2").replace(/(\d|s) °([FC])/g, "$1°$2");

const MAX_RINGS = 5;
const INSIDE_KINDS = new Set(["lining"]);

/** `format` "markdown" writes the copy as Markdown with absolute links, for the page's .md version. */
export function garmentPage(g: Garment, format: "html" | "markdown" = "html") {
  const M = (t: string, o: { links?: boolean; missing?: "throw" | "text" } = {}) => (format === "html" ? md(t, o) : markdown(t, o));
  const bold = (t: string) => (format === "html" ? `<strong>${t}</strong>` : `**${t}**`);
  const p = g.page;
  const ill = illustration(g.id);
  const rules = rulesFor(g);

  // hero rings: outside anatomy parts that are local in the front view, max 5, never crowded
  const rings: Ring[] = [];
  const aspect = ill.hero.width / ill.hero.height;
  // The tightest layout is mobile: the hero is at most 350px wide or 560px tall, rings 24px.
  const mW = Math.min(350, 560 * aspect);
  const px = ([x, y]: Point): Point => [x * mW, (y * mW) / aspect];
  const D = 24;
  for (const a of p.anatomy) {
    if (rings.length === MAX_RINGS) break;
    const part = ill.positions.components.find((c) => c.id === a.component_id);
    if (!part || part.status !== "local" || INSIDE_KINDS.has(part.kind)) continue;
    const pl = frontPlacement(ill, a.component_id);
    if (!pl) continue;
    let [x, y] = px(onHero(ill, pl.marker));
    const near = rings.map((r) => px([r.x, r.y])).find(([rx, ry]) => Math.hypot(x - rx, y - ry) < 1.5 * D);
    if (near) {
      const d = Math.hypot(x - near[0], y - near[1]);
      if (d < D) continue; // too close to move without leaving the part
      [x, y] = [near[0] + ((x - near[0]) * 1.5 * D) / d, near[1] + ((y - near[1]) * 1.5 * D) / d];
      if (rings.some((r) => { const [rx, ry] = px([r.x, r.y]); return Math.hypot(x - rx, y - ry) < 1.5 * D; })) continue;
    }
    rings.push({ n: rings.length + 1, x: x / mW, y: (y * aspect) / mW, label: a.label, note: plain(a.note) });
  }

  const tiles: Tile[] = p.anatomy.map((a) => {
    const image = ill.closeups.get(a.component_id);
    if (!image) throw new Error(`${g.id}: anatomy part ${a.component_id} has no close-up (not a local part)`);
    const gd = guideFor(a.component_id);
    return { image, label: a.label, note: a.note, guide: gd ? { href: `${guideUrl(gd.id)}#${a.component_id}`, label: guideLabel(gd) } : null };
  });
  const inside = p.inside.map((a) => {
    const gd = guideFor(a.component_id);
    return { label: a.label, note: a.note, guide: gd ? { href: `${guideUrl(gd.id)}#${a.component_id}`, label: guideLabel(gd) } : null };
  });

  // fit diagram: points on a part (its front marker) or at a free spot (`at`, front view only) sit on the drawing;
  // the rest are listed under it
  const callouts: Callout[] = [];
  const freePoints: string[] = [];
  for (const fp of p.fit_points) {
    const pl = fp.component_id ? frontPlacement(ill, fp.component_id) : null;
    const spot = pl ? pl.marker : !fp.component_id && fp.at?.view === 0 ? fp.at.point : null;
    if (spot) {
      const [x, y] = onLine(ill, spot);
      if (x < -0.02 || x > 1.02 || y < -0.02 || y > 1.02) throw new Error(`${g.id}: fit point "${fp.label}" at ${spot} is off the front drawing`);
      callouts.push({ label: fp.label, x, y });
    } else freePoints.push(fp.label);
  }
  callouts.sort((a, b) => a.x - b.x);

  // outfit band: this garment first, then the outfit
  const outfit: OutfitItem[] = [g, ...p.outfit.map(garment)].map((o) => {
    const img = illustration(o.id).hero;
    const h = OUTFIT_HEIGHT[o.category] ?? 330;
    const scale = Math.min(h / img.height, OUTFIT_MAX_W / img.width);
    return { name: o.name, href: o === g ? null : garmentUrl(o), image: img, scale, slot: o.category };
  });

  // story: the lede's first sentence is the big line, the rest is prose with a bold lead sentence
  const lede = paragraphs(stripCites(g.editorial.lede));
  const firstPara = sentences(lede[0]);
  const bigLine = firstPara[0];
  const rest = [firstPara.slice(1).join(" "), ...lede.slice(1)].filter(Boolean);
  const storyParas = rest.map((para, i) => {
    if (i > 0) return M(para);
    const [lead, ...more] = sentences(para);
    return `${bold(M(lead))} ${M(more.join(" "))}`.trim();
  });

  const to = g.page.timeline_origin;
  const originYears = to.years ?? (g.era.end_year ? `${g.era.start_year}–${g.era.end_year}` : `${g.era.start_year}`);
  const timeline: TimelineRow[] = [
    { years: dash(originYears), span: [to.years ? decadeSpan(to.years)[0] : g.era.start_year, g.era.end_year ?? NOW], who: to.who ?? null, what: to.short },
    ...g.fashion_history.map((m) => ({ years: dash(m.decades), span: decadeSpan(m.decades), who: m.who ?? m.scene, what: m.short ?? m.text })),
  ];
  const first = Math.min(...timeline.map((r) => r.span[0]));
  const step = NOW - first > 125 ? 50 : 25;
  const axisLo = Math.floor(first / step) * step;
  const ticks: { v: number; label: string }[] = [];
  // keep the last year tick clear of "now"
  for (let v = axisLo; (NOW - v) / (NOW - axisLo) > 0.16; v += step) ticks.push({ v, label: String(v) });
  ticks.push({ v: NOW, label: "now" });
  const mid = Math.round((axisLo + NOW) / 2 / 10) * 10;
  const ticksShort = [{ v: axisLo, label: String(axisLo) }, { v: mid, label: String(mid) }, { v: NOW, label: "now" }];

  const versions = g.variants.map((v) => ({
    name: v.short_name ?? v.name,
    years: v.years.replace(/\s*-\s*/, " to ").replace(/present/i, "today"),
    swatches: v.swatch ?? [],
    text: M(v.differences),
  }));

  // lookalikes: line art for all, a circle on the part that tells them apart
  const tellCount = new Map<string, { n: number; box: Box }>();
  for (const lt of ill.positions.lookalike_tells)
    for (const t of lt.tells)
      if (t.view === 0 && t.component_id) {
        const c = tellCount.get(t.component_id) ?? { n: 0, box: t.box };
        tellCount.set(t.component_id, { n: c.n + 1, box: c.box });
      }
  const ownTell = [...tellCount.values()].sort((a, b) => b.n - a.n)[0];
  const lookalikes: Lookalike[] = [
    { name: g.name, href: null, tag: "This page", this: true, image: ill.line, ellipse: ownTell ? boxOnLine(ill, ownTell.box) : null, tell: M(p.signature) },
  ];
  const shortLookalikes: ShortLookalike[] = [];
  for (const oc of g.often_confused_with) {
    const tell = M(oc.tell_short ?? oc.how_to_tell_apart);
    const other = garmentById.get(oc.garment_id);
    if (!other) {
      const nm = nameFromId(oc.garment_id);
      shortLookalikes.push({ name: nm[0].toUpperCase() + nm.slice(1), tell });
      continue;
    }
    const oill = illustration(other.id);
    const pl = oc.tell_component ? frontPlacement(oill, oc.tell_component) : null;
    const rel = g.related.find((r) => r.garment_id === other.id);
    lookalikes.push({
      name: other.name,
      href: garmentUrl(other),
      tag: rel ? RELATION_TAGS[rel.relation] : other.typeLabel,
      this: false,
      image: oill.line,
      ellipse: pl ? boxOnLine(oill, pl.box) : null,
      tell,
    });
  }

  const { prev, next } = prevNext(g);
  const contents = [
    { id: "anatomy", label: "Anatomy", short: "Anatomy" },
    { id: "wear", label: "How to wear it", short: "Wear" },
    { id: "story", label: "The story", short: "Story" },
    ...(versions.length ? [{ id: "versions", label: "Versions", short: "Versions" }] : []),
    ...(lookalikes.length > 1 || shortLookalikes.length ? [{ id: "lookalikes", label: "Often confused with", short: "Lookalikes" }] : []),
  ];


  return {
    g,
    mode: p.hero_mode,
    crumbs: { section: g.section, type: g.typeLabel, typeHref: typeUrl(g.section, g.type) },
    // official nomenclature ("Jacket, Intermediate, MA-1") reads badly in a list, so the hero names the plain ones
    aka: alsoCalled(g.name, g.aka),
    verdict: p.verdict?.trim() || null,
    dek: sentences(g.summary)[0],
    signature: M(p.signature, { links: false }),
    hero: { image: ill.hero, top: ill.top, rings },
    openers: [
      { title: "Where it came from", text: M(p.origin_short), href: "#story", more: "The full story" },
      { title: "How to wear it", text: M(p.wear_short), href: "#wear", more: "Fit and outfits" },
    ],
    facts: facts(g),
    contents,
    anatomy: { tiles, inside },
    fit: {
      rule: M(p.fit_rule),
      paras: paragraphs(g.editorial.fit).map((t) => M(t)),
      image: ill.line,
      callouts,
      freePoints,
      checks: rules.checks.map((c) => c.instruction),
    },
    wear: {
      rule: M(p.wearing_rule),
      outfit,
      slots: p.wearing_slots.map((s) => ({ slot: s.slot, works: M(s.works), avoid: s.avoid ? M(s.avoid) : null })),
      practice: rules.etiquette.map((e) => e.rule),
    },
    buying: {
      rule: M(p.buying_rule),
      keep: g.editorial.keep.map((t) => M(t, { missing: "text" })),
      change: g.editorial.fine_to_change.map((t) => M(t, { missing: "text" })),
      avoid: g.editorial.no_longer.map((t) => M(t, { missing: "text" })),
      fixTitle: g.section === "footwear" ? "What a cobbler can fix" : "What a tailor can fix",
      fixes: (
        [
          ["Easy", rules.alterations.easy],
          ["At a cost", rules.alterations.at_cost],
          ["Can’t", rules.alterations.cannot],
        ] as const
      )
        .filter(([, list]) => list.length)
        .map(([level, list]) => ({ level, items: list.map((a) => ({ part: a.part, text: a.text })) })),
      weather: g.temp_practical.note,
    },
    story: {
      bigLine: M(bigLine),
      bigSize: bigLine.length <= 64 ? "xl" : bigLine.length <= 120 ? "l" : "m",
      paras: storyParas,
      timeline,
      axis: { lo: axisLo, hi: NOW, ticks, ticksShort },
    },
    versions: { intro: p.variants_tell ?? null, rows: versions },
    lookalikes,
    shortLookalikes,
    prev: prev ? { name: prev.name, href: garmentUrl(prev) } : null,
    next: next ? { name: next.name, href: garmentUrl(next) } : null,
    description: plain(g.summary),
  };
}

export type GarmentPage = ReturnType<typeof garmentPage>;
