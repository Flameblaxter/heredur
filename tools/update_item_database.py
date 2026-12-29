#!/usr/bin/env python3
"""A tárgyadatbázis frissítése egy lépésben, amikor a játék kliens frissül.

Végigfuttatja a teljes adat-pipeline-t:
  1. kliens adatok kinyerése           (extract_client_data.py)
  2. tárgy-, kaszt-, világ- és eseményadatok  (build_item_database.py, build_class_data.py,
     build_world_data.py, build_extra_data.py, build_event_data.py, build_event_pages.py)
  3. esemény-naptár a fórum havi bejelentéseiből (fetch_event_calendar.py, hálózat)
  4. változások összegzése             (új/törölt/módosult tárgyak, szettek, ikonok)
  5. ikonok frissítése inkrementálisan (build_item_icons.py – csak új/változott ikonok, tárgy + kaszt)
  6. opcionálisan az oldal buildjének ellenőrzése (--build -> npm run build)

A kliens mappa alapértelmezése: %LOCALAPPDATA%\\Temp\\DSOClient (mint a többi eszköznél).

Használat:
    python tools/update_item_database.py
    python tools/update_item_database.py --build          # + npm run build ellenőrzés
    python tools/update_item_database.py --skip-icons     # csak az adatok
    python tools/update_item_database.py --skip-calendar  # fórum-naptár frissítése nélkül
    python tools/update_item_database.py --force-icons    # minden ikon újraépítése
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_class_data  # noqa: E402
import build_calculators  # noqa: E402
import build_bosses  # noqa: E402
import build_riftforce  # noqa: E402
import build_event_data  # noqa: E402
import build_sale_pages  # noqa: E402
import build_status_effects  # noqa: E402
import build_event_pages  # noqa: E402
import build_extra_data  # noqa: E402
import build_feed  # noqa: E402
import build_game_data  # noqa: E402
import build_ics  # noqa: E402
import build_item_sources  # noqa: E402
import build_item_database  # noqa: E402
import build_item_icons  # noqa: E402
import build_world_data  # noqa: E402
import extract_client_data  # noqa: E402
import fetch_event_calendar  # noqa: E402
from extract_client_assets import DEFAULT_SOURCE  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, ".client-cache")
DATA_DIR = build_item_database.OUT_DIR
PREVIEW_LIMIT = 12


def load_dataset() -> dict | None:
    """A jelenleg (lemezen) lévő adatbázis betöltése az összehasonlításhoz."""
    index_path = os.path.join(DATA_DIR, "index.json")
    if not os.path.exists(index_path):
        return None
    with open(index_path, encoding="utf-8") as fh:
        index = json.load(fh)
    items: dict[str, dict] = {}
    for group in index.get("groups", []):
        path = os.path.join(DATA_DIR, f"{group['id']}.json")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            for record in json.load(fh):
                items[record["id"]] = record
    return {
        "total": len(items),
        "items": items,
        "sets": index.get("sets", {}),
        "icons": {r["icon"] for r in items.values() if r.get("icon")},
    }


def diff_datasets(before: dict, after: dict) -> dict:
    """Két adatbázis-állapot összehasonlítása."""
    before_items, after_items = before["items"], after["items"]
    added = sorted(set(after_items) - set(before_items))
    removed = [
        (item_id, before_items[item_id].get("name", ""))
        for item_id in sorted(set(before_items) - set(after_items))
    ]
    renamed = []
    modified = []
    for item_id in sorted(set(before_items) & set(after_items)):
        old, new = before_items[item_id], after_items[item_id]
        if old == new:
            continue
        if old.get("name") != new.get("name"):
            renamed.append((item_id, old.get("name", ""), new.get("name", "")))
        else:
            modified.append(item_id)
    sets_before, sets_after = before["sets"], after["sets"]
    return {
        "total_before": before["total"],
        "total_after": after["total"],
        "added": added,
        "removed": removed,
        "renamed": renamed,
        "modified": modified,
        "sets_added": sorted(set(sets_after) - set(sets_before)),
        "sets_removed": sorted(set(sets_before) - set(sets_after)),
        "sets_renamed": [
            (sid, sets_before[sid].get("name", ""), sets_after[sid].get("name", ""))
            for sid in sorted(set(sets_before) & set(sets_after))
            if sets_before[sid].get("name") != sets_after[sid].get("name")
        ],
        "icons_added": sorted(after["icons"] - before["icons"]),
        "icons_removed": sorted(before["icons"] - after["icons"]),
    }


def print_list(title: str, lines: list[str]) -> None:
    if not lines:
        return
    print(f"  {title} ({len(lines)}):")
    for line in lines[:PREVIEW_LIMIT]:
        print(f"    {line}")
    if len(lines) > PREVIEW_LIMIT:
        print(f"    … és még {len(lines) - PREVIEW_LIMIT} további")


def print_diff(diff: dict, after: dict) -> bool:
    """A változások kiírása; True, ha történt érdemi változás."""
    total_before, total_after = diff["total_before"], diff["total_after"]
    print(f"  tárgyak: {total_before} -> {total_after} ({total_after - total_before:+d})")
    changed_keys = (
        "added",
        "removed",
        "renamed",
        "modified",
        "sets_added",
        "sets_removed",
        "sets_renamed",
        "icons_added",
        "icons_removed",
    )
    if not any(diff[key] for key in changed_keys):
        print("  nincs tartalmi változás – az adatbázis naprakész.")
        return False

    items = after["items"]
    print_list("új tárgy", [f"+ {items[i]['name']} ({i})" for i in diff["added"]])
    print_list("törölt tárgy", [f"- {name} ({i})" for i, name in diff["removed"]])
    print_list("átnevezett tárgy", [f"~ {i}: „{old}” -> „{new}”" for i, old, new in diff["renamed"]])
    if diff["modified"]:
        print(f"  egyéb adatváltozás: {len(diff['modified'])} tárgy")
    sets_after = after["sets"]
    print_list("új szett", [f"+ {sets_after[s]['name']} ({s})" for s in diff["sets_added"]])
    print_list("törölt szett", [f"- {s}" for s in diff["sets_removed"]])
    print_list("átnevezett szett", [f"~ {s}: „{old}” -> „{new}”" for s, old, new in diff["sets_renamed"]])
    print(f"  ikonok: +{len(diff['icons_added'])} új, -{len(diff['icons_removed'])} eltűnt")
    return True


def main() -> int:
    # A kimenet ne álljon meg olyan karaktereken, amit a konzol kódlapja nem ismer.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="kliens mappa (bundles_*.nb.* fájlokkal)")
    parser.add_argument("--skip-icons", action="store_true", help="ikonok frissítésének kihagyása")
    parser.add_argument(
        "--skip-calendar",
        action="store_true",
        help="az esemény-naptár (fórum) frissítésének kihagyása",
    )
    parser.add_argument("--force-icons", action="store_true", help="minden ikon újraépítése")
    parser.add_argument(
        "--build",
        action="store_true",
        help="az oldal buildjének ellenőrzése (npm run build) a frissítés végén",
    )
    parser.add_argument("--size", type=int, default=build_item_icons.ICON_SIZE, help="ikonméret képpontban")
    parser.add_argument("--quality", type=int, default=build_item_icons.ICON_QUALITY, help="WebP minőség")
    args = parser.parse_args()

    source = os.path.abspath(args.source)
    if not os.path.isdir(source):
        print(f"kliens mappa nem található: {source}", file=sys.stderr)
        print("Add meg a --source opcióval (pl. --source \"%LOCALAPPDATA%\\Temp\\DSOClient\").", file=sys.stderr)
        return 1

    print(f"Kliens: {source}")
    started = time.time()
    before = load_dataset()

    print("\n[1/3] Kliens adatok kinyerése…")
    step = time.time()
    written = extract_client_data.extract(source, CACHE_DIR, list(extract_client_data.DEFAULT_PATTERNS))
    print(f"  {len(written)} fájl kinyerve ({time.time() - step:.1f} s)")
    client_info = extract_client_data.write_client_version(source)
    if client_info.get("release") or client_info.get("label"):
        shown = client_info.get("release") or client_info.get("label")
        extra = f" ({client_info['arch']} · {client_info['build']})" if client_info.get("build") else ""
        print(f"  kliens verzió: {shown}{extra} (adat-azonosító: {client_info['root'][:8]}…)")

    print("\n[2/3] Tárgyadatbázis, kasztadatok és világ-adatbázisok építése…")
    step = time.time()
    build_item_database.build()
    build_class_data.build()
    build_world_data.main()
    build_bosses.main()
    build_extra_data.main()
    build_calculators.main()
    build_riftforce.main()
    build_status_effects.main()
    build_game_data.main()
    build_event_data.main()
    build_sale_pages.main()
    if args.skip_calendar:
        print("  esemény-naptár (fórum) frissítése kihagyva (--skip-calendar)")
    else:
        try:
            fetch_event_calendar.build_calendar()
        except Exception as exc:  # hálózati hiba: marad a korábbi calendar.json
            print(f"  figyelem: az esemény-naptár frissítése nem sikerült ({exc})")
    build_event_pages.main()
    build_feed.main()
    build_ics.main()
    build_item_sources.main()
    print(f"  kész ({time.time() - step:.1f} s)")

    after = load_dataset()
    if after is None:
        print("Az adatbázis építése nem hozott létre adatfájlokat.", file=sys.stderr)
        return 1

    print("\nVáltozások:")
    if before is None:
        print(f"  nincs korábbi adatbázis – ez az első építés ({after['total']} tárgy).")
    else:
        print_diff(diff_datasets(before, after), after)

    if args.skip_icons:
        print("\n[3/3] Ikonok frissítése kihagyva (--skip-icons).")
    else:
        print("\n[3/3] Ikonok frissítése (csak az új/változott ikonok)…")
        step = time.time()
        stats = build_item_icons.build_icons(
            source, size=args.size, quality=args.quality, force=args.force_icons
        )
        print(
            f"  {stats['icons']} ikon: {stats['converted']} kinyerve, {stats['skipped']} kihagyva, "
            f"{stats['placeholders']} helyőrző, {stats['removed']} törölt ({time.time() - step:.1f} s)"
        )

    if args.build:
        print("\nAz oldal buildjének ellenőrzése (npm run build)…")
        result = subprocess.run("npm run build", cwd=ROOT, shell=True)
        if result.returncode != 0:
            print("A build nem sikerült – nézd meg a fenti hibaüzenetet.", file=sys.stderr)
            return result.returncode
        print("  a build sikeres.")

    print(f"\nKész, összesen {time.time() - started:.1f} s.")
    print("Következő lépések:")
    print("  git status")
    print("  git add -A")
    print('  git commit -m "Targyadatbazis frissitese (kliens valtozasok)"')
    print("  git push        # a GitHub Actions automatikusan publikálja az oldalt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

