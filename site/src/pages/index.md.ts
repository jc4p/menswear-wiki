// Markdown version of the home page (see lib/page-markdown.ts).
import type { APIRoute } from "astro";
import { homeMd } from "../lib/page-markdown";

export const GET: APIRoute = () => new Response(homeMd(), { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
