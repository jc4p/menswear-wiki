// Splits a guide's body into the page's parts, without adding or rewording anything.
// The body is an essay. A sentence whose subject is one part (component) goes on that part's card, with the
// sentences that carry on about it; sentences that compare parts or speak about the whole stay as prose, in
// body order between the runs of cards. Groups break at paragraphs and where the component kind changes
// (welts -> soles). Every sentence lands exactly once; split() asserts that.
//
// Pure: takes plain data so it can be checked outside Astro: bun src/components/guide/debug_split.ts

export type PartRef = { id: string; kind: string; label: string; aka?: string[] };
export type Segment = { prose: string[] } | { parts: string[] };
export type SplitGroup = { kind: string; segments: Segment[] };
export type Split = {
  dek: string;
  /** an "As a rule, X" sentence, with "As a rule(of thumb), " dropped */
  rule: string | null;
  groups: SplitGroup[];
  /** sentences owned by each part */
  text: Map<string, string[]>;
  /** parts the body never names */
  unnamed: string[];
};

const SUBJECT_WORDS = 7; // a part named this early in a sentence is its subject
const CLAUSE_WORDS = 2; // ...or this early in a clause, for telling comparisons ("a low rise ..., a mid rise ...")
const HEAD_WORDS = 8; // a label's first word alone ("Blake", "Leather") names the part only this early
const LEAD_WORDS = 5; // a sentence this short, naming nothing, before a new part introduces it ("Soles vary too.")

const norm = (t: string) =>
  ` ${t
    .toLowerCase()
    .replace(/[’']s\b/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim()} `;
const words = (t: string) => norm(t).trim().split(" ").filter(Boolean);
/** "Roping is ..." opens a sentence about the roped shoulder: endings only count for a sentence's first word (stemFirst) */
const stem = (w: string) => w.replace(/(ing|ed)$/, "");

type Names = { full: string[]; head: string | null };
/** Names a part goes by in running text: label, aka, singular or plural, the label without its first word when
 * no other part shares it ("welt breast pocket" -> "breast pocket"), and the label's first word ("Blake"). */
function namesOf(parts: PartRef[]): Map<string, Names> {
  const base = (p: PartRef) => [p.label, ...(p.aka ?? [])].map((n) => norm(n).trim());
  const firstWord = (p: PartRef) => norm(p.label.split(/\s+/)[0]).trim();
  const count = (xs: string[]) => xs.reduce((m, x) => m.set(x, (m.get(x) ?? 0) + 1), new Map<string, number>());
  const tails = count(parts.map((p) => words(p.label).slice(1).join(" ")));
  const heads = count(parts.map(firstWord));
  const all = new Set(parts.flatMap(base).flatMap((n) => [n, n.endsWith("s") ? n.slice(0, -1) : `${n}s`]));
  const out = new Map<string, Names>();
  for (const p of parts) {
    const full = new Set<string>();
    for (const n of base(p)) {
      full.add(n);
      full.add(n.endsWith("s") ? n.slice(0, -1) : `${n}s`);
      // a plural first word: "brace buttons" also reads "braces buttons"
      const [first, ...rest] = n.split(" ");
      if (rest.length && !first.endsWith("s")) full.add([`${first}s`, ...rest].join(" "));
    }
    const w = words(p.label);
    const tail = w.slice(1).join(" ");
    if (w.length >= 3 && tails.get(tail) === 1 && !all.has(tail)) full.add(tail);
    const head = firstWord(p);
    out.set(p.id, { full: [...full], head: heads.get(head) === 1 && head.length >= 3 && p.label.includes(" ") ? head : null });
  }
  return out;
}

/** Word position of each part named in a text, earliest first. */
export function mentions(text: string, parts: PartRef[], opts: { headsAnywhere?: boolean; stemFirst?: boolean } = {}): { id: string; at: number }[] {
  const w = words(text);
  const s = ` ${w.join(" ")} `;
  const stems = w.map(stem);
  const wordAt = (i: number) => s.slice(0, i).trim().split(" ").filter(Boolean).length;
  const found: { id: string; at: number }[] = [];
  for (const [id, n] of namesOf(parts)) {
    let best = Infinity;
    for (const f of n.full) {
      const i = s.indexOf(` ${f} `);
      if (i >= 0) best = Math.min(best, wordAt(i + 1));
    }
    if (n.head) {
      const hw = n.head.split(" ");
      for (let i = 0; i + hw.length <= w.length && (opts.headsAnywhere || i < HEAD_WORDS); i++) {
        if (hw.every((x, k) => (w[i + k] === x || (opts.stemFirst && i === 0 && hw.length === 1 && stems[0] === stem(x))))) {
          best = Math.min(best, i);
          break;
        }
      }
    }
    if (best < Infinity) found.push({ id, at: best });
  }
  return found.sort((a, b) => a.at - b.at);
}

