// Share images for every page, from the approved Stone spec (scratchpad stone/SHARE_SPEC.md):
//   og 1200x630 for every routed page: home, sections, garments, guides, the guides index and search
//   square 1080 for all of them, and vertical 1080x1350 for garments
// Rendered with satori (layout + text) and resvg (raster) into public/og/ (gitignored), before astro build.
// Incremental: a card re-renders when its inputs, its source images' mtimes, this script or the fonts change.
// Usage: bun scripts/share-images.ts [--force] [--only id,id,section,guide,index,search,guides]
import satori from "satori";
import { Resvg } from "@resvg/resvg-js";
import opentype from "opentype.js";
import sharp from "sharp";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { cpus, tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { type Box, type Framing, clampBox, pad, toColourBox, toPx } from "../src/lib/geometry";

// any change to this script or its fonts re-renders everything
const SRC_VERSION = 1; // bump when the source crops change
const VERSION = createHash("sha1").update(readFileSync(import.meta.path)).digest("hex").slice(0, 12);
const ROOT = join(import.meta.dir, "../..");
const DATA = join(ROOT, "data");
const ILL = join(DATA, "illustrations");
const OUT = join(import.meta.dir, "../public/og"); // gitignored; astro copies it into dist/og
const SRC_CACHE = join(import.meta.dir, "../derived/og-src");
const FONTS = join(import.meta.dir, "fonts");

const GROUND = "#F5F4F0", INK = "#141413", MUTED = "#5E5D58";
const SECTIONS = ["outerwear", "shirts", "trousers", "footwear", "tailoring"] as const;
type Section = (typeof SECTIONS)[number];
const SECTION_TITLES: Record<Section, string> = { outerwear: "Outerwear", shirts: "Shirts", trousers: "Trousers", footwear: "Footwear", tailoring: "Tailoring" };

// ---------- section, guide and home content ----------

/** Built from each section's type labels. */
const SECTION_LINE: Record<Section, string> = {
  outerwear: "Flight, field and work jackets, leather, denim and waxed jackets, parkas and coats.",
  shirts: "Dress, oxford, work and resort shirts, polos, T-shirts, sweatshirts and sweaters.",
  trousers: "Jeans and chinos, work, military and tailored trousers, statement cuts and sportswear.",
  footwear: "Loafers, lace-ups and sneakers, dress, work, outdoor and western boots, and sandals.",
  tailoring: "Suits, blazers, jackets and waistcoats, evening wear and formal day wear.",
};
/** Square shows all four; og leaves out the third. */
const SECTION_PICKS: Record<Section, string[]> = {
  outerwear: ["trench-coat", "peacoat", "barn-jacket", "ma-1"],
  shirts: ["brooks-brothers-ocbd", "flannel-shirt", "aloha-shirt", "navy-issue-t-shirt"],
  trousers: ["levis-501xx", "army-khaki-chinos", "carhartt-b01-double-knee", "grey-flannels"],
  footwear: ["engineer-boot", "chelsea-boot", "canvas-high-top", "penny-loafer"],
  tailoring: ["tailcoat", "double-breasted-suit", "dinner-jacket", "navy-blazer"],
};
const SECTION_H_OG = [500, 410, 370];
const SECTION_H_SQ = [560, 470, 430, 400];

/** Guide examples: the garment, the part it shows, and a short label.
 *  `heights` sets relative drawing heights. Guides not listed pick their own from the parts they cover. */
type GuidePick = { id: string; part: string; label?: string };
type GuideSpec = { picks: GuidePick[]; heights?: number[] };
const GUIDE_PICKS: Record<string, GuideSpec> = {
  "welts-and-soles": {
    picks: [
      { id: "derby-shoe", part: "goodyear-welt", label: "Goodyear welt" },
      { id: "desert-boot", part: "stitchdown", label: "Stitchdown" },
      { id: "canvas-high-top", part: "foxing-stripe", label: "Vulcanized" },
    ],
    heights: [0.86, 1, 1.08],
  },
  "button-stances": {
    picks: [
      { id: "seersucker-suit", part: "two-button-front", label: "Two-button" },
      { id: "navy-blazer", part: "three-roll-two", label: "Three-roll-two" },
      { id: "double-breasted-suit", part: "double-breasted-front", label: "Double-breasted" },
    ],
  },
  "canvas-vs-fused": {
    picks: [
      { id: "drape-suit", part: "full-canvas", label: "Full canvas" },
      { id: "armani-unstructured-suit", part: "unstructured-construction", label: "Unstructured" },
    ],
  },
  collars: {
    picks: [
      { id: "point-collar-dress-shirt", part: "point-collar", label: "Point" },
      { id: "spread-collar-dress-shirt", part: "spread-collar", label: "Spread" },
      { id: "brooks-brothers-ocbd", part: "button-down-collar", label: "Button-down" },
    ],
  },
  lapels: {
    picks: [
      { id: "navy-blazer", part: "notch-lapels", label: "Notch" },
      { id: "double-breasted-suit", part: "peak-lapels", label: "Peak" },
      { id: "smoking-jacket", part: "shawl-lapels", label: "Shawl" },
    ],
  },
  pockets: {
    picks: [
      { id: "navy-blazer", part: "patch-pocket", label: "Patch" },
      { id: "sack-suit", part: "flap-pockets", label: "Flap" },
      { id: "dinner-jacket", part: "jetted-pockets", label: "Jetted" },
    ],
  },
  shoulders: {
    picks: [
      { id: "sack-suit", part: "natural-shoulder", label: "Natural" },
      { id: "neapolitan-suit", part: "spalla-camicia", label: "Spalla camicia" },
      { id: "double-breasted-suit", part: "padded-shoulder", label: "Padded" },
    ],
  },
  "trouser-rise-and-pleats": {
    picks: [
      { id: "dickies-874", part: "flat-front", label: "Flat front" },
      { id: "grey-flannels", part: "single-pleat", label: "Single pleat" },
      { id: "hollywood-waist-trousers", part: "double-pleat", label: "Double pleat" },
    ],
  },
};

const HOME_PICKS = ["ma-1", "flannel-shirt", "grey-flannels", "chelsea-boot", "navy-blazer"];
const HOME_H = [250, 255, 310, 118, 285];
const TAGLINE = "A field guide to men’s clothes";

// ---------- data ----------

type Placement = { view: number; box: Box; primary: boolean };
type Positions = { framing: Framing; views: { index: number; box: Box }[]; components: { id: string; status: string; placements: Placement[] }[] };
type Page = { short_name?: string; card_line?: string; signature?: string; hero_mode: "rings" | "signature"; anatomy: { component_id: string; label: string; note: string }[] };
type Garment = { id: string; name: string; section: Section; page: Page; file: string; components: Set<string> };
type Guide = { id: string; title: string; components: string[]; body: string; file: string };
type Component = { id: string; label: string; aka?: string[]; description: string };

const garments: Garment[] = SECTIONS.flatMap((section) =>
  readdirSync(join(DATA, section))
    .filter((f) => f.endsWith(".json"))
    .map((f) => {
      const file = join(DATA, section, f);
      const g = JSON.parse(readFileSync(file, "utf8"));
      return { id: g.id, name: g.name, section, page: g.editorial.page, file, components: new Set(Object.values(g.components as Record<string, string[]>).flat()) };
    }),
);
const garmentById = new Map(garments.map((g) => [g.id, g]));
const components = new Map<string, Component>((JSON.parse(readFileSync(join(DATA, "components.json"), "utf8")) as Component[]).map((c) => [c.id, c]));
for (const g of garments) for (const c of JSON.parse(readFileSync(g.file, "utf8")).new_components ?? []) if (!components.has(c.id)) components.set(c.id, c);
const guides: Guide[] = readdirSync(join(DATA, "rules/guides"))
  .filter((f) => f.endsWith(".json"))
  .map((f) => ({ ...JSON.parse(readFileSync(join(DATA, "rules/guides", f), "utf8")), file: join(DATA, "rules/guides", f) }));
const positionsCache = new Map<string, Positions>();
function positions(id: string): Positions {
  if (!positionsCache.has(id)) positionsCache.set(id, JSON.parse(readFileSync(join(ILL, `${id}.json`), "utf8")).positions);
  return positionsCache.get(id)!;
}
const mtime = (f: string) => (existsSync(f) ? statSync(f).mtimeMs : 0);

// ---------- fonts and text measurement ----------

const fontFile = (name: string) => readFileSync(join(FONTS, name));
const FONT_FILES = { sg800: fontFile("SchibstedGrotesk-800.ttf"), hg400: fontFile("HankenGrotesk-400.ttf"), hg700: fontFile("HankenGrotesk-700.ttf") };
const satoriFonts = [
  { name: "Schibsted Grotesk", data: FONT_FILES.sg800, weight: 800 as const, style: "normal" as const },
  { name: "Hanken Grotesk", data: FONT_FILES.hg400, weight: 400 as const, style: "normal" as const },
  { name: "Hanken Grotesk", data: FONT_FILES.hg700, weight: 700 as const, style: "normal" as const },
];
const toAB = (b: Buffer) => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
const OT = { name: opentype.parse(toAB(FONT_FILES.sg800)), body: opentype.parse(toAB(FONT_FILES.hg400)), bold: opentype.parse(toAB(FONT_FILES.hg700)) };

/** Advance width with kerning, no shaping (opentype.js cannot shape these fonts' ccmp tables). */
function advance(f: opentype.Font, s: string, size: number): number {
  const glyphs = [...s].map((c) => f.charToGlyph(c));
  let units = 0;
  glyphs.forEach((g, i) => {
    units += g.advanceWidth ?? 0;
    if (i + 1 < glyphs.length) units += f.getKerningValue(g, glyphs[i + 1]);
  });
  return (units / f.unitsPerEm) * size;
}

/** Number of lines greedy wrapping makes; satori wraps the same way (balance and pretty keep the count). */
function lineCount(text: string, size: number, width: number, font: "name" | "body" | "bold"): number {
  const f = OT[font];
  const track = font === "name" ? -0.04 * size : 0;
  const w = (s: string) => advance(f, s, size) + track * [...s].length;
  const words = text.split(/\s+/).filter(Boolean);
  let n = 1, line = "";
  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (line && w(next) > width + 0.5) (n++, (line = word));
    else line = next;
  }
  return n;
}
/** Largest size whose name fits in `maxLines`, or null. */
const fitName = (text: string, width: number, sizes: number[], maxLines: number) => sizes.find((s) => lineCount(text, s, width, "name") <= maxLines) ?? null;
const nameLH = (size: number) => Math.round(size * 0.92);

