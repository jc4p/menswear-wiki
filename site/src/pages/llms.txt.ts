// /llms.txt: what the site is and where the Markdown versions of its key pages are.
import type { APIRoute } from "astro";
import { llmsTxt } from "../lib/page-markdown";

export const GET: APIRoute = () => new Response(llmsTxt(), { headers: { "Content-Type": "text/plain; charset=utf-8" } });
