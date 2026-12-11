// Cuts the source images the site needs out of data/illustrations, before astro build:
//   derived/hero/<id>.png               colour cutout, front view (view 0), trimmed to the drawing; hero, outfit band, cards
//   derived/top/<id>.png                colour cutout of the top view (view 1), for footwear drawn side + top
//   derived/line/<id>.png               line flat, front view, trimmed; fit diagram and lookalikes
//   derived/closeup/<id>/<part>.png     colour close-up of each anatomy part on the garment page, from its primary
//                                       placement's crop box (only parts a page uses: Vite copies any unused import
//                                       into dist as a raw PNG; add ids to `wanted` when another page needs more)
//   derived/manifest.json               pixel boxes of all of the above, so the pages can place markers
// The colour cutouts come from derived-src/colour/<id>.webp when it is there and newer than the drawing: the drawing
// upscaled 4x (scripts/upscale/upscale.py, Real-ESRGAN line-art weights). Boxes are found on, and stored in pixels
// of, the original drawing either way; only the pixels are cut from the 4x copy. Without it, the original is used.
// astro:assets then makes the responsive webp from these.
// Usage: bun scripts/derive-images.ts [--force] [--only id,id]
import sharp from "sharp";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { type Box, type Framing, clampBox, pad, toAspect, toColourBox, toPx } from "../src/lib/geometry";

const DATA = join(import.meta.dir, "../../data/illustrations");
const GARMENT_DIRS = ["outerwear", "tailoring", "shirts", "trousers", "footwear"].map((d) => join(import.meta.dir, "../../data", d));
const OUT = join(import.meta.dir, "../derived");
const UPSCALED = join(import.meta.dir, "../derived-src/colour");
const UP = 4; // derived-src scale
const CLOSEUP_ASPECT = 1.25; // anatomy tiles are 418x334 on desktop
const CLOSEUP_W = 836; // 2x the tile, from the upscaled drawing
const HERO_MAX_W = 1520; // 2x the widest hero (760), from the upscaled drawing

type Placement = { view: number; box: Box; marker: [number, number]; primary: boolean; crop: Box };
type Sidecar = {
  garment_id: string;
  positions: {
    framing: Framing;
    views: { index: number; name: string; box: Box }[];
    components: { id: string; status: "local" | "global" | "not_visible"; placements: Placement[] }[];
  };
};
export type ManifestEntry = {
  colour_size: [number, number];
  line_size: [number, number];
  hero: Box; // px of the colour drawing
  top?: Box; // px of the colour drawing, before the upright turn; only when view 1 is a top view
  line: Box; // px of the line flat
  closeups: Record<string, Box>; // px of the colour drawing
};

const args = process.argv.slice(2);
const force = args.includes("--force");
const only = args.includes("--only") ? new Set(args[args.indexOf("--only") + 1].split(",")) : null;

const manifestPath = join(OUT, "manifest.json");
const manifest: Record<string, ManifestEntry & { stamp: number }> = existsSync(manifestPath)
  ? JSON.parse(readFileSync(manifestPath, "utf8"))
  : {};

