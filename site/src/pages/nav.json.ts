// What the masthead search lists before you type: each section with its types, then the detail guides.
// Fetched by src/components/masthead/msearch.ts when the field first opens.
import type { APIRoute } from "astro";
import { SECTIONS, SECTION_TITLES, guideUrl, sectionUrl } from "../lib/data";
import { guideShort, guidesOf, typeGroups } from "../components/browse/browse";
import type { Nav } from "../components/masthead/msearch";

export const GET: APIRoute = () => {
  const nav: Nav = {
    sections: SECTIONS.map((s) => ({ title: SECTION_TITLES[s], url: sectionUrl(s), types: typeGroups(s).map((t) => t.label) })),
    guides: SECTIONS.flatMap((s) => guidesOf(s)).map((gd) => ({ label: guideShort(gd), url: guideUrl(gd.id) })),
  };
  return new Response(JSON.stringify(nav), { headers: { "Content-Type": "application/json" } });
};
