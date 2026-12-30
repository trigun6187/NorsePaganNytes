#!/usr/bin/env python3
"""Build the local Norse Paganism wiki from md/ into static HTML.

Rebuild with:
    uv run --with markdown python build_wiki.py
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
MD = ROOT / "md"
OUT = ROOT
ASSETS = OUT / "assets"

PAGES = [
    ("index", "Start Here"),
    ("beginner-notes", "Beginner Notes"),
    ("heathenry", "Heathenry Basics"),
    ("gods", "Gods & Powers"),
    ("cosmology", "Cosmology"),
    ("edda-guide", "Edda Guide"),
    ("voluspa", "Völuspá Deep Dive"),
    ("havamal", "Hávamál"),
    ("reading-plan", "Reading Plan"),
    ("practice", "Practice"),
    ("translations", "Translations"),
    ("pronunciation", "Pronunciation"),
    ("glossary", "Glossary"),
]

NAV_BY_SLUG = dict(PAGES)
SKIP_TAGS = {
    "a", "code", "pre", "h1", "h2", "h3", "h4", "summary", "script", "style",
}
ALIASES = {
    "urd": ["Urðr", "Urth"],
    "verdandi": ["Verðandi", "Verthandi"],
    "jotnar": ["Jötnar"],
    "jormungandr": ["Jörmungandr"],
    "nidhogg": ["Níðhöggr"],
    "brisingamen": ["Brísingamen"],
    "seidr": ["Seiðr"],
    "skadi": ["Skaði"],
    "hod": ["Höðr"],
    "asgard": ["Ásgarðr"],
}


def norm_key(text: str) -> str:
    text = text.replace("Æ", "Ae").replace("æ", "ae")
    text = text.replace("Ø", "O").replace("ø", "o")
    text = text.replace("Þ", "Th").replace("þ", "th")
    text = text.replace("Ð", "D").replace("ð", "d")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def slugify(text: str) -> str:
    return norm_key(text).replace(" ", "-")


def load_pronunciations() -> dict[str, dict[str, str]]:
    text = (MD / "pronunciation.md").read_text(encoding="utf-8")
    out: dict[str, dict[str, str]] = {}
    for line in text.splitlines():
        match = re.match(r"^\s*-\s+\*([^*]+)\*\s*=\s*\*\*([^*]+)\*\*", line)
        if match:
            out[norm_key(match.group(1))] = {
                "term": match.group(1).strip(),
                "pron": match.group(2).strip(),
            }
    return out


def load_glossary() -> list[dict[str, str]]:
    text = (MD / "glossary.md").read_text(encoding="utf-8")
    entries: list[dict[str, str]] = []
    for line in text.splitlines():
        match = re.match(r"^\*\*(.+?)\*\*:\s*(.+)$", line)
        if match:
            term = match.group(1).strip()
            entries.append({
                "term": term,
                "definition": match.group(2).strip(),
                "slug": slugify(term),
            })
    return entries


def make_auto_terms(
    entries: list[dict[str, str]],
    pronunciations: dict[str, dict[str, str]],
) -> tuple[re.Pattern[str], dict[str, dict[str, str]]]:
    lookup: dict[str, dict[str, str]] = {}
    aliases: list[str] = []
    for entry in entries:
        term = entry["term"]
        main = term.split(" (")[0].strip()
        pron = pronunciations.get(norm_key(main)) or pronunciations.get(norm_key(term))
        if not pron:
            continue
        info = {"slug": entry["slug"], "pron": pron["pron"]}
        names = {main, term, *ALIASES.get(norm_key(main), [])}
        for name in names:
            key = norm_key(name)
            if key not in lookup:
                lookup[key] = info
                aliases.append(name)
    aliases.sort(key=len, reverse=True)
    pattern = re.compile(
        r"(?<!\w)(?:" + "|".join(re.escape(x) for x in aliases) + r")(?!\w)",
        re.IGNORECASE,
    )
    return pattern, lookup


def linkify_html(
    body: str,
    pattern: re.Pattern[str],
    lookup: dict[str, dict[str, str]],
) -> str:
    parts = re.split(r"(<[^>]+>)", body)
    out: list[str] = []
    skip_stack: list[str] = []
    linked: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        info = lookup.get(norm_key(match.group(0)))
        if not info or info["slug"] in linked:
            return match.group(0)
        linked.add(info["slug"])
        pron = html.escape(info["pron"], quote=True)
        label = html.escape(
            f'{match.group(0)}, pronounced {info["pron"]}',
            quote=True,
        )
        return (
            f'<a class="gloss" href="glossary.html#{info["slug"]}" '
            f'data-pron="{pron}" aria-label="{label}">{match.group(0)}</a>'
        )

    for token in parts:
        if not token:
            continue
        if token.startswith("<"):
            out.append(token)
            tag_match = re.match(r"<\s*(/?)\s*([a-zA-Z0-9]+)", token)
            if tag_match:
                closing = tag_match.group(1) == "/"
                tag = tag_match.group(2).lower()
                if tag in SKIP_TAGS:
                    if closing:
                        if skip_stack:
                            skip_stack.pop()
                    elif not token.rstrip().endswith("/>"):
                        skip_stack.append(tag)
            continue
        if skip_stack:
            out.append(token)
        else:
            out.append(pattern.sub(replace, token))
    return "".join(out)


def render_glossary(
    entries: list[dict[str, str]],
    pronunciations: dict[str, dict[str, str]],
    page_texts: dict[str, str],
) -> str:
    inline = markdown.Markdown(extensions=["extra"])
    parts = [
        "<h1>Glossary</h1>",
        '<p>For a plain-English sound guide with more names, see '
        '<a href="pronunciation.html">Pronunciation</a>.</p>'
    ]
    for entry in entries:
        term = entry["term"]
        main = term.split(" (")[0].strip()
        pron = pronunciations.get(norm_key(main)) or pronunciations.get(norm_key(term))
        head = f'<span class="gloss-term">{html.escape(term)}</span>'
        if pron:
            head += f' <span class="gloss-pron">{html.escape(pron["pron"])}</span>'

        inline.reset()
        definition = inline.convert(entry["definition"])
        definition = re.sub(r"^<p>|</p>\s*$", "", definition, flags=re.S)

        counts = []
        for page_slug, page_text in page_texts.items():
            if page_slug in ("glossary", "pronunciation"):
                continue
            hits = len(re.findall(
                r"(?<!\w)" + re.escape(main) + r"(?!\w)",
                page_text,
                re.IGNORECASE,
            ))
            if hits:
                counts.append((hits, page_slug))
        counts.sort(key=lambda item: -item[0])
        see = ""
        if counts:
            links = " · ".join(
                f'<a href="{page_slug}.html">{html.escape(NAV_BY_SLUG[page_slug])}</a>'
                for _, page_slug in counts[:2]
            )
            see = f'<p class="gloss-links">Read more: {links}</p>'

        parts.append(
            f'<article class="gloss-entry" id="{entry["slug"]}">'
            f'<div class="gloss-head">{head}</div>'
            f'<p class="gloss-def">{definition}</p>'
            f'{see}</article>'
        )
    parts.append(
        '<p>Return to <a href="index.html">Start Here</a> or '
        '<a href="heathenry.html">Heathenry Basics</a>.</p>'
    )
    return "\n".join(parts)

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="dark">
  <meta name="theme-color" content="#1a242b">
  <meta name="description" content="A study wiki for Norse Heathenry, built from the Eddas, The Longship, and Resurrecting Heathenry.">
  <title>{title} · Norse Paganism Wiki</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%231a242b'/%3E%3Cpath d='M32 10 54 32 32 54 10 32Z' fill='none' stroke='%238cc0d4' stroke-width='4'/%3E%3Ccircle cx='32' cy='32' r='6' fill='%238cc0d4'/%3E%3C/svg%3E">
  <link rel="preload" href="assets/fonts/eb-garamond-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="assets/fonts/source-sans-3-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="assets/wiki.css">
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="index.html">
        <span class="brand-kicker">The Study Wiki</span>
        <span class="brand-name">Norse Paganism</span>
      </a>
      <div class="search-wrap">
        <label class="sr-only" for="search">Search the wiki</label>
        <input id="search" type="search" placeholder="Search the wiki..." autocomplete="off">
        <div id="results" class="results" hidden></div>
      </div>
    </div>
  </header>
  <div class="layout">
    <aside class="sidebar">
      <p class="sidebar-label">Contents</p>
      <nav aria-label="Wiki pages">
        <ul>
{nav}
        </ul>
      </nav>
      <p class="sidebar-note">Built from the four Edda editions linked on the Translations page and The Longship.</p>
    </aside>
    <main class="content">
{contents}
      <footer class="page-footer">
        <div class="pager">{pager}</div>
        <p class="footer-note">Study wiki. Text sources: Bellows 1923, Thorpe 1866, Bray 1908, Pettit 2023, and The Longship.</p>
      </footer>
    </main>
  </div>
  <script src="assets/search-data.js"></script>
  <script src="assets/wiki.js"></script>
</body>
</html>
"""


