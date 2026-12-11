"""Fetch a page through the Zyte API and print its readable text.

Use for sites that block direct fetches (403/429): Google Books, Smithsonian, IWM, NYT, maker sites.

Needs ZYTE_API_KEY in the environment (e.g. `uv run --env-file .env ...`).

usage: uv run pipeline/02_fetch_sources/zyte_fetch.py <url> [--browser] [--max-chars 20000] [--raw]
       uv run pipeline/02_fetch_sources/zyte_fetch.py --books "<query>"      Google Books full-text search (JSON API), prints snippets
"""

import argparse
import base64
import re
import os
import sys
import urllib.parse
from html.parser import HTMLParser

import httpx

def load_key() -> str:
    return os.environ["ZYTE_API_KEY"]


def zyte_get(url: str, browser: bool = False, attempts: int = 3) -> tuple[str, int]:
    """Zyte returns 520 when the target bans its attempt; those are worth retrying."""
    body = {"url": url, "browserHtml": True} if browser else {"url": url, "httpResponseBody": True}
    for attempt in range(1, attempts + 1):
        r = httpx.post("https://api.zyte.com/v1/extract", auth=(load_key(), ""), json=body, timeout=180)
        if r.status_code not in (520, 521) or attempt == attempts:
            break
        print(f"[zyte {r.status_code}, retrying {attempt}/{attempts - 1}]", file=sys.stderr)
    r.raise_for_status()
    d = r.json()
    if browser:
        return d.get("browserHtml", ""), d.get("statusCode")
    raw = d.get("httpResponseBody")
    return (base64.b64decode(raw).decode("utf-8", "ignore") if raw else ""), d.get("statusCode")


class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article", "blockquote"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        t = "".join(self.parts)
        t = re.sub(r"[ \t\r\f\v]+", " ", t)
        return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def html_to_text(html: str) -> str:
    p = TextExtractor()
    p.feed(html)
    return p.text()


def clean_books_url(url: str) -> str:
    """Keep only the volume id and page/search params, so the link is stable and citable."""
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(url.replace("&amp;", "&")).query)
    keep = {k: qs[k][0] for k in ("id", "pg", "q") if k in qs}
    return "https://books.google.com/books?" + urllib.parse.urlencode(keep)


def books_search(query: str) -> None:
    """Google Books full-text search, rendered via Zyte (the JSON API is banned for Zyte)."""
    url = "https://www.google.com/search?" + urllib.parse.urlencode({"tbm": "bks", "q": query, "num": 20})
    html, status = zyte_get(url, browser=True)
    assert status == 200, f"Google Books search returned {status}"
    # One result per <h3> title; its link is the last books.google href before the title.
    titles = [m.start() for m in re.finditer(r"<h3", html)]
    seen = set()
    for i, pos in enumerate(titles):
        links = list(re.finditer(r'href="(https://books\.google\.[^"]+)"', html[:pos]))
        if not links:
            continue
        link = clean_books_url(links[-1].group(1))
        if link in seen:
            continue
        seen.add(link)
        end = titles[i + 1] if i + 1 < len(titles) else len(html)
        text = html_to_text(html[pos:end])
        text = re.sub(r"books\.google\.com › books\s*", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        print(f"- {link}\n  {text[:700]}\n")
    if not seen:
        print("no results")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?")
    ap.add_argument("--books", help="Google Books full-text search query")
    ap.add_argument("--browser", action="store_true", help="render JavaScript (slower)")
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--raw", action="store_true", help="print raw HTML instead of text")
    args = ap.parse_args()

    if args.books:
        books_search(args.books)
        return
    if not args.url:
        sys.exit("give a url or --books")
    html, status = zyte_get(args.url, browser=args.browser)
    print(f"[status {status}] {args.url}\n")
    out = html if args.raw else html_to_text(html)
    print(out[: args.max_chars])
    if len(out) > args.max_chars:
        print(f"\n[... truncated, {len(out)} chars total; use --max-chars]")


if __name__ == "__main__":
    main()
