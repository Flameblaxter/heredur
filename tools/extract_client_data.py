#!/usr/bin/env python3
"""A tárgyadatbázishoz szükséges adattáblák és nyelvi fájlok kinyerése a kliensből.

Forrás: a kliens mappa (alapértelmezés: a felhasználó Temp\\DSOClient mappája),
ugyanaz a bundle-formátum, mint az ``extract_client_assets.py``-nál. A kliens
mappában több generáció is lehet ugyanabból a bundle-ből, ezért fájlnév szerint
mindig a legfrissebb (legkésőbbi módosítású) bundle-ből nyerünk.

Kinyert fájlok (a .client-cache mappába, a kliens szerinti útvonallal):
    export_win32/data/tables/db/item*.ert      – tárgy-táblák
    export_win32/data/tables/db/itemset.ert    – tárgyszettek
    export_win32/data/tables/db/skill*.ert stb. – kaszt- és képesség-táblák
    export_win32/language/{hu,en}/db.*.xml     – magyar és angol szövegek
    export_win32/language/{hu,en}/gui.*.xml    – felületi szövegek (kasztleírások stb.)

Használat:
    python tools/extract_client_data.py
    python tools/extract_client_data.py --lang hu en --source "%LOCALAPPDATA%\\Temp\\DSOClient"
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_client_assets import DEFAULT_SOURCE, iter_bundle_blocks, iter_bundle_names  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT_INFO_PATH = os.path.join(ROOT, "public", "data", "kliens.json")

# A kaszt- és világadatokhoz kellett további táblák (a tárgy-táblákon felül).
EXTRA_TABLES = (
    "player|playercharacter|playertemplate|skill_player|skill_newclass|skilltalent|"
    "talents|talentcategories|trait|focustalent|skillattribute|actorattribute|"
    "startequipment|skilluiconfig|"
    "monster|monster_boss|monster_event|monster_pvp|monsterranks|monsterlvlcurves|monsterxp|"
    "npc|travelmap|travelmap_regions|map_templates|map_difficulty|map_accessgroup|chapter|act|"
    "achievements|achievementscategory|itemset|craftingrecipes[^/]*|recipebook[^/]*|"
    "skill_monster|skill_bossmonster|"
    "events|events_legacy|events_sales|events_maplocal|event_progressbar|statuseffect_events"
)

# A tárgy-, kaszt- és világadatokhoz kellett fájlok (a bundle-n belüli útvonalra illesztett regexek).
DEFAULT_PATTERNS = [
    r"^export_win32/data/tables/db/item[^/]*\.(ert|xml)$",
    rf"^export_win32/data/tables/db/({EXTRA_TABLES})\.(ert|xml)$",
    r"^export_win32/language/(hu|en)/(db|gui)\.[^/]*\.xml$",
    r"^export_win32/language/(hu|en)/quest\.[^/]*\.xml$",
]


def newest_bundles(source: str, patterns: list[re.Pattern[str]]) -> dict[str, str]:
    """Minden minta-illeszkedő fájlhoz a legfrissebb bundle útvonala: {fájlnév: bundle}."""
    wanted: dict[str, tuple[str, float]] = {}
    for path in sorted(glob.glob(os.path.join(source, "bundles_*.nb.*"))):
        mtime = os.stat(path).st_mtime
        for name in iter_bundle_names(path):
            if any(p.search(name) for p in patterns):
                prev = wanted.get(name)
                if prev is None or mtime > prev[1]:
                    wanted[name] = (path, mtime)
    return {name: path for name, (path, _mtime) in wanted.items()}


def extract(source: str, out_dir: str, patterns: list[str]) -> list[str]:
    regexes = [re.compile(p) for p in patterns]
    wanted = newest_bundles(source, regexes)

    by_bundle: dict[str, set[str]] = collections.defaultdict(set)
    for name, path in wanted.items():
        by_bundle[path].add(name)

    written: list[str] = []
    for path in sorted(by_bundle):
        names = set(by_bundle[path])
        for name, (_raw_size, data) in zip(iter_bundle_names(path), iter_bundle_blocks(path)):
            if name not in names:
                continue
            target = os.path.join(out_dir, name.replace("/", os.sep))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as fh:
                fh.write(data)
            written.append(name)
    return written


def client_version(source: str) -> dict:
    """A kliens verziója és adat-azonosítója a launcher manifestjéből.

    A `dlcache/manifest2.xml` `version` attribútuma a kliens build-száma
    (pl. 131 -> 1.131), a `dlcache/__root.txt` pedig a letöltött adatcsomag
    azonosítója (ugyanez szerepel a `__toc._<hash>` fájl nevében is).
    """
    info = {
        "version": "",
        "label": "",
        "root": "",
        "extracted": dt.date.today().isoformat(),
        "source": "Drakensang Online kliens",
    }
    manifest = os.path.join(source, "dlcache", "manifest2.xml")
    if os.path.exists(manifest):
        try:
            root = ET.parse(manifest).getroot()
            version = (root.get("version") or "").strip()
            if version:
                info["version"] = version
                info["label"] = version if "." in version else f"1.{version}"
        except (ET.ParseError, OSError):
            pass
    root_file = os.path.join(source, "dlcache", "__root.txt")
    if os.path.exists(root_file):
        try:
            with open(root_file, encoding="utf-8") as fh:
                info["root"] = fh.read().strip()
        except OSError:
            pass
    return info


def write_client_version(source: str, out_path: str | None = None) -> dict:
    """A kliens verzióinformációinak kiírása (alapértelmezés: public/data/kliens.json)."""
    info = client_version(source)
    target = out_path or CLIENT_INFO_PATH
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=1)
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="kliens mappa (bundles_*.nb.* fájlokkal)")
    parser.add_argument("--out", default=".client-cache", help="kimeneti mappa")
    parser.add_argument(
        "--lang",
        nargs="+",
        default=["hu", "en"],
        help="nyelvi fájlok nyelvei (alapértelmezés: hu en)",
    )
    args = parser.parse_args()

    source = os.path.abspath(args.source)
    if not os.path.isdir(source):
        print(f"forrás mappa nem található: {source}", file=sys.stderr)
        return 1

    patterns = list(DEFAULT_PATTERNS)
    # A nyelvi mintákat a megadott nyelvekre szűkítjük (a táblák mintái maradnak).
    langs = "|".join(re.escape(lang) for lang in args.lang)
    patterns[2] = rf"^export_win32/language/({langs})/(db|gui)\.[^/]*\.xml$"
    patterns[3] = rf"^export_win32/language/({langs})/quest\.[^/]*\.xml$"

    written = extract(source, os.path.abspath(args.out), patterns)
    for name in sorted(written):
        print(f"kinyerve: {name}")
    print(f"{len(written)} fájl -> {os.path.abspath(args.out)}")

    info = write_client_version(source)
    if info["label"]:
        print(f"kliens verzió: {info['label']} (adat-azonosító: {info['root'][:8]}…) -> {CLIENT_INFO_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
