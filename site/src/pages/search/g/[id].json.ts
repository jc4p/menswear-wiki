// What the search results page shows about its top garment: the drawing, names, summary and its closest lookalike.
import type { APIRoute } from "astro";
import { boxOnLine, frontPlacement, garmentById, garments, illustration, plain, sentences } from "../../../lib/data";
import { garmentPage } from "../../../lib/garment-page";
import { pic } from "../../../components/search/pics";

export function getStaticPaths() {
  return garments.map((g) => ({ params: { id: g.id } }));
}

const GENERIC_NOTE = "<strong>The circle</strong> marks the detail that tells them apart.";

export const GET: APIRoute = async ({ params }) => {
  const g = garmentById.get(params.id!)!;
  const p = garmentPage(g);
  const ss = sentences(plain(g.summary));
  const [self, other, ...rest] = p.lookalikes;
  let look = null;
  if (other) {
    const oc = g.often_confused_with.find((o) => garmentById.get(o.garment_id)?.name === other.name)!;
    const first = sentences(plain(oc.how_to_tell_apart))[0];
    const note = /^(Look|Check)\b/.test(first) && first.length <= 70 ? `<strong>${first}</strong>` : GENERIC_NOTE;
    const side = async (l: typeof self) => ({ name: l.name, url: l.href, tell: l.tell, line: await pic(l.image, 360), ellipse: l.ellipse });
    // circle what tells this garment from that one in particular: the part named by the pair's front-view tell
    const ill = illustration(g.id);
    const tell = ill.positions.lookalike_tells.find((lt) => lt.garment_id === oc.garment_id)?.tells.find((t) => t.view === 0);
    const pl = tell?.component_id ? frontPlacement(ill, tell.component_id) : null;
    const own = { ...(await side(self)), ellipse: pl ? boxOnLine(ill, pl.box) : tell ? boxOnLine(ill, tell.box) : self.ellipse };
    look = {
      title: garmentById.get(oc.garment_id)!.page.short_name,
      note,
      pair: [own, await side(other)],
      also: [...rest.map((l) => ({ name: l.name, url: l.href })), ...p.shortLookalikes.map((s) => ({ name: s.name, url: null }))],
    };
  }
  const body = {
    id: g.id,
    name: g.name.replace(/\s*\(.+\)$/, ""),
    aka: g.aka.filter((a) => !a.includes(",")).slice(0, 3),
    lead: ss.slice(0, 2).join(" "),
    more: ss.slice(2, 3).join(" "),
    hero: await pic(illustration(g.id).hero, 660),
    look,
  };
  return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
};
