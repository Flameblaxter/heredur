#!/usr/bin/env python3
"""Kiegészítő adatbázisok a kliensből: teljesítmények, szettek, receptek, NPC-k.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/achievements.ert, achievementscategory.ert
    export_win32/data/tables/db/itemset.ert
    export_win32/data/tables/db/craftingrecipes*.ert
    export_win32/data/tables/db/npc.ert
    export_win32/language/{hu,en}/db.*.xml, gui.*.xml
    public/data/targyadatbazis/*.json         – tárgynevek az eredményekhez/összetevőkhöz

Kimenet:
    public/data/teljesitmenyek/   – teljesítmények (kategóriákkal, pontszámmal, leírással)
    public/data/szettek/          – tárgy-szettek (darabok, bónuszok)
    public/data/receptek/         – kézműves receptek (összetevők, eredmény)
    public/data/npck/             – NPC-k (szerep, helyszín, modell)

Használat:
    python tools/extract_client_data.py
    python tools/build_extra_data.py
"""

from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import (  # noqa: E402
    clean_text,
    load_language,
    normalize_game_text,
    parse_table,
    to_float,
    to_int,
)
from build_world_data import (  # noqa: E402
    LANG_DIR,
    OUT_ROOT,
    load_gui_window,
    slugify,
    strip_markup,
    write_dataset,
)

ITEM_DIR = os.path.join(OUT_ROOT, "targyadatbazis")

# ---------------------------------------------------------------------------
# Közös segédfüggvények
# ---------------------------------------------------------------------------


def load_xml_file(relative: str, lang: str = "hu") -> dict[str, str]:
    """Egy nyelvi XML (pl. db.achievementtitles.xml) összes szövege."""
    path = os.path.join(LANG_DIR, lang, relative)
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


_item_cache: dict[str, dict] | None = None


def item_index() -> dict[str, dict]:
    """Tárgy-ID -> a generált tárgyadatbázis rekordja."""
    global _item_cache
    if _item_cache is None:
        items: dict[str, dict] = {}
        for path in glob.glob(os.path.join(ITEM_DIR, "*.json")):
            if path.endswith("index.json"):
                continue
            with open(path, encoding="utf-8") as fh:
                for record in json.load(fh):
                    items[str(record.get("id", "")).lower()] = record
        _item_cache = items
    return _item_cache


def item_record(item_id: str) -> dict:
    return item_index().get(str(item_id or "").strip().lower(), {})


_item_meta: dict | None = None


def item_meta() -> dict:
    """A tárgyadatbázis index.json helyesírási térképei (típusok, helyek, ritkaságok)."""
    global _item_meta
    if _item_meta is None:
        path = os.path.join(ITEM_DIR, "index.json")
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
        _item_meta = {
            "slots": data.get("slots") or {},
            "types": data.get("types") or {},
            "rarities": {
                entry["id"]: entry["name"]
                for entry in data.get("rarities", [])
                if isinstance(entry, dict) and entry.get("id")
            },
            "sets": {
                set_id: (set_data.get("name") or "")
                for set_id, set_data in (data.get("sets") or {}).items()
                if isinstance(set_data, dict)
            },
        }
    return _item_meta


def item_name(item_id: str) -> str:
    return str(item_record(item_id).get("name") or "")


def map_prefix_names(hu: dict[str, str], en: dict[str, str]) -> dict[str, str]:
    """Térkép-előtag (pl. „a0200”) -> térképnév (a küldetések/NPC-k helyszínéhez)."""
    hu_gui = load_gui_window("hu")
    en_gui = load_gui_window("en")
    names: dict[str, str] = {}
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
                names.setdefault(map_id.split("_")[0].lower(), name)
    return names


def plural(count: int, singular: str = "darab") -> str:
    return f"{count} {singular}"


# ---------------------------------------------------------------------------
# Teljesítmények
# ---------------------------------------------------------------------------

