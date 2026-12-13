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
# Google Analytics 4 measurement ID. Loaded only after the visitor accepts the cookie banner.
# Set to "" to remove analytics and the banner entirely.
GA_ID = "G-1LXT43RX9Y"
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


def analytics_html():
    return (SRC / "analytics.html").read_text().replace("{{ga_id}}", GA_ID)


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
        "analytics": analytics_html() if GA_ID else "",
    }.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def write(url_path, content):
    dest = OUT / url_path.lstrip("/") / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content)


def fmt_date(iso):
    return datetime.date.fromisoformat(iso).strftime("%B %-d, %Y")


LANG_LABELS = {"python": "Python", "bash": "Shell", "notebook": "Notebook cell", "conf": "Config"}
LEXERS = {"python": "python", "bash": "bash", "notebook": "bash", "conf": "ini"}


def shell_accents(code):
    """Colour the command name at the start of each shell line and any -flags (text outside tags only)."""
    code = re.sub(r'<span class="w">(\s*)</span>', r"\1", code)
    out = []
    for line in code.split("\n"):
        line = re.sub(r"^(\s*!?)((?:sudo\s+)?[A-Za-z_./][\w./-]*)", r'\1<span class="cmd">\2</span>', line)
        parts = re.split(r"(<[^>]+>)", line)
        parts = [p if p.startswith("<") else re.sub(r"(^|\s)(--?[A-Za-z][\w-]*)", r'\1<span class="flag">\2</span>', p) for p in parts]
        out.append("".join(parts))
    return "\n".join(out)


def highlight_code(body):
    """Wrap <pre><code class="language-x"> blocks with a header bar and Pygments highlighting.
    Falls back to plain (escaped) code if Pygments isn't installed."""
    try:
        from pygments import highlight
        from pygments.formatters import HtmlFormatter
        from pygments.lexers import get_lexer_by_name
    except ImportError:
        highlight = None

    def repl(m):
        lang, code = m.group(1) or "text", m.group(2)
        if highlight:
            src = html.unescape(code)
            code = highlight(src, get_lexer_by_name(LEXERS.get(lang, "text")), HtmlFormatter(nowrap=True)).rstrip("\n")
            if lang in ("bash", "notebook"):
                code = shell_accents(code)
        label = LANG_LABELS.get(lang, lang.title())
        return (f'<div class="code"><div class="code-bar"><span>{label}</span>'
                f'<button type="button" class="copy" aria-label="Copy code">Copy</button></div>'
                f'<pre><code>{code}</code></pre></div>')

    return re.sub(r'<pre><code(?: class="language-([\w-]+)")?>(.*?)</code></pre>', repl, body, flags=re.S)


def html_to_text(body):
    """Rough HTML -> Markdown-ish plain text, for llms-full.txt."""
    t = re.sub(r"<(script|style|svg|button)\b.*?</\1>", "", body, flags=re.S | re.I)
    t = re.sub(r'<p class="(?:no-print|print-only)".*?</p>', "", t, flags=re.S)
    t = re.sub(r"<img[^>]*>|<figure>|</figure>", "", t)
    t = re.sub(r"<figcaption>(.*?)</figcaption>", r"\n(Figure: \1)\n", t, flags=re.S)
    t = re.sub(r'<pre><code(?: class="language-([\w-]+)")?>(.*?)</code></pre>',
               lambda m: "\n```" + LEXERS.get(m.group(1) or "", "") + "\n" + m.group(2) + "\n```\n", t, flags=re.S)
    for n in range(1, 5):
        t = re.sub(rf"<h{n}[^>]*>(.*?)</h{n}>", lambda m, n=n: "\n\n" + "#" * (n + 1) + " " + m.group(1) + "\n", t, flags=re.S)
    t = re.sub(r'<a [^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', r"[\2](\1)", t, flags=re.S)
    t = re.sub(r'<a [^>]*href="(/[^"]*)"[^>]*>(.*?)</a>', lambda m: f"[{m.group(2)}]({SITE_URL}{m.group(1)})", t, flags=re.S)
    t = re.sub(r"<li[^>]*>", "\n- ", t)
    t = re.sub(r"<(?:strong|b)>(.*?)</(?:strong|b)>", r"**\1**", t, flags=re.S)
    t = re.sub(r"<(?:em|i)>(.*?)</(?:em|i)>", r"*\1*", t, flags=re.S)
    t = re.sub(r"</(?:p|div|ul|ol|dl|section|header|article|dd)>|<br\s*/?>", "\n", t)
    t = re.sub(r"<dt>(.*?)</dt>", r"\n**\1**: ", t, flags=re.S)
    t = re.sub(r"<span class=\"when\">(.*?)</span>", r" (\1)", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def write_llms_files(pages, posts):
    """llms.txt (index for AI tools, see llmstxt.org) and llms-full.txt (all content)."""
    articles = "\n".join(f'- [{m["title"]}]({SITE_URL}{m["path"]}): {m.get("description", "")}' for m, _ in posts)
    index = (SRC / "llms.txt").read_text().replace("{{site}}", SITE_URL).replace("{{articles}}", articles)
    (OUT / "llms.txt").write_text(index)

    order = ["/", "/research/", "/publications/", "/cv/", "/resume/"]
    parts = [index, "\n\n---\n\n# Full site content\n"]
    for path in order:
        meta, body = pages[path]
        parts.append(f"\n\n---\n\n# {meta['title']}\nSource: {SITE_URL}{path}\n\n{html_to_text(body)}\n")
    for m, body in posts:
        by = f"\nAuthors: {m['authors']}" if m.get("authors") else ""
        parts.append(f"\n\n---\n\n# {m['title']}\nSource: {SITE_URL}{m['path']}\nPublished: {m['date']}{by}\n\n{html_to_text(body)}\n")
    (OUT / "llms-full.txt").write_text("".join(parts))


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT)

    # Posts
    posts = []
    for f in sorted((SRC / "posts").glob("*.html")):
        meta, body = read_page(f)
        posts.append((meta, body))
        authors = f'<span> · {html.escape(meta["authors"])}</span>' if meta.get("authors") else ""
        page = f"""<a class="backlink" href="/articles/">&larr; All articles</a>
<header class="article-head">
  <h1>{html.escape(meta["title"])}</h1>
  <p class="meta"><time datetime="{meta["date"]}">{fmt_date(meta["date"])}</time>{authors}</p>
</header>
<article class="article">
{highlight_code(body)}
</article>"""
        write(meta["path"], render(meta, page, meta["path"]))
    posts.sort(key=lambda p: p[0]["date"], reverse=True)

    note_items = "\n".join(
        f'<li><a class="thumb" href="{m["path"]}" tabindex="-1" aria-hidden="true">'
        f'<img src="{m["image"]}" alt="" loading="lazy"></a><div>'
        f'<time datetime="{m["date"]}">{fmt_date(m["date"])}'
        f'{" · " + html.escape(m["context"]) if m.get("context") else ""}</time>'
        f'<a class="t" href="{m["path"]}">{html.escape(m["title"])}</a>'
        f'<p>{html.escape(m.get("description", ""))}</p></div></li>' for m, _ in posts)

    # Pages
    pages = {}
    for f in sorted((SRC / "pages").glob("*.html")):
        meta, body = read_page(f)
        body = body.replace("{{notes_list}}", note_items)
        pages[meta["path"]] = (meta, body)
        write(meta["path"], render(meta, body, meta["path"]))

    write_llms_files(pages, posts)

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
    urls = [p for p, _ in NAV] + [m["path"] for m, _ in posts]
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
