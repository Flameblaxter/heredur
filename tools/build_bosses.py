#!/usr/bin/env python3
"""Bossok adatbázisa a Szörnyek adataiból (boss-rangú szörnyek).

Bemenet:
    public/data/szornyek/index.json és a csoportonkénti JSON-ok (build_world_data.py)

Kimenet:
    public/data/bossok/index.json + csoportonkénti JSON-ok (EntityDatabase-formátum)

A `szornyek` adatbázisból a boss-rangú rekordok kerülnek át (Boss, Főboss, Torony-boss):
a részletek és a „Képességek” szakasz változatlanul (a képességek típusa, sebzéstípusa,
célzása, hatótávolsága és töltési ideje a kliens `skill_monster` / `skill_bossmonster`
tábláiból már ott van).

Használat:
    python tools/build_world_data.py
    python tools/build_bosses.py
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_world_data import OUT_ROOT, write_dataset  # noqa: E402

MONSTER_DIR = os.path.join(OUT_ROOT, "szornyek")
BOSS_KINDS = ("boss", "boss_lead", "boss_endlesstower")


def build() -> int:
    index_path = os.path.join(MONSTER_DIR, "index.json")
    with open(index_path, encoding="utf-8") as handle:
        index = json.load(handle)
    kind_names = {kind["id"]: kind["name"] for kind in index.get("kinds", [])}
    group_names = {group["id"]: group["name"] for group in index.get("groups", [])}

    records: list[dict] = []
    for group in index.get("groups", []):
        path = os.path.join(MONSTER_DIR, f"{group['id']}.json")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as handle:
            for record in json.load(handle):
                if record.get("kind") in BOSS_KINDS:
                    records.append(record)

    return write_dataset(
        "bossok",
        "Bossok",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – monster.ert, monster_boss.ert, skill_monster.ert, "
        "skill_bossmonster.ert (a Szörnyek adatbázisából)",
    )


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Bossok adatbázisa")
    total = build()
    print(f"  {total} boss kiírva ({os.path.join(OUT_ROOT, 'bossok')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
