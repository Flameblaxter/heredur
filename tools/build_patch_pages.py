#!/usr/bin/env python3
"""A fórum-frissítésekből (patchnotes, karbantartás) Frissítések-oldalak generálása.

Bemenet:
    public/data/frissitesek/forum.json         – az angol eredeti (fetch_patch_notes.py)
    public/data/frissitesek/translations.json  – a magyar fordítások (translate_patch_notes.py)
Kimenet:
    src/content/docs/frissitesek/<slug>.md     – egy bejegyzés oldala magyar szöveggel
                                                  (ha még nincs fordítás: angol szöveggel)

A kézzel írt oldalakat (pl. `2026-decemberi-frissites.md`) nem érinti; a korábban
generált, már nem létező bejegyzések oldalait törli.

Használat:
    python tools/build_patch_pages.py
"""

from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "public", "data", "frissitesek")
PAGES_DIR = os.path.join(ROOT, "src", "content", "docs", "frissitesek")
FORUM_PATH = os.path.join(DATA_DIR, "forum.json")
TRANSLATIONS_PATH = os.path.join(DATA_DIR, "translations.json")

KIND_LABELS = {
    "patch": "patchnotes",
    "release": "kiadas",
    "maintenance": "karbantartas",
    "content": "tartalom",
}

FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---", re.S)


def load_json(path: str, fallback):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return fallback


def quoted(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def is_generated(path: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            match = FRONTMATTER_RE.match(fh.read())
    except OSError:
        return False
    return bool(match and re.search(r"^generated:\s*true\s*$", match.group(1), re.M))


def page_content(thread: dict, translation: dict | None) -> str:
    """Egy Frissítés-oldal tartalma (frontmatter + törzs)."""
    english_title = thread.get("title", "")
    title = (translation or {}).get("title") or english_title
    description = (translation or {}).get("description") or ""
    if not description:
        description = re.sub(r"\s+", " ", thread.get("body", ""))[:160].strip()
    kind_label = KIND_LABELS.get(thread.get("kind", ""), "frissites")

    lines = ["---", f"title: {quoted(title)}"]
    if description:
        lines.append(f"description: {quoted(description)}")
    if thread.get("date"):
        lines.append(f"datum: {quoted(thread['date'])}")
    if thread.get("version"):
        lines.append(f"verzio: {quoted(thread['version'])}")
    lines.append("cimkek:")
    lines.append("  - frissites")
    lines.append("  - forum")
    lines.append(f"  - {kind_label}")
    lines.append("tipus: frissites")
    if thread.get("url"):
        lines.append(f"forras: {quoted(thread['url'])}")
    lines.append("sidebar:")
    lines.append("  hidden: true")
    lines.append("generated: true")
    lines.append("---")

    body_lines = [""]
    if translation and translation.get("body"):
        body_lines.append(translation["body"].strip())
    else:
        body_lines.append(
            "> Ehhez a bejegyzéshez még nincs magyar fordítás – az eredeti angol szöveg látható."
        )
        body_lines.append("")
        body_lines.append(thread.get("body", "").strip())
    body_lines.append("")
    body_lines.append(
        f"*Forrás: [Drakensang Online fórum – {english_title}]({thread.get('url', '')}) "
        "(eredeti angol bejegyzés).*"
    )
    body_lines.append("")
    return "\n".join(lines) + "\n" + "\n".join(body_lines)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    forum = load_json(FORUM_PATH, {})
    threads = forum.get("threads", [])
    if not threads:
        print(f"hiányzó vagy üres: {FORUM_PATH} (futtasd a fetch_patch_notes.py-t)", file=sys.stderr)
        return 1
    translations = load_json(TRANSLATIONS_PATH, {}).get("translations", {})

    os.makedirs(PAGES_DIR, exist_ok=True)

    # A generált oldalak nyilvántartása (a kézieket nem bántjuk).
    generated = set()
    for name in os.listdir(PAGES_DIR):
        if not name.endswith(".md"):
            continue
        slug = name[:-3]
        if slug == "index":
            continue
        if is_generated(os.path.join(PAGES_DIR, name)):
            generated.add(slug)

    written: list[str] = []
    translated = 0
    for thread in threads:
        slug = thread["slug"]
        translation = translations.get(slug)
        if translation and translation.get("body"):
            translated += 1
        content = page_content(thread, translation)
        path = os.path.join(PAGES_DIR, f"{slug}.md")
        current = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                current = fh.read()
        if current != content:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
        written.append(slug)

    removed = []
    for slug in sorted(generated - set(written)):
        path = os.path.join(PAGES_DIR, f"{slug}.md")
        if os.path.exists(path):
            os.remove(path)
            removed.append(slug)

    print(
        f"== Frissítés-oldalak\n  {len(written)} oldal ({translated} magyar fordítással, "
        f"{len(written) - translated} angol eredetivel)"
    )
    if removed:
        print(f"  törölt elavult oldalak: {', '.join(removed[:8])}"
              + (f" … és még {len(removed) - 8}" if len(removed) > 8 else ""))
    print(f"kimenet: {PAGES_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
