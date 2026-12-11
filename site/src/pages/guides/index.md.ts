// Markdown version of the guides index.
import type { APIRoute } from "astro";
import { guidesIndexMd } from "../../lib/page-markdown";

export const GET: APIRoute = () => new Response(guidesIndexMd(), { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
