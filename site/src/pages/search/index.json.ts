// The search index: every garment's names, type and two small drawings. Loaded by the search box.
import type { APIRoute } from "astro";
import { garmentUrl, garments, illustration, sectionUrl, sentences, plain, SECTION_TITLES, typeUrl } from "../../lib/data";
import { pic } from "../../components/search/pics";
import type { Entry } from "../../components/search/match";

// how many other garments link to each one: worn with it, or mistaken for it
const links = new Map<string, number>();
for (const g of garments)
  for (const id of [...g.worn_with.map((w) => w.garment_id), ...g.often_confused_with.map((o) => o.garment_id)])
    if (id !== g.id) links.set(id, (links.get(id) ?? 0) + 1);

export const GET: APIRoute = async () => {
  const index: Entry[] = [];
  for (const g of garments) {
    const ill = illustration(g.id);
    index.push({
      id: g.id,
      name: g.name,
      short: g.page.short_name,
      aka: g.aka,
      type: g.typeLabel,
      typeUrl: typeUrl(g.section, g.type),
      section: SECTION_TITLES[g.section],
      sectionUrl: sectionUrl(g.section),
      url: garmentUrl(g),
      rank: links.get(g.id) ?? 0,
      icon: await pic(ill.line, 48),
      thumb: await pic(ill.hero, 240),
      dek: plain(sentences(g.summary)[0]),
    });
  }
  return new Response(JSON.stringify(index), { headers: { "Content-Type": "application/json" } });
};
