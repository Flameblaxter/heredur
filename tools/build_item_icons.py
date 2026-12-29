#!/usr/bin/env python3
"""Tárgy-inventory ikonok kinyerése a kliensből és webes WebP-vé alakítása.

Bemenet:
    public/data/targyadatbazis/*.json  – a build_item_database.py kimenete (icon mezők)
    a kliens bundle-jei               – export_win32/textures/<icon>.dds (128×128 DDS)

Kimenet:
    public/media/icons/<icon>.webp    – 64×64-es WebP ikonok (a tárgyak listájához
                                        és részletpaneljéhez)

A kliensben nem létező ikonokhoz üres, átlátszó helyőrző kerül, hogy a weboldal
ne indítson 404-es kéréseket. Mindig a legfrissebb (legkésőbbi módosítású) bundle-ből
dolgozunk, ugyanúgy, mint az ``extract_client_data.py``-nál.

Használat:
    python tools/build_item_database.py
    python tools/build_item_icons.py              # csak az új/változott ikonok
    python tools/build_item_icons.py --force      # minden ikon újraépítése
    python tools/build_item_icons.py --limit 5    # próba néhány ikonnal

A ``tools/item_icons_manifest.json`` tartja nyilván, melyik kliens-bundle-ből készült
az adott ikon, így játékfrissítés után csak a változott/új ikonok konvertálódnak.
"""

from __future__ import annotations

import argparse
import collections
import glob
import io
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_client_assets import (  # noqa: E402
    DEFAULT_SOURCE,
    iter_bundle_blocks,
    iter_bundle_names,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "public", "data", "targyadatbazis")
CLASS_DATA_DIR = os.path.join(ROOT, "public", "data", "kasztok")
EVENT_DATA_DIR = os.path.join(ROOT, "public", "data", "esemenyek")
ACHIEVEMENT_DIR = os.path.join(ROOT, "public", "data", "teljesitmenyek")
NPC_DIR = os.path.join(ROOT, "public", "data", "npck")
OUT_DIR = os.path.join(ROOT, "public", "media", "icons")
ICON_PREFIX = "export_win32/textures/"
ICON_SIZE = 64
ICON_QUALITY = 82


def collect_icons() -> list[str]:
    """A generált adatokban (tárgyak, kasztok, események) szereplő összes ikonút."""
    icons: set[str] = set()

    def walk(node) -> None:
        if isinstance(node, dict):
            for key in ("icon", "banner"):
                icon = node.get(key)
                if isinstance(icon, str) and icon:
                    icons.add(icon)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for data_dir in (DATA_DIR, CLASS_DATA_DIR, EVENT_DATA_DIR, ACHIEVEMENT_DIR, NPC_DIR):
        for path in sorted(glob.glob(os.path.join(data_dir, "*.json"))):
            if os.path.basename(path) == "index.json":
                continue
            try:
                with open(path, encoding="utf-8") as fh:
                    walk(json.load(fh))
            except (OSError, ValueError):
                continue
    return sorted(icons)


def scan_textures(source: str):
    """A kliens textúra-DDS-ei: legfrissebb bundle fájlnév szerint + basename-térkép."""
    best: dict[str, tuple[str, float]] = {}
    by_basename: dict[str, set[str]] = collections.defaultdict(set)
    for path in sorted(glob.glob(os.path.join(source, "bundles_*.nb.*"))):
        mtime = os.stat(path).st_mtime
        for name in iter_bundle_names(path):
            lower = name.lower()
            if not lower.startswith(ICON_PREFIX) or not lower.endswith(".dds"):
                continue
            by_basename[os.path.basename(name).lower()].add(name)
            prev = best.get(name)
            if prev is None or mtime > prev[1]:
                best[name] = (path, mtime)
    return best, by_basename


def resolve_icon(icon: str, best: dict, by_basename: dict) -> str | None:
    """A kliens fájlnév az ikonúthoz: közvetlen találat, majd egyértelmű basename."""
    direct = f"{ICON_PREFIX}{icon}.dds"
    if direct in best:
        return direct
    candidates = sorted(by_basename.get(os.path.basename(icon).lower() + ".dds", set()))
    if len(candidates) == 1:
        return candidates[0]
    return None


def icon_target(icon: str) -> str:
    return os.path.join(OUT_DIR, *icon.split("/")) + ".webp"


def save_webp(image: Image.Image, icon: str, size: int, quality: int) -> int:
    target = icon_target(icon)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if image.size != (size, size):
        image = image.resize((size, size), Image.Resampling.LANCZOS)
    image.save(target, "WEBP", quality=quality, method=6)
    return os.path.getsize(target)


def save_placeholder(icon: str, size: int) -> int:
    """Átlátszó helyőrző a kliensben nem létező ikonokhoz (nincs 404)."""
    target = icon_target(icon)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    image.save(target, "WEBP", quality=50, method=6)
    return os.path.getsize(target)


MANIFEST_PATH = os.path.join(ROOT, "tools", "item_icons_manifest.json")


