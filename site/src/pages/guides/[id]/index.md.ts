// Markdown version of a guide.
import type { APIRoute } from "astro";
import { guides } from "../../../lib/data";
import { guideMd } from "../../../lib/page-markdown";

export function getStaticPaths() {
  return guides.map((gd) => ({ params: { id: gd.id } }));
}
export const GET: APIRoute = ({ params }) => new Response(guideMd(params.id!), { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