const plain = (t: string) => t.replace(/\*\*([^*]+)\*\*/g, "$1");

// ---------- source images (cached JPEGs flattened onto the ground) ----------

// Concurrent builds and this run's workers share the caches: write to a unique temp name, then rename into place.
const tmp = (file: string) => `${file}.${process.pid}.tmp`;
function writeAtomic(file: string, data: string | Buffer) {
  writeFileSync(tmp(file), data);
  renameSync(tmp(file), file);
}

type Img = { uri: string; w: number; h: number; box: Box; src: [number, number]; framing: Framing; line: boolean };
const imgCache = new Map<string, Img>();

/** Bounding box of pixels passing `keep` inside `box`, from one channel. */
async function inkBox(file: string, box: Box, channel: "alpha" | 0, keep: (v: number) => boolean): Promise<Box> {
  const [x0, y0, x1, y1] = box;
  const { data, info } = await sharp(file).extract({ left: x0, top: y0, width: x1 - x0, height: y1 - y0 }).extractChannel(channel).raw().toBuffer({ resolveWithObject: true });
  let minX = info.width, minY = info.height, maxX = -1, maxY = -1;
  for (let y = 0; y < info.height; y++)
    for (let x = 0; x < info.width; x++)
      if (keep(data[y * info.width + x])) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
  if (maxX < 0) throw new Error(`${file}: nothing drawn inside ${box}`);
  return [x0 + minX, y0 + minY, x0 + maxX + 1, y0 + maxY + 1];
}

