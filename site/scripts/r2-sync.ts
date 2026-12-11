// Moves the built drawings to R2 (bucket menswear-wiki-assets, served at https://assets.menswear.wiki), after
// `astro build` and check-dist, before `wrangler pages deploy`: Pages caps a deploy at 20,000 files.
//   1. rclone copy dist/_astro images to the bucket (S3 API via the `r2:` remote; immutable: names carry hashes)
//   2. rclone check: every built image is in the bucket at its size; and every assets.menswear.wiki URL in dist
//      HTML and JSON is a built image. Fail otherwise
//   3. delete those images from dist
// Uses copy, never sync: nothing is ever deleted from R2, since pages from older deploys point at older hashes.
// Usage: bun scripts/r2-sync.ts [--dry-run] [--dist <dir>]
import { existsSync, readFileSync, readdirSync, rmSync, statSync, unlinkSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";

const IMAGE = /\.(webp|png|jpe?g|avif)$/i;

const args = process.argv.slice(2);
const dry = args.includes("--dry-run");
const DIST = args.includes("--dist") ? args[args.indexOf("--dist") + 1] : join(import.meta.dir, "../dist");

// ---------- what dist has and needs ----------
const astroDir = join(DIST, "_astro");
const images = readdirSync(astroDir).filter((f) => IMAGE.test(f));

function textFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    if (statSync(p).isDirectory()) return f === "_astro" || f === "pagefind" ? [] : textFiles(p);
    return /\.(html|json)$/.test(f) ? [p] : [];
  });
}
const referenced = new Set<string>();
for (const f of textFiles(DIST))
  for (const m of readFileSync(f, "utf8").matchAll(/https:\/\/assets\.menswear\.wiki\/([^"\s,)]+)/g)) referenced.add(decodeURI(m[1]));

const REMOTE = "r2:menswear-wiki-assets/_astro";
const INCLUDE = ["--include", "*.{webp,png,jpg,jpeg,avif}"];

/** run rclone; its config is never printed */
function rclone(args: string[], ok: (code: number) => boolean = (c) => c === 0) {
  const r = Bun.spawnSync(["rclone", ...args], { stdout: "pipe", stderr: "pipe" });
  const out = r.stdout.toString() + r.stderr.toString();
  if (!ok(r.exitCode)) throw new Error(`rclone ${args[0]} failed (exit ${r.exitCode}):\n${out.slice(-2000)}`);
  return out;
}
/** files in dist/_astro missing from the bucket (or at another size) */
function missingOnR2(): string[] {
  const list = join(tmpdir(), `r2-missing-${process.pid}.txt`);
  rclone(["check", astroDir, REMOTE, "--one-way", "--size-only", ...INCLUDE, "--missing-on-dst", list, "--differ", list + ".differ"], (c) => c === 0 || c === 1);
  const read = (f: string) => (existsSync(f) ? readFileSync(f, "utf8").split("\n").filter(Boolean) : []);
  const out = [...read(list), ...read(list + ".differ")];
  rmSync(list, { force: true });
  rmSync(list + ".differ", { force: true });
  return out;
}

const built = new Set(images.map((f) => `_astro/${f}`));
if (!referenced.size) throw new Error("dist has no assets.menswear.wiki URLs: build with R2_ASSETS=1 (bun run deploy does)");
const unbuilt = [...referenced].filter((k) => !built.has(k));
if (unbuilt.length) throw new Error(`referenced but not built into dist/_astro: ${unbuilt.slice(0, 5).join(", ")}${unbuilt.length > 5 ? ` and ${unbuilt.length - 5} more` : ""}`);

const before = missingOnR2();
const bytes = before.reduce((n, f) => n + statSync(join(astroDir, f)).size, 0);
console.log(`r2-sync: ${images.length} images in dist/_astro (${referenced.size} referenced), ${before.length} to upload (${(bytes / 1e6).toFixed(1)} MB)`);

const copyArgs = ["copy", astroDir, REMOTE, ...INCLUDE, "--header-upload", "Cache-Control: public, max-age=31536000, immutable",
  "--transfers", "32", "--checkers", "32", "--size-only", "--fast-list"];
if (dry) {
  console.log(rclone([...copyArgs, "--dry-run"]).split("\n").filter((l) => /Skipped|Transferred:/.test(l)).slice(-3).join("\n"));
  console.log(`dry run: would upload ${before.length} files, then delete ${images.length} images from dist`);
  process.exit(0);
}

const t0 = Date.now();
rclone(copyArgs);
console.log(`uploaded ${before.length} files, ${(bytes / 1e6).toFixed(1)} MB in ${((Date.now() - t0) / 1000).toFixed(0)} s`);

const after = missingOnR2();
if (after.length) throw new Error(`rclone check: ${after.length} images still missing from the bucket, e.g. ${after.slice(0, 5).join(", ")}`);
console.log(`verified: rclone check finds 0 of ${images.length} images missing from ${REMOTE}`);

for (const f of images) unlinkSync(join(astroDir, f));
console.log(`removed ${images.length} images from dist/_astro`);
