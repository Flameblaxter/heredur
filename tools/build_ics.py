#!/usr/bin/env python3
"""Eseménynaptár iCalendar (ICS) export a fórum-naptárból.

Bemenet:  public/data/esemenyek/calendar.json, public/data/esemenyek/pages.json
Kimenet:  public/esemenyek.ics  (iCalendar 2.0; a lapok a rel="alternate" linkkel ajánlják fel)

Használat:
    python tools/build_ics.py
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENT_DIR = os.path.join(ROOT, "public", "data", "esemenyek")
OUT = os.path.join(ROOT, "public", "esemenyek.ics")

SITE = "https://dsowiki.hu"
MAX_OCCURRENCES = 400


def ics_escape(text: str) -> str:
    """iCalendar szöveg: vessző, pontosvessző, backslash és sortörés escapelése."""
    value = str(text or "")
    value = value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return " ".join(value.split())


def ics_time(stamp: str, fallback_hour: int = 0, fallback_minute: int = 0) -> str:
    """„2026-01-07T12:00” -> „20260107T120000” (helyi idő, lebegő)."""
    text = (stamp or "").strip()
    date_part, _, time_part = text.partition("T")
    date_part = date_part.replace("-", "")
    if len(date_part) != 8:
        return ""
    hour, minute = fallback_hour, fallback_minute
    if time_part:
        head, _, tail = time_part.partition(":")
        hour = int(head) if head.isdigit() else fallback_hour
        minute = int(tail[:2]) if tail[:2].isdigit() else fallback_minute
    return f"{date_part}T{hour:02d}{minute:02d}00"


def load_json(name: str, default):
    try:
        with open(os.path.join(EVENT_DIR, name), encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def build() -> str:
    calendar = load_json("calendar.json", {})
    pages = (load_json("pages.json", {}) or {}).get("pages") or {}
    families = calendar.get("families") or {}
    slug_by_family: dict[str, str] = {}
    for slug, meta in pages.items():
        family = (meta or {}).get("family")
        if family:
            slug_by_family.setdefault(str(family), str(slug))

    events: list[str] = []
    for key, family in sorted(families.items()):
        name = str(family.get("name") or key)
        slug = slug_by_family.get(str(key))
        url = f"{SITE}/eventek/{slug}/" if slug else f"{SITE}/eventek/"
        for index, occurrence in enumerate(family.get("occurrences") or []):
            start = ics_time(occurrence.get("start", ""), 0, 0)
            end = ics_time(occurrence.get("end", ""), 23, 59)
            if not start:
                continue
            if not end or end < start:
                end = start
            events.append(
                "\n".join(
                    [
                        "BEGIN:VEVENT",
                        f"UID:{key}-{index}@dsowiki.hu",
                        f"DTSTAMP:{start}Z",
                        f"DTSTART:{start}",
                        f"DTEND:{end}",
                        f"SUMMARY:{ics_escape(name)}",
                        f"DESCRIPTION:{ics_escape(name)} – {url}",
                        f"URL:{url}",
                        "END:VEVENT",
                    ]
                )
            )

    events.sort(key=lambda block: block.split("DTSTART:", 1)[-1][:15])
    if len(events) > MAX_OCCURRENCES:
        events = events[-MAX_OCCURRENCES:]

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Heredur//dsowiki.hu//HU",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Heredúr – Drakensang Online események",
        "X-WR-CALDESC:A Drakensang Online eseményei a hivatalos fórum bejelentései alapján (időpontok CET).",
        "X-WR-TIMEZONE:Europe/Budapest",
        *events,
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def main() -> int:
    content = build()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as handle:
            if handle.read() == content:
                print("  esemenyek.ics: nincs változás")
                return 0
    with open(OUT, "w", encoding="utf-8", newline="") as handle:
        handle.write(content)
    print(f"  esemenyek.ics: {content.count('BEGIN:VEVENT')} esemény kiírva ({OUT})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
