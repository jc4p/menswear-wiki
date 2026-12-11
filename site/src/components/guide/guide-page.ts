// Everything a component guide page shows, from data/rules/guides/<id>.json and the rules that touch its parts.
// The body is split into cards and prose by split.ts; nothing here writes copy of its own beyond headings.
import type { ImageMetadata } from "astro";
import {
  SECTIONS,
  alterationTree,
  checkList,
  etiquetteList,
  SECTION_TITLES,
  components,
  garmentUrl,
  garments,
  guideUrl,
  guides,
  illustration,
  sectionUrl,
  sentences,
  type AlterationLevel,
  type Garment,
  type Guide,
  type Section,
} from "../../lib/data";
import { mentions, split, type PartRef } from "./split";

// Comparison drawings, data/rules/guides/drawings/<guide>/<n>.png (n counts from 1 in the guide's `drawings`).
// A drawing that isn't there yet is simply left out. Captions come from a briefs file beside them when it has
// one (a list of {guide, n, caption}, or {"<guide>/<n>": {caption}}), else from the guide's own description.
const drawingFiles = import.meta.glob<ImageMetadata>("../../../../data/rules/guides/drawings/*/*.png", { eager: true, import: "default" });
type Brief = { guide?: string; n?: number; caption?: string };
const briefFiles = import.meta.glob<Brief[] | Record<string, Brief>>("../../../../data/rules/guides/drawings/**/*.json", {
  eager: true,
  import: "default",
});
const captions = new Map<string, string>();
for (const file of Object.values(briefFiles))
  for (const [key, b] of Array.isArray(file) ? file.map((b) => [`${b.guide}/${b.n}`, b] as const) : Object.entries(file))
    if (b?.caption) captions.set(key, b.caption);
function drawing(gd: Guide, n: number): ImageMetadata | null {
  const hit = Object.entries(drawingFiles).find(([path]) => path.endsWith(`/drawings/${gd.id}/${n}.png`));
  return hit ? hit[1] : null;
}

// ---------- types ----------

export type Chip = { name: string; href: string; image: ImageMetadata };
export type Figure = { image: ImageMetadata; caption: string };
export type Note = { label: string; text: string; more: string | null };
export type Card = {
  id: string; // anchor
  name: string;
  aka: string[];
  text: string[];
  figure: Figure | null;
  notes: Note[];
  usedOn: Chip[];
};
export type Block = { kind: "prose"; text: string[] } | { kind: "figures"; figures: Figure[] } | { kind: "cards"; cards: Card[]; wide: boolean };
export type Group = { title: string | null; anchor: string | null; aside: string[]; blocks: Block[] };
export type FixLevel = { level: string; items: { part: string; text: string }[] };
export type GuidePage = {
  guide: Guide;
  section: Section;
  dek: string;
  rule: string | null;
  toc: { label: string; items: { label: string; href: string }[] }[];
  jump: { label: string; href: string }[];
  groups: Group[];
  wearing: { rule: string; why: string | null }[];
  shop: { instruction: string; good: string }[];
  fix: { title: string; levels: FixLevel[] } | null;
  others: { title: string; href: string }[];
};

// ---------- helpers ----------

const LEVELS: [AlterationLevel, string][] = [
  ["easy", "Easy"],
  ["at_cost", "At a cost"],
  ["cannot", "Can’t"],
];

/** "construction" -> "Constructions": group titles only appear when a guide covers more than one kind of part. */
const kindTitle = (k: string) => `${k[0].toUpperCase()}${k.slice(1)}s`;


/** Rules that are mostly about this guide's parts: at least half of the parts they name are in it. */
function relevant<T extends { applies_to: { components: string[] } }>(rules: T[], parts: Set<string>): { rule: T; overlap: string[] }[] {
  return rules
    .map((rule) => ({ rule, overlap: rule.applies_to.components.filter((c) => parts.has(c)) }))
    .filter(({ rule, overlap }) => overlap.length > 0 && overlap.length * 2 >= rule.applies_to.components.length);
}