# A kliens teljesítmény-típusai (TYPE mező).
ACHIEVEMENT_TYPES = {
    "Kill": "Ölés",
    "Crafting": "Kézművesség",
    "Pick_Up": "Tárgy felvétele",
    "ClearDungeon": "Kazamata teljesítése",
    "Quest": "Küldetés",
    "ItemKill": "Tárggyal szerzett ölés",
    "UnlockAchievements": "Teljesítmény feloldása",
    "Interact": "Kölcsönhatás",
    "Class_Level": "Kaszt szintlépés",
    "Enter_Map": "Terület felfedezése",
    "EquipItem": "Tárgy felszerelése",
    "EventProgressCollected": "Event gyűjtése",
    "Points": "Pontszerzés",
    "Use": "Tárgy használata",
    "UnlockSkin": "Kinézet feloldása",
    "Stickerbook": "Matricás könyv",
    "Pvp_Kill": "PvP ölés",
    "Pvp_Match": "PvP mérkőzés",
    "EquipRarity": "Ritkaság felszerelése",
    "GuildMembers": "Céhtagok",
    "VeteranLevelUnlock": "Veterán szint",
    "CollectedGameCurrency": "Játékpénz gyűjtése",
    "HighScoreRanking": "Ranglista",
    "FinishEndlessTower": "Végtelen torony",
}

# A főkategóriákhoz tartozó jelvényszínek (a listában és a kártyán).
ACHIEVEMENT_COLORS = {
    "General": "uncommon",
    "Lore": "unique",
    "PvP": "rare",
    "Challenges": "epic",
    "Crafting": "magic",
    "Events": "magic",
    "parallel_worlds": "epic",
    "elemental_dungeons": "rare",
    "Transmogrification": "uncommon",
    "legacy": "common",
}


def build_achievements(hu: dict[str, str], en: dict[str, str]) -> int:
    hu_rewards = load_xml_file("db.achievementtitles.xml", "hu")
    en_rewards = load_xml_file("db.achievementtitles.xml", "en")
    categories = {row.get("cICT", ""): row for row in parse_table("achievementscategory")}

    kind_names: dict[str, str] = {}
    group_names: dict[str, str] = {}
    records: list[dict] = []
    seen: set[str] = set()

    for row in parse_table("achievements"):
        iden = row.get("IDEN", "")
        if not iden or iden in seen:
            continue
        name = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
        if not name:
            continue
        seen.add(iden)

        name_en = clean_text(en.get(f"{iden}Title"))
        desc = normalize_game_text(hu.get(f"{iden}Desc") or en.get(f"{iden}Desc") or "")

        category_id = row.get("cICT", "")
        category_row = categories.get(category_id, {})
        parent_id = category_row.get("PARE", "") or category_id
        top_name = (
            clean_text(hu.get(f"{parent_id}Title"))
            or clean_text(en.get(f"{parent_id}Title"))
            or parent_id
            or "Egyéb"
        )
        sub_name = (
            clean_text(hu.get(f"{category_id}Title"))
            or clean_text(en.get(f"{category_id}Title"))
            or category_id
            or top_name
        )
        group = slugify(top_name)
        kind = slugify(sub_name)
        group_names.setdefault(group, top_name)
        kind_names.setdefault(kind, sub_name)
        color = ACHIEVEMENT_COLORS.get(parent_id, "common")

        points = to_int(row.get("POIN", ""))
        amount = row.get("Amou", "").strip()
        param = row.get("PARM", "").strip()
        reward = clean_text(hu_rewards.get(iden)) or clean_text(en_rewards.get(iden))

        details: list[list[str]] = [
            ["Kategória", f"{top_name} → {sub_name}" if top_name != sub_name else top_name],
            ["Típus", ACHIEVEMENT_TYPES.get(row.get("TYPE", ""), row.get("TYPE", "") or "Teljesítmény")],
        ]
        if points:
            details.append(["Teljesítménypont", str(points)])
        if amount and amount != "0":
            details.append(["Cél", amount])
        if param:
            details.append(["Paraméter", param])
        if reward:
            details.append(["Jutalom-titulus", reward])
        details.append(["Azonosító", iden])

        sections: list[dict] = []
        if desc:
            sections.append({"title": "Leírás", "items": [{"text": desc}]})

        summary = re.sub(r"\s+", " ", strip_markup(desc)).strip()
        if len(summary) > 160:
            summary = summary[:157].rstrip() + "…"
        if not summary:
            summary = sub_name if sub_name == top_name else f"{top_name} · {sub_name}"

        records.append(
            {
                "id": iden,
                "name": name,
                **({"nameEn": name_en} if name_en and name_en != name else {}),
                "kind": kind,
                "group": group,
                "level": [0, 0],
                "color": color,
                "summary": summary,
                "details": details,
                "sections": sections,
            }
        )

    return write_dataset(
        "teljesitmenyek",
        "Teljesítmények",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – achievements.ert, achievementscategory.ert és db.achievements.xml / db.achievementscategory.xml / db.achievementtitles.xml",
    )



