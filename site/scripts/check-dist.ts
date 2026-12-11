// Checks the built site, before r2-sync moves the drawings out: every <img>/srcset file exists (also those
// in the search JSON; https://assets.menswear.wiki/_astro/... counts as dist/_astro/...), every internal link and #anchor resolves,
// every page's og/twitter share image exists at its declared size (garments: with .square/.vertical siblings),
// and no [[link]] or **bold** markup leaked into a page. Every content page (all but search and 404) has its Markdown
// version (index.md, linked from its head) with no HTML tags or [[links]] left in it, and the links in the .md files
// and llms.txt resolve. Pages other agents haven't built yet are reported, not failed.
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

// Markdown versions: one beside every content page, linked from its head, clean, with links that resolve
const NO_MD = new Set(["/search/", "/404.html"]);
const badMarkdown: string[] = [];
const mdFiles: string[] = [];
for (const file of pages) {
  const here = pathOf(file);
  if (NO_MD.has(here)) continue;
  const md = join(DIST, here, "index.md");
  if (!existsSync(md)) badMarkdown.push(`${here}: no index.md`);
  else mdFiles.push(md);
  if (!readFileSync(file, "utf8").includes(`<link rel="alternate" type="text/markdown" href="${SITE}${here}index.md">`)) badMarkdown.push(`${here}: no alternate link`);
}
const llms = join(DIST, "llms.txt");
if (!existsSync(llms)) badMarkdown.push("no llms.txt");
for (const file of [...mdFiles, ...(existsSync(llms) ? [llms] : [])]) {
  const text = readFileSync(file, "utf8");
  const where = "/" + file.slice(DIST.length + 1);
  for (const m of text.matchAll(/<\/?[a-z][a-z0-9]*(?:\s[^>]*)?>|\[\[[^\]]*\]\]|\[\^[a-z0-9-]+\]/gi)) badMarkdown.push(`${where}: leftover ${m[0]}`);
  for (const m of text.matchAll(/\]\((https:\/\/menswear\.wiki\/[^)\s]*)\)/g)) {
    const [path, hash] = m[1].slice(SITE.length).split("#");
    const ok = path.endsWith(".md") || path.endsWith(".txt") ? existsSync(join(DIST, path)) : existsSync(join(DIST, path, "index.html"));
    if (!ok) badMarkdown.push(`${where}: link to missing ${m[1]}`);
    else if (hash && ids.has(path) && !ids.get(path)!.has(hash)) badMarkdown.push(`${where}: broken anchor ${m[1]}`);
  }
}

console.log(`${pages.length} pages, ${jsons.length} JSON files and ${mdFiles.length} Markdown files checked`);
console.log(`missing images: ${missingImages.size}`, [...missingImages].slice(0, 10));
console.log(`broken anchors: ${badAnchors.length}`, badAnchors.slice(0, 10));
console.log(`markup leaks: ${leaks.length}`, leaks.slice(0, 10));
console.log(`share image problems: ${badShare.length}`, badShare.slice(0, 10));
console.log(`markdown problems: ${badMarkdown.length}`, badMarkdown.slice(0, 10));
console.log(`links to pages not built yet: ${missingPages.size}`);
for (const [p, n] of [...missingPages].sort((a, b) => b[1] - a[1])) console.log(`  ${p}  (${n} links)`);
const fail = missingImages.size || badAnchors.length || leaks.length || badShare.length || badMarkdown.length || (strict && missingPages.size);
process.exit(fail ? 1 : 0);
