#!/usr/bin/env python3
"""Atom hírfolyam: a Hírek és a Játék frissítései bejegyzéseiből.

Bemenet:  src/content/docs/hirek/*.md, src/content/docs/frissitesek/*.md (frontmatter)
Kimenet:  public/feed.xml (Atom 1.0)

Használat:
    python tools/build_feed.py
"""

from __future__ import annotations

import glob
import os
import re
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "src", "content", "docs")
OUT = os.path.join(ROOT, "public", "feed.xml")

SITE = "https://dsowiki.hu"
TITLE = "Heredúr – Drakensang Online magyar wiki"
SUBTITLE = "Hírek, játékfrissítések és útmutatók a Drakensang Online magyar közösségének."
MAX_ENTRIES = 40

# (mappa, URL-előtag, kategória)
SOURCES = [
    ("hirek", "/hirek/", "Hírek"),
    ("frissitesek", "/frissitesek/", "Játék frissítései"),
]


def parse_frontmatter(text: str) -> dict[str, str]:
    """Az első `---` blokk egyszerű kulcs-érték párjai."""
    match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not match:
        return {}
    out: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line or line.startswith((" ", "\t", "-")):
            continue
        key, _, value = line.partition(":")
        value = value.strip().strip('"').strip("'")
        if key.strip() and value:
            out[key.strip()] = value
    return out


def collect() -> list[dict]:
    entries: list[dict] = []
    for folder, prefix, category in SOURCES:
        for path in sorted(glob.glob(os.path.join(DOCS, folder, "*.md*"))):
            name = os.path.basename(path)
            if name.startswith("index."):
                continue
            with open(path, encoding="utf-8") as handle:
                meta = parse_frontmatter(handle.read())
            date = (meta.get("datum") or meta.get("frissitve") or "").strip()
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
                continue
            slug = os.path.splitext(name)[0]
            entries.append(
                {
                    "title": meta.get("title", slug),
                    "summary": meta.get("description", ""),
                    "date": date,
                    "url": f"{SITE}{prefix}{slug}/",
                    "category": category,
                    "id": f"{SITE}{prefix}{slug}/",
                }
            )
    entries.sort(key=lambda entry: (entry["date"], entry["url"]), reverse=True)
    return entries[:MAX_ENTRIES]


def render(entries: list[dict]) -> str:
    updated = entries[0]["date"] if entries else "2026-01-01"
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        f"  <title>{escape(TITLE)}</title>",
        f"  <subtitle>{escape(SUBTITLE)}</subtitle>",
        f'  <link href="{SITE}/feed.xml" rel="self" type="application/atom+xml"/>',
        f'  <link href="{SITE}/" rel="alternate" type="text/html"/>',
        f"  <id>{SITE}/</id>",
        f"  <updated>{updated}T00:00:00Z</updated>",
        "  <author><name>Heredúr szerkesztői</name></author>",
        "  <language>hu</language>",
    ]
    for entry in entries:
        lines += [
            "  <entry>",
            f"    <title>{escape(entry['title'])}</title>",
            f'    <link href="{entry["url"]}" rel="alternate" type="text/html"/>',
            f"    <id>{entry['id']}</id>",
            f"    <updated>{entry['date']}T00:00:00Z</updated>",
            f"    <category term=\"{escape(entry['category'])}\"/>",
        ]
        if entry["summary"]:
            lines.append(f"    <summary>{escape(entry['summary'])}</summary>")
        lines.append("  </entry>")
    lines.append("</feed>")
    return "\n".join(lines) + "\n"


def main() -> int:
    entries = collect()
    content = render(entries)
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as handle:
            if handle.read() == content:
                print(f"  feed.xml: nincs változás ({len(entries)} bejegyzés)")
                return 0
    with open(OUT, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    print(f"  feed.xml: {len(entries)} bejegyzés kiírva ({OUT})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