export const usersOf = (componentId: string): Garment[] => garments.filter((g) => g.componentIds.has(componentId));

/** The section most of the guide's garments belong to. */
function sectionOf(gd: Guide): Section {
  const count = new Map<Section, number>();
  for (const c of gd.components) for (const g of usersOf(c)) count.set(g.section, (count.get(g.section) ?? 0) + 1);
  return [...count.entries()].sort((a, b) => b[1] - a[1] || SECTIONS.indexOf(a[0]) - SECTIONS.indexOf(b[0]))[0]?.[0] ?? "tailoring";
}

// ---------- page ----------

export function guidePage(gd: Guide): GuidePage {
  const parts: PartRef[] = gd.components.map((id) => {
    const c = components.get(id);
    if (!c) throw new Error(`guide ${gd.id}: unknown component ${id}`);
    return c;
  });
  const partIds = new Set(gd.components);
  const s = split(gd.body, parts, sentences);
  const section = sectionOf(gd);

  // shop checks and wearing conventions: on the card when they name one or two parts, guide-wide when more
  const checks = relevant(checkList, partIds);
  const etiquette = relevant(etiquetteList, partIds);
  const wideChecks = checks.filter((c) => c.overlap.length >= 3).map((c) => c.rule);
  const wideEtiquette = etiquette.filter((e) => e.overlap.length >= 3).map((e) => e.rule);
  // the page's rule: the body's own "As a rule" sentence, else a quality check about this guide's parts alone
  const ruleCheck = s.rule ? null : (wideChecks.find((c) => c.kind === "quality" && c.applies_to.components.every((x) => partIds.has(x))) ?? null);
  const rule = s.rule ?? ruleCheck?.instruction ?? null;
  const shop = wideChecks.filter((c) => c !== ruleCheck);

  // drawings: one that names a single part as its subject goes on that part's card; the rest are figures
  const cardFigure = new Map<string, Figure>();
  const figuresBefore = new Map<string, Figure[]>(); // first part of the run of cards a figure goes before
  const runOf = new Map<string, string[]>(); // part -> its run of cards
  const runs: string[][] = []; // in body order
  for (const g of s.groups) for (const seg of g.segments) if ("parts" in seg) runs.push(seg.parts);
  for (const r of runs) for (const p of r) runOf.set(p, r);
  let lastRun: string[] = runOf.get(gd.components[0]) ?? [];
  gd.drawings.forEach((desc, i) => {
    const n = i + 1;
    const image = drawing(gd, n);
    const m = mentions(desc, parts, { headsAnywhere: true });
    // the run of cards holding most of the parts it shows (the later one on a tie); else beside the previous drawing
    if (m.length) {
      const hits = m.map((x) => runOf.get(x.id)!);
      const score = (r: string[]) => hits.filter((x) => x === r).length * 1000 + runs.indexOf(r);
      lastRun = hits.reduce((best, r) => (score(r) > score(best) ? r : best));
    }
    if (!image) return;
    const fig = { image, caption: captions.get(`${gd.id}/${n}`) ?? desc };
    if (m.length === 1 && m[0].at < 3 && !cardFigure.has(m[0].id)) cardFigure.set(m[0].id, fig);
    else figuresBefore.set(lastRun[0], [...(figuresBefore.get(lastRun[0]) ?? []), fig]);
  });

  const card = (id: string): Card => {
    const c = components.get(id)!;
    const notes: Note[] = [];
    for (const { rule, overlap } of checks)
      if (overlap.length < 3 && overlap.includes(id)) {
        const identify = rule.id.endsWith("-identify");
        notes.push({ label: identify ? "How to spot it" : "In the shop", text: rule.instruction, more: identify ? null : rule.good });
      }
    for (const { rule, overlap } of etiquette)
      if (overlap.length < 3 && overlap.includes(id)) {
        notes.push({ label: "Wearing it", text: rule.rule, more: null });
      }
    const own = s.text.get(id) ?? [];
    return {
      id,
      name: c.label,
      aka: (c.aka ?? []).filter((a) => a.toLowerCase() !== c.label.toLowerCase()).slice(0, 2),
      // a part with no sentence of its own is introduced by its definition from the component list
      text: own.length ? own : [c.description],
      figure: cardFigure.get(id) ?? null,
      notes,
      usedOn: usersOf(id).map((g) => ({ name: g.name, href: garmentUrl(g), image: illustration(g.id).hero })),
    };
  };

  const titled = new Set(s.groups.map((g) => g.kind)).size > 1;
  const seenKinds = new Set<string>();
  const groups: Group[] = s.groups.map((g) => {
    const first = titled && !seenKinds.has(g.kind);
    seenKinds.add(g.kind);
    const blocks: Block[] = [];
    let aside: string[] = [];
    g.segments.forEach((seg, i) => {
      if ("prose" in seg) {
        if (first && i === 0) aside = seg.prose;
        else blocks.push({ kind: "prose", text: seg.prose });
        return;
      }
      const figs = figuresBefore.get(seg.parts[0]);
      if (figs) blocks.push({ kind: "figures", figures: figs });
      const cards = seg.parts.map(card);
      blocks.push({ kind: "cards", cards, wide: cards.some((c) => c.figure) });
    });
    return { title: first ? kindTitle(g.kind) : null, anchor: first ? `${g.kind}s` : null, aside, blocks };
  });

  // repairs: every alteration about the guide's parts
  const fixLevels: FixLevel[] = LEVELS.map(([lvl, level]) => {
    const items = SECTIONS.flatMap((sec) => relevant(alterationTree[sec][lvl], partIds).map((r) => r.rule));
    return { level, items: items.map((r) => ({ part: r.part, text: r.text })) };
  }).filter((l) => l.items.length);
  const fix = fixLevels.length ? { title: section === "footwear" ? "What a cobbler can fix" : "What a tailor can fix", levels: fixLevels } : null;

  const cardsIn = (g: Group) => g.blocks.flatMap((b) => (b.kind === "cards" ? b.cards : []));
  const allCards = groups.flatMap(cardsIn);
  const toc: GuidePage["toc"] = [];
  if (titled)
    groups.forEach((g, i) => {
      const items = cardsIn(g).map((c) => ({ label: c.name, href: `#${c.id}` }));
      if (g.title) toc.push({ label: g.title, items });
      else toc.at(-1)?.items.push(...items);
      if (i === groups.length - 1 && fix) toc.at(-1)!.items.push({ label: fix.title, href: "#repairs" });
    });
  else toc.push({ label: "In this guide", items: [...allCards.map((c) => ({ label: c.name, href: `#${c.id}` })), ...(fix ? [{ label: fix.title, href: "#repairs" }] : [])] });
  if (titled && fix && toc.length > 1) toc.at(-1)!.label = `${toc.at(-1)!.label} and repairs`;

  const jump = [
    ...groups.filter((g) => g.title).map((g) => ({ label: g.title!, href: `#${g.anchor}` })),
    ...(fix ? [{ label: "Repairs", href: "#repairs" }] : []),
  ];

  return {
    guide: gd,
    section,
    dek: s.dek,
    rule,
    toc,
    jump: jump.length > 1 ? jump : [],
    groups,
    wearing: wideEtiquette.map((e) => ({ rule: e.rule, why: e.why ?? null })),
    shop: shop.map((c) => ({ instruction: c.instruction, good: c.good })),
    fix,
    others: guides.filter((x) => x.id !== gd.id).map((x) => ({ title: x.title, href: guideUrl(x.id) })),
  };
}

export const sectionLink = (s: Section) => ({ label: SECTION_TITLES[s], href: sectionUrl(s) });
