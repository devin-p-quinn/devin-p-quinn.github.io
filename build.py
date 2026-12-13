#!/usr/bin/env python3
"""Build the static site into docs/ (served by GitHub Pages).

    python3 build.py            # build once
    python3 build.py --serve    # build, then preview at http://localhost:8000

Content lives in src/pages/*.html and src/posts/*.html. Each file starts with a
JSON metadata block inside an HTML comment, followed by the page body.
Static files (CSS, images, PDFs, CNAME) live in static/ and are copied as-is.
"""
import datetime, html, json, re, shutil, sys
from pathlib import Path

SITE_URL = "https://www.devin-quinn.com"
ROOT = Path(__file__).parent
SRC, STATIC, OUT = ROOT / "src", ROOT / "static", ROOT / "docs"

NAV = [("/", "Home"), ("/research/", "Research"), ("/publications/", "Publications"),
       ("/cv/", "CV"), ("/resume/", "Resume"),
       ("/articles/", "Articles")]

# Old WordPress URLs -> new pages (keeps inbound links working)
REDIRECTS = {"/about/": "/cv/", "/projects/": "/research/", "/contact/": "/#contact"}

LAYOUT = (SRC / "layout.html").read_text()


def read_page(path):
    text = path.read_text()
    m = re.match(r"\s*<!--(.*?)-->\s*", text, re.S)
    if not m:
        sys.exit(f"{path}: missing metadata comment")
    return json.loads(m.group(1)), text[m.end():]


def nav_html(current):
    items = []
    for href, label in NAV:
        active = current == href or (href == "/articles/" and re.match(r"/20\d\d/", current))
        items.append(f'<a href="{href}"{" aria-current=page" if active else ""}>{label}</a>')
    return "\n      ".join(items)


def render(meta, body, current):
    title = meta["title"]
    page_title = "Devin Quinn" if current == "/" else f"{title} · Devin Quinn"
    if meta.get("page_title"):
        page_title = meta["page_title"]
    out = LAYOUT
    for k, v in {
        "page_title": html.escape(page_title),
        "description": html.escape(meta.get("description", "")),
        "canonical": SITE_URL + current,
        "site_url": SITE_URL,
        "og_type": "article" if "date" in meta else "website",
        "head_extra": meta.get("head_extra", ""),
        "nav": nav_html(current),
        "year": str(datetime.date.today().year),
        "content": body,
    }.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def write(url_path, content):
    dest = OUT / url_path.lstrip("/") / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content)


def fmt_date(iso):
    return datetime.date.fromisoformat(iso).strftime("%B %-d, %Y")


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT)

    # Posts
    posts = []
    for f in sorted((SRC / "posts").glob("*.html")):
        meta, body = read_page(f)
        posts.append(meta)
        authors = f'<span> · {html.escape(meta["authors"])}</span>' if meta.get("authors") else ""
        page = f"""<a class="backlink" href="/articles/">&larr; All articles</a>
<header class="article-head">
  <h1>{html.escape(meta["title"])}</h1>
  <p class="meta"><time datetime="{meta["date"]}">{fmt_date(meta["date"])}</time>{authors}</p>
</header>
<article class="article">
{body}
</article>"""
        write(meta["path"], render(meta, page, meta["path"]))
    posts.sort(key=lambda m: m["date"], reverse=True)

    note_items = "\n".join(
        f'<li><a class="thumb" href="{m["path"]}" tabindex="-1" aria-hidden="true">'
        f'<img src="{m["image"]}" alt="" loading="lazy"></a><div>'
        f'<time datetime="{m["date"]}">{fmt_date(m["date"])}'
        f'{" · " + html.escape(m["context"]) if m.get("context") else ""}</time>'
        f'<a class="t" href="{m["path"]}">{html.escape(m["title"])}</a>'
        f'<p>{html.escape(m.get("description", ""))}</p></div></li>' for m in posts)

    # Pages
    for f in sorted((SRC / "pages").glob("*.html")):
        meta, body = read_page(f)
        body = body.replace("{{notes_list}}", note_items)
        write(meta["path"], render(meta, body, meta["path"]))

    # Redirect stubs for old WordPress URLs
    for old, new in REDIRECTS.items():
        write(old, f'<!doctype html><meta charset="utf-8"><title>Redirecting…</title>'
                   f'<link rel="canonical" href="{SITE_URL}{new}">'
                   f'<meta http-equiv="refresh" content="0; url={new}">'
                   f'<p>This page has moved to <a href="{new}">{new}</a>.</p>')

    # 404 page (GitHub Pages serves /404.html)
    (OUT / "404.html").write_text(render(
        {"title": "Page not found", "description": "Page not found."},
        '<div class="prose"><h1>Page not found</h1><p>That page doesn\'t exist. '
        'Try the <a href="/">home page</a> or the <a href="/articles/">articles index</a>.</p></div>',
        "/404"))

    # sitemap.xml + robots.txt
    urls = [p for p, _ in NAV] + [m["path"] for m in posts]
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{SITE_URL}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    print(f"Built {len(posts)} posts and {len(list((SRC / 'pages').glob('*.html')))} pages into {OUT}/")


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        import functools, http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
        print("Serving on http://localhost:8000  (Ctrl+C to stop)")
        http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler).serve_forever()