def load_manifest() -> dict:
    if not os.path.exists(MANIFEST_PATH):
        return {}
    try:
        with open(MANIFEST_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_manifest(manifest: dict) -> None:
    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")


def manifest_icon_map(manifest: dict, size: int, quality: int) -> tuple[dict[str, str], set[str]]:
    """A manifest alapján: ikon -> bundle fájlnév, illetve helyőrző ikonok halmaza."""
    if manifest.get("size") != size or manifest.get("quality") != quality:
        return {}, set()
    icon_bundle: dict[str, str] = {}
    for bundle_name, icons in (manifest.get("bundles") or {}).items():
        for icon in icons:
            icon_bundle[icon] = bundle_name
    return icon_bundle, set(manifest.get("placeholders") or [])


def cleanup_stale(expected: set[str]) -> int:
    """A már nem használt ikon-WebP-k törlése (törölt tárgyak/ikonok) és üres mappáké."""
    removed = 0
    if not os.path.isdir(OUT_DIR):
        return 0
    for root, _dirs, files in os.walk(OUT_DIR, topdown=False):
        for name in files:
            if not name.lower().endswith(".webp"):
                continue
            path = os.path.join(root, name)
            if path not in expected:
                os.remove(path)
                removed += 1
        try:
            if not os.listdir(root) and os.path.abspath(root) != os.path.abspath(OUT_DIR):
                os.rmdir(root)
        except OSError:
            pass
    return removed


def build_icons(
    source: str,
    size: int = ICON_SIZE,
    quality: int = ICON_QUALITY,
    force: bool = False,
    limit: int = 0,
) -> dict:
    """Ikonok építése; inkrementálisan, a manifest alapján (force=True: mindent újra)."""
    icons = collect_icons()
    if limit:
        icons = icons[:limit]
    if not icons:
        raise SystemExit("nincs ikon a tárgyadatokban (futtasd a build_item_database.py-t)")

    best, by_basename = scan_textures(source)
    prev_icon_bundle, prev_placeholders = (
        ({}, set()) if force else manifest_icon_map(load_manifest(), size, quality)
    )

    wanted: dict[str, dict[str, list[str]]] = collections.defaultdict(
        lambda: collections.defaultdict(list)
    )
    resolved_bundle: dict[str, str] = {}
    missing: list[str] = []
    skipped = 0

    for icon in icons:
        name = resolve_icon(icon, best, by_basename)
        if name is None:
            missing.append(icon)
            continue
        bundle_path = best[name][0]
        bundle_name = os.path.basename(bundle_path)
        resolved_bundle[icon] = bundle_name
        if prev_icon_bundle.get(icon) == bundle_name and os.path.exists(icon_target(icon)):
            skipped += 1
            continue
        # Egy kliens-DDS-hez több ikonút is tartozhat (pl. eltérő előtaggal).
        wanted[bundle_path][name].append(icon)

    os.makedirs(OUT_DIR, exist_ok=True)
    converted = 0
    total_bytes = 0
    for bundle in sorted(wanted):
        name_map = wanted[bundle]
        names = iter_bundle_names(bundle)
        last_index = max(index for index, name in enumerate(names) if name in name_map)
        count = 0
        for index, (name, (_raw, data)) in enumerate(zip(names, iter_bundle_blocks(bundle))):
            if name in name_map:
                try:
                    image = Image.open(io.BytesIO(data)).convert("RGBA")
                except Exception as exc:  # noqa: BLE001
                    print(f"hibás DDS: {name} ({exc}) – helyőrző kerül a helyére", file=sys.stderr)
                    for icon in name_map[name]:
                        resolved_bundle.pop(icon, None)
                        missing.append(icon)
                else:
                    for icon in name_map[name]:
                        total_bytes += save_webp(image, icon, size, quality)
                        converted += 1
                        count += 1
            if index >= last_index:
                break
        print(f"kész: {os.path.basename(bundle)} ({count} ikon)", flush=True)

    placeholders = 0
    for icon in missing:
        if icon in prev_placeholders and os.path.exists(icon_target(icon)):
            skipped += 1
            continue
        total_bytes += save_placeholder(icon, size)
        placeholders += 1

    removed = 0
    if not limit:
        expected = {icon_target(icon) for icon in icons}
        removed = cleanup_stale(expected)
        bundles_manifest: dict[str, list[str]] = collections.defaultdict(list)
        for icon, bundle_name in resolved_bundle.items():
            bundles_manifest[bundle_name].append(icon)
        save_manifest(
            {
                "size": size,
                "quality": quality,
                "bundles": {k: sorted(v) for k, v in sorted(bundles_manifest.items())},
                "placeholders": sorted(missing),
            }
        )

    return {
        "icons": len(icons),
        "converted": converted,
        "skipped": skipped,
        "placeholders": placeholders,
        "removed": removed,
        "bytes": total_bytes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="kliens mappa (bundles_*.nb.* fájlokkal)")
    parser.add_argument("--size", type=int, default=ICON_SIZE, help="kimeneti ikonméret képpontban")
    parser.add_argument("--quality", type=int, default=ICON_QUALITY, help="WebP minőség")
    parser.add_argument("--limit", type=int, default=0, help="csak az első N ikon (próbához)")
    parser.add_argument(
        "--force",
        action="store_true",
        help="minden ikon újraépítése (a manifest figyelmen kívül hagyása)",
    )
    args = parser.parse_args()

    source = os.path.abspath(args.source)
    if not os.path.isdir(source):
        print(f"forrás mappa nem található: {source}", file=sys.stderr)
        return 1

    stats = build_icons(source, size=args.size, quality=args.quality, force=args.force, limit=args.limit)
    print(
        f"ikonok: {stats['icons']} összesen, {stats['converted']} kinyerve, "
        f"{stats['skipped']} kihagyva, {stats['placeholders']} helyőrző, "
        f"{stats['removed']} törölt, {stats['bytes'] / 1e6:.1f} MB"
    )
    print(f"kimenet: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

