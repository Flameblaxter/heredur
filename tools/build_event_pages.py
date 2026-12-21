#!/usr/bin/env python3
"""Esemény-oldalak generálása a kliensből származó adatokból.

A `public/data/esemenyek/families.json` (a build_event_data.py kimenete) alapján
létrehozza a `src/content/docs/eventek/<slug>.md` oldalakat. A megjelenítést a
MarkdownContent override + EventTemplate.astro végzi az `eventId` frontmatter alapján.

Szabályok:
  * csak a „jelenlegi, látható” események kapnak oldalt (nem régi/legacy, nem rejtett
    SILENT, és nincs kizárva a Tél ünnepe család);
  * egy család (azonos című változatok) = egy oldal; a legtartalmasabb változat az
    `eventId`, a többi a „Változatok” szakaszban jelenik meg;
  * ha egy eseményhez már van kézzel szerkesztett oldal (pl. Esszenciák sivataga),
    azt nem írja felül;
  * a korábban generált (frontmatter: `generated: true`) oldalakat frissíti, az
    elavultakat törli.

Használat:
    python tools/build_event_data.py
    python tools/build_event_pages.py
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_world_data import OUT_ROOT, slugify  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENT_DATA_DIR = os.path.join(OUT_ROOT, "esemenyek")
PAGES_DIR = os.path.join(ROOT, "src", "content", "docs", "eventek")

# Kézi oldal, amelyhez nincs generált család (a Tél ünnepe a fórum-naptárban
# „Winter Solstice” néven szerepel).
MANUAL_FAMILY_BY_SLUG = {
    "teli-fesztival": "tel-unnepe",
}

FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---", re.S)
KV_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")


def parse_frontmatter(text: str) -> dict[str, str]:
    """Egyszerű frontmatter-olvasó (a skalár kulcsokra: title, eventId, generated, kezdet)."""
    match = FRONTMATTER_RE.match(text)
    data: dict[str, str] = {}
    if not match:
        return data
    for raw in match.group(1).splitlines():
        kv = KV_RE.match(raw.strip())
        if not kv:
            continue
        key, value = kv.group(1), kv.group(2).strip()
        if value.startswith(('"', "'")) and value.endswith(('"', "'")) and len(value) >= 2:
            value = value[1:-1]
        data[key] = value
    return data


def quoted(value: str) -> str:
    """YAML-biztos, dupla idézőjeles szöveg."""
    return json.dumps(str(value), ensure_ascii=False)


def page_content(family: dict) -> str:
    """Egy generált eseményoldal tartalma (frontmatter; a törzs üres)."""
    lines = ["---", f"title: {quoted(family['name'])}"]
    if family.get("summary"):
        lines.append(f"description: {quoted(family['summary'])}")
    lines.append("tipus: event")
    lines.append(f"eventId: {family['primaryId']}")
    lines.append(f"sorrend: {family['sorrend']}")
    aliases = [alias for alias in (family.get("nameEn"),) if alias and alias != family["name"]]
    if aliases:
        lines.append("aliasok:")
        lines.extend(f"  - {quoted(alias)}" for alias in aliases)
    lines.append("cimkek:")
    lines.append("  - event")
    lines.append("sidebar:")
    lines.append("  hidden: true")
    lines.append("generated: true")
    lines.append("---")
    return "\n".join(lines) + "\n"


def main() -> int:
    families_path = os.path.join(EVENT_DATA_DIR, "families.json")
    if not os.path.exists(families_path):
        raise SystemExit(f"hiányzó adatfájl: {families_path} (futtasd a build_event_data.py-t)")
    with open(families_path, encoding="utf-8") as fh:
        families = json.load(fh).get("families", [])

    os.makedirs(PAGES_DIR, exist_ok=True)

    # Meglévő oldalak: kézi (eventId vagy cím alapján) és generált (generated: true).
    manual_event_ids: set[str] = set()
    manual_slugs: set[str] = set()
    manual_meta: dict[str, dict] = {}
    generated_slugs: set[str] = set()
    for path in glob.glob(os.path.join(PAGES_DIR, "*.md")) + glob.glob(
        os.path.join(PAGES_DIR, "*.mdx")
    ):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        with open(path, encoding="utf-8") as fh:
            meta = parse_frontmatter(fh.read())
        if meta.get("generated", "").lower() == "true":
            generated_slugs.add(slug)
            continue
        manual_slugs.add(slug)
        manual_meta[slug] = meta
        if meta.get("eventId"):
            manual_event_ids.add(meta["eventId"].strip().lower())

    written: list[str] = []
    written_families: dict[str, dict] = {}
    skipped: list[str] = []
    kept_slugs: set[str] = set()

    for family in families:
        ids = [str(item).lower() for item in family.get("ids", [])]
        primary_id = str(family["primaryId"]).lower()
        if primary_id in manual_event_ids or any(item in manual_event_ids for item in ids):
            skipped.append(f"{family['name']} (kézi oldal)")
            continue

        slug = slugify(family["name"])
        candidate = slug
        counter = 2
        while candidate in manual_slugs or (candidate in written):
            candidate = f"{slug}-{counter}"
            counter += 1
        slug = candidate

        path = os.path.join(PAGES_DIR, f"{slug}.md")
        content = page_content(family)
        existing = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                existing = fh.read()
        if existing != content:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
        written.append(slug)
        written_families[slug] = family
        kept_slugs.add(slug)

    removed: list[str] = []
    for slug in sorted(generated_slugs - kept_slugs):
        for ext in (".md", ".mdx"):
            path = os.path.join(PAGES_DIR, f"{slug}{ext}")
            if os.path.exists(path):
                os.remove(path)
                removed.append(slug)

    # Oldal -> esemény-család megfeleltetés (a naptárhoz és az oldalsávhoz).
    event_to_family: dict[str, str] = {}
    for family in families:
        for item in family.get("ids", []):
            event_to_family[str(item).lower()] = family["key"]

    pages: dict[str, dict] = {}
    for slug, family in written_families.items():
        pages[slug] = {"family": family["key"], "title": family["name"], "manual": False}
    for slug, meta in sorted(manual_meta.items()):
        event_id = str(meta.get("eventId", "")).strip().lower()
        family_key = event_to_family.get(event_id) or MANUAL_FAMILY_BY_SLUG.get(slug, "")
        pages[slug] = {
            "family": family_key,
            "title": meta.get("title") or slug,
            "manual": True,
        }

    pages_payload = {
        "generated": dt.date.today().isoformat(),
        "pages": pages,
    }
    with open(os.path.join(EVENT_DATA_DIR, "pages.json"), "w", encoding="utf-8") as fh:
        json.dump(pages_payload, fh, ensure_ascii=False, separators=(",", ":"))

    print(f"== Eseményoldalak\n  {len(written)} oldal ({len(skipped)} kihagyva kézi oldal miatt)")
    for entry in skipped:
        print(f"    kihagyva: {entry}")
    if removed:
        print(f"  törölt elavult oldalak: {', '.join(removed)}")
    print(f"kimenet: {PAGES_DIR} (+ {os.path.join(EVENT_DATA_DIR, 'pages.json')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
