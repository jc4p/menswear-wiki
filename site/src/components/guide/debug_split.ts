// Prints how each guide's body splits into the page's parts: bun src/components/guide/debug_split.ts [guide-id]
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { split, mentions, type PartRef } from "./split";

const DATA = join(import.meta.dir, "../../../../data");
const comps = new Map<string, PartRef>(JSON.parse(readFileSync(join(DATA, "components.json"), "utf8")).map((c: PartRef) => [c.id, c]));
const sentences = (t: string) => t.match(/[^.!?]+(?:[.!?]+(?=\s+[A-Z"'‘“(]|\s*$)|$)/g)?.map((s) => s.trim()).filter(Boolean) ?? [t];
const only = process.argv[2];
for (const f of readdirSync(join(DATA, "rules/guides")).filter((f) => f.endsWith(".json"))) {
  const g = JSON.parse(readFileSync(join(DATA, "rules/guides", f), "utf8"));
  if (only && g.id !== only) continue;
  const parts = g.components.map((c: string) => comps.get(c)!);
  const r = split(g.body, parts, sentences);
  console.log(`\n===== ${g.id}\nDEK  ${r.dek}\nRULE ${r.rule}`);
  for (const gr of r.groups) {
    console.log(`  -- group ${gr.kind}`);
    for (const seg of gr.segments) {
      if ("prose" in seg) for (const s of seg.prose) console.log(`     prose: ${s}`);
      else for (const p of seg.parts) console.log(`     [${p}] ${(r.text.get(p) ?? []).join(" ") || "(no text)"}`);
    }
  }
  if (r.unnamed.length) console.log(`  UNNAMED ${r.unnamed}`);
  g.drawings.forEach((d: string, i: number) => console.log(`  DRAW ${i + 1} -> ${mentions(d, parts, { headsAnywhere: true }).map((m) => m.id)}`));
}
