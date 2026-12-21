#!/usr/bin/env python3
"""A kliensből kinyert textúrákból a weboldalhoz szükséges képek előállítása.

Bemenet:  .client-cache/export_win32/textures/...  (az extract_client_assets.py kimenete)
Kimenet:  public/media/*.webp  és  public/favicon.png

A képek színpalettája a kliens UI-textúráiból származik (lásd src/styles/custom.css).
Használat:
    python tools/extract_client_assets.py --match "..."
    python tools/build_site_media.py
"""

from __future__ import annotations

import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".client-cache", "export_win32", "textures")
OUT_MEDIA = os.path.join(ROOT, "public", "media")
OUT_PUBLIC = os.path.join(ROOT, "public")

# (forrás a cache-en belül, cél, méret, webp minőség)
JOBS = [
    ("effects/dso_logo_01.dds", "dso-dragon.webp", (256, 256), 88),
    ("ui/artwork_cave.dds", "dso-hero.webp", (768, 384), 80),
    ("ui/artwork_faehrmann.dds", "dso-faehrmann.webp", (768, 384), 80),
]


def main() -> int:
    os.makedirs(OUT_MEDIA, exist_ok=True)
    for src_rel, dest_name, size, quality in JOBS:
        src = os.path.join(CACHE, src_rel.replace("/", os.sep))
        if not os.path.exists(src):
            raise SystemExit(f"hiányzó forrás: {src} (futtasd az extract_client_assets.py-t)")
        img = Image.open(src).convert("RGBA")
        img = img.resize(size, Image.Resampling.LANCZOS)
        dest = os.path.join(OUT_MEDIA, dest_name)
        img.save(dest, "WEBP", quality=quality, method=6)
        print(f"kész: {dest_name} {img.size[0]}x{img.size[1]} ({os.path.getsize(dest) // 1024} kB)")

    # favicon a sárkány-logóból
    logo = Image.open(os.path.join(CACHE, "effects", "dso_logo_01.dds")).convert("RGBA")
    logo = logo.resize((64, 64), Image.Resampling.LANCZOS)
    favicon = os.path.join(OUT_PUBLIC, "favicon.png")
    logo.save(favicon, "PNG", optimize=True)
    print(f"kész: favicon.png ({os.path.getsize(favicon) // 1024} kB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
