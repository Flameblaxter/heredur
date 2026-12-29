#!/usr/bin/env python3
"""A kliensből kinyert textúrákból a weboldalhoz szükséges képek előállítása.

Bemenet:  .client-cache/export_win32/textures/...  (az extract_client_assets.py kimenete)
Kimenet:  public/media/*.webp, public/media/dso-og.png  és  public/favicon.png

A képek színpalettája a kliens UI-textúráiból származik (lásd src/styles/custom.css).
Használat:
    python tools/extract_client_assets.py --match "..."
    python tools/build_site_media.py
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".client-cache", "export_win32", "textures")
OUT_MEDIA = os.path.join(ROOT, "public", "media")
OUT_PUBLIC = os.path.join(ROOT, "public")

# A DSO-paletta (src/styles/custom.css :root) a HTML-oldali képekhez.
BG_TOP = (23, 17, 10)
BG_BOTTOM = (18, 14, 9)
GOLD = (236, 214, 115)
GOLD_SOFT = (216, 185, 91)
TEXT = (240, 228, 200)
TEXT_DIM = (201, 180, 140)

# OG-kép (közösségi megosztás): 1200×630.
OG_SIZE = (1200, 630)
OG_TITLE = "Heredúr"
OG_SUBTITLE = ("Drakensang Online", "magyar wiki és adatbázis")
OG_URL = "dsowiki.hu"

# A feliratokhoz használt betűtípusok (az első, amelyik létezik).
FONT_CANDIDATES = [
    os.path.join("C:", os.sep, "Windows", "Fonts", "segoeuib.ttf"),
    os.path.join("C:", os.sep, "Windows", "Fonts", "segoeui.ttf"),
    os.path.join("C:", os.sep, "Windows", "Fonts", "arialbd.ttf"),
    os.path.join("C:", os.sep, "Windows", "Fonts", "arial.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/Library/Fonts/Arial.ttf",
]

# (forrás a cache-en belül, cél, méret, webp minőség)
JOBS = [
    ("effects/dso_logo_01.dds", "dso-dragon.webp", (256, 256), 88),
    ("ui/artwork_cave.dds", "dso-hero.webp", (768, 384), 80),
    ("ui/artwork_faehrmann.dds", "dso-faehrmann.webp", (768, 384), 80),
]


def _font(size: int, bold: bool = False):
    """Egy létező betűtípus a listából (ha nincs, None – a felirat kimarad)."""
    candidates = FONT_CANDIDATES if bold else FONT_CANDIDATES[1::2] + FONT_CANDIDATES[:1]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return None


def _gradient(size: tuple[int, int]) -> Image.Image:
    """Függőleges sötét gradiens (a DSO-paletta két színéből)."""
    width, height = size
    image = Image.new("RGB", size, BG_BOTTOM)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        ratio = y / max(1, height - 1)
        color = tuple(
            round(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * ratio) for i in range(3)
        )
        draw.line([(0, y), (width, y)], fill=color)
    return image


def build_og_image(logo_source: str) -> None:
    """Közösségi megosztáshoz 1200×630-as OG-kép: sötét háttér, sárkány-logó, cím."""
    canvas = _gradient(OG_SIZE).convert("RGBA")
    width, height = OG_SIZE

    logo = Image.open(logo_source).convert("RGBA")
    logo.thumbnail((360, 360), Image.Resampling.LANCZOS)

    # Arany derengés a logó mögé (elmosott körök).
    glow = Image.new("RGBA", OG_SIZE, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    center_x, center_y = width - 280, height // 2
    for radius, alpha in ((300, 30), (220, 34), (150, 38)):
        glow_draw.ellipse(
            [center_x - radius, center_y - radius, center_x + radius, center_y + radius],
            fill=(*GOLD, alpha),
        )
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    canvas = Image.alpha_composite(canvas, glow)

    logo_x = center_x - logo.width // 2
    logo_y = center_y - logo.height // 2
    canvas.alpha_composite(logo, (logo_x, logo_y))

    draw = ImageDraw.Draw(canvas)
    title_font = _font(112, bold=True)
    subtitle_font = _font(34)
    url_font = _font(26)

    left = 80
    if title_font:
        draw.text((left, 140), OG_TITLE, font=title_font, fill=GOLD)
    # vékony arany vonal a cím alatt
    draw.line([(left, 288), (left + 470, 288)], fill=GOLD_SOFT, width=2)
    if subtitle_font:
        for index, line in enumerate(OG_SUBTITLE):
            draw.text((left, 306 + index * 44), line, font=subtitle_font, fill=TEXT)
    if url_font:
        draw.text((left, 430), OG_URL, font=url_font, fill=GOLD_SOFT)

    dest = os.path.join(OUT_MEDIA, "dso-og.png")
    canvas.convert("RGB").save(dest, "PNG", optimize=True)
    print(f"kész: dso-og.png {OG_SIZE[0]}x{OG_SIZE[1]} ({os.path.getsize(dest) // 1024} kB)")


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
    logo_path = os.path.join(CACHE, "effects", "dso_logo_01.dds")
    logo = Image.open(logo_path).convert("RGBA")
    logo = logo.resize((64, 64), Image.Resampling.LANCZOS)
    favicon = os.path.join(OUT_PUBLIC, "favicon.png")
    logo.save(favicon, "PNG", optimize=True)
    print(f"kész: favicon.png ({os.path.getsize(favicon) // 1024} kB)")

    # OG-kép a közösségi megosztáshoz (og:image)
    build_og_image(logo_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