const hasColour = (id: string) => existsSync(join(ILL, "colour", `${id}.png`));

/** View 0 of the colour cutout (or, failing that, of the line flat), cropped and flattened onto the ground. */
async function sourceImage(id: string, kind: "colour" | "line"): Promise<Img> {
  const key = `${kind}:${id}`;
  if (imgCache.has(key)) return imgCache.get(key)!;
  const pos = positions(id);
  const fr = pos.framing;
  const front = pos.views[0].box;
  const colourFile = join(ILL, "colour", `${id}.png`);
  const lineFile = join(ILL, `${id}.png`);
  const useLine = kind === "line" || !existsSync(colourFile);
  const file = useLine ? lineFile : colourFile;
  const size: [number, number] = useLine ? fr.line_size : fr.colour_size;
  const stamp = `${SRC_VERSION}-${mtime(file)}-${mtime(join(ILL, `${id}.json`))}`;
  const out = join(SRC_CACHE, `${useLine ? "line" : "colour"}-${id}.jpg`);
  const meta = join(SRC_CACHE, `${useLine ? "line" : "colour"}-${id}.json`);
  let box: Box;
  if (existsSync(meta) && JSON.parse(readFileSync(meta, "utf8")).stamp === stamp && existsSync(out)) {
    box = JSON.parse(readFileSync(meta, "utf8")).box;
  } else {
    if (useLine) {
      const view = clampBox(pad(toPx(front, size), 4), size);
      box = clampBox(pad(await inkBox(file, view, 0, (v) => v < 200), 6), size);
      const crop = await sharp(file).extract({ left: box[0], top: box[1], width: box[2] - box[0], height: box[3] - box[1] }).removeAlpha().greyscale().toColourspace("srgb").png().toBuffer();
      // multiply the graphite onto the ground
      await sharp({ create: { width: box[2] - box[0], height: box[3] - box[1], channels: 3, background: GROUND } })
        .composite([{ input: crop, blend: "multiply" }])
        .jpeg({ quality: 86 })
        .toFile(tmp(out));
      renameSync(tmp(out), out);
    } else {
      const view = clampBox(pad(toPx(toColourBox(fr, 0, front), size), 4), size);
      box = clampBox(pad(await inkBox(file, view, "alpha", (v) => v > 120), 6), size);
      await sharp(file).extract({ left: box[0], top: box[1], width: box[2] - box[0], height: box[3] - box[1] }).flatten({ background: GROUND }).jpeg({ quality: 86 }).toFile(tmp(out));
      renameSync(tmp(out), out);
    }
    writeAtomic(meta, JSON.stringify({ stamp, box }));
  }
  const img: Img = { uri: `data:image/jpeg;base64,${readFileSync(out).toString("base64")}`, w: box[2] - box[0], h: box[3] - box[1], box, src: size, framing: fr, line: useLine };
  imgCache.set(key, img);
  return img;
}