/** Parts that open a clause of the sentence: two or more means it compares them. */
function clauseSubjects(sentence: string, parts: PartRef[]): Set<string> {
  const out = new Set<string>();
  for (const clause of sentence.split(/[;:,]| and | or | while | but /)) {
    for (const m of mentions(clause, parts)) if (m.at < CLAUSE_WORDS) out.add(m.id);
  }
  return out;
}

export function split(body: string, parts: PartRef[], sentencesOf: (t: string) => string[]): Split {
  const paras = body
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map(sentencesOf);
  const flat = paras.flatMap((sents, pi) => sents.map((s, si) => ({ s, paraStart: si === 0 && pi > 0 })));
  const kindOf = new Map(parts.map((p) => [p.id, p.kind]));
  const text = new Map<string, string[]>();
  const groups: SplitGroup[] = [];
  const where = new Map<string, SplitGroup>(); // sentence -> its group
  let dek = "";
  let rule: string | null = null;
  let current: string | null = null; // part whose card is open
  let lead: string[] = []; // short sentences held back to open whatever comes next

  const group = () => groups.at(-1)!;
  const newGroup = (kind: string) => {
    groups.push({ kind, segments: [] });
    current = null;
  };
  const prose = (s: string) => {
    const seg = group().segments.at(-1);
    if (seg && "prose" in seg) seg.prose.push(s);
    else group().segments.push({ prose: [s] });
    where.set(s, group());
  };
  const card = (id: string, s: string) => {
    if (!text.has(id)) {
      text.set(id, []);
      const seg = group().segments.at(-1);
      if (seg && "parts" in seg) seg.parts.push(id);
      else group().segments.push({ parts: [id] });
    }
    text.get(id)!.push(s);
    where.set(s, group());
    current = id;
  };
  const flushLead = () => {
    for (const s of lead) prose(s);
    lead = [];
  };

  flat.forEach(({ s, paraStart }, i) => {
    if (i === 0) {
      dek = s;
      newGroup(parts[0].kind);
      return;
    }
    const asRule = s.match(/^As a rule(?: of thumb)?,\s*(.)(.*)$/);
    if (asRule && !rule) {
      rule = asRule[1].toUpperCase() + asRule[2];
      return;
    }
    const m = mentions(s, parts, { stemFirst: true });
    const subjects = clauseSubjects(s, parts);
    const subject = subjects.size < 2 && m.length && m[0].at < SUBJECT_WORDS ? m[0].id : null;
    if (paraStart) {
      flushLead();
      newGroup(group().kind);
    }
    if (!m.length && current && words(s).length <= LEAD_WORDS) {
      const next = flat[i + 1] ? mentions(flat[i + 1].s, parts) : [];
      if (next.length && next[0].id !== current) {
        lead.push(s);
        return;
      }
    }
    if (subject && kindOf.get(subject) !== group().kind) newGroup(kindOf.get(subject)!);
    flushLead();
    if (subject) card(subject, s);
    else if (current && m.every((x) => x.id === current)) {
      text.get(current)!.push(s);
      where.set(s, group());
    } else {
      prose(s);
      current = null;
    }
  });
  flushLead();

  // a part with no sentence of its own still gets a card: in the first run of cards after the body first names
  // it (a new run right after that prose if none), else at the end of the last group of its kind
  const unnamed: string[] = [];
  for (const p of parts) {
    if (text.has(p.id)) continue;
    text.set(p.id, []);
    const first = flat.find(({ s }) => where.has(s) && mentions(s, parts).some((x) => x.id === p.id));
    if (!first) {
      unnamed.push(p.id);
      const g = groups.findLast((g) => g.kind === p.kind) ?? group();
      const seg = g.segments.findLast((x) => "parts" in x);
      if (seg && "parts" in seg) seg.parts.push(p.id);
      else g.segments.push({ parts: [p.id] });
      continue;
    }
    const g = where.get(first.s)!;
    const at = g.segments.findIndex((x) => "prose" in x && x.prose.includes(first.s));
    const after = g.segments.slice(Math.max(at, 0)).find((x) => "parts" in x);
    if (after && "parts" in after) after.parts.push(p.id);
    else g.segments.splice(at + 1, 0, { parts: [p.id] });
  }
  // cards in a run follow the data's order of parts
  const order = new Map(parts.map((p, i) => [p.id, i]));
  for (const seg of groups.flatMap((g) => g.segments)) if ("parts" in seg) seg.parts.sort((a, b) => order.get(a)! - order.get(b)!);

  const placed =
    1 +
    (rule ? 1 : 0) +
    groups.flatMap((g) => g.segments).reduce((n, x) => n + ("prose" in x ? x.prose.length : 0), 0) +
    [...text.values()].reduce((n, t) => n + t.length, 0);
  if (placed !== flat.length) throw new Error(`guide split placed ${placed} of ${flat.length} sentences`);
  return { dek, rule, groups: groups.filter((g) => g.segments.length), text, unnamed };
}