/** Bounding box of pixels passing `keep` inside `box`, from one raw channel. */
async function inkBox(file: string, box: Box, channel: "alpha" | 0, keep: (v: number) => boolean): Promise<Box> {
  const [x0, y0, x1, y1] = box;
  const { data, info } = await sharp(file)
    .extract({ left: x0, top: y0, width: x1 - x0, height: y1 - y0 })
    .extractChannel(channel)
    .raw()
    .toBuffer({ resolveWithObject: true });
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

async function save(file: string, src: string, b: Box, grey = false, rotate = 0) {
  let img = sharp(src).extract({ left: b[0], top: b[1], width: b[2] - b[0], height: b[3] - b[1] });
  if (rotate) img = img.rotate(rotate);
  if (grey) img = img.greyscale();
  await img.png({ compressionLevel: 6 }).toFile(file);
}

type Raw = { data: Buffer; info: sharp.OutputInfo };
/** The 4x copy of a colour drawing, decoded once, if there is a current one. */
async function upscaled(id: string, colourFile: string, [w, h]: [number, number]): Promise<Raw | null> {
  const file = join(UPSCALED, `${id}.webp`);
  if (!existsSync(file)) return null;
  if (statSync(file).mtimeMs < statSync(colourFile).mtimeMs) {
    console.warn(`${id}: derived-src upscale is older than the drawing; using the original (rerun scripts/upscale)`);
    return null;
  }
  const raw = await sharp(file).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  if (raw.info.width !== w * UP || raw.info.height !== h * UP) throw new Error(`${id}: upscale is ${raw.info.width}x${raw.info.height}, not ${UP}x ${w}x${h}`);
  return raw;
}

/** Cut box `b` (px of the original drawing) from the 4x copy, resized to `width` px; or from the original at its own size. */
async function saveColour(file: string, src: string, up: Raw | null, b: Box, width: number, rotate = 0) {
  if (!up) return save(file, src, b, false, rotate);
  const { width: W, height: H, channels } = up.info;
  const img = sharp(up.data, { raw: { width: W, height: H, channels } })
    .extract({ left: b[0] * UP, top: b[1] * UP, width: (b[2] - b[0]) * UP, height: (b[3] - b[1]) * UP })
    .resize({ width: Math.round(width), kernel: "lanczos3" });
  // sharp rotates before it resizes within one pipeline, so turn the resized image in a second one
  const out = rotate ? sharp(await img.png().toBuffer()).rotate(rotate) : img;
  await out.png({ compressionLevel: 6 }).toFile(file);
}

/** Parts of a garment that get a close-up: its page's anatomy picks. */
function wanted(id: string): Set<string> {
  const dir = GARMENT_DIRS.find((d) => existsSync(join(d, `${id}.json`)));
  if (!dir) throw new Error(`${id}: no garment file`);
  const g = JSON.parse(readFileSync(join(dir, `${id}.json`), "utf8"));
  return new Set((g.editorial?.page?.anatomy ?? []).map((a: { component_id: string }) => a.component_id));
}

async function derive(id: string): Promise<ManifestEntry> {
  const side: Sidecar = JSON.parse(readFileSync(join(DATA, `${id}.json`), "utf8"));
  const pos = side.positions;
  const colourFile = join(DATA, "colour", `${id}.png`);
  const lineFile = join(DATA, `${id}.png`);
  const cMeta = await sharp(colourFile).metadata();
  const lMeta = await sharp(lineFile).metadata();
  const cSize: [number, number] = [cMeta.width!, cMeta.height!];
  const lSize: [number, number] = [lMeta.width!, lMeta.height!];
  const fr = pos.framing;
  const up = await upscaled(id, colourFile, cSize);
  if (fr.colour_size[0] !== cSize[0] || fr.colour_size[1] !== cSize[1]) throw new Error(`${id}: colour size ${cSize} != framing ${fr.colour_size}`);
  if (fr.line_size[0] !== lSize[0] || fr.line_size[1] !== lSize[1]) throw new Error(`${id}: line size ${lSize} != framing ${fr.line_size}; positions are stale`);

  const front = pos.views[0].box;
  // hero: the front view of the colour drawing, trimmed to its alpha, with a little air
  const heroView = clampBox(pad(toPx(toColourBox(fr, 0, front), cSize), 4), cSize);
  const hero = clampBox(pad(await inkBox(colourFile, heroView, "alpha", (v) => v > 20), 8), cSize);
  // line: the front view of the line flat, trimmed to its ink
  const lineView = clampBox(pad(toPx(front, lSize), 4), lSize);
  const line = clampBox(pad(await inkBox(lineFile, lineView, 0, (v) => v < 200), 6), lSize);

  mkdirSync(join(OUT, "hero"), { recursive: true });
  mkdirSync(join(OUT, "line"), { recursive: true });
  await saveColour(join(OUT, "hero", `${id}.png`), colourFile, up, hero, Math.min(HERO_MAX_W, (hero[2] - hero[0]) * UP));
  await save(join(OUT, "line", `${id}.png`), lineFile, line, true);

  // top: footwear is drawn side (view 0) + top (view 1); the hero shows both
  let top: Box | undefined;
  const v1 = pos.views[1];
  if (v1?.name.startsWith("top")) {
    const topView = clampBox(pad(toPx(toColourBox(fr, 1, v1.box), cSize), 4), cSize);
    top = clampBox(pad(await inkBox(colourFile, topView, "alpha", (v) => v > 20), 8), cSize);
    mkdirSync(join(OUT, "top"), { recursive: true });
    // stand a top view drawn lying down (toe to the left, like the side view) on its heel, toe up, like the rest
    await saveColour(join(OUT, "top", `${id}.png`), colourFile, up, top, Math.min(HERO_MAX_W, (top[2] - top[0]) * UP), top[2] - top[0] > top[3] - top[1] ? 90 : 0);
  }

  const closeups: Record<string, Box> = {};
  const parts = wanted(id);
  rmSync(join(OUT, "closeup", id), { recursive: true, force: true });
  mkdirSync(join(OUT, "closeup", id), { recursive: true });
  for (const c of pos.components) {
    if (c.status !== "local" || !parts.has(c.id)) continue;
    const p = c.placements.find((p) => p.primary) ?? c.placements[0];
    const crop = toPx(toColourBox(fr, p.view, p.crop), cSize);
    const b = toAspect(crop, CLOSEUP_ASPECT, cSize, Math.round(cSize[0] * 0.16));
    closeups[c.id] = b;
    await saveColour(join(OUT, "closeup", id, `${c.id}.png`), colourFile, up, b, CLOSEUP_W);
  }
  return { colour_size: cSize, line_size: lSize, hero, ...(top && { top }), line, closeups };
}

const ids = readdirSync(DATA)
  .filter((f) => f.endsWith(".json"))
  .map((f) => f.slice(0, -5))
  .filter((id) => !only || only.has(id))
  .sort();

let made = 0;
for (const id of ids) {
  const garmentFile = GARMENT_DIRS.map((d) => join(d, `${id}.json`)).find(existsSync)!;
  const upFile = join(UPSCALED, `${id}.webp`);
  const stamp = Math.max(
    statSync(garmentFile).mtimeMs,
    ...[`${id}.json`, `${id}.png`, `colour/${id}.png`].map((f) => statSync(join(DATA, f)).mtimeMs),
    existsSync(upFile) ? statSync(upFile).mtimeMs : 0,
  );
  if (!force && manifest[id]?.stamp === stamp && existsSync(join(OUT, "hero", `${id}.png`))) continue;
  manifest[id] = { ...(await derive(id)), stamp };
  made++;
}
writeFileSync(manifestPath, JSON.stringify(manifest));
console.log(`derive-images: ${made} derived, ${ids.length - made} up to date`);