# ---------------------------------------------------------------------------
# Szettek
# ---------------------------------------------------------------------------

SET_CLASS_NAMES = {
    "warrior": "Sárkányharcos",
    "mage": "Körmágus",
    "ranger": "Kalandvadász",
    "dwarf": "Törpemester",
    "necro": "Lélekmágus",
}

SET_SLOT_LABELS = {
    "BootsSlot": "Csizma",
    "GlovesSlot": "Kesztű",
    "TorsoSlot": "Mellvért",
    "HelmetSlot": "Sisak",
    "ShoulderSlot": "Vállvédő",
    "LeftHandSlot": "Bal kéz",
    "RightHandSlot": "Jobb kéz",
    "RightHandSlot,LeftHandSlot": "Kétkezes fegyver",
    "RingSlot": "Gyűrű",
    "CloakSlot": "Köpeny",
    "AmuletSlot": "Amulett",
    "WeaponModSlot": "Fegyver-kiegészítő",
    "BeltSlot": "Öv",
    "MercenaryAmuletSlot": "Zsoldos amulett",
    "MercenaryCloakSlot": "Zsoldos köpeny",
    "MercenaryBeltSlot": "Zsoldos öv",
}

# A szett-bónuszok statisztikáinak magyar felirata (a kliens MODI mezője alapján).
SET_STAT_LABELS = {
    "Damage": "Sebzés",
    "Resistance": "Ellenállás",
    "CriticalValue": "Kritikus érték",
    "MaxHealthPoints": "Max. életerő",
    "Speed": "Mozgási sebesség",
    "MaxSkillResource": "Max. erőforrás",
    "BlockValue": "Blokkolási érték",
    "HealthGlobeBonus": "Életerő-gömb bónusz",
    "CoolDown": "Töltési idő",
    "SkillDamage": "Képességsebzés",
    "ResourceCost": "Erőforrásköltség",
    "SkillTiming": "Képesség-időzítés",
    "SummonAnotherMonsterAmount": "Idézett szörnyek száma",
    "ActorVariable": "Változó",
}

SET_TARGET_LABELS = {
    "Movement": "mozgás",
    "Min": "sebzés",
    "Max": "sebzés",
    "Physical": "fizikai",
    "Fire": "tűz",
    "Ice": "jég",
    "Lightning": "villám",
    "Poison": "méreg",
    "DarkMagic": "fekete mágia",
    "NetherMagic": "alvilági mágia",
    "HitPoints": "találatpont",
}


def format_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:.4f}".rstrip("0").rstrip(".")



