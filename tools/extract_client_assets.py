#!/usr/bin/env python3
"""Kiválasztott assetek kinyerése a Drakensang Online kliens bundle-jeiből.

Forrás: a kliens mappa (alapértelmezés: a felhasználó Temp\\DSOClient mappája).
A kliens ``bundles_*.nb.<hash>`` fájljai saját (Nebula) konténerformátumúak:

    [8 byte mágia: _B3NHB3N]
    [u32: fájlszám][u32: névtábla eleje = 24][u32: névtábla vége][u32: adat eleje]
    [névtábla: u16 hossz + UTF-8 útvonal, fájlszámszor]
    [index régió]
    [adatblokkok: 4 byte "__ZN" + u32 nyers méret + zlib folyam]

A blokkok sorrendje megegyezik a névtábla sorrendjével.

Használat:
    python tools/extract_client_assets.py --list "textures/ui/.*\\.dds$"
    python tools/extract_client_assets.py --match "textures/effects/dso_logo_01" --out .client-cache
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import struct
import sys
import zlib

BUNDLE_MAGIC = b"_B3NHB3N"
BLOCK_MAGIC = b"__ZN"
DEFAULT_SOURCE = os.path.join(
    os.environ.get("LOCALAPPDATA", ""), "Temp", "DSOClient"
)


def iter_bundle_names(path: str) -> list[str]:
    """A bundle névtáblájában szereplő útvonalak."""
    with open(path, "rb") as fh:
        header = fh.read(24)
        if header[:8] != BUNDLE_MAGIC:
            return []
        count, names_start, names_end, _data_start = struct.unpack_from("<IIII", header, 8)
        fh.seek(names_start)
        table = fh.read(names_end - names_start)

    names: list[str] = []
    off = 0
    for _ in range(count):
        length = struct.unpack_from("<H", table, off)[0]
        off += 2
        names.append(table[off : off + length].decode("utf-8", "replace"))
        off += length
    return names


def iter_bundle_blocks(path: str):
    """A bundle adatblokkjai (nyers méret + kicsomagolt tartalom) sorban."""
    with open(path, "rb") as fh:
        header = fh.read(24)
        if header[:8] != BUNDLE_MAGIC:
            return
        _count, _names_start, _names_end, data_start = struct.unpack_from("<IIII", header, 8)
        fh.seek(data_start)
        blob = fh.read()

    off = 0
    size = len(blob)
    while off + 8 <= size:
        if blob[off : off + 4] != BLOCK_MAGIC:
            break
        raw_size = struct.unpack_from("<I", blob, off + 4)[0]
        decomp = zlib.decompressobj()
        try:
            data = decomp.decompress(blob[off + 8 :])
            data += decomp.flush()
        except zlib.error:
            break
        consumed = len(blob) - (off + 8) - len(decomp.unused_data)
        off += 8 + consumed
        yield raw_size, data


def collect_index(source: str) -> list[tuple[str, str]]:
    """Az összes bundle összes bejegyzése: (bundle útvonal, fájl útvonal)."""
    entries: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(source, "bundles_*.nb.*"))):
        for name in iter_bundle_names(path):
            entries.append((path, name))
    return entries


def extract(source: str, patterns: list[str], out_dir: str) -> list[str]:
    regexes = [re.compile(p) for p in patterns]
    wanted: dict[str, list[str]] = {}
    for path in sorted(glob.glob(os.path.join(source, "bundles_*.nb.*"))):
        names = iter_bundle_names(path)
        hits = [n for n in names if any(r.search(n) for r in regexes)]
        if hits:
            wanted[path] = hits
        else:
            wanted[path] = []

    written: list[str] = []
    for path, hits in wanted.items():
        if not hits:
            continue
        wanted_set = set(hits)
        for name, (_raw_size, data) in zip(iter_bundle_names(path), iter_bundle_blocks(path)):
            if name not in wanted_set:
                continue
            target = os.path.join(out_dir, name.replace("/", os.sep))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as fh:
                fh.write(data)
            written.append(name)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="kliens mappa (bundles_*.nb.* fájlokkal)")
    parser.add_argument("--out", default=".client-cache", help="kimeneti mappa")
    parser.add_argument("--match", action="append", default=[], help="regex, amit a fájlútvonalra illesztünk (többször megadható)")
    parser.add_argument("--list", help="csak listázás, nem ír fájlt")
    args = parser.parse_args()

    source = os.path.abspath(args.source)
    if not os.path.isdir(source):
        print(f"forrás mappa nem található: {source}", file=sys.stderr)
        return 1

    if args.list:
        regex = re.compile(args.list)
        entries = collect_index(source)
        hits = sorted({name for _path, name in entries if regex.search(name)})
        print(f"{len(hits)} találat / {len(entries)} bejegyzés")
        for name in hits:
            print(name)
        return 0

    if not args.match:
        parser.error("adj meg legalább egy --match mintát, vagy használd a --list opciót")

    written = extract(source, args.match, os.path.abspath(args.out))
    for name in written:
        print(f"kinyerve: {name}")
    print(f"{len(written)} fájl -> {os.path.abspath(args.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
