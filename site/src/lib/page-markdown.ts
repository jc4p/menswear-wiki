// The Markdown version of each content page (index.md beside its index.html), for AI assistants and agents.
// Built from the same page models and data as the HTML pages, in the same order; links are absolute.
import {
  FORMALITY_LABELS,
  SECTIONS,
  SECTION_TITLES,
  absUrl,
  components,
  garmentUrl,
  guideUrl,
  guides,
  markdown,
  sectionUrl,
  sinceDecade,
  type Garment,
  type Section,
} from "./data";
import { facts, garmentPage } from "./garment-page";
import { guidePage } from "../components/guide/guide-page";
import { guidesOf, primer, startHere, typeGroups } from "../components/browse/browse";

/** Link text with its brackets escaped, so a title like "[~50's] M47" stays one link. */
const linkText = (t: string) => t.replace(/[[\]]/g, "\\$&");
const link = (text: string, path: string) => `[${linkText(text)}](${absUrl(path)})`;
const list = (xs: string[]) => (xs.length > 1 ? `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}` : (xs[0] ?? ""));
/** Join blocks with blank lines, dropping empty ones. */
const doc = (...blocks: (string | null | false | undefined)[]) => blocks.filter(Boolean).join("\n\n") + "\n";
const bullets = (xs: string[]) => xs.map((x) => `- ${x}`).join("\n");

/** Weather as the garment page gives it: "25–55°F (about −4 to 13°C)". */
function weather(g: Garment): string {
  const w = facts(g).find((f) => f.label === "Weather")!;
  const c = w.caption.match(/^About (.+?°C)\./)![1];
  return `${w.value} (about ${c})`;
}
const formality = (g: Garment) => `${FORMALITY_LABELS[g.formality]} (${g.formality} of 5)`;

// ---------- garment ----------

export function garmentMd(g: Garment): string {
  const p = garmentPage(g, "markdown");
  const sentence = (t: string) => (/[.!?]$/.test(t) ? t : `${t}.`);

  const top = doc(
    `# ${g.name}`,
    `${link(SECTION_TITLES[g.section], sectionUrl(g.section))} › ${link(p.crumbs.type, p.crumbs.typeHref)}`,
    p.verdict && `**${p.verdict}**`,
    p.aka.length > 0 && `Also called the ${p.aka.join(" or ")}.`,
    p.dek,
    `**How to spot one:** ${p.signature}`,
    ...p.openers.map((o) => `**${o.title}:** ${o.text}`),
    bullets(p.facts.map((f) => `**${f.label}:** ${f.label === "Weather" ? weather(g) : f.label === "Formality" ? formality(g) : f.value}. ${f.caption.replace(/^About .+?°C\.\s*/, "")}`.trim())),
  );

  const { tiles, inside } = p.anatomy;
  const part = (x: { label: string; note: string; guide: { href: string; label: string } | null }) =>
    `**${x.label}.** ${markdown(x.note)}${x.guide ? ` ${link(x.guide.label, x.guide.href)}.` : ""}`;
  const anatomy = doc("## Anatomy", bullets(tiles.map(part)), inside.length > 0 && `### Inside\n\n${bullets(inside.map(part))}`);

  const f = p.fit;
  const fitPoints = [...f.callouts.map((c) => c.label), ...f.freePoints];
  const fit = doc(
    "## How to wear it",
    "### Fit",
    f.rule,
    ...f.paras,
    fitPoints.length > 0 && `Where to check the fit: ${list(fitPoints.map((x) => x.toLowerCase()))}.`,
    f.checks.length > 0 && `#### In the shop\n\n${bullets(f.checks)}`,
  );

  const w = p.wear;
  const wear = doc(
    "### Wear it with",
    w.rule,
    `#### An easy first outfit\n\n${w.outfit.map((o) => (o.href ? link(o.name, o.href) : o.name)).join(" + ")}`,
    bullets(w.slots.map((s) => `**${s.slot}.** Works: ${s.works}${s.avoid ? ` Avoid: ${s.avoid}` : ""}`)),
    w.practice.length > 0 && `#### In practice\n\n${bullets(w.practice)}`,
  );

  const b = p.buying;
  const buying = doc(
    "### Buying one",
    b.rule,
    ...(
      [
        ["Keep", b.keep],
        ["Fine to change", b.change],
        ["Avoid", b.avoid],
      ] as const
    )
      .filter(([, xs]) => xs.length)
      .map(([t, xs]) => `#### ${t}\n\n${bullets(xs)}`),
    b.fixes.length > 0 && `#### ${b.fixTitle}\n\n${b.fixes.map((l) => `${l.level}:\n\n${bullets(l.items.map((i) => `**${i.part}.** ${i.text}`))}`).join("\n\n")}`,
    `#### Weather\n\n${weather(g)}. ${b.weather}`,
  );

  const s = p.story;
  const story = doc(
    "## The story",
    `**${s.bigLine}**`,
    ...s.paras,
    `### Timeline\n\n${bullets(s.timeline.map((r) => `${r.years}: ${r.who ? `**${r.who}**. ` : ""}${sentence(r.what)}`))}`,
  );

  const v = p.versions;
  const versions =
    v.rows.length > 0 &&
    doc(
      "## Versions",
      v.intro,
      bullets(v.rows.map((r) => `**${r.name}** (${r.years}). ${r.text}${r.swatches.length ? ` Colours: ${list(r.swatches.map((c) => c.name))}.` : ""}`)),
    );

  const others = p.lookalikes.filter((l) => !l.this);
  const lookalikes =
    (others.length > 0 || p.shortLookalikes.length > 0) &&
    doc(
      "## Often confused with",
      others.length > 0 && bullets(others.map((l) => `${link(l.name, l.href!)} (${l.tag.toLowerCase()}): ${l.tell}`)),
      p.shortLookalikes.length > 0 && `### Also mistaken for\n\n${bullets(p.shortLookalikes.map((l) => `**${l.name}:** ${l.tell}`))}`,
    );

  const type = g.typeLabel;
  const more = doc(
    `## More ${type.toLowerCase()}`,
    bullets(
      [
        p.prev && `Previous: ${link(p.prev.name, p.prev.href)}`,
        p.next && `Next: ${link(p.next.name, p.next.href)}`,
        link(`All ${type[0].toLowerCase()}${type.slice(1)}`, p.crumbs.typeHref),
      ].filter((x): x is string => !!x),
    ),
  );

  const sources = g.sources.length > 0 && doc("## Sources", bullets(g.sources.map((x) => `[${linkText(x.title)}](${x.url})`)));

  return doc(top, anatomy, fit, wear, buying, story, versions, lookalikes, more, sources).replace(/\n{3,}/g, "\n\n");
}