def describe_set_modi(modi: str, hu: dict[str, str], en: dict[str, str]) -> list[tuple[int, list[str]]]:
    """A szett MODI mezőjének értelmezése: [(darabszám, [bónusz-szövegek]), ...]."""
    gui_hu = load_gui_window("hu")
    gui_en = load_gui_window("en")
    talents = {row.get("IDEN", ""): row for row in parse_table("skilltalent")}

    def status_text(effect_id: str, label_key: str) -> tuple[str, str]:
        effect_name = clean_text(hu.get(f"{effect_id}Title")) or clean_text(
            en.get(f"{effect_id}Title")
        )
        desc = ""
        for key in ([label_key] if label_key else []) + [effect_id]:
            desc = clean_text(gui_hu.get(key)) or clean_text(gui_en.get(key))
            if desc:
                break
        return effect_name, normalize_game_text(desc)

    def talent_name(talent_id: str) -> str:
        row = talents.get(talent_id, {})
        skill_id = row.get("SGID", "")
        for key in (f"{skill_id}Title", f"{skill_id}_defaultTitle", f"{talent_id}Title"):
            text = clean_text(hu.get(key)) or clean_text(en.get(key))
            if text:
                return text
        return talent_id

    bonuses: list[tuple[int, list[str]]] = []
    for raw_part in (modi or "").split("|"):
        part = raw_part.strip()
        if not part:
            continue
        match = re.match(r"^(\d+)\)(.*)$", part)
        if not match:
            continue
        count = int(match.group(1))
        lines: list[str] = []
        for entry in match.group(2).split(";"):
            entry = entry.strip()
            if not entry or ":" not in entry:
                continue
            stat, _, value = entry.partition(":")
            stat = stat.strip()
            if stat == "ActorStatusEffect":
                body, _, label_key = value.partition("#")
                tokens = [token.strip() for token in body.split(",")]
                effect_id = tokens[1] if len(tokens) > 1 else ""
                effect_name, desc = status_text(effect_id, label_key if label_key != "~" else "")
                if desc:
                    lines.append(f"{effect_name}: {desc}" if effect_name else desc)
                elif effect_name:
                    lines.append(effect_name)
                continue
            if stat == "TalentLevelBonus":
                tokens = [token.strip() for token in value.split(",")]
                level = tokens[0] if tokens else ""
                talent_id = tokens[1] if len(tokens) > 1 else ""
                if talent_id:
                    lines.append(f"{talent_name(talent_id)} talent: +{level} szint")
                continue

            tokens = [token.strip() for token in value.split(",")]
            raw_value = tokens[0] if tokens else ""
            if not raw_value:
                continue
            mode = tokens[1] if len(tokens) > 1 else ""
            rest = tokens[2:]
            targets = [SET_TARGET_LABELS[token] for token in rest if token in SET_TARGET_LABELS]
            level_mod = "LevelModifier" in rest
            number = to_float(raw_value)
            if mode == "relative":
                value_text = f"{format_number(number * 100)}%"
            else:
                value_text = format_number(number)
            label = SET_STAT_LABELS.get(stat, stat)
            target_text = f" ({', '.join(dict.fromkeys(targets))})" if targets else ""
            suffix = " – szinttől függő" if level_mod else ""
            lines.append(f"{label}{target_text}: {value_text}{suffix}")
        if lines:
            bonuses.append((count, lines))
    return bonuses



def build_sets(hu: dict[str, str], en: dict[str, str]) -> int:
    kind_names: dict[str, str] = {"szett": "Szett"}
    group_names: dict[str, str] = {}
    records: list[dict] = []
    seen: set[str] = set()

    for row in parse_table("itemset"):
        iden = row.get("IDEN", "")
        if not iden or iden in seen:
            continue
        name = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
        if not name:
            continue
        seen.add(iden)
        name_en = clean_text(en.get(f"{iden}Title"))

        item_ids = [token.strip() for token in row.get("STPA", "").split(";") if token.strip()]
        if not item_ids:
            continue

        lower_id = iden.lower()
        class_id = ""
        for candidate in ("warrior", "mage", "ranger", "dwarf", "necro"):
            if re.search(rf"(?:set|prset)_{candidate}", lower_id):
                class_id = candidate
                break
        class_name = SET_CLASS_NAMES.get(class_id, "Közös szettek")
        group = slugify(class_name)
        group_names.setdefault(group, class_name)

        pieces: list[dict] = []
        slots = item_meta()["slots"]
        for item_id in item_ids:
            record = item_record(item_id)
            slot_raw = str(record.get("slot") or "")
            slot = (
                slots.get(slot_raw)
                or SET_SLOT_LABELS.get(slot_raw)
                or slot_raw.replace("Slot", "")
            )
            pieces.append({"name": record.get("name") or item_id, "meta": slot})

        bonuses = describe_set_modi(row.get("MODI", ""), hu, en)
        sections: list[dict] = [{"title": "Szett darabjai", "items": pieces}]
        if bonuses:
            sections.append(
                {
                    "title": "Szett-bónuszok",
                    "items": [
                        {"name": f"{count} darab", "text": "\n".join(lines)}
                        for count, lines in bonuses
                    ],
                }
            )

        details: list[list[str]] = [
            ["Kaszt", class_name],
            ["Darabszám", plural(len(item_ids), "tárgy")],
            ["Bónuszok", plural(len(bonuses), "bónusz") if bonuses else "nincs"],
            ["Azonosító", iden],
        ]

        summary = f"{plural(len(item_ids), 'tárgy')} · {class_name}"
        if bonuses:
            summary += f" · {plural(len(bonuses), 'bónusz')}"

        records.append(
            {
                "id": iden,
                "name": name,
                **({"nameEn": name_en} if name_en and name_en != name else {}),
                "kind": "szett",
                "group": group,
                "level": [0, 0],
                "color": "set",
                "summary": summary,
                "details": details,
                "sections": sections,
            }
        )

    return write_dataset(
        "szettek",
        "Szettek",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – itemset.ert, db.itemset.xml és a tárgyadatbázis",
    )