// ---------- satori element helpers ----------

type El = { type: string; props: Record<string, unknown> };
type Style = Record<string, string | number>;
const h = (type: string, style: Style, children?: unknown, extra: Record<string, unknown> = {}): El => ({ type, props: { style, children, ...extra } });
const div = (style: Style, children?: unknown) => h("div", { display: "flex", ...style }, children);
const at = (x: number, y: number, child: El, w?: number) => div({ position: "absolute", left: Math.round(x), top: Math.round(y), ...(w ? { width: w } : {}) }, child);

const nameEl = (text: string, size: number, width?: number) =>
  h("div", { fontFamily: "Schibsted Grotesk", fontWeight: 800, fontSize: size, lineHeight: `${nameLH(size)}px`, letterSpacing: -0.04 * size, color: INK, textWrap: "balance", ...(width ? { width } : {}) }, text);
const markEl = (size: number) =>
  h("div", { fontFamily: "Schibsted Grotesk", fontWeight: 800, fontSize: size, lineHeight: `${size + 4}px`, letterSpacing: -0.04 * size, color: INK, whiteSpace: "nowrap" }, "menswear.wiki");

/** Body line; `**bold**` (signature) is set in ink 700 and the rest muted. */
function lineEl(text: string, size: number, lh: number, width: number, signature: boolean): El {
  const base: Style = { fontFamily: "Hanken Grotesk", fontWeight: 400, fontSize: size, lineHeight: `${lh}px`, color: signature ? MUTED : INK, textWrap: "pretty", width };
  if (!signature) return h("div", { display: "block", ...base }, text);
  const parts = text.split(/(\*\*[^*]+\*\*)/).filter(Boolean);
  return h(
    "div",
    { display: "block", ...base },
    parts.map((p) => (p.startsWith("**") ? h("span", { fontWeight: 700, color: INK }, p.slice(2, -2)) : p)),
  );
}

const frame = (w: number, hgt: number, children: unknown[]) => div({ position: "relative", width: w, height: hgt, backgroundColor: GROUND, overflow: "hidden" }, children);

type Geo = { x: number; y: number; w: number; h: number; s: number };
/** contain-fit an image into an area. */
function fit(img: Img, ax: number, ay: number, aw: number, ah: number, align: "left" | "center" | "right" = "center", valign: "top" | "center" | "bottom" | number = "center"): Geo {
  const s = Math.min(aw / img.w, ah / img.h);
  const w = img.w * s, hh = img.h * s;
  const x = ax + { left: 0, center: (aw - w) / 2, right: aw - w }[align];
  const y = ay + (typeof valign === "number" ? (ah - hh) * valign : { top: 0, center: (ah - hh) / 2, bottom: ah - hh }[valign]);
  return { x, y, w, h: hh, s };
}
const imgEl = (img: Img, g: Geo) =>
  h("img", { position: "absolute", left: Math.round(g.x), top: Math.round(g.y), width: Math.round(g.w), height: Math.round(g.h) }, undefined, { src: img.uri, width: Math.round(g.w), height: Math.round(g.h) });

/** View-0 box of a part; only parts drawn in one place ("local") unless `anyStatus`. */
function view0Box(id: string, part: string, anyStatus = false): Box | null {
  const c = positions(id).components.find((c) => c.id === part && (anyStatus || c.status === "local"));
  const p = c?.placements.filter((p) => p.view === 0);
  if (!p?.length) return null;
  return (p.find((x) => x.primary) ?? p[0]).box;
}

const isWide = (img: Img) => img.h / img.w < 0.62;
const garmentName = (g: Garment) => g.page.short_name || g.name;
const cardLine = (g: Garment) => g.page.card_line || (g.page.signature ? plain(g.page.signature) : "");

async function garmentImg(g: Garment) {
  return sourceImage(g.id, hasColour(g.id) ? "colour" : "line");
}