// ---------- section ----------

const garmentLine = (g: Garment) =>
  `${link(g.name, garmentUrl(g))}: ${g.page.card_line.replace(/\.?$/, ".")} Weather: ${weather(g)}. Formality: ${formality(g)}. ${sinceDecade(g)}.`;

export function sectionMd(section: Section): string {
  const title = SECTION_TITLES[section];
  const groups = typeGroups(section);
  const n = groups.reduce((k, t) => k + t.garments.length, 0);
  const gds = guidesOf(section);
  return doc(
    `# ${title}`,
    `${link("menswear.wiki", "/")} › ${title}`,
    primer(section).text,
    `${n} garments in ${groups.length} types. Weather is the outdoor temperature range each garment suits; formality runs from 1 (rugged) to 5 (formal).`,
    ...groups.map((t) => `## ${t.label}\n\n${bullets(t.garments.map(garmentLine))}`),
    gds.length > 0 && `## Guides\n\n${bullets(gds.map((gd) => link(gd.title, guideUrl(gd.id))))}`,
    `## Other sections\n\n${bullets(SECTIONS.filter((s) => s !== section).map((s) => link(SECTION_TITLES[s], sectionUrl(s))))}`,
  );
}

// ---------- home ----------

export const SITE_LINE = "menswear.wiki is a field guide to men’s clothes: what each garment is, where it came from, how it should fit and what to wear it with.";

