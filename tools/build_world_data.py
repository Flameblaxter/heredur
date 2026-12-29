#!/usr/bin/env python3
"""Világ-adatbázisok építése a kliensből: szörnyek, területek, küldetések.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/monster*.ert          – szörnyek (alap, boss, event, pvp)
    export_win32/data/tables/db/travelmap*.ert        – utazási térképek, régiók
    export_win32/data/tables/db/map_templates.ert     – térkép-sablonok (típus, szintek)
    export_win32/data/tables/db/chapter.ert, act.ert  – fejezetek, aktusok
    export_win32/language/{hu,en}/db.*.xml            – szövegek (db.monster, db.travelmap, db.chapter)
    export_win32/language/{hu,en}/gui.*.xml           – régiónevek, térkép-tooltipek
    export_win32/language/{hu,en}/quest.*.xml         – küldetésszövegek

Kimenet (datasetenként index.json + csoportonkénti JSON-ok):
    public/data/szornyek/      – szörnyek
    public/data/teruletek/     – térképek, régiók és fejezetek
    public/data/kuldetesek/    – küldetések

Használat:
    python tools/extract_client_data.py
    python tools/build_world_data.py
"""

from __future__ import annotations

import collections
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import (  # noqa: E402
    DAMAGE_TYPES,
    SKILL_TYPES,
    clean_text,
    load_language,
    normalize_game_text,
    parse_table,
    stable_generated,
    to_float,
    to_int,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANG_DIR = os.path.join(ROOT, ".client-cache", "export_win32", "language")
OUT_ROOT = os.path.join(ROOT, "public", "data")

# Sebzéstípusok magyar feliratai (a monster RESI mezőjéhez).
RESISTANCE_LABELS = {
    "Fire": "Tűz",
    "Ice": "Jég",
    "Lightning": "Villám",
    "Poison": "Méreg",
    "DarkMagic": "Fekete mágia",
    "NetherMagic": "Alvilági mágia",
    "Physical": "Fizikai",
}

# Szörny-rangok (RANK): slug, magyar felirat, szín.
MONSTER_RANKS = {
    "Rank_monster": ("monster", "Szörny", "common"),
    "Rank_add": ("add", "Kísérő szörny", "uncommon"),
    "Rank_champion": ("champion", "Bajnok", "epic"),
    "Rank_leader": ("leader", "Vezető", "rare"),
    "Rank_sentinel": ("sentinel", "Őrszem", "set"),
    "Rank_guardian": ("guardian", "Őrző", "magic"),
    "Rank_boss": ("boss", "Boss", "unique"),
    "Rank_boss_no_loot": ("boss_no_loot", "Boss (zsákmány nélkül)", "unique"),
    "Rank_boss_lead": ("boss_lead", "Főboss", "unique"),
    "Rank_manifested_fear": ("manifested_fear", "Megtestesült félelem", "mythic"),
    "Rank_boss_endlesstower": ("boss_endlesstower", "Torony-boss", "unique"),
}

# Térkép-típusok (MDAT): slug, magyar felirat, szín.
MAP_TYPES = {
    "Hub": ("hub", "Városi terület", "unique"),
    "ClosedPVE": ("closedpve", "Kazamata", "rare"),
    "OpenPVE": ("openpve", "Vadon", "uncommon"),
    "Boss": ("boss", "Boss-kazamata", "epic"),
}

MONSTER_TABLES = [
    ("monster", "Alap szörny"),
    ("monster_boss", "Boss"),
    ("monster_event", "Event-szörny"),
    ("monster_pvp", "PvP-szörny"),
]


def strip_markup(text: str) -> str:
    """Játék-színkódok és egyéb <...> tagok eltávolítása (összefoglalókhoz)."""
    return re.sub(r"<[^>]+>", "", text or "")


def pretty_rank(raw: str) -> str:
    """Ismeretlen Rank_* érték emberi felirata (pl. Rank_groupchest -> Groupchest)."""
    label = (raw or "").replace("Rank_", "").replace("_", " ").strip()
    return label[:1].upper() + label[1:] if label else "Szörny"


def slugify(value: str) -> str:
    text = unicodedata.normalize("NFD", str(value or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "egyeb"


def load_gui_window(lang: str) -> dict[str, str]:
    """gui.window.xml összes szövege (kategóriától függetlenül)."""
    path = os.path.join(LANG_DIR, lang, "gui.window.xml")
    if not os.path.exists(path):
        return {}
    root = ET.parse(path).getroot()
    out: dict[str, str] = {}
    for category in root:
        for item in category.findall("item"):
            key = item.get("name")
            text = clean_text(item.text)
            if key and text:
                out.setdefault(key, text)
    return out


def region_names(hu_gui: dict[str, str], en_gui: dict[str, str]) -> dict[str, str]:
    """Régió-kód -> megjelenő név a gui.window.travelmap kulcsaiból."""
    names: dict[str, str] = {}
    skip_prefixes = ("Tooltip_", "Desc_", "travel", "display")
    for source in (en_gui, hu_gui):
        for key, text in source.items():
            if any(key.startswith(prefix) for prefix in skip_prefixes):
                continue
            if len(text) > 40:
                continue
            names.setdefault(key.lower(), text)
    return names


def region_display(raw: str, regions: dict[str, str]) -> str:
    if not raw:
        return "Egyéb"
    return regions.get(raw.lower(), raw)


def format_level(level: list[int] | None) -> str:
    if not level:
        return ""
    low, high = level
    if not low and not high:
        return ""
    if not high or high == low:
        return str(low or high)
    return f"{low}–{high}"


def format_resistances(raw: str) -> str:
    parts = []
    for token in (raw or "").split(";"):
        if ":" not in token:
            continue
        key, value = token.split(":", 1)
        label = RESISTANCE_LABELS.get(key.strip(), key.strip())
        parts.append(f"{label} {value.strip()}")
    return " · ".join(parts)


def parse_desc_level(text: str) -> list[int] | None:
    """„17-20. szint” / „40. szint” szövegből szinttartomány."""
    match = re.search(r"(\d+)\s*[-–]\s*(\d+)", text or "")
    if match:
        return [int(match.group(1)), int(match.group(2))]
    match = re.search(r"(\d+)\.\s*szint", text or "")
    if match:
        value = int(match.group(1))
        return [value, value]
    return None


def write_dataset(
    dataset: str,
    title: str,
    records: list[dict],
    kind_names: dict[str, str],
    group_names: dict[str, str],
    source: str,
) -> int:
    """index.json + csoportonkénti JSON-ok kiírása."""
    out_dir = os.path.join(OUT_ROOT, dataset)
    os.makedirs(out_dir, exist_ok=True)
    for old in glob.glob(os.path.join(out_dir, "*.json")):
        os.remove(old)

    by_group: dict[str, list[dict]] = collections.defaultdict(list)
    for record in records:
        by_group[record["group"]].append(record)

    group_meta = []
    for group_id in sorted(by_group, key=lambda g: (-len(by_group[g]), group_names.get(g, g))):
        items = sorted(by_group[group_id], key=lambda r: (r["name"].lower(), r["id"]))
        group_meta.append(
            {"id": group_id, "name": group_names.get(group_id, group_id), "count": len(items)}
        )
        with open(os.path.join(out_dir, f"{group_id}.json"), "w", encoding="utf-8") as fh:
            json.dump(items, fh, ensure_ascii=False, separators=(",", ":"))

    kind_counts = collections.Counter(r["kind"] for r in records)
    kind_meta = [
        {"id": kind, "name": kind_names.get(kind, kind), "count": count}
        for kind, count in sorted(
            kind_counts.items(), key=lambda kv: (-kv[1], kind_names.get(kv[0], kv[0]))
        )
    ]

    index = {
        "dataset": dataset,
        "title": title,
        "generated": dt.date.today().isoformat(),
        "source": source,
        "total": len(records),
        "groups": group_meta,
        "kinds": kind_meta,
        "records": [
            {
                "id": r["id"],
                "name": r["name"],
                **({"nameEn": r["nameEn"]} if r.get("nameEn") else {}),
                "kind": r["kind"],
                "group": r["group"],
                "level": r.get("level") or [0, 0],
                "summary": r.get("summary", ""),
                "color": r.get("color", "common"),
                **({"icon": r["icon"]} if r.get("icon") else {}),
                # Opcionális, csak bizonyos adatbázisoknál (pl. bolt): ár és akció-jelző.
                **({"price": r["price"]} if r.get("price") else {}),
                **({"sale": True} if r.get("sale") else {}),
            }
            for r in sorted(records, key=lambda r: (r["name"].lower(), r["id"]))
        ],
    }
    index_path = os.path.join(out_dir, "index.json")
    index = stable_generated(index, index_path)
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))
    return len(records)



# Szörny-képességek célzástípusai (TaTY mező).
MONSTER_SKILL_TARGETS = {
    "Radius": "Terület",
    "Actor": "Célpont",
    "User": "Önmaga",
    "Angle": "Szög",
    "Cone": "Kúp",
    "RandomPosition": "Véletlen pont",
}

# Szörny-típus (ViTy), méret (ASID) és szint-skálázás (SCTY) feliratai.
MONSTER_TYPES = {
    "Monster": "Szörny",
    "MiniBossMonster": "Mini-bossz",
    "BossMonster": "Boss",
    "PvPDestroyable": "PvP-ben elpusztítható",
}
MONSTER_SIZES = {"small": "Kicsi", "medium": "Közepes", "large": "Nagy"}
MONSTER_SCALING = {
    "ToPlayerLevel": "A játékos szintjéhez",
    "NoScaling": "Nincs skálázás",
    "ToMapConfigID": "A térkép szintjéhez",
}

# A szörny-rangok szorzói (monsterranks.ert mezői).
RANK_FACTOR_FIELDS = [
    ("Életerő", "HPFR"),
    ("Sebzés (min)", "MIDF"),
    ("Sebzés (max)", "MADF"),
    ("Pajzs", "SHDF"),
    ("Ellenállás", "RESF"),
    ("XP", "XPKF"),
    ("Arany XP", "GXKF"),
]


def format_damage_types(raw: str) -> str:
    parts = []
    for token in (raw or "").split(";"):
        if not token.strip():
            continue
        key, _, share = token.partition(":")
        label = DAMAGE_TYPES.get(key.strip(), key.strip())
        share = share.strip()
        if share:
            parts.append(f"{label} {int(round(to_float(share) * 100))}%")
        else:
            parts.append(label)
    return " + ".join(parts)


def describe_monster_skills(
    raw: str, skill_lookup: dict[str, dict], hu: dict[str, str], en: dict[str, str]
) -> list[dict]:
    """A szörny SKLZ mezőjének képességei: név (ha lokalizált) és kliens-tulajdonságok."""
    items: list[dict] = []
    for token in (raw or "").split(","):
        token = token.strip()
        if not token:
            continue
        match = re.match(r"^(.*?)[:;](\d+)$", token)
        skill_id = (match.group(1) if match else token).strip()
        count = match.group(2) if match else ""
        if not skill_id:
            continue
        row = skill_lookup.get(skill_id, {})
        name = ""
        if row:
            base = row.get("NAME", "")
            for key in (f"{base}_defaultTitle", f"{base}Title"):
                name = clean_text(hu.get(key)) or clean_text(en.get(key))
                if name:
                    break
        meta_bits: list[str] = []
        if row:
            skill_type = SKILL_TYPES.get(row.get("SKTY", ""), "")
            if skill_type:
                meta_bits.append(skill_type)
            damage = format_damage_types(row.get("DATY", ""))
            if damage:
                meta_bits.append(damage)
            target = MONSTER_SKILL_TARGETS.get(row.get("TaTY", ""), "")
            if target:
                meta_bits.append(target)
            rang = row.get("RANG", "")
            if rang and rang not in ("0", "0.0"):
                meta_bits.append(f"{rang} m")
            cooldown = row.get("CODO", "")
            if cooldown and cooldown not in ("0", "0.0"):
                meta_bits.append(f"{cooldown} s")
        if count and int(count) > 1:
            meta_bits.append(f"{count}×")
        items.append({"name": name or skill_id, "meta": " · ".join(meta_bits)})
    return items


def build_monsters(hu: dict[str, str], en: dict[str, str], regions: dict[str, str]) -> int:
    kind_names: dict[str, str] = {}
    group_names: dict[str, str] = {}
    records: list[dict] = []
    seen: set[str] = set()
    skill_lookup = {row.get("IDEN", ""): row for row in parse_table("skill_monster")}
    for row in parse_table("skill_bossmonster"):
        skill_lookup.setdefault(row.get("IDEN", ""), row)
    rank_rows = {row.get("IDEN", ""): row for row in parse_table("monsterranks")}

    for table, source_label in MONSTER_TABLES:
        for row in parse_table(table):
            iden = row.get("IDEN", "")
            if not iden or iden in seen:
                continue
            name = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
            if not name or not name.strip("?").strip():
                continue
            name_en = clean_text(en.get(f"{iden}Title"))
            seen.add(iden)

            rank_raw = row.get("RANK", "")
            kind, kind_label, color = MONSTER_RANKS.get(
                rank_raw, (slugify(rank_raw or "monster"), pretty_rank(rank_raw), "common")
            )
            kind_names.setdefault(kind, kind_label)

            region_raw = row.get("Regi", "")
            group_display = region_display(region_raw, regions)
            group = slugify(group_display)
            group_names.setdefault(group, group_display)

            lvl_low = to_int(row.get("MIND", ""))
            lvl_high = to_int(row.get("MAXD", ""))
            if not lvl_low and not lvl_high:
                clvl = to_int(row.get("CLVL", ""))
                lvl_low = lvl_high = clvl
            level = [lvl_low, lvl_high] if (lvl_low or lvl_high) else None

            details: list[list[str]] = []
            if level:
                details.append(["Szint", format_level(level)])
            for label, col in (
                ("Életerő", "HIPO"),
                ("Páncél", "ARMR"),
                ("Támadási sebesség", "ARSP"),
                ("Mozgási sebesség", "RUSP"),
                ("Agresszió", "AGGR"),
                ("Észlelési távolság", "ESCR"),
            ):
                value = row.get(col, "")
                if value and value not in ("0", "0.0"):
                    details.append([label, value])
            resistances = format_resistances(row.get("RESI", ""))
            if resistances:
                details.append(["Ellenállások", resistances])
            monster_type = MONSTER_TYPES.get(row.get("ViTy", ""), row.get("ViTy", ""))
            if monster_type:
                details.append(["Szörny-típus", monster_type])
            size = MONSTER_SIZES.get(row.get("ASID", ""), row.get("ASID", ""))
            if size:
                details.append(["Méret", size])
            shield = (row.get("SHLD") or "").strip()
            if shield and shield not in ("0", "0.0"):
                details.append(["Pajzs", shield])
            scaling = MONSTER_SCALING.get(row.get("SCTY", ""), row.get("SCTY", ""))
            if scaling:
                details.append(["Szint-skálázás", scaling])
            if row.get("GRFX"):
                details.append(["Modell", row["GRFX"]])
            if row.get("ChrS"):
                details.append(["Modell-azonosító", row["ChrS"]])
            details.append(["Rang", kind_label])
            rank_row = rank_rows.get(rank_raw, {})
            if rank_row:
                factors = []
                for label, col in RANK_FACTOR_FIELDS:
                    value = rank_row.get(col, "")
                    if value and value not in ("0", "0.0", "1", "1.0"):
                        factors.append(f"{label} ×{value}")
                if factors:
                    details.append(["Rang szorzói", " · ".join(factors)])
            details.append(["Régió", group_display])
            if row.get("BHAV"):
                details.append(["Viselkedés", row["BHAV"]])
            if row.get("LOOT"):
                details.append(["Zsákmány", row["LOOT"]])
            details.append(["Forrás", source_label])

            sections: list[dict] = []
            skills = describe_monster_skills(row.get("SKLZ", ""), skill_lookup, hu, en)
            if skills:
                sections.append({"title": "Képességek", "items": skills})

            summary_bits = [kind_label]
            if group_display != "Egyéb":
                summary_bits.append(group_display)
            if level:
                summary_bits.append(f"{format_level(level)}. szint")

            records.append(
                {
                    "id": iden,
                    "name": name,
                    **({"nameEn": name_en} if name_en and name_en != name else {}),
                    "kind": kind,
                    "group": group,
                    "level": level or [0, 0],
                    "color": color,
                    "summary": " · ".join(summary_bits),
                    "details": details,
                    "sections": sections,
                }
            )

    return write_dataset(
        "szornyek",
        "Szörnyek",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – monster*.ert és db.monster.xml",
    )



def build_areas(
    hu: dict[str, str], en: dict[str, str], hu_gui: dict[str, str], en_gui: dict[str, str],
    regions: dict[str, str],
) -> int:
    kind_names: dict[str, str] = {}
    group_names: dict[str, str] = {}
    records: list[dict] = []

    travel = {row.get("IDEN", ""): row for row in parse_table("travelmap")}
    templates = {row.get("MATE", ""): row for row in parse_table("map_templates")}
    acts = {row.get("IDEN", ""): row for row in parse_table("act")}
    chapters = parse_table("chapter")

    def map_name(map_id: str) -> tuple[str, str]:
        name_hu = clean_text(hu.get(f"{map_id}Title"))
        name_en = clean_text(en.get(f"{map_id}Title"))
        suffix = map_id.split("_", 1)[1] if "_" in map_id else map_id
        if not name_hu:
            name_hu = clean_text(hu_gui.get(f"Tooltip_{suffix}")) or clean_text(
                en_gui.get(f"Tooltip_{suffix}")
            )
        if not name_en:
            name_en = clean_text(en_gui.get(f"Tooltip_{suffix}"))
        return name_hu, name_en

    def map_desc(map_id: str) -> str:
        suffix = map_id.split("_", 1)[1] if "_" in map_id else map_id
        return clean_text(hu_gui.get(f"Desc_{suffix}")) or clean_text(en_gui.get(f"Desc_{suffix}"))

    map_ids = sorted(set(travel) | set(templates))
    for map_id in map_ids:
        name, name_en = map_name(map_id)
        if not name:
            continue
        template = templates.get(map_id, {})
        travel_row = travel.get(map_id, {})
        type_raw = template.get("MDAT", "")
        kind, kind_label, color = MAP_TYPES.get(
            type_raw, (slugify(type_raw or "terulet"), type_raw or "Terület", "common")
        )
        kind_names.setdefault(kind, kind_label)

        region_raw = travel_row.get("Regi") or template.get("Regi") or ""
        group_display = region_display(region_raw, regions)
        group = slugify(group_display)
        group_names.setdefault(group, group_display)

        lvl_low = to_int(template.get("MLvl", ""))
        lvl_high = to_int(template.get("MSLV", ""))
        level = [lvl_low, lvl_high] if (lvl_low or lvl_high) else parse_desc_level(map_desc(map_id))

        details: list[list[str]] = [
            ["Régió", group_display],
            ["Típus", kind_label],
        ]
        if level:
            details.append(["Szinttartomány", format_level(level)])
        chapter_raw = template.get("CHRE", "")
        if chapter_raw:
            chapter_key = chapter_raw.replace(" ", "").lower()
            details.append(["Fejezet", regions.get(chapter_key, chapter_raw)])
        details.append(["Utazási pont", "Igen" if travel_row else "Nem"])
        if travel_row.get("MAPL"):
            details.append(["Térkép-szint", travel_row["MAPL"]])
        details.append(["Térkép azonosító", map_id])

        summary_bits = [kind_label]
        if group_display != "Egyéb":
            summary_bits.append(group_display)
        if level:
            summary_bits.append(f"{format_level(level)}. szint")

        map_description = normalize_game_text(map_desc(map_id)) if map_desc(map_id) else ""
        # A térkép-leírás néha csak a szinttartomány (pl. „17-20. szint”) – azt nem írjuk leírásnak.
        if map_description and re.fullmatch(
            r"\d+(?:\s*[-–]\s*\d+)?\.?\s*szint\.?", map_description.strip(), flags=re.IGNORECASE
        ):
            map_description = ""
        area_sections: list[dict] = []
        if map_description:
            area_sections.append({"title": "Leírás", "items": [{"name": "", "text": map_description}]})

        records.append(
            {
                "id": map_id,
                "name": name,
                **({"nameEn": name_en} if name_en and name_en != name else {}),
                "kind": kind,
                "group": group,
                "level": level or [0, 0],
                "color": color,
                "summary": " · ".join(summary_bits),
                "details": details,
                "sections": area_sections,
            }
        )

    # --- fejezetek (chapter.ert + db.chapter.xml) ---------------------------
    kind_names.setdefault("chapter", "Fejezet")
    for row in chapters:
        chapter_id = row.get("IDEN", "")
        name = clean_text(hu.get(f"{chapter_id}Title")) or clean_text(en.get(f"{chapter_id}Title"))
        if not chapter_id or not name:
            continue
        name_en = clean_text(en.get(f"{chapter_id}Title"))
        act_id = row.get("CTID", "")
        act_row = acts.get(act_id, {})
        act_num = to_int(act_row.get("CTNU", ""))
        if act_id == "act_00" or (not act_num and act_id == "act_00"):
            group_display = "Prológus"
        elif act_num:
            group_display = f"{act_num}. akt"
        else:
            group_display = act_id or "Egyéb"
        group = slugify(group_display)
        group_names.setdefault(group, group_display)

        chapter_type = row.get("CHCo", "")
        details = [
            ["Aktus", group_display],
            ["Típus", "Fő történet" if chapter_type == "Main" else chapter_type or "Fejezet"],
        ]
        if row.get("CHNU"):
            details.append(["Fejezet sorszáma", row["CHNU"]])
        details.append(["Fejezet azonosító", chapter_id])

        records.append(
            {
                "id": chapter_id,
                "name": name,
                **({"nameEn": name_en} if name_en and name_en != name else {}),
                "kind": "chapter",
                "group": group,
                "level": [0, 0],
                "color": "unique",
                "summary": f"Fejezet · {group_display}",
                "details": details,
                "sections": [],
            }
        )

    return write_dataset(
        "teruletek",
        "Területek",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – travelmap, map_templates, chapter táblák és db.travelmap/db.chapter/gui.window szövegek",
    )



QUEST_TEXT_LABELS = [("offer", "Ajánlat"), ("progress", "Folyamat"), ("complete", "Befejezés")]
QUEST_RESERVED_KEYS = {"title", "offer", "progress", "complete"}


def load_quest_file(path: str) -> dict[str, str]:
    root = ET.parse(path).getroot()
    out: dict[str, str] = {}
    for category in root:
        for item in category.findall("item"):
            key = item.get("name")
            text = (item.text or "").strip()
            if key and text:
                out.setdefault(key, text)
    return out


def build_quests(hu: dict[str, str], en: dict[str, str], hu_gui: dict[str, str], en_gui: dict[str, str]) -> int:
    hu_files = {
        os.path.basename(p)[len("quest.") : -len(".xml")]: p
        for p in glob.glob(os.path.join(LANG_DIR, "hu", "quest.*.xml"))
    }
    en_files = {
        os.path.basename(p)[len("quest.") : -len(".xml")]: p
        for p in glob.glob(os.path.join(LANG_DIR, "en", "quest.*.xml"))
    }

    # térkép-prefix (pl. "a0200") -> térképnév, hogy a küldetések helyszínhez köthetők legyenek
    map_prefix_names: dict[str, str] = {}
    for table, id_column in (("travelmap", "IDEN"), ("map_templates", "MATE")):
        for row in parse_table(table):
            map_id = row.get(id_column, "")
            if not map_id:
                continue
            name = clean_text(hu.get(f"{map_id}Title")) or clean_text(en.get(f"{map_id}Title"))
            if not name:
                suffix = map_id.split("_", 1)[1] if "_" in map_id else map_id
                name = clean_text(hu_gui.get(f"Tooltip_{suffix}")) or clean_text(
                    en_gui.get(f"Tooltip_{suffix}")
                )
            if name:
                map_prefix_names.setdefault(map_id.split("_")[0].lower(), name)

    kind_names: dict[str, str] = {}
    group_names: dict[str, str] = {}
    records: list[dict] = []

    for quest_id in sorted(set(hu_files) | set(en_files)):
        if not quest_id or quest_id.lower().startswith("test"):
            continue
        hu_items = load_quest_file(hu_files[quest_id]) if quest_id in hu_files else {}
        en_items = load_quest_file(en_files[quest_id]) if quest_id in en_files else {}
        title = clean_text(hu_items.get("title")) or clean_text(en_items.get("title"))
        if not title:
            continue
        # A kliens teszt-/helyőrző küldetései („Teendő”, „ToDo”) nem kerülnek be.
        if title.strip().lower() in {"teendő", "teendo", "todo"}:
            continue
        name_en = clean_text(en_items.get("title"))

        qid_low = quest_id.lower()
        if "pvp" in qid_low:
            kind, kind_label, color = "pvp", "PvP-küldetés", "rare"
        elif "daily" in qid_low:
            kind, kind_label, color = "daily", "Napi küldetés", "magic"
        elif qid_low.startswith(("e-", "e_", "ce")) or "event" in qid_low:
            kind, kind_label, color = "event", "Event-küldetés", "epic"
        else:
            kind, kind_label, color = "quest", "Küldetés", "unique"
        kind_names.setdefault(kind, kind_label)

        prefix = re.split(r"[-_]", quest_id)[0].lower()
        fallback_group = {
            "event": "Eventek",
            "pvp": "PvP",
            "daily": "Napi küldetések",
        }.get(kind, "Egyéb")
        group_display = map_prefix_names.get(prefix) or fallback_group
        group = slugify(group_display)
        group_names.setdefault(group, group_display)

        def text_for(key: str) -> str:
            raw = hu_items.get(key) or en_items.get(key) or ""
            return normalize_game_text(raw) if raw else ""

        sections: list[dict] = []
        dialogue = []
        for key, label in QUEST_TEXT_LABELS:
            text = text_for(key)
            if text:
                dialogue.append({"name": label, "text": text})
        if dialogue:
            sections.append({"title": "Küldetés szövegei", "items": dialogue})

        objectives = []
        for key in sorted(hu_items):
            if key in QUEST_RESERVED_KEYS or key.endswith(".f"):
                continue
            text = text_for(key)
            if not text:
                continue
            objectives.append(
                {"name": text, "meta": "Teljesítve" if key.endswith("Final") else "Cél"}
            )
        if objectives:
            sections.append({"title": "Célok", "items": objectives})

        offer = text_for("offer")
        summary = re.sub(r"\s+", " ", strip_markup(offer)).strip()
        if len(summary) > 160:
            summary = summary[:157].rstrip() + "…"
        if not summary:
            summary = f"{kind_label} · {group_display}"

        records.append(
            {
                "id": quest_id,
                "name": title,
                **({"nameEn": name_en} if name_en and name_en != title else {}),
                "kind": kind,
                "group": group,
                "level": [0, 0],
                "color": color,
                "summary": summary,
                "details": [
                    ["Típus", kind_label],
                    ["Helyszín", group_display],
                    ["Küldetés azonosító", quest_id],
                ],
                "sections": sections,
            }
        )

    return write_dataset(
        "kuldetesek",
        "Küldetések",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – language/{hu,en}/quest.*.xml",
    )


def main() -> int:
    hu = load_language("hu")
    en = load_language("en")
    hu_gui = load_gui_window("hu")
    en_gui = load_gui_window("en")
    regions = region_names(hu_gui, en_gui)

    print("== Szörnyek")
    print(f"  {build_monsters(hu, en, regions)} szörny")
    print("== Területek")
    print(f"  {build_areas(hu, en, hu_gui, en_gui, regions)} terület")
    print("== Küldetések")
    print(f"  {build_quests(hu, en, hu_gui, en_gui)} küldetés")
    print(f"kimenet: {OUT_ROOT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