async function ogGarment(g: Garment): Promise<El> {
  const img = await garmentImg(g);
  const name = garmentName(g);
  const line = cardLine(g);
  const kids: unknown[] = [];
  let geo: Geo, text: El;
  const lineBlock = (w: number) => (line ? [lineEl(line, 26, 34, w, false)] : []);
  if (!isWide(img)) {
    // largest size on 2 lines; otherwise the smallest, which wraps to 3 when single words are long ("Brooks / Brothers / OCBD")
    const ns = fitName(name, 470, [112, 104, 96, 88, 80, 72], 2) ?? 72;
    text = at(64, 56, div({ flexDirection: "column", gap: 22, width: 470 }, [nameEl(name, ns, 470), ...lineBlock(440)]));
    geo = fit(img, 560, 36, 600, 558);
  } else {
    const ns = fitName(name, 1072, [120, 112, 104, 96], 1);
    text = at(64, 52, div({ flexDirection: "column", gap: 18, width: 1072 }, [nameEl(name, ns ?? 96, 1072), ...lineBlock(560)]));
    const ih = ns ? 330 : 250;
    geo = fit(img, 300, 594 - ih, 860, ih, "right", "bottom");
  }
  kids.push(imgEl(img, geo));
  kids.push(text, at(64, 548, markEl(26)));
  return frame(1200, 630, kids);
}

const headEl = () =>
  div({ flexShrink: 0, boxSizing: "border-box", height: 100, padding: "44px 56px 0px", borderBottom: `1.5px solid ${INK}` }, markEl(30));

function tallName(name: string) {
  const one = fitName(name, 968, [120, 112, 104, 96, 88], 1);
  if (one) return { size: one, lines: 1 };
  const size = fitName(name, 968, [104, 96, 88, 80], 2) ?? 80;
  return { size, lines: lineCount(name, size, 968, "name") };
}

/** Square (1080) and vertical (1350): mark and rule, garment filling what the text leaves, name and line at the foot. */
async function tallGarment(g: Garment, H: number): Promise<El> {
  const img = await garmentImg(g);
  const name = garmentName(g);
  const line = cardLine(g);
  const ns = tallName(name);
  const wide = isWide(img);
  const textH = ns.lines * nameLH(ns.size) + (line ? 18 + lineCount(line, 30, 860, "body") * 40 : 0);
  const textBlock = (padding: string) =>
    div({ flexShrink: 0, flexDirection: "column", gap: 18, padding }, [nameEl(name, ns.size, 968), ...(line ? [lineEl(line, 30, 40, 860, false)] : [])]);
  let geo: Geo, column: El[];
  if (wide && H === 1350) {
    // vertical + wide: name block up under the rule, the drawing nearly edge to edge and low in the frame
    const top = 100 + 64 + textH + 40;
    geo = fit(img, 24, top, 1080 - 48, H - 72 - top, "center", 0.75);
    column = [headEl(), textBlock("64px 56px 0px")];
  } else {
    const m = wide ? [56, 56, 56] : [40, 56, 44];
    const top = 100 + m[0];
    const bottom = H - 64 - textH - m[2];
    geo = fit(img, m[1], top, 1080 - 2 * m[1], bottom - top, "center", wide ? "bottom" : "center");
    column = [headEl(), div({ flexGrow: 1 }), textBlock("0px 56px 64px")];
  }
  return frame(1080, H, [imgEl(img, geo), div({ position: "absolute", left: 0, top: 0, width: 1080, height: H, flexDirection: "column" }, column)]);
}

// ---------- rows of drawings (section, guide, home) ----------

/** Bottom-aligned line-up at relative heights, scaled to fit `maxw` (and `maxh`), right-aligned in its area. */
function row(imgs: Img[], heights: number[], x: number, yBase: number, maxw: number, gap: number, maxh = Infinity, align: "left" | "right" = "right"): Geo[] {
  const ws = imgs.map((im, i) => (heights[i] * im.w) / im.h);
  const total = ws.reduce((a, b) => a + b, 0);
  const s = Math.min(1, (maxw - gap * (imgs.length - 1)) / total, maxh / Math.max(...heights));
  let cx = x + (align === "right" ? maxw - (total * s + gap * (imgs.length - 1)) : 0);
  return imgs.map((im, i) => {
    const hh = heights[i] * s, ww = ws[i] * s;
    const g = { x: cx, y: yBase - hh, w: ww, h: hh, s: hh / im.h };
    cx += ww + gap;
    return g;
  });
}

/** og: name and line on the left, three drawings bottom-aligned on the right. */
async function ogRowCard(name: string, line: string, imgs: Img[], heights = SECTION_H_OG): Promise<El> {
  const geos = row(imgs, heights, 370, 594, 790, 28, 594 - 196);
  return frame(1200, 630, [
    ...imgs.map((im, i) => imgEl(im, geos[i])),
    at(64, 52, nameEl(name, 120, 700)),
    at(64, 180, lineEl(line, 26, 34, 270, false)),
    at(64, 548, markEl(26)),
  ]);
}

