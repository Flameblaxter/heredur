#!/usr/bin/env python3
"""A dsoapi csatorna (hivatalos DSO Discord-botok) esemény-naptárának feldolgozása.

A Heredúr Discord szerver `dsoapi` csatornájára a hivatalos Drakensang Online
Discord botok továbbítják a hivatalos bejelentéseket (pl. `#event-calendar`).
Ez a modul a `.discord-cache/`-ből olvassa a csatorna üzeneteit, kinyeri az
„EVENTS COMING IN <hónap>” bejegyzések időpontjait, és a `fetch_event_calendar.py`
naptárába illeszti – a fórum-adatokkal egyeztetve.

Szabályok:
  * a **fórum az elsődleges forrás**: ha egy időpont (család + kezdő + vég) már
    szerepel a fórum-adatok között, a Discord-adat kimarad (nincs duplikáció);
  * a Discord-adat csak a **hiányzó hónapokat** tölti ki (pl. amikor a
    fórum-bejegyzés még nem jelent meg);
  * a Discord-forrású időpont `"source": "dsoapi"` jelölést kap.

A `.discord-cache/` nincs a repóban (és a CI-ban sincs), ezért a kinyert időpontok
egy **committolt pillanatképbe** (`public/data/esemenyek/calendar-dsoapi.json`)
kerülnek: azt a `fetch_event_calendar.py` minden futáskor beolvassa. Ha van friss
cache (helyi futás), a pillanatkép előbb újraíródik.

Használat:
    python tools/dsoapi_calendar.py        # önálló próba: mit adna hozzá
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import stable_generated  # noqa: E402
from fetch_event_calendar import (  # noqa: E402
    MONTHS,
    match_family,
    normalize,
    parse_entries,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, ".discord-cache")
SNAPSHOT = os.path.join(ROOT, "public", "data", "esemenyek", "calendar-dsoapi.json")
CHANNEL_NAME = "dsoapi"
SOURCE = "Discord – dsoapi csatorna (hivatalos DSO #event-calendar bot)"
TITLE_RE = re.compile(r"EVENTS\s+COMING\s+IN\s+([A-Za-z]+)", re.I)


def read_json(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def find_channel(name: str = CHANNEL_NAME) -> str | None:
    """A cache-ben lévő `dsoapi` csatorna fájlja (az első találat)."""
    if not os.path.isdir(CACHE_DIR):
        return None
    for guild in sorted(os.listdir(CACHE_DIR)):
        index = read_json(os.path.join(CACHE_DIR, guild, "index.json"))
        if not isinstance(index, dict):
            continue
        for channel in index.get("channels") or []:
            if str(channel.get("name", "")).lower() != name:
                continue
            path = os.path.join(CACHE_DIR, guild, "channels", f"{channel['id']}.json")
            if os.path.exists(path):
                return path
    return None


def clean_name(raw: str) -> str:
    """A Discord-eseménynév: csillagok és emoji nélkül."""
    text = re.sub(r"[*_`]", "", str(raw or ""))
    text = re.sub(r"[^\w\s().%'’–—-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def entries_from_cache() -> dict | None:
    """A discord cache-ből kinyert időpontok (None, ha nincs `dsoapi` cache)."""
    path = find_channel()
    if not path:
        return None
    data = read_json(path) or {}
    entries: list[dict] = []
    months: set[str] = set()
    for message in data.get("messages") or []:
        content = message.get("content") or ""
        title = TITLE_RE.search(content)
        if not title:
            continue
        month_name = title.group(1).lower()
        if month_name not in MONTHS:
            continue
        stamp = str(message.get("ts") or "")
        try:
            year, month = int(stamp[:4]), int(stamp[5:7])
        except ValueError:
            continue
        target_month = MONTHS[month_name]
        target_year = year + 1 if target_month < month else year
        target = f"{target_year}-{target_month:02d}"
        parsed = parse_entries(content, target_year, target_month)
        if not parsed:
            continue
        months.add(target)
        for entry in parsed:
            name = clean_name(entry["name"])
            if not name:
                continue
            entries.append(
                {
                    "name": name,
                    "start": entry["start"],
                    "end": entry["end"],
                    "month": target,
                    "source": SOURCE,
                }
            )
    # duplikátumok (ugyanaz az időpont többször) kiszűrése
    unique: dict[tuple[str, str, str], dict] = {}
    for entry in entries:
        unique[(entry["start"], entry["end"], entry["name"])] = entry
    ordered = sorted(unique.values(), key=lambda item: (item["start"], item["end"], item["name"]))
    return {
        "generated": dt.date.today().isoformat(),
        "source": SOURCE,
        "note": (
            "A Heredúr Discord `dsoapi` csatornájára továbbított hivatalos "
            "Drakensang Online #event-calendar bejegyzésekből. Csak a fórum-adatokból "
            "hiányzó időpontok kerülnek a naptárba."
        ),
        "months": sorted(months),
        "entries": ordered,
    }


def refresh_snapshot() -> dict | None:
    """A pillanatkép újraírása a cache-ből (ha van); visszaadja a pillanatképet."""
    fresh = entries_from_cache()
    if fresh is None:
        return None
    payload = stable_generated(fresh, SNAPSHOT)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    existing = ""
    if os.path.exists(SNAPSHOT):
        try:
            with open(SNAPSHOT, encoding="utf-8") as fh:
                existing = fh.read()
        except OSError:
            existing = ""
    if text != existing:
        os.makedirs(os.path.dirname(SNAPSHOT), exist_ok=True)
        with open(SNAPSHOT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return payload


def load_snapshot() -> dict:
    data = read_json(SNAPSHOT)
    if not isinstance(data, dict):
        return {"months": [], "entries": []}
    return data


def merge_into(occurrences: dict, families: list[dict]) -> tuple[int, set[str]]:
    """A pillanatkép időpontjainak beillesztése a `build_calendar` occurrences szótárába.

    A fórum-adatokkal egyező (család + kezdő + vég) időpontok kimaradnak.
    Visszaad: (hozzáadott darabszám, érintett hónapok halmaza)
    """
    snapshot = load_snapshot()
    added = 0
    months: set[str] = set()
    for entry in snapshot.get("entries") or []:
        start, end, name = entry.get("start"), entry.get("end"), entry.get("name")
        if not start or not end or not name:
            continue
        family = match_family(name, families)
        key = family or f"__unmatched__:{normalize(name)}"
        bucket = occurrences.get(key)
        existing = {(s, e) for (s, e, _n) in bucket} if bucket else set()
        if (start, end) in existing:
            continue
        if bucket is None:
            bucket = occurrences.setdefault(key, {})
        bucket[(start, end, name)] = {
            "name": name,
            "start": start,
            "end": end,
            "month": entry.get("month") or start[:7],
            "thread": "",
            "source": entry.get("source") or SOURCE,
        }
        added += 1
        months.add(entry.get("month") or start[:7])
    return added, months


def main() -> int:
    refresh_snapshot()
    snapshot = load_snapshot()
    families: list[dict] = []
    data = read_json(os.path.join(ROOT, "public", "data", "esemenyek", "families.json"))
    if isinstance(data, dict):
        families = data.get("families") or []
    print(f"== dsoapi naptár\n  hónapok: {', '.join(snapshot.get('months') or []) or '–'}")
    for entry in snapshot.get("entries") or []:
        family = match_family(entry["name"], families) or "?"
        print(f"  {entry['start']} – {entry['end']}  {entry['name']}  ->  {family}")
    print(f"kimenet: {SNAPSHOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