# ---------------------------------------------------------------------------
# Receptek
# ---------------------------------------------------------------------------

RECIPE_FAMILIES = [
    ("craftingrecipes_gem", "Drágakő-fejlesztés"),
    ("craftingrecipes_gem_combined", "Drágakő-egyesítés"),
    ("craftingrecipes_buff", "Bájitalfőzés"),
    ("craftingrecipes_ammunition", "Lőszerkészítés"),
    ("craftingrecipes", "Küldetés-receptek"),
]

# Az eredmény tárgy-típusainak magyar feliratai (az item-adatbázis `type` mezője).
ITEM_TYPE_LABELS = {
    "EquipmentGem": "Drágakő",
    "Consumable": "Fogyasztható",
    "Ammunition": "Lőszer",
    "QuestItem": "Küldetéstárgy",
    "IngredientItem": "Összetevő",
    "UpgradeItem": "Fejlesztőtárgy",
    "Armor": "Páncél",
    "Weapon": "Fegyver",
    "Jewelry": "Ékszer",
    "Shield": "Pajzs",
    "Book": "Könyv",
    "Orb": "Gömb",
    "Trinket": "Csecsebecse",
    "Trophy": "Trófea",
    "Pet": "Háziállat",
    "Mount": "Hátas",
    "ItemCurrency": "Pénznem",
    "EquipmentRune": "Rúna",
    "EquipmentJewel": "Ékkő",
    "Switchable": "Váltható tárgy",
    "Key": "Kulcs",
    "TravelItem": "Utazási tárgy",
    "LootGenItem": "Zsákmánytárgy",
    "Mercenary": "Zsoldos",
    "Growth": "Növekedési tárgy",
}


def parse_item_token(token: str) -> tuple[str, int]:
    """„gem_amethyst_a:1” -> („gem_amethyst_a”, 1)."""
    token = (token or "").strip()
    if not token:
        return "", 0
    item_id, _, count = token.partition(":")
    return item_id.strip(), max(1, to_int(count.strip(), 1))


def build_recipes(hu: dict[str, str], en: dict[str, str]) -> int:
    kind_names: dict[str, str] = {}
    group_names: dict[str, str] = {}
    records: list[dict] = []
    seen: set[str] = set()

    for table, family in RECIPE_FAMILIES:
        group = slugify(family)
        group_names.setdefault(group, family)
        family_slug = family and family.split("-")[0]

        for row in parse_table(table):
            iden = row.get("IDEN", "")
            result_id, result_count = parse_item_token(row.get("TaII", ""))
            record = item_record(result_id)
            if not iden or not record:
                continue
            unique_id = iden
            if unique_id in seen:
                unique_id = f"{family_slug}_{iden}"
                if unique_id in seen:
                    unique_id = f"{table}_{iden}"
            if unique_id in seen:
                continue
            seen.add(unique_id)

            meta = item_meta()
            result_name = str(record.get("name") or result_id)
            result_type = str(record.get("type") or "")
            kind_label = (
                meta["types"].get(result_type)
                or ITEM_TYPE_LABELS.get(result_type)
                or result_type
                or "Recept"
            )
            kind = slugify(kind_label)
            kind_names.setdefault(kind, kind_label)
            rarity_label = meta["rarities"].get(str(record.get("rarity") or ""), "")

            ingredients: list[dict] = []
            for slot in range(1, 5):
                ingredient_id, ingredient_count = parse_item_token(row.get(f"IgI{slot}", ""))
                if not ingredient_id:
                    continue
                ingredients.append(
                    {
                        "name": item_name(ingredient_id) or ingredient_id,
                        "meta": f"×{ingredient_count}",
                    }
                )

            sections: list[dict] = []
            if ingredients:
                sections.append({"title": "Összetevők", "items": ingredients})
            result_meta = " · ".join(
                bit
                for bit in (
                    f"{result_count} db" if result_count > 1 else "",
                    kind_label,
                    rarity_label,
                )
                if bit
            )
            sections.append(
                {"title": "Eredmény", "items": [{"name": result_name, "meta": result_meta}]}
            )

            details: list[list[str]] = [
                ["Recept típusa", family],
                ["Eredmény", result_name + (f" ×{result_count}" if result_count > 1 else "")],
                ["Összetevők", plural(len(ingredients), "összetevő")],
                ["Eredmény típusa", kind_label],
                ["Azonosító", iden],
            ]
            if row.get("TaRu"):
                details.insert(2, ["Eljárás", row["TaRu"]])

            ingredient_summary = ", ".join(
                f"{item['meta']} {item['name']}" for item in ingredients
            )
            records.append(
                {
                    "id": unique_id,
                    "name": result_name,
                    **(
                        {"nameEn": record.get("nameEn")}
                        if record.get("nameEn") and record.get("nameEn") != result_name
                        else {}
                    ),
                    "kind": kind,
                    "group": group,
                    "level": [0, 0],
                    "color": str(record.get("rarity") or "common"),
                    "summary": ingredient_summary or family,
                    "details": details,
                    "sections": sections,
                }
            )

    return write_dataset(
        "receptek",
        "Kézműves receptek",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – craftingrecipes*.ert és a tárgyadatbázis",
    )



