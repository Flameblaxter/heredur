#!/usr/bin/env python3
"""Esemény-oldalak generálása a kliensből származó adatokból.

A `public/data/esemenyek/families.json` (a build_event_data.py kimenete) alapján
létrehozza a `src/content/docs/eventek/<slug>.md` oldalakat. A megjelenítést a
MarkdownContent override + EventTemplate.astro végzi az `eventId` frontmatter alapján.

Szabályok:
  * csak a „jelenlegi, látható” események kapnak oldalt (nem régi/legacy, nem rejtett
    SILENT); a Tél ünnepe (Winter Solstice) eseményei egy közös családot alkotnak;
  * egy család (azonos című változatok) = egy oldal; a legtartalmasabb változat az
    `eventId`, a többi a „Változatok” szakaszban jelenik meg;
  * ha egy eseményhez már van kézzel szerkesztett oldal (pl. Esszenciák sivataga,
    A tél ünnepe), azt nem írja felül – ott a kézi törzs mellé a sablon teszi be a
    kliens-adatokat (`eventId` alapján);
  * a generált oldalak (frontmatter: `generated: true`, vagy a pages.json szerint
    generáltak) frissülnek, de a **kézzel hozzáadott tartalom megmarad**: a Markdown
    törzs és a nem kezelt frontmatter-mezők (pl. kezdet, vege, helyszin, jutalom,
    saját címkék) érintetlenül maradnak; csak a generált mezők (title, description,
    eventId, sorrend, aliasok, sidebar) frissülnek az adatokból;
  * az elavult generált oldalakat törli.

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
from build_class_data import stable_generated  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENT_DATA_DIR = os.path.join(OUT_ROOT, "esemenyek")
PAGES_DIR = os.path.join(ROOT, "src", "content", "docs", "eventek")

# Kézi oldal, amelyhez nincs generált család (a Tél ünnepe a fórum-naptárban
# „Winter Solstice” néven szerepel).
MANUAL_FAMILY_BY_SLUG = {
    "teli-fesztival": "tel-unnepe",
}

# A generátor által kezelt frontmatter-mezők: ezek frissülnek az adatokból.
MANAGED_KEYS = ("title", "description", "tipus", "eventId", "sorrend", "aliasok")

FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---", re.S)


def parse_scalar(value: str):
    """YAML skalár értelmezése: idézőjeles szöveg, logikai érték, szám."""
    text = (value or "").strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        try:
            return json.loads(text)
        except ValueError:
            return text[1:-1]
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1]
    if text.lower() in ("true", "false"):
        return text.lower() == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Frontmatter és törzs szétválasztása (skalár, lista, egy szintű leképezés)."""
    text = text.lstrip("\ufeff")
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    body = text[match.end() :]
    data: dict = {}
    pending = None
    for raw in match.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        list_item = re.match(r"^\s+-\s+(.*)$", raw)
        nested = re.match(r"^\s+([A-Za-z0-9_-]+):\s*(.*)$", raw)
        kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", raw)
        if list_item and pending:
            if not isinstance(data.get(pending), list):
                data[pending] = []
            data[pending].append(parse_scalar(list_item.group(1)))
            continue
        if nested and pending:
            if not isinstance(data.get(pending), dict):
                data[pending] = {}
            data[pending][nested.group(1)] = parse_scalar(nested.group(2))
            continue
        if kv:
            key, value = kv.group(1), kv.group(2).strip()
            if value == "":
                data[key] = None
                pending = key
            else:
                data[key] = parse_scalar(value)
                pending = None
    data = {key: value for key, value in data.items() if value is not None}
    return data, body


def quoted(value: str) -> str:
    """YAML-biztos, dupla idézőjeles szöveg."""
    return json.dumps(str(value), ensure_ascii=False)


PLAIN_SAFE_RE = re.compile(r"^[A-Za-z0-9_./-]+$")
RESERVED_SCALARS = {"true", "false", "null", "yes", "no", "on", "off", "~"}


def yaml_scalar(value: str) -> str:
    """Szöveg YAML-reprezentációja: egyszerű érték idézőjel nélkül, minden más idézőjelben."""
    text = str(value)
    if (
        PLAIN_SAFE_RE.match(text)
        and text.lower() not in RESERVED_SCALARS
        and not re.fullmatch(r"-?\d+(\.\d+)?", text)
        and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text)
    ):
        return text
    return quoted(text)


def render_page(meta: dict, body: str = "") -> str:
    """Frontmatter + (megőrzött) törzs kiírása."""
    lines = ["---"]
    for key, value in meta.items():
        if value is None:
            continue
        if isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        elif isinstance(value, int):
            lines.append(f"{key}: {value}")
        elif isinstance(value, list):
            if not value:
                continue
            lines.append(f"{key}:")
            lines.extend(f"  - {yaml_scalar(item)}" for item in value)
        elif isinstance(value, dict):
            if not value:
                continue
            lines.append(f"{key}:")
            for sub_key, sub_value in value.items():
                if isinstance(sub_value, bool):
                    rendered = "true" if sub_value else "false"
                elif isinstance(sub_value, int):
                    rendered = str(sub_value)
                else:
                    rendered = yaml_scalar(sub_value)
                lines.append(f"  {sub_key}: {rendered}")
        else:
            lines.append(f"{key}: {yaml_scalar(value)}")
    lines.append("---")
    text = "\n".join(lines) + "\n"
    body_text = (body or "").strip()
    if body_text:
        text += "\n" + body_text + "\n"
    return text


