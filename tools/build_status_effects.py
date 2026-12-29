#!/usr/bin/env python3
"""Állapothatások (buffok/debuffok) adatbázisa a kliens statuseffect táblájából.

Bemenet:
    .client-cache/export_win32/data/tables/db/statuseffect.ert
    .client-cache/export_win32/language/{hu,en}/db.statuseffect.xml, gui.statuseffects.xml
    public/media/icons/*.webp  – az effektek ikonjai (ha megvannak)

Kimenet:
    public/data/hatasok/index.json + csoportonkénti JSON-ok (EntityDatabase-formátum)

A hatás neve a `LcID` lokalizációs kulcsból vagy az `IDEN` + „Title” kulcsból jön; a
leírás az `IDEN` / `IDEN` + „Desc” / `IDEN` + „Description” kulcsból (ha van).
A „Jelleg” (negatív/pozitív/közmetikai…) a kliens `GROU` jelzőiből származik
(Debuff, CrowdControl, DamageOverTime → negatív; Buff; Costume/Skin/Vanity → kinézet;
Pet → kedvenc; Aura; egyéb); a csoport a `DisabledMatchPvP` jelző alapján PvP-tiltott
vagy általános.

Használat:
    python tools/extract_client_data.py
    python tools/build_status_effects.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import TABLES_DIR, parse_table  # noqa: E402
from build_world_data import OUT_ROOT, strip_markup, write_dataset  # noqa: E402
import set_effects as se  # noqa: E402

ICON_DIR = os.path.join(os.path.dirname(OUT_ROOT), "media", "icons")

# A `GROU` jelzők alapján képzett jellegek: id -> (felirat, ritkasági szín a listához).
KIND_META = {
    "debuff": ("Negatív hatás", "mythic"),
    "buff": ("Pozitív hatás", "uncommon"),
    "kinezet": ("Kinézet", "magic"),
    "kedvenc": ("Kedvenc-hatás", "epic"),
    "aura": ("Aura", "rare"),
    "egyeb": ("Egyéb", "common"),
}

GROUP_NAMES = {"altalanos": "Általános", "pvp-tiltott": "PvP-ben tiltott"}

DEBUFF_FLAGS = {"Debuff", "DebuffUI", "CrowdControl", "DamageOverTime"}
BUFF_FLAGS = {"Buff", "BuffUI", "Heal"}
COSMETIC_FLAGS = {
    "Costume",
    "EffectCostume",
    "Skin",
    "Vanity",
    "VanityTrail",
    "VanityGroundmarker",
}

SUMMARY_LIMIT = 160

# A hatás-táblák (a `statuseffect` az alap, a többi kiegészítő csoport: játékos-
# képességek, események, új kasztok, hátasok, gyűjtőalbum, talentek, buffok, PvP…).
STATUS_TABLES = [
    "statuseffect",
    "statuseffect_player",
    "statuseffect_events",
    "statuseffect_newclass",
    "statuseffect_mounts",
    "statuseffect_stickerbook",
    "statuseffect_talents",
    "statuseffect_buff",
    "statuseffect_pvp",
    "statuseffect_quest",
    "statuseffect_shrines",
    "statuseffect_talents_group",
    "statuseffect_talents_wisdom",
    "statuseffect_newclass_talents",
    "statuseffect_asia",
]


def read_table(name: str) -> list[dict]:
    """Egy hatás-tábla sorai (ha a fájl nincs kinyerve, üres lista)."""
    path = os.path.join(TABLES_DIR, f"{name}.ert")
    if not os.path.exists(path):
        return []
    return parse_table(name)


def flags_of(row: dict) -> set[str]:
    """A `GROU` és `ExGr` mezők jelzői halmazként."""
    tokens: set[str] = set()
    for field in ("GROU", "ExGr"):
        for token in (row.get(field) or "").split(";"):
            token = token.strip()
            if token:
                tokens.add(token)
    return tokens


def classify(flags: set[str]) -> str:
    """Jelleg: a jelzők alapján (a közmetikai és kedvenc-hatások elöl)."""
    if flags & COSMETIC_FLAGS:
        return "kinezet"
    if "Pet" in flags:
        return "kedvenc"
    if flags & DEBUFF_FLAGS:
        return "debuff"
    if flags & BUFF_FLAGS:
        return "buff"
    if "Aura" in flags:
        return "aura"
    return "egyeb"


def group_of(flags: set[str]) -> str:
    return "pvp-tiltott" if "DisabledMatchPvP" in flags else "altalanos"


def localized(key: str, lang: dict[str, str]) -> str:
    """Egy nyelvi szöveg a kulcsból (a „Localize:” helyőrzőket kihagyva)."""
    text = (lang.get(key) or "").strip()
    if not text or text.startswith("Localize:"):
        return ""
    return text


def name_keys(row: dict) -> list[str]:
    """A név lehetséges kulcsai: `LcID`, majd `IDEN` + „Title”."""
    keys: list[str] = []
    lcid = (row.get("LcID") or "").strip()
    if lcid:
        keys.append(lcid)
    iden = (row.get("IDEN") or "").strip()
    if iden:
        keys.append(f"{iden}Title")
    return keys


def name_of(row: dict, lang: dict[str, str]) -> str:
    for key in name_keys(row):
        text = localized(key, lang)
        if text:
            return text
    return ""


def desc_keys(row: dict) -> list[str]:
    """A leírás lehetséges kulcsai (`IDEN`, + Desc/Description, illetve az LcID tőve)."""
    keys: list[str] = []
    iden = (row.get("IDEN") or "").strip()
    if iden:
        keys.extend([f"{iden}Desc", iden, f"{iden}Description"])
    lcid = (row.get("LcID") or "").strip()
    if lcid.endswith("Title"):
        keys.append(lcid[: -len("Title")])
    if lcid:
        keys.append(f"{lcid}Desc")
    return keys


def desc_of(row: dict, lang: dict[str, str]) -> str:
    for key in desc_keys(row):
        text = localized(key, lang)
        if text:
            return se.normalize_game_text(text)
    return ""


def icon_of(row: dict) -> str:
    """Az ikon útvonala, ha az oldalon létezik a webp (különben üres)."""
    icon = (row.get("ICON") or "").strip()
    if not icon:
        return ""
    return icon if os.path.exists(os.path.join(ICON_DIR, f"{icon}.webp")) else ""


def build() -> int:
    hu = se.strings("hu")
    en = se.strings("en")
    rows: list[dict] = []
    for table in STATUS_TABLES:
        rows.extend(read_table(table))
    kind_names = {key: meta[0] for key, meta in KIND_META.items()}
    records: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        iden = (row.get("IDEN") or "").strip()
        if not iden or iden in seen:
            continue
        name = name_of(row, hu) or name_of(row, en)
        if not name or name.startswith("#"):
            continue
        seen.add(iden)
        name_en = name_of(row, en)
        flags = flags_of(row)
        kind = classify(flags)
        kind_label, color = KIND_META[kind]
        group = group_of(flags)
        desc = desc_of(row, hu) or desc_of(row, en)
        plain = " ".join(strip_markup(desc).split())[:SUMMARY_LIMIT]
        grou = (row.get("GROU") or "").strip()
        summary_bits = [kind_label]
        if grou:
            summary_bits.append(grou)
        if plain:
            summary_bits.append(plain)
        summary = " · ".join(summary_bits[:2])
        if plain:
            summary = f"{summary} – {plain}"
        summary = summary[: SUMMARY_LIMIT + 60]

        details: list[list[str]] = [
            ["Jelleg", kind_label],
            ["Csoport", GROUP_NAMES[group]],
        ]
        if grou:
            details.append(["Kliens-csoportok", grou])
        details.append(["Max. halmozódás", (row.get("MSTS") or "–").strip() or "–"])
        details.append(["Azonosító", iden])

        sections: list[dict] = []
        if desc:
            sections.append({"title": "Leírás", "items": [{"name": "", "text": desc}]})

        record: dict = {
            "id": iden,
            "name": name,
            "kind": kind,
            "group": group,
            "level": [0, 0],
            "summary": summary,
            "color": color,
            "details": details,
        }
        if name_en and name_en != name:
            record["nameEn"] = name_en
        icon = icon_of(row)
        if icon:
            record["icon"] = icon
        if sections:
            record["sections"] = sections
        records.append(record)

    written = write_dataset(
        "hatasok",
        "Állapothatások",
        records,
        kind_names,
        GROUP_NAMES,
        "Drakensang Online kliens – statuseffect.ert és a nyelvi fájlok (db.statuseffect, gui.statuseffects)",
    )
    return written


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Állapothatások (buffok/debuffok)")
    total = build()
    data = os.path.join(OUT_ROOT, "hatasok", "index.json")
    print(f"  {total} hatás kiírva ({data})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
