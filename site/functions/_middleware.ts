// Serve a page's Markdown version (the index.md built beside its index.html) to AI assistants and agents:
// when the Accept header prefers text/markdown over text/html, or the User-Agent is a known AI agent or crawler.
// Plain search crawlers get HTML. /<path>.md is an alias for /<path>/index.md.
// public/_routes.json keeps assets and the .md files themselves from invoking this.

type Ctx = {
  request: Request;
  env: { ASSETS: { fetch: (req: Request | string) => Promise<Response> } };
  next: () => Promise<Response>;
};

const AGENTS = [
  "Claude-User",
  "ClaudeBot",
  "Claude-SearchBot",
  "anthropic-ai",
  "ChatGPT-User",
  "GPTBot",
  "OAI-SearchBot",
  "PerplexityBot",
  "Perplexity-User",
  "MistralAI-User",
  "DuckAssistBot",
  "meta-externalagent",
  "cohere-ai",
  "YouBot",
].map((a) => a.toLowerCase());

const isAgent = (ua: string) => {
  const u = ua.toLowerCase();
  return AGENTS.some((a) => u.includes(a));
};

/** q of a media type under an Accept header, with its position in the list (for ties); -1 if not accepted. */
function quality(accept: string, type: string): { q: number; at: number } {
  const [major] = type.split("/");
  let best = { q: -1, at: Infinity, rank: -1 };
  accept.split(",").forEach((part, at) => {
    const [range, ...params] = part.trim().toLowerCase().split(";");
    const rank = range === type ? 2 : range === `${major}/*` ? 1 : range === "*/*" ? 0 : -1;
    if (rank < 0 || rank < best.rank) return;
    const qp = params.map((p) => p.trim()).find((p) => p.startsWith("q="));
    best = { q: qp ? Number(qp.slice(2)) : 1, at: rank === 2 ? at : Infinity, rank };
  });
  return { q: best.q, at: best.at };
}

/** Markdown preferred: a higher q than HTML, or the same q and listed first. */
function prefersMarkdown(accept: string | null): boolean {
  if (!accept) return false;
  const md = quality(accept, "text/markdown");
  const html = quality(accept, "text/html");
  return md.q > 0 && (md.q > html.q || (md.q === html.q && md.at < html.at));
}

async function markdown(ctx: Ctx, mdPath: string, extra: Record<string, string> = {}): Promise<Response | null> {
  const url = new URL(ctx.request.url);
  url.pathname = mdPath;
  url.search = "";
  // no conditional headers passed on: a 304 from the asset would read as "no Markdown here"
  const res = await ctx.env.ASSETS.fetch(new Request(url, { method: ctx.request.method }));
  if (!res.ok) return null;
  return new Response(ctx.request.method === "HEAD" ? null : res.body, {
    status: 200,
    headers: {
      "Content-Type": "text/markdown; charset=utf-8",
      "Vary": "Accept, User-Agent",
      "Cache-Control": "public, max-age=0, must-revalidate",
      ...extra,
    },
  });
}

export const onRequest = async (ctx: Ctx): Promise<Response> => {
  const { request } = ctx;
  if (request.method !== "GET" && request.method !== "HEAD") return ctx.next();
  const path = new URL(request.url).pathname;

  // /outerwear/ma-1.md -> /outerwear/ma-1/index.md (the files themselves are served without this function)
  if (path.endsWith(".md")) {
    const res = await markdown(ctx, `${path.slice(0, -3)}/index.md`, { "X-Robots-Tag": "noindex" });
    return res ?? ctx.next();
  }

  // pages only: /, /outerwear/, /outerwear/ma-1/ (a file with an extension is never a page)
  const page = path.endsWith("/") || !/\.[a-z0-9]+$/i.test(path.split("/").pop()!);
  if (!page) return ctx.next();

  if (prefersMarkdown(request.headers.get("Accept")) || isAgent(request.headers.get("User-Agent") ?? "")) {
    const res = await markdown(ctx, `${path.endsWith("/") ? path : `${path}/`}index.md`, {
      Link: `<https://menswear.wiki${path}>; rel="canonical"`,
    });
    if (res) return res;
  }

  // the same URL answers HTML or Markdown depending on these, so caches must key on them
  const res = await ctx.next();
  const out = new Response(res.body, res);
  out.headers.append("Vary", "Accept, User-Agent");
  return out;
};