def build_frontmatter(family: dict, existing: dict | None = None) -> dict:
    """A generált oldal frontmattere: kezelt mezők az adatokból, a többi megőrizve."""
    existing = existing or {}
    meta: dict = {"title": family["name"]}
    if family.get("summary"):
        meta["description"] = family["summary"]
    meta["tipus"] = "event"
    meta["eventId"] = family["primaryId"]
    meta["sorrend"] = family["sorrend"]
    aliases = [alias for alias in (family.get("nameEn"),) if alias and alias != family["name"]]
    if aliases:
        meta["aliasok"] = aliases
    # A felhasználó által hozzáadott mezők (kezdet, vege, helyszin, jutalom, allapot…) megmaradnak.
    for key, value in existing.items():
        if key in MANAGED_KEYS or key in ("cimkek", "sidebar", "generated"):
            continue
        meta[key] = value
    tags = existing.get("cimkek")
    meta["cimkek"] = list(tags) if isinstance(tags, list) and tags else ["event"]
    meta["sidebar"] = {"hidden": True}
    meta["generated"] = True
    return meta


def main() -> int:
    families_path = os.path.join(EVENT_DATA_DIR, "families.json")
    if not os.path.exists(families_path):
        raise SystemExit(f"hiányzó adatfájl: {families_path} (futtasd a build_event_data.py-t)")
    with open(families_path, encoding="utf-8") as fh:
        families = json.load(fh).get("families", [])

    os.makedirs(PAGES_DIR, exist_ok=True)

    # Előző generálási nyilvántartás: mely oldalakat generálta ez a script.
    previous_pages: dict = {}
    pages_path = os.path.join(EVENT_DATA_DIR, "pages.json")
    if os.path.exists(pages_path):
        try:
            with open(pages_path, encoding="utf-8") as fh:
                previous_pages = json.load(fh).get("pages", {})
        except (OSError, ValueError):
            previous_pages = {}

    # Meglévő oldalak: kézi (érintetlen) és generált (frissül, a törzse megmarad).
    manual_event_ids: set[str] = set()
    manual_slugs: set[str] = set()
    manual_meta: dict[str, dict] = {}
    generated_files: dict[str, dict] = {}
    for path in glob.glob(os.path.join(PAGES_DIR, "*.md")) + glob.glob(
        os.path.join(PAGES_DIR, "*.mdx")
    ):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        with open(path, encoding="utf-8") as fh:
            meta, body = parse_frontmatter(fh.read())
        is_generated = meta.get("generated") is True or (
            previous_pages.get(slug, {}).get("manual") is False
        )
        if meta.get("generated") is False:
            is_generated = False
        if is_generated:
            generated_files[slug] = {"meta": meta, "body": body}
            continue
        manual_slugs.add(slug)
        manual_meta[slug] = meta
        if meta.get("eventId"):
            manual_event_ids.add(str(meta["eventId"]).strip().lower())


    written: list[str] = []
    written_families: dict[str, dict] = {}
    skipped: list[str] = []
    kept_slugs: set[str] = set()
    updated_bodies: list[str] = []

    for family in families:
        ids = [str(item).lower() for item in family.get("ids", [])]
        primary_id = str(family["primaryId"]).lower()
        if primary_id in manual_event_ids or any(item in manual_event_ids for item in ids):
            skipped.append(f"{family['name']} (kézi oldal)")
            continue

        slug = slugify(family["name"])
        candidate = slug
        counter = 2
        while candidate in manual_slugs or candidate in written:
            candidate = f"{slug}-{counter}"
            counter += 1
        slug = candidate

        path = os.path.join(PAGES_DIR, f"{slug}.md")
        existing = generated_files.get(slug, {})
        meta = build_frontmatter(family, existing.get("meta"))
        body = existing.get("body", "")
        if body.strip():
            updated_bodies.append(slug)
        content = render_page(meta, body)
        existing_text = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                existing_text = fh.read()
        if existing_text != content:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
        written.append(slug)
        written_families[slug] = family
        kept_slugs.add(slug)

    removed: list[str] = []
    for slug in sorted(set(generated_files) - kept_slugs):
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
    pages_payload = stable_generated(pages_payload, pages_path)
    with open(pages_path, "w", encoding="utf-8") as fh:
        json.dump(pages_payload, fh, ensure_ascii=False, separators=(",", ":"))

    print(f"== Eseményoldalak\n  {len(written)} oldal ({len(skipped)} kihagyva kézi oldal miatt)")
    for entry in skipped:
        print(f"    kihagyva: {entry}")
    if updated_bodies:
        print(f"  megőrzött kézi törzs: {', '.join(updated_bodies)}")
    if removed:
        print(f"  törölt elavult oldalak: {', '.join(removed)}")
    print(f"kimenet: {PAGES_DIR} (+ {pages_path})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
