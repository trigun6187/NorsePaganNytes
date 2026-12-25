#!/usr/bin/env python3
"""Build the local Norse Paganism wiki from md/ into static HTML.

Rebuild with:
    uv run --with markdown python build_wiki.py
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
MD = ROOT / "md"
OUT = ROOT
ASSETS = OUT / "assets"

PAGES = [
    ("index", "Start Here"),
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

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <meta name="theme-color" content="#eef1f2">
  <meta name="description" content="A study wiki for Norse Heathenry, built from the Eddas and The Longship.">
  <title>{title} · Norse Paganism Wiki</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%23eef1f2'/%3E%3Cpath d='M32 10 54 32 32 54 10 32Z' fill='none' stroke='%232b5d7a' stroke-width='4'/%3E%3Ccircle cx='32' cy='32' r='6' fill='%232b5d7a'/%3E%3C/svg%3E">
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

    for slug, nav in PAGES:
        source = (MD / f"{slug}.md").read_text(encoding="utf-8")
        md.reset()
        body = md.convert(source)
        titles[slug] = first_h1(source) or nav
        rendered_pages[slug] = body
        search.append({
            "slug": slug,
            "title": titles[slug],
            "text": plain_text(body)[:12000],
        })

    nav_items = []
    for slug, nav in PAGES:
        active = ""
        if slug == "index":
            active = ""
        nav_items.append(f'<li><a href="{slug}.html">{html.escape(nav)}</a></li>')
    nav_html = "\n".join(nav_items)

    for i, (slug, nav) in enumerate(PAGES):
        body = rendered_pages[slug]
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