/** square: mark and rule, four drawings in a row, name and line at the foot. */
async function sqRowCard(name: string, line: string, imgs: Img[], heights = SECTION_H_SQ): Promise<El> {
  const ll = lineCount(line, 30, 860, "body");
  const ty = 1080 - 64 - (110 + 18 + ll * 40);
  const geos = row(imgs, heights, 56, ty - 56, 968, 16, ty - 56 - 140);
  return frame(1080, 1080, [
    ...imgs.map((im, i) => imgEl(im, geos[i])),
    div({ position: "absolute", left: 0, top: 0, width: 1080, flexDirection: "column" }, headEl()),
    at(56, ty, div({ flexDirection: "column", gap: 18 }, [nameEl(name, 120, 968), lineEl(line, 30, 40, 860, false)])),
  ]);
}

const colourImgs = (ids: string[]) => Promise.all(ids.map((id) => sourceImage(id, hasColour(id) ? "colour" : "line")));
const lineImgs = (ids: string[]) => Promise.all(ids.map((id) => sourceImage(id, "line")));

// og shows picks 0, 1 and 3; square all four
const ogSection = async (sec: Section) => ogRowCard(SECTION_TITLES[sec], SECTION_LINE[sec], await colourImgs(SECTION_PICKS[sec].filter((_, i) => i !== 2)));
const sqSection = async (sec: Section) => sqRowCard(SECTION_TITLES[sec], SECTION_LINE[sec], await colourImgs(SECTION_PICKS[sec]));

/** Pages with a card of their own but no garment: search (colour drawings) and the guides index (line art). */
const LISTING_CARDS = {
  search: { name: "Search", line: "Find a garment by its name or nickname.", picks: ["ma-1", "levis-501xx", "navy-blazer", "penny-loafer"], heights: [330, 440, 360, 150], art: "colour" },
  guides: { name: "Guides", line: "Guides to the parts of men’s clothes: collars, lapels, pockets, soles and more.", picks: ["brooks-brothers-ocbd", "navy-blazer", "grey-flannels", "derby-shoe"], heights: [330, 360, 440, 150], art: "line" },
} as const;
async function listingImgs(key: keyof typeof LISTING_CARDS) {
  const c = LISTING_CARDS[key];
  return c.art === "colour" ? colourImgs([...c.picks]) : lineImgs([...c.picks]);
}

function firstSentence(body: string): string {
  return body.split(/(?<=[.!?])\s+(?=[A-Z])/)[0];
}

/** Up to three examples for a guide: listed picks, else the first parts it covers that a garment draws in front view. */
function guideSpec(gd: Guide): GuideSpec {
  if (GUIDE_PICKS[gd.id]) return GUIDE_PICKS[gd.id];
  const used = new Set<string>();
  const picks: GuidePick[] = [];
  for (const part of gd.components) {
    const candidates = garments.filter((g) => !used.has(g.id) && view0Box(g.id, part));
    // prefer a garment whose page calls the part out
    const pick = candidates.find((g) => g.page.anatomy.some((a) => a.component_id === part)) ?? candidates[0];
    if (!pick) continue;
    used.add(pick.id);
    picks.push({ id: pick.id, part });
    if (picks.length === 3) break;
  }
  if (!picks.length) throw new Error(`guide ${gd.id}: no example drawings; add it to GUIDE_PICKS`);
  return { picks };
}

/** The examples' line art in a bottom-aligned row, each with a bold label under it. */
async function guideRow(gd: Guide, x: number, yBase: number, maxw: number, hh: number, gap: number, fs: number, sw: number, align: "left" | "right") {
  const { picks, heights } = guideSpec(gd);
  const imgs = await Promise.all(picks.map((p) => sourceImage(p.id, "line")));
  const rel = picks.map((_, i) => hh * (heights?.[i] ?? 1));
  const labels = picks.map((p) => {
    const text = p.label ?? components.get(p.part)?.label;
    if (!text) throw new Error(`guide ${gd.id}: no label for ${p.part}`);
    return { text, w: advance(OT.bold, text, fs) };
  });
  // each drawing takes a slot as wide as itself or its label, whichever is wider; shrink the drawings until the slots fit
  const ws = imgs.map((im, i) => (rel[i] * im.w) / im.h);
  let s = 1;
  const slots = () => ws.map((w, i) => Math.max(w * s, labels[i].w));
  const span = () => slots().reduce((a, b) => a + b, 0) + gap * (picks.length - 1);
  while (span() > maxw && s > 0.05) s *= 0.98;
  let cx = x + (align === "right" ? maxw - span() : 0);
  const geos: Geo[] = imgs.map((im, i) => {
    const g = { x: cx, y: yBase - rel[i] * s, w: ws[i] * s, h: rel[i] * s, s: (rel[i] * s) / im.h };
    cx += slots()[i] + gap;
    return g;
  });
  const kids: El[] = [];
  picks.forEach((p, i) => {
    const g = geos[i];
    kids.push(imgEl(imgs[i], g));
    kids.push(at(g.x, yBase + 14, h("div", { fontFamily: "Hanken Grotesk", fontWeight: 700, fontSize: fs, lineHeight: `${fs + 8}px`, color: INK, whiteSpace: "nowrap" }, labels[i].text)));
  });
  return kids;
}

