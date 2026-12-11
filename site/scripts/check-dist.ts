// Checks the built site, before r2-sync moves the drawings out: every <img>/srcset file exists (also those
// in the search JSON; https://assets.menswear.wiki/_astro/... counts as dist/_astro/...), every internal link and #anchor resolves,
// every page's og/twitter share image exists at its declared size (garments: with .square/.vertical siblings),
// and no [[link]] or **bold** markup leaked into a page. Pages other agents haven't built yet are reported, not failed.
// Usage: bun scripts/check-dist.ts [--strict] [--dist <dir>]   (--strict fails on missing pages too)
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

const DIST = process.argv.includes("--dist") ? process.argv[process.argv.indexOf("--dist") + 1] : join(import.meta.dir, "../dist");
const strict = process.argv.includes("--strict");

function htmlFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    if (statSync(p).isDirectory()) return f === "_astro" || f === "pagefind" ? [] : htmlFiles(p);
    return f.endsWith(".html") ? [p] : [];
  });
}

const pages = htmlFiles(DIST);
const jsonFiles = (dir: string): string[] =>
  readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    if (statSync(p).isDirectory()) return f === "_astro" || f === "pagefind" || f === "og" ? [] : jsonFiles(p);
    return f.endsWith(".json") ? [p] : [];
  });
const ASSETS = "https://assets.menswear.wiki";
/** dist file behind an image URL: site-relative, or on the assets host (uploaded from dist/_astro by r2-sync) */
const imageFile = (url: string) => {
  const path = url.startsWith(ASSETS + "/") ? url.slice(ASSETS.length) : url.startsWith("/") ? url : null;
  return path && join(DIST, decodeURI(path.split("?")[0]));
};
const missingImages = new Set<string>();
const missingPages = new Map<string, number>();
const badAnchors: string[] = [];
const leaks: string[] = [];
const badShare: string[] = [];
const SITE = "https://menswear.wiki";
/** Width and height from a PNG's IHDR chunk. */
const pngSize = (file: string) => {
  const b = readFileSync(file);
  return [b.readUInt32BE(16), b.readUInt32BE(20)];
};
const ids = new Map<string, Set<string>>();
const pathOf = (file: string) => "/" + file.slice(DIST.length + 1).replace(/index\.html$/, "");

for (const file of pages) {
  const html = readFileSync(file, "utf8");
  ids.set(pathOf(file), new Set([...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1])));
}

for (const file of pages) {
  const html = readFileSync(file, "utf8");
  const here = pathOf(file);
  for (const m of html.matchAll(/\s(?:src|srcset)="([^"]+)"/g))
    for (const part of m[1].split(",")) {
      const url = part.trim().split(/\s+/)[0];
      const f = imageFile(url);
      if (f && !existsSync(f)) missingImages.add(url);
    }
  for (const m of html.matchAll(/\shref="([^"]+)"/g)) {
    const href = m[1];
    if (/^(https?:|mailto:)/.test(href) || href.endsWith(".svg") || href.endsWith(".ico")) continue;
    const [pathQ, hash] = href.split("#");
    const path = pathQ.split("?")[0];
    const target = path === "" ? here : path;
    if (path && !existsSync(join(DIST, target, "index.html")) && !(existsSync(join(DIST, target)) && statSync(join(DIST, target)).isFile())) {
      missingPages.set(target, (missingPages.get(target) ?? 0) + 1);
      continue;
    }
    if (hash && ids.has(target) && !ids.get(target)!.has(hash)) badAnchors.push(`${here} -> ${href}`);
  }
  const og = html.match(/property="og:image" content="([^"]+)"/)?.[1];
  const ogW = html.match(/property="og:image:width" content="(\d+)"/)?.[1];
  const ogH = html.match(/property="og:image:height" content="(\d+)"/)?.[1];
  const tw = html.match(/name="twitter:image" content="([^"]+)"/)?.[1];
  if (!og || !og.startsWith(SITE + "/og/") || tw !== og) badShare.push(`${here}: og ${og} twitter ${tw}`);
  else {
    const file = join(DIST, og.slice(SITE.length));
    if (!existsSync(file)) badShare.push(`${here}: missing ${og.slice(SITE.length)}`);
    else if (pngSize(file).join("x") !== `${ogW}x${ogH}`) badShare.push(`${here}: ${pngSize(file).join("x")} != ${ogW}x${ogH}`);
    // garments also get square and vertical cards (astro-share's set; other pages have fewer)
    const garmentPage = /^\/(outerwear|shirts|trousers|footwear|tailoring)\/[^/]+\/$/.test(here);
    for (const v of garmentPage ? ["square", "vertical"] : []) {
      const sib = file.replace(/\.png$/, `.${v}.png`);
      if (!existsSync(sib)) badShare.push(`${here}: missing ${sib.slice(DIST.length)}`);
    }
  }
  const text = html.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/g, "");
  if (/\[\[[a-z0-9-]+\]\]|\*\*[^*\s][^*]*\*\*|\[\^[a-z0-9-]+\]/.test(text)) leaks.push(here);
}

// the search index and its per-garment files carry image URLs too
const jsons = jsonFiles(DIST);
for (const file of jsons)
  for (const m of readFileSync(file, "utf8").matchAll(/(https:\/\/assets\.menswear\.wiki|)\/_astro\/[^"\s,]+\.(?:webp|png|jpe?g|avif)/g)) {
    const f = imageFile(m[0]);
    if (f && !existsSync(f)) missingImages.add(m[0]);
  }

console.log(`${pages.length} pages and ${jsons.length} JSON files checked`);
console.log(`missing images: ${missingImages.size}`, [...missingImages].slice(0, 10));
console.log(`broken anchors: ${badAnchors.length}`, badAnchors.slice(0, 10));
console.log(`markup leaks: ${leaks.length}`, leaks.slice(0, 10));
console.log(`share image problems: ${badShare.length}`, badShare.slice(0, 10));
console.log(`links to pages not built yet: ${missingPages.size}`);
for (const [p, n] of [...missingPages].sort((a, b) => b[1] - a[1])) console.log(`  ${p}  (${n} links)`);
const fail = missingImages.size || badAnchors.length || leaks.length || badShare.length || (strict && missingPages.size);
process.exit(fail ? 1 : 0);
