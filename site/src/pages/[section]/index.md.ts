// Markdown version of a section page: every garment with its one-liner, weather range and formality.
import type { APIRoute } from "astro";
import { SECTIONS, type Section } from "../../lib/data";
import { sectionMd } from "../../lib/page-markdown";

export function getStaticPaths() {
  return SECTIONS.map((section) => ({ params: { section } }));
}
export const GET: APIRoute = ({ params }) =>
  new Response(sectionMd(params.section as Section), { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