async function ogGuide(gd: Guide): Promise<El> {
  // the og card keeps the title's head ("Lapels: notch, peak and shawl" -> "Lapels"); og:title carries the rest
  const title = gd.title.split(":")[0];
  const ns = fitName(title, 1072, [120, 112, 104, 96], 1) ?? fitName(title, 1072, [96, 88, 80, 72], 2) ?? 72;
  const nl = lineCount(title, ns, 1072, "name");
  const sentence = firstSentence(gd.body);
  const textBottom = 52 + nl * nameLH(ns) + 18 + lineCount(sentence, 26, 620, "body") * 34;
  const hh = (540 - textBottom - 40) / 1.08; // the row then shrinks to fit its width
  return frame(1200, 630, [
    ...(await guideRow(gd, 330, 540, 830, hh, 44, 24, 3.5, "right")),
    at(64, 52, div({ flexDirection: "column", gap: 18 }, [nameEl(title, ns, 1072), lineEl(sentence, 26, 34, 620, false)])),
    at(64, 548, markEl(26)),
  ]);
}

async function sqGuide(gd: Guide): Promise<El> {
  const ns = tallName(gd.title);
  const sentence = firstSentence(gd.body);
  const ty = 1080 - 64 - (ns.lines * nameLH(ns.size) + 18 + lineCount(sentence, 30, 860, "body") * 40);
  const hh = Math.min(420, (ty - 120 - 100 - 60) / 1.08);
  return frame(1080, 1080, [
    ...(await guideRow(gd, 56, ty - 120, 968, hh, 36, 28, 4, "left")),
    div({ position: "absolute", left: 0, top: 0, width: 1080, flexDirection: "column" }, headEl()),
    at(56, ty, div({ flexDirection: "column", gap: 18 }, [nameEl(gd.title, ns.size, 968), lineEl(sentence, 30, 40, 860, false)])),
  ]);
}

async function ogHome(): Promise<El> {
  const imgs = await Promise.all(HOME_PICKS.map((id) => sourceImage(id, "colour")));
  const geos = row(imgs, HOME_H, 64, 594, 1072, 36);
  return frame(1200, 630, [
    ...imgs.map((im, i) => imgEl(im, geos[i])),
    at(64, 52, nameEl("menswear.wiki", 120, 1072)),
    at(64, 172, lineEl(TAGLINE, 30, 40, 700, false)),
  ]);
}

async function sqHome(): Promise<El> {
  const imgs = await Promise.all(HOME_PICKS.map((id) => sourceImage(id, "colour")));
  const ty = 1080 - 64 - (110 + 18 + 40);
  const geos = row(imgs, HOME_H.map((x) => x * 1.5), 56, ty - 80, 968, 20);
  return frame(1080, 1080, [
    ...imgs.map((im, i) => imgEl(im, geos[i])),
    at(56, ty, div({ flexDirection: "column", gap: 18 }, [nameEl("menswear.wiki", 120, 968), lineEl(TAGLINE, 30, 40, 860, false)])),
  ]);
}

// ---------- jobs ----------

/** Output paths follow ogImagePath() in src/lib/data.ts: "/outerwear/ma-1/" -> og/outerwear/ma-1.png */
type Job = { out: string; w: number; h: number; inputs: unknown[]; make: () => Promise<El> };
const fmt = (base: string, kind: "og" | "square" | "vertical") => (kind === "og" ? `${base}.png` : `${base}.${kind}.png`);