def first_h1(text: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else ""


def plain_text(rendered: str) -> str:
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", rendered, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def build() -> None:
    ASSETS.mkdir(exist_ok=True)
    md = markdown.Markdown(extensions=["extra", "sane_lists", "toc"])
    titles: dict[str, str] = {}
    rendered_pages: dict[str, str] = {}
    search: list[dict[str, str]] = []
    page_texts: dict[str, str] = {}
    pronunciations = load_pronunciations()
    glossary_entries = load_glossary()
    term_pattern, term_lookup = make_auto_terms(glossary_entries, pronunciations)

    for slug, nav in PAGES:
        source = (MD / f"{slug}.md").read_text(encoding="utf-8")
        md.reset()
        body = md.convert(source)
        titles[slug] = first_h1(source) or nav
        rendered_pages[slug] = body
        text = plain_text(body)
        page_texts[slug] = text
        search.append({
            "slug": slug,
            "title": titles[slug],
            "text": text[:12000],
        })

    rendered_pages["glossary"] = render_glossary(
        glossary_entries,
        pronunciations,
        page_texts,
    )

    nav_items = []
    for slug, nav in PAGES:
        active = ""
        if slug == "index":
            active = ""
        nav_items.append(f'<li><a href="{slug}.html">{html.escape(nav)}</a></li>')
    nav_html = "\n".join(nav_items)

    for i, (slug, nav) in enumerate(PAGES):
        body = rendered_pages[slug]
        if slug not in ("glossary", "pronunciation"):
            body = linkify_html(body, term_pattern, term_lookup)
        # Add a small in-page table of contents when the page is long enough.
        md.reset()
        source = (MD / f"{slug}.md").read_text(encoding="utf-8")
        md.convert(source)
        toc = md.toc
        if slug != "index" and source.count("\n## ") >= 4 and toc:
            body = f'<details class="toc"><summary>On this page</summary>{toc}</details>\n' + body

        pager = []
        if i > 0:
            prev_slug, prev_nav = PAGES[i - 1]
            pager.append(f'<a href="{prev_slug}.html">← {html.escape(prev_nav)}</a>')
        if i < len(PAGES) - 1:
            next_slug, next_nav = PAGES[i + 1]
            pager.append(f'<a href="{next_slug}.html">{html.escape(next_nav)} →</a>')
        pager_html = " ".join(pager)

        # Mark the active link in a copy of the nav for this page.
        active_item = f'<a href="{slug}.html" aria-current="page">{html.escape(nav)}</a>'
        page_nav = nav_html.replace(f'<a href="{slug}.html">{html.escape(nav)}</a>', active_item, 1)

        page = TEMPLATE.format(
            title=html.escape(nav),
            nav=page_nav,
            contents=body,
            pager=pager_html,
        )
        (OUT / f"{slug}.html").write_text(page, encoding="utf-8")

    (ASSETS / "search-data.js").write_text(
        "window.WIKI_SEARCH = " + json.dumps(search, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    print(f"Built {len(PAGES)} pages into {OUT}")


if __name__ == "__main__":
    build()
