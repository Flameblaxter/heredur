#!/usr/bin/env python3
"""Tárgy-források: melyik tárgy hol szerezhető be.

Bemenet:
    public/data/bolt/*.json        – bolt-ajánlatok (a rekord azonosítója = tárgy-ID)
    public/data/esemenyek/*.json   – esemény-jutalmak (`rewards`, `progress[].steps[].reward`)
    public/data/receptek/*.json    – receptek (az azonosító = az eredmény tárgy-ID-ja)
    public/data/gyujtoalbum/*.json – gyűjtőalbum-tételek (`details` → „Tárgy”)

Kimenet:
    public/data/forrasok/index.json – { "<tárgy-id>": [ {k, n, d, u}, ... ] }
        k = forrás fajtája (bolt / esemeny / recept / gyujtoalbum)
        n = megjelenő név (pl. „Bolt és árak”)
        d = rövid részlet (pl. „1 600 andermant — Gyógyszerész”)
        u = hivatkozás a befogadó oldalra (base nélküli útvonal, pl. „bolt/#<id>”)

Használat:
    python tools/build_item_sources.py
"""

from __future__ import annotations

import collections
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "public", "data")
OUT_DIR = os.path.join(DATA, "forrasok")
OUT_FILE = os.path.join(OUT_DIR, "index.json")

MAX_PER_ITEM = 14
DETAIL_LIMIT = 110


def load_group_records(dataset: str) -> list[dict]:
    """Egy adatbázis csoportonkénti fájljainak rekordjai (az index.json nélkül)."""
    records: list[dict] = []
    for path in sorted(glob.glob(os.path.join(DATA, dataset, "*.json"))):
        name = os.path.basename(path)
        if name in ("index.json", "pages.json", "calendar.json", "families.json"):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if isinstance(data, list):
            records.extend(record for record in data if isinstance(record, dict))
    return records


def shorten(text: str, limit: int = DETAIL_LIMIT) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def add(sources: dict[str, list[dict]], item_id: str, entry: dict) -> None:
    item_id = str(item_id or "").strip()
    if not item_id:
        return
    bucket = sources.setdefault(item_id, [])
    if len(bucket) >= MAX_PER_ITEM:
        return
    if any(existing["k"] == entry["k"] and existing["u"] == entry["u"] for existing in bucket):
        return
    bucket.append(entry)


def event_slugs() -> dict[str, str]:
    """Esemény-család -> oldal slug (a pages.json alapján)."""
    path = os.path.join(DATA, "esemenyek", "pages.json")
    try:
        with open(path, encoding="utf-8") as handle:
            pages = json.load(handle).get("pages") or {}
    except (OSError, ValueError):
        return {}
    mapping: dict[str, str] = {}
    for slug, meta in pages.items():
        family = (meta or {}).get("family")
        if family:
            mapping.setdefault(str(family), str(slug))
    return mapping


def build() -> dict[str, list[dict]]:
    sources: dict[str, list[dict]] = collections.defaultdict(list)

    # 1) Bolt és árak
    for record in load_group_records("bolt"):
        offers: list[str] = []
        for section in record.get("sections") or []:
            for entry in section.get("items") or []:
                if entry.get("name"):
                    offers.append(str(entry["name"]))
        detail = shorten(offers[0]) if offers else ""
        if len(offers) > 1:
            detail = f"{detail} (+{len(offers) - 1} ajánlat)"
        item_id = record.get("id")
        add(sources, item_id, {"k": "bolt", "n": "Bolt és árak", "d": detail, "u": f"bolt/#{item_id}"})

    # 2) Esemény-jutalmak (az esemény-adat egyenkénti JSON-ok: `id`, `name`, `family`…)
    slugs = event_slugs()
    for path in sorted(glob.glob(os.path.join(DATA, "esemenyek", "*.json"))):
        if os.path.basename(path) in ("index.json", "pages.json", "calendar.json", "families.json"):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
        except (OSError, ValueError):
            continue
        if not isinstance(record, dict):
            continue
        family = str(record.get("family") or "")
        slug = slugs.get(family)
        url = f"eventek/{slug}/" if slug else "eventek/"
        name = record.get("name") or record.get("id") or ""
        reward_ids: list[str] = []
        for reward in record.get("rewards") or []:
            if isinstance(reward, dict) and reward.get("id"):
                reward_ids.append(str(reward["id"]))
        for bar in record.get("progress") or []:
            for step in bar.get("steps") or []:
                reward = step.get("reward") or {}
                if isinstance(reward, dict) and reward.get("id"):
                    reward_ids.append(str(reward["id"]))
        for reward_id in dict.fromkeys(reward_ids):
            add(sources, reward_id, {"k": "esemeny", "n": "Esemény-jutalom", "d": shorten(name), "u": url})

    # 3) Receptek (az azonosító az eredmény tárgy ID-ja)
    for record in load_group_records("receptek"):
        detail = ""
        for label, value in record.get("details") or []:
            if label in ("Recept típusa", "Eljárás"):
                detail = value
                break
        item_id = record.get("id")
        add(sources, item_id, {"k": "recept", "n": "Kézműves recept", "d": shorten(detail), "u": f"receptek/#{item_id}"})

    # 4) Gyűjtőalbum
    for record in load_group_records("gyujtoalbum"):
        item_id = ""
        set_name = ""
        for label, value in record.get("details") or []:
            if label == "Tárgy":
                item_id = value
            elif label == "Szett":
                set_name = value
        if item_id:
            add(
                sources,
                item_id,
                {
                    "k": "gyujtoalbum",
                    "n": "Gyűjtőalbum",
                    "d": shorten(set_name),
                    "u": f"gyujtoalbum/#{record.get('id')}",
                },
            )

    return sources


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Tárgy-források (hol szerezhető)")
    sources = build()
    payload = {
        "generated": dt.date.today().isoformat(),
        "source": "Drakensang Online kliens – bolt, esemény, recept és gyűjtőalbum adatok",
        "total": len(sources),
        "items": dict(sorted(sources.items())),
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    existing = None
    if os.path.exists(OUT_FILE):
        try:
            with open(OUT_FILE, encoding="utf-8") as handle:
                existing = json.load(handle)
        except (OSError, ValueError):
            existing = None
    if existing and existing.get("items") == payload["items"]:
        print(f"  {len(sources)} tárgy forrása – nincs változás")
        return 0
    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    counts = collections.Counter(entry["k"] for bucket in sources.values() for entry in bucket)
    print(f"  {len(sources)} tárgy, {sum(counts.values())} forrás-bejegyzés {dict(counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