function jobs(only: Set<string> | null): Job[] {
  const list: Job[] = [];
  const srcStamp = (id: string) => [mtime(join(ILL, "colour", `${id}.png`)), mtime(join(ILL, `${id}.png`)), mtime(join(ILL, `${id}.json`))];
  for (const g of garments) {
    if (only && !only.has(g.id)) continue;
    const base = `${g.section}/${g.id}`;
    const inputs = [g.page, g.name, srcStamp(g.id), "no-ring"];
    list.push({ out: fmt(base, "og"), w: 1200, h: 630, inputs, make: () => ogGarment(g) });
    list.push({ out: fmt(base, "square"), w: 1080, h: 1080, inputs, make: () => tallGarment(g, 1080) });
    list.push({ out: fmt(base, "vertical"), w: 1080, h: 1350, inputs, make: () => tallGarment(g, 1350) });
  }
  for (const sec of SECTIONS) {
    if (only && !only.has(sec)) continue;
    const inputs = [SECTION_LINE[sec], SECTION_PICKS[sec].map(srcStamp)];
    list.push({ out: fmt(sec, "og"), w: 1200, h: 630, inputs, make: () => ogSection(sec) });
    list.push({ out: fmt(sec, "square"), w: 1080, h: 1080, inputs, make: () => sqSection(sec) });
  }
  for (const gd of guides) {
    if (only && !only.has(gd.id)) continue;
    const spec = guideSpec(gd);
    const inputs = [gd.title, gd.body, gd.components, spec, spec.picks.map((p) => srcStamp(p.id))];
    list.push({ out: fmt(`guides/${gd.id}`, "og"), w: 1200, h: 630, inputs, make: () => ogGuide(gd) });
    list.push({ out: fmt(`guides/${gd.id}`, "square"), w: 1080, h: 1080, inputs, make: () => sqGuide(gd) });
  }
  for (const key of Object.keys(LISTING_CARDS) as (keyof typeof LISTING_CARDS)[]) {
    if (only && !only.has(key)) continue;
    const c = LISTING_CARDS[key];
    const inputs = [c, c.picks.map(srcStamp)];
    list.push({ out: fmt(key, "og"), w: 1200, h: 630, inputs, make: async () => ogRowCard(c.name, c.line, (await listingImgs(key)).filter((_, i) => i !== 2), c.heights.filter((_, i) => i !== 2)) });
    list.push({ out: fmt(key, "square"), w: 1080, h: 1080, inputs, make: async () => sqRowCard(c.name, c.line, await listingImgs(key), [...c.heights].map((x) => x * 1.25)) });
  }
  if (!only || only.has("index")) {
    const inputs = [TAGLINE, HOME_PICKS.map(srcStamp)];
    list.push({ out: fmt("index", "og"), w: 1200, h: 630, inputs, make: ogHome });
    list.push({ out: fmt("index", "square"), w: 1080, h: 1080, inputs, make: sqHome });
  }
  return list;
}

async function render(el: El, w: number, hgt: number): Promise<Buffer> {
  const svg = await satori(el as never, { width: w, height: hgt, fonts: satoriFonts });
  const png = new Resvg(svg, { fitTo: { mode: "original" }, font: { loadSystemFonts: false } }).render().asPng();
  // dithered 256-colour PNG: a third of the size, no visible difference on the drawings
  return sharp(png).png({ palette: true, quality: 85, effort: 8, dither: 1, compressionLevel: 9 }).toBuffer();
}

// ---------- main ----------

const FONT_STAMP = createHash("sha1").update(Buffer.concat(Object.values(FONT_FILES))).digest("hex").slice(0, 12);
const jobKey = (job: Job) => createHash("sha1").update(JSON.stringify([VERSION, FONT_STAMP, job.out, job.inputs])).digest("hex");

async function renderJobs(list: Job[]) {
  for (const job of list) {
    const file = join(OUT, job.out);
    mkdirSync(dirname(file), { recursive: true });
    writeAtomic(file, await render(await job.make(), job.w, job.h));
  }
}

if (import.meta.main) {
  const args = process.argv.slice(2);
  const flag = (name: string) => (args.includes(name) ? args[args.indexOf(name) + 1] : null);
  const only = flag("--only") ? new Set(flag("--only")!.split(",")) : null;

  const all = jobs(only);

  // worker: render the jobs it is handed, nothing else
  const worker = flag("--worker");
  if (worker) {
    const outs = new Set(JSON.parse(readFileSync(worker, "utf8")) as string[]);
    await renderJobs(all.filter((j) => outs.has(j.out)));
    process.exit(0);
  }

  const force = args.includes("--force");
  mkdirSync(OUT, { recursive: true });
  mkdirSync(SRC_CACHE, { recursive: true });
  const stampsPath = join(SRC_CACHE, "stamps.json");
  const stamps: Record<string, string> = existsSync(stampsPath) ? JSON.parse(readFileSync(stampsPath, "utf8")) : {};
  const t0 = performance.now();
  const stale = all.filter((j) => force || stamps[j.out] !== jobKey(j) || !existsSync(join(OUT, j.out)));

  if (stale.length > 24) {
    // satori and resvg are single-threaded: fan out to worker processes
    const n = Math.min(cpus().length, 12, Math.ceil(stale.length / 12));
    const lists = mkdtempSync(join(tmpdir(), "share-images-"));
    const procs = Array.from({ length: n }, (_, k) => {
      const list = join(lists, `worker-${k}.json`);
      writeFileSync(list, JSON.stringify(stale.filter((_, i) => i % n === k).map((j) => j.out)));
      return Bun.spawn(["bun", import.meta.path, "--worker", list, ...(only ? ["--only", [...only].join(",")] : [])], { stdout: "inherit", stderr: "inherit" });
    });
    const codes = await Promise.all(procs.map((p) => p.exited));
    if (codes.some((c) => c !== 0)) throw new Error(`share-images: a worker failed (${codes})`);
    rmSync(lists, { recursive: true });
  } else {
    await renderJobs(stale);
  }
  for (const j of stale) stamps[j.out] = jobKey(j);
  writeAtomic(stampsPath, JSON.stringify(stamps));
  console.log(`share-images: ${stale.length} rendered, ${all.length - stale.length} up to date, ${((performance.now() - t0) / 1000).toFixed(1)}s`);
}
