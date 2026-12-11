// Shared derivations for the home, section and search pages. Everything comes from the data, so a new type or
// garment shows up on its own.
import {
  SECTIONS,
  SECTION_TITLES,
  TYPES,
  garment,
  garments,
  garmentsOfType,
  guides,
  primers,
  sentences,
  stripCites,
  type Garment,
  type Guide,
  type Section,
} from "../../lib/data";

export type TypeGroup = { slug: string; label: string; garments: Garment[] };

/** Types of a section that have garments, in schema order, each oldest first. */
export function typeGroups(section: Section): TypeGroup[] {
  return Object.entries(TYPES[section])
    .map(([slug, label]) => ({ slug, label, garments: garmentsOfType(section, slug) }))
    .filter((t) => t.garments.length > 0);
}

export const sectionCount = (section: Section) => garments.filter((g) => g.section === section).length;

export function nextSection(section: Section): Section {
  return SECTIONS[(SECTIONS.indexOf(section) + 1) % SECTIONS.length];
}

/** How many other garments name this one in their worn_with. */
export const pairings = new Map<string, number>();
const partners = new Map<string, Set<string>>();
for (const g of garments) {
  for (const w of g.worn_with) {
    const other = w.garment_id;
    if (other === g.id || !garments.some((x) => x.id === other)) continue;
    pairings.set(other, (pairings.get(other) ?? 0) + 1);
    if (!partners.has(g.id)) partners.set(g.id, new Set());
    if (!partners.has(other)) partners.set(other, new Set());
    partners.get(g.id)!.add(other);
    partners.get(other)!.add(g.id);
  }
}
const byPairings = (a: Garment, b: Garment) => (pairings.get(b.id) ?? 0) - (pairings.get(a.id) ?? 0) || a.name.localeCompare(b.name);

/** The garments that go with the most others, each with its three most-paired partners. */
export function startHere(n = 8): { g: Garment; goesWith: Garment[] }[] {
  return [...garments]
    .sort(byPairings)
    .slice(0, n)
    .map((g) => ({ g, goesWith: [...(partners.get(g.id) ?? [])].map(garment).sort(byPairings).slice(0, 3) }));
}

/** One drawing per section for the line-up, at display heights roughly true to each other. */
const LINEUP: Record<string, { id: string; h: number }> = {
  outerwear: { id: "ma-1", h: 196 },
  shirts: { id: "flannel-shirt", h: 200 },
  trousers: { id: "grey-flannels", h: 244 },
  footwear: { id: "chelsea-boot", h: 92 },
  tailoring: { id: "navy-blazer", h: 224 },
};
export function lineup() {
  return SECTIONS.map((s) => {
    const pick = LINEUP[s] ?? { id: [...garments].filter((g) => g.section === s).sort(byPairings)[0].id, h: 200 };
    return { section: s, title: SECTION_TITLES[s], g: garment(pick.id), h: pick.h, types: typeGroups(s) };
  });
}

/** A guide belongs to the section whose garments use its parts most. */
export function guidesOf(section: Section): Guide[] {
  return guides.filter((gd) => {
    const counts = SECTIONS.map((s) => garments.filter((g) => g.section === s && gd.components.some((c) => g.componentIds.has(c))).length);
    return SECTIONS[counts.indexOf(Math.max(...counts))] === section;
  });
}
/** "Lapels: notch, peak and shawl" -> "Lapels" */
export const guideShort = (gd: Guide) => gd.title.split(":")[0];

export function primer(section: Section) {
  const p = primers.get(section);
  if (!p) throw new Error(`no primer for ${section}`);
  const text = stripCites(p.text);
  const ss = sentences(text);
  return { text, lead: ss[0], rest: ss.slice(1, 3).join(" ") };
}
