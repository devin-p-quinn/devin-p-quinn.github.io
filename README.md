# devin-quinn.com

Personal academic website, served by GitHub Pages from the `docs/` folder.

## Editing

| What | Where |
|---|---|
| Home, Research, Publications, CV, Resume, Articles index | `src/pages/*.html` |
| Articles | `src/posts/*.html` |
| Header, footer, `<head>` | `src/layout.html` |
| Nav items, old-URL redirects | `build.py` (`NAV`, `REDIRECTS`) |
| Styles, images, PDFs, CNAME | `static/` |
| AI-tool summary (`/llms.txt`) | `src/llms.txt` — the article list and `/llms-full.txt` are generated |

Each source file starts with a JSON metadata comment (`title`, `path`, `description`; posts also need `date`, and can set `authors`).

To add an article, copy an existing file in `src/posts/`, change its metadata (pick a new `path`, such as `/2027/01/15/my-post/`), and write the body in plain HTML.

## Build and preview

Python 3 only, with no dependencies:

```sh
python3 build.py --serve     # rebuilds docs/ and serves http://localhost:8000
```

Commit both `src/` and the regenerated `docs/` folder, then push. GitHub Pages publishes within about a minute.

The CV and Resume pages have a print stylesheet: open `/cv/` or `/resume/` and use **Save as PDF** to get a clean one-column PDF.

## Private files

`*.docx` is git-ignored on purpose. The source CV and resume contain phone numbers and references' contact details, so don't commit them.
