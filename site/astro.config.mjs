// @ts-check
import { defineConfig } from "astro/config";

// Static site; the taxonomy data lives one level up in ../data.
// Image URLs point at R2 only in the deploy build (R2_ASSETS=1, set by `bun run deploy`). A local build keeps them
// on the site, so previewing it never requests images that are not uploaded yet: the edge caches those 404s for a year.
const R2 = process.env.R2_ASSETS === "1";
const A = "https://assets.menswear.wiki";

export default defineConfig({
  site: "https://menswear.wiki",
  trailingSlash: "always",
  devToolbar: { enabled: false },
  // Drawings are served from R2 (scripts/r2-sync.ts uploads them and drops them from dist; Pages caps files at
  // 20,000). CSS, JS and fonts stay on the site.
  build: R2
    ? {
        assetsPrefix: {
          webp: A,
          png: A,
          jpg: A,
          avif: A,
          fallback: "/", // same origin: Astro requires a fallback and treats "" as unset
        },
      }
    : {},
  vite: {
    server: { fs: { allow: [".."] } },
    // The masthead search is bundled as one standalone ES file (Base.astro loads it with ?worker&url and a plain
    // import()), so its loader carries no preload helper and stays a few hundred bytes.
    worker: { format: "es" },
  },
});