export function homeMd(): string {
  return doc(
    "# menswear.wiki",
    SITE_LINE,
    `## Sections\n\n${bullets(SECTIONS.map((s) => `${link(SECTION_TITLES[s], sectionUrl(s))}: ${typeGroups(s).map((t) => t.label).join(", ")}.`))}`,
    "## Start with what goes with everything",
    ...startHere(8).map(
      ({ g, goesWith }) =>
        `### ${link(g.page.short_name, garmentUrl(g))}\n\n${markdown(g.page.wear_short)}\n\nGoes with ${list(goesWith.map((o) => link(o.page.short_name, garmentUrl(o))))}.`,
    ),
    "## What to look at first",
    ...SECTIONS.map((s) => {
      const pr = primer(s);
      const gds = guidesOf(s);
      return doc(`### ${link(SECTION_TITLES[s], sectionUrl(s))}`, `**${pr.lead}** ${pr.rest}`, gds.length > 0 && `Guides: ${gds.map((gd) => link(gd.title, guideUrl(gd.id))).join(", ")}.`).trim();
    }),
  );
}

// ---------- guides ----------

export function guidesIndexMd(): string {
  return doc(
    "# Guides",
    `${link("menswear.wiki", "/")} › Guides`,
    "Guides to the parts of men’s clothes.",
    ...guides.map((gd) => {
      const p = guidePage(gd);
      return `## ${link(gd.title, guideUrl(gd.id))}\n\n${p.dek}\n\nParts: ${gd.components.map((c) => components.get(c)!.label).join(", ")}.`;
    }),
  );
}

export function guideMd(id: string): string {
  const gd = guides.find((x) => x.id === id)!;
  const p = guidePage(gd);
  const anchor = (href: string) => (href.startsWith("#") ? `${guideUrl(gd.id)}${href}` : href);
  const groups = p.groups.map((g) =>
    doc(
      g.title && `## ${g.title}`,
      g.title && g.aside.length > 0 && g.aside.join(" "),
      ...g.blocks.flatMap((b) =>
        b.kind === "prose"
          ? [b.text.join(" ")]
          : b.kind === "figures"
            ? b.figures.map((f) => `Drawing: ${f.caption}`)
            : b.cards.map((c) =>
                doc(
                  `### ${c.name}`,
                  c.aka.length > 0 && `Also called ${c.aka.join(", ")}.`,
                  c.figure && `Drawing: ${c.figure.caption}`,
                  c.text.length > 0 && c.text.join(" "),
                  ...c.notes.map((n) => `**${n.label}:** ${n.text}${n.more ? ` ${n.more}` : ""}`),
                  c.usedOn.length > 0 && `Used on: ${c.usedOn.map((u) => link(u.name, u.href)).join(", ")}.`,
                ).trim(),
              ),
      ),
    ).trim(),
  );
  return doc(
    `# ${gd.title}`,
    `${link(SECTION_TITLES[p.section], sectionUrl(p.section))} › ${link("Guides", "/guides/")}`,
    p.dek,
    p.rule && `**${p.rule}**`,
    ...p.toc.map((t) => `${t.label}: ${t.items.map((i) => link(i.label, anchor(i.href))).join(", ")}.`),
    ...groups,
    p.shop.length > 0 && `## In the shop\n\n${bullets(p.shop.map((c) => `**${c.instruction}** ${c.good}`))}`,
    p.wearing.length > 0 && `## Wearing them\n\n${bullets(p.wearing.map((w) => `**${w.rule}**${w.why ? ` ${w.why}` : ""}`))}`,
    p.fix && `## ${p.fix.title}\n\n${p.fix.levels.map((l) => `${l.level}:\n\n${bullets(l.items.map((i) => `**${i.part}.** ${i.text}`))}`).join("\n\n")}`,
    `## Other guides\n\n${bullets(p.others.map((o) => link(o.title, o.href)))}`,
  ).replace(/\n{3,}/g, "\n\n");
}

// ---------- llms.txt ----------

export function llmsTxt(): string {
  const md = (path: string) => absUrl(`${path}index.md`);
  return doc(
    "# menswear.wiki",
    `> ${SITE_LINE}`,
    "Every page has a Markdown version: add index.md to its URL, or ask for text/markdown.",
    `## Sections\n\n${bullets(SECTIONS.map((s) => `[${SECTION_TITLES[s]}](${md(sectionUrl(s))}): ${typeGroups(s).map((t) => t.label).join(", ")}`))}`,
    `## Guides\n\n${bullets(guides.map((gd) => `[${gd.title}](${md(guideUrl(gd.id))})`))}`,
    `## Other pages\n\n${bullets([`[Home](${md("/")})`, `[All guides](${md("/guides/")})`])}`,
  );
}
