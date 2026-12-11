// Name and nickname search over the garment index. Runs in the browser; also importable at build time for checks.

export type Pic = { src: string; srcset: string; w: number; h: number };
export type Entry = {
  id: string;
  name: string;
  short: string;
  aka: string[];
  type: string;
  typeUrl: string;
  section: string;
  sectionUrl: string;
  url: string;
  /** how many other garments link to it (worn with, or mistaken for it); breaks ties */
  rank: number;
  icon: Pic; // line art
  thumb: Pic; // colour
  dek: string;
};
export type Hit = { e: Entry; via: string | null; score: number };

const fold = (s: string) =>
  s
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[’'`]/g, "");
const words = (s: string) => fold(s).split(/[^a-z0-9]+/).filter(Boolean);
/** loafers -> loafer, but keep short words and words ending in ss/us */
const stem = (w: string) => (w.length > 3 && w.endsWith("s") && !/(ss|us)$/.test(w) ? w.slice(0, -1) : w);
const compact = (s: string) => fold(s).replace(/[^a-z0-9]/g, "");

export function tokens(q: string): string[] {
  return words(q).map(stem);
}

// Match tiers, best first. Ties go to the garment more other garments link to (worn with or mistaken for).
// 0  the full name or a full nickname: "cords", "docs", and a nickname that is the query plus the garment's own
//    name words ("MA-1 bomber jacket" for "bomber" or "bomber jacket" on the MA-1 Flight Jacket)
// 1  every query word is a whole word of the name
// 2  every query word is a whole word of a nickname
// 3  partial: words by their start, or a run of letters ("ma1" in "MA-1")
// 4  the leading words in the name, the last one in the type ("oxford shirt")
const NONE = 99;

function exact(qt: string[], q: string, text: string): boolean {
  return compact(text) === compact(q) || words(text).map(stem).join(" ") === qt.join(" ");
}
const whole = (qt: string[], text: string) => {
  const tw = words(text).map(stem);
  return qt.every((t) => tw.includes(t));
};
function partial(qt: string[], q: string, text: string): boolean {
  const tw = words(text).map(stem);
  if (qt.every((t) => tw.some((w) => w.startsWith(t)))) return true;
  const qc = compact(q);
  return qc.length >= 3 && compact(text).includes(qc);
}

function tier(e: Entry, qt: string[], q: string): { score: number; via: string | null } {
  const own = [e.name, e.short];
  const ownWords = new Set(own.flatMap((t) => words(t).map(stem)));
  if (own.some((t) => exact(qt, q, t))) return { score: 0, via: null };
  const qRest = qt.filter((w) => !ownWords.has(w)).join(" ");
  for (const a of e.aka) {
    const rest = words(a).map(stem).filter((w) => !ownWords.has(w)).join(" ");
    if (exact(qt, q, a) || (qRest && rest === qRest)) return { score: 0, via: a };
  }
  if (own.some((t) => whole(qt, t))) return { score: 1, via: null };
  const wa = e.aka.find((a) => whole(qt, a));
  if (wa) return { score: 2, via: wa };
  if (own.some((t) => partial(qt, q, t))) return { score: 3, via: null };
  const pa = e.aka.find((a) => partial(qt, q, a));
  if (pa) return { score: 3, via: pa };
  if (qt.length > 1 && whole(qt.slice(0, -1), e.name) && partial(qt, q, `${e.name} ${e.type}`)) return { score: 4, via: null };
  return { score: NONE, via: null };
}

/** Garments called this, by name or nickname, best first. */
export function search(index: Entry[], q: string): Hit[] {
  const qt = tokens(q);
  if (!qt.length) return [];
  const hits: Hit[] = [];
  for (const e of index) {
    const t = tier(e, qt, q);
    if (t.score < NONE) hits.push({ e, ...t });
  }
  return hits.sort((a, b) => a.score - b.score || b.e.rank - a.e.rank || a.e.name.localeCompare(b.e.name));
}

export type Results = {
  direct: Hit[];
  /** for a query of two or more words: garments sharing its last word ("loafer" for "tassel loafer"),
   * kept to the top garment's type; with no direct hit, only when the list stays short */
  head: { word: string; hits: Hit[] } | null;
};

const HEAD_MAX = 12;

export function results(index: Entry[], q: string): Results {
  const direct = search(index, q);
  const ws = words(q);
  if (ws.length < 2) return { direct, head: null };
  const last = ws.at(-1)!;
  const seen = new Set(direct.map((h) => h.e.id));
  let hits = search(index, last).filter((h) => !seen.has(h.e.id));
  if (direct.length) hits = hits.filter((h) => h.e.type === direct[0].e.type && h.e.section === direct[0].e.section);
  else if (hits.length > HEAD_MAX) hits = [];
  return { direct, head: hits.length ? { word: last, hits } : null };
}

export const plural = (w: string) => (w.endsWith("s") ? w : `${w}s`);

const esc = (t: string) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Escaped text with each query word wrapped (at word starts) in <tag>. */
export function mark(text: string, q: string, tag: "u" | "b"): string {
  const qt = words(q).map(stem).filter(Boolean);
  if (!qt.length) return esc(text);
  const ranges: [number, number][] = [];
  const re = /[A-Za-z0-9À-ɏ’']+/g;
  for (const m of text.matchAll(re)) {
    const w = fold(m[0]);
    const t = qt.find((t) => w.startsWith(t));
    if (!t) continue;
    // map the folded length back onto the original (apostrophes are dropped by fold)
    let n = 0, k = 0;
    while (k < m[0].length && n < t.length) {
      if (!/[’']/.test(m[0][k])) n++;
      k++;
    }
    ranges.push([m.index!, m.index! + k]);
  }
  let out = "", at = 0;
  for (const [a, b] of ranges) {
    out += esc(text.slice(at, a)) + `<${tag}>${esc(text.slice(a, b))}</${tag}>`;
    at = b;
  }
  return out + esc(text.slice(at));
}
export { esc };
