// Markdown version of a garment page, in the page's own order.
import type { APIRoute } from "astro";
import { garments, garment } from "../../../lib/data";
import { garmentMd } from "../../../lib/page-markdown";

export function getStaticPaths() {
  return garments.map((g) => ({ params: { section: g.section, id: g.id } }));
}
export const GET: APIRoute = ({ params }) => new Response(garmentMd(garment(params.id!)), { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