# ---------------------------------------------------------------------------
# NPC-k
# ---------------------------------------------------------------------------

# Szerep-felismerés az NPC azonosítója alapján (a kliens nem tárol külön szerepet).
NPC_ROLES = [
    (("merchant", "trader", "vendor", "seller"), "Kereskedő", "uncommon"),
    (("smith", "blacksmith"), "Kovács", "rare"),
    (("trainer",), "Képző", "magic"),
    (("alchemist",), "Alkímista", "magic"),
    (("priest", "healer"), "Pap", "rare"),
    (("guard", "sentinel", "watch"), "Őr", "rare"),
    (("bank", "banker"), "Bankár", "uncommon"),
    (("deco", "decoration", "dummy"), "Dekoráció", "common"),
    (("quest",), "Küldetésadó", "unique"),
]


def npc_role(iden: str) -> tuple[str, str]:
    tokens = set(re.split(r"[_\d]+", iden.lower()))
    for keywords, label, color in NPC_ROLES:
        if tokens & set(keywords):
            return label, color
    return "NPC", "common"


def build_npcs(hu: dict[str, str], en: dict[str, str]) -> int:
    prefix_names = map_prefix_names(hu, en)
    kind_names: dict[str, str] = {}
    group_names: dict[str, str] = {}
    records: list[dict] = []
    seen: set[str] = set()

    for row in parse_table("npc"):
        iden = row.get("IDEN", "")
        if not iden or iden in seen:
            continue
        name = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
        if not name:
            continue
        seen.add(iden)
        name_en = clean_text(en.get(f"{iden}Title"))

        role, color = npc_role(iden)
        kind = slugify(role)
        kind_names.setdefault(kind, role)

        prefix = re.split(r"[-_]", iden)[0].lower()
        place = prefix_names.get(prefix, "Egyéb")
        group = slugify(place)
        group_names.setdefault(group, place)

        details: list[list[str]] = [
            ["Szerep", role],
            ["Helyszín", place],
        ]
        for label, column in (
            ("Modell", "GRFX"),
            ("Portré", "PORT"),
            ("Animáció", "ANMS"),
            ("Mozgási sebesség", "RUSP"),
        ):
            value = row.get(column, "").strip()
            if value:
                details.append([label, value])
        details.append(["Azonosító", iden])

        records.append(
            {
                "id": iden,
                "name": name,
                **({"nameEn": name_en} if name_en and name_en != name else {}),
                "kind": kind,
                "group": group,
                "level": [0, 0],
                "color": color,
                "summary": f"{role} · {place}",
                "details": details,
                "sections": [],
            }
        )

    return write_dataset(
        "npck",
        "NPC-k",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – npc.ert és db.npc.xml",
    )


def main() -> int:
    hu = load_language("hu")
    en = load_language("en")

    print("== Teljesítmények")
    print(f"  {build_achievements(hu, en)} teljesítmény")
    print("== Szettek")
    print(f"  {build_sets(hu, en)} szett")
    print("== Receptek")
    print(f"  {build_recipes(hu, en)} recept")
    print("== NPC-k")
    print(f"  {build_npcs(hu, en)} NPC")
    print(f"kimenet: {OUT_ROOT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

