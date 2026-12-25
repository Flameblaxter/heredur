#!/usr/bin/env python3
"""Tárgyadatbázis építése a kliensből kinyert adatokból.

Bemenet (az ``extract_client_data.py`` kimenete a .client-cache mappában):
    export_win32/data/tables/db/item*.ert     – tárgy-táblák (Nebula XML táblák)
    export_win32/data/tables/db/itemset.ert   – tárgyszettek
    export_win32/language/hu/db.*.xml         – magyar szövegek
    export_win32/language/en/db.*.xml         – angol szövegek

Kimenet (a weboldal statikus adatfájljai):
    public/data/targyadatbazis/index.json     – metaadatok (csoportok, ritkaságok, szettek)
    public/data/targyadatbazis/<csoport>.json – az adott csoport tárgyai

Nyelvi szabály: minden szövegnél (név, leírás) a magyar fordítás az elsődleges,
ha nincs magyar, az angol szöveg marad; ha egyik sincs, a tábla saját NAME mezője
(ha az emberi olvasásra alkalmas), különben a tárgy kimarad.

Használat:
    python tools/extract_client_data.py
    python tools/build_item_database.py
"""

from __future__ import annotations

import collections
import datetime as dt
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import stable_generated  # noqa: E402
from set_effects import (  # noqa: E402
    class_health_factors,
    compact_effect,
    describe_item_modifiers,
    fallback_set_name,
    load_progressions,
    parse_set_members,
    resolve_item_stats,
    set_effect_tiers,
)

CACHE = os.path.join(ROOT, ".client-cache", "export_win32")
TABLES_DIR = os.path.join(CACHE, "data", "tables", "db")
LANG_DIR = os.path.join(CACHE, "language")
OUT_DIR = os.path.join(ROOT, "public", "data", "targyadatbazis")

# --- Csoportok (a böngészőben megjelenő fő kategóriák, sorrendben) ------------------

GROUPS = [
    ("felszereles", "Felszerelés"),
    ("gem", "Drágakövek és ékkövek"),
    ("hasznalati", "Használati tárgyak"),
    ("kedvenc", "Kedvencek és hátasok"),
    ("kozmetika", "Kozmetika és kinézet"),
    ("anyag", "Anyagok, receptek és pénznemek"),
    ("kuldetes", "Küldetéstárgyak"),
    ("egyeb", "Egyéb tárgyak"),
]

# A kliens ITCA (ItemCategory) értéke -> csoport.
ITCA_GROUP = {
    # Felszerelés
    "Armor": "felszereles",
    "Weapon": "felszereles",
    "SmallWeapon": "felszereles",
    "Shield": "felszereles",
    "OffenseShield": "felszereles",
    "Jewelry": "felszereles",
    "WeaponModifier": "felszereles",
    "OffenseBackitem": "felszereles",
    "DefenseBackitem": "felszereles",
    "MercenaryJewelry": "felszereles",
    "MercenaryArmor": "felszereles",
    "MercenaryDefenseBackitem": "felszereles",
    "Emblem": "felszereles",
    "Orb": "felszereles",
    "Book": "felszereles",
    "Absorber": "felszereles",
    "Wrench": "felszereles",
    "OffenseQuiver": "felszereles",
    "DefenseQuiver": "felszereles",
    "AncientTrinket": "felszereles",
    "RuneTrinket": "felszereles",
    "JewelTrinket": "felszereles",
    "Ammunition": "felszereles",
    # Drágakövek és ékkövek
    "EquipmentGem": "gem",
    "EquipmentJewel": "gem",
    "EquipmentRune": "gem",
    "EquipmentAncient": "gem",
    "SkillGem": "gem",
    # Használati tárgyak
    "Consumable": "hasznalati",
    "InstantConsumable": "hasznalati",
    "RecipeConsumable": "hasznalati",
    "OpenQuest": "hasznalati",
    "PortableSalvageKit": "hasznalati",
    "RespawnItem": "hasznalati",
    "ResurrectionItem": "hasznalati",
    "Growth": "hasznalati",
    "WishingWell": "hasznalati",
    "LevelToken": "hasznalati",
    "AddWantedTimes": "hasznalati",
    "AddWantedVIPTime": "hasznalati",
    "SeasonPassExp": "hasznalati",
    "EffectItem": "hasznalati",
    # Kedvencek és hátasok
    "Pet": "kedvenc",
    "Mount": "kedvenc",
    "Mercenary": "kedvenc",
    # Kozmetika és kinézet
    "Switchable": "kozmetika",
    "SkinConsumable": "kozmetika",
    "ColorizeItem": "kozmetika",
    "Wings": "kozmetika",
    "Emote": "kozmetika",
    # Anyagok, receptek és pénznemek
    "IngredientItem": "anyag",
    "TrashLoot": "anyag",
    "UpgradeItem": "anyag",
    "Key": "anyag",
    "RecipeItem": "anyag",
    "TravelItem": "anyag",
    "TravelMapItem": "anyag",
    "Currency": "anyag",
    "ItemCurrency": "anyag",
    "NoAutoUseCurrency": "anyag",
    "LootGenItem": "anyag",
    "LootGenItemAutoIdent": "anyag",
    # Küldetéstárgyak
    "QuestItem": "kuldetes",
    "TipsItem": "kuldetes",
    # Egyéb
    "BankExtension": "egyeb",
    "InventoryExtension": "egyeb",
    "QuickbarExtension": "egyeb",
    "CharacterSlotExtension": "egyeb",
    "PaymentItem": "egyeb",
    "ConsumablePaymentItem": "egyeb",
    "LotteryTicket": "egyeb",
    "Selective": "egyeb",
    "Flag": "egyeb",
    "UnlockClass": "egyeb",
}

# A feldolgozott tárgy-táblák (a sorrend csak a hibakeresést segíti).
TABLES = [
    "item_equip_unique",
    "item_equip_basic",
    "item_equip_base",
    "item_ammunition",
    "item_gem",
    "item_buff",
    "item",
    "item_instantconsumable",
    "item_costume",
    "item_color",
    "item_mount",
    "item_pet",
    "item_ingredient",
    "item_recipe",
    "item_key",
    "item_currency",
    "item_travelitem",
    "item_lootgenitem",
    "item_quest",
    "item_event",
    "item_equipmenteffect",
]

# A táblákhoz tartozó tartalék csoport, ha az ITCA nem szerepel a fenti térképben.
TABLE_GROUP = {
    "item_equip_unique": "felszereles",
    "item_equip_basic": "felszereles",
    "item_equip_base": "felszereles",
    "item_ammunition": "felszereles",
    "item_gem": "gem",
    "item_buff": "hasznalati",
    "item": "hasznalati",
    "item_instantconsumable": "kozmetika",
    "item_costume": "kozmetika",
    "item_color": "kozmetika",
    "item_mount": "kedvenc",
    "item_pet": "kedvenc",
    "item_ingredient": "anyag",
    "item_recipe": "anyag",
    "item_key": "anyag",
    "item_currency": "anyag",
    "item_travelitem": "anyag",
    "item_lootgenitem": "anyag",
    "item_quest": "kuldetes",
    "item_event": "egyeb",
    "item_equipmenteffect": "egyeb",
}

# A kliens ITCA értékeihez tartozó magyar feliratok.
ITCA_LABELS = {
    "Armor": "Páncél",
    "Weapon": "Fegyver",
    "SmallWeapon": "Kis fegyver",
    "Shield": "Pajzs",
    "OffenseShield": "Támadó pajzs",
    "Jewelry": "Ékszer",
    "WeaponModifier": "Fegyver-kiegészítő",
    "OffenseBackitem": "Támadó hátitárgy",
    "DefenseBackitem": "Védő hátitárgy",
    "MercenaryJewelry": "Zsoldos-ékszer",
    "MercenaryArmor": "Zsoldos-páncél",
    "MercenaryDefenseBackitem": "Zsoldos hátitárgy",
    "Emblem": "Jelvény",
    "Orb": "Varázsgömb",
    "Book": "Könyv",
    "Absorber": "Elnyelő",
    "Wrench": "Csavarkulcs",
    "OffenseQuiver": "Támadó tegez",
    "DefenseQuiver": "Védő tegez",
    "AncientTrinket": "Ősi trinket",
    "RuneTrinket": "Rúna-trinket",
    "JewelTrinket": "Ékkő-trinket",
    "Ammunition": "Lőszer",
    "EquipmentGem": "Drágakő",
    "EquipmentJewel": "Ékkő",
    "EquipmentRune": "Rúna",
    "EquipmentAncient": "Ősi kő",
    "SkillGem": "Képesség-drágakő",
    "Consumable": "Használati tárgy",
    "InstantConsumable": "Azonnali tárgy",
    "RecipeConsumable": "Recept (használati)",
    "OpenQuest": "Kincsestérkép",
    "PortableSalvageKit": "Olvasztókészlet",
    "RespawnItem": "Lélektalizmán",
    "ResurrectionItem": "Feltámasztó tárgy",
    "Growth": "Növekedési tárgy",
    "WishingWell": "Kívánságkút-tárgy",
    "LevelToken": "Szintlépési tárgy",
    "AddWantedTimes": "Körözött-nyom",
    "AddWantedVIPTime": "Körözött-prémium",
    "SeasonPassExp": "Szezonbérlet-tapasztalat",
    "EffectItem": "Hatás-tárgy",
    "Pet": "Kedvenc",
    "Mount": "Hátas",
    "Mercenary": "Zsoldos",
    "Switchable": "Kosztüm",
    "SkinConsumable": "Kinézet-tárgy",
    "ColorizeItem": "Színező",
    "Wings": "Szárny",
    "Emote": "Emóció",
    "IngredientItem": "Alapanyag",
    "TrashLoot": "Zsákmány",
    "UpgradeItem": "Fejlesztőtárgy",
    "Key": "Kulcs",
    "RecipeItem": "Recept",
    "TravelItem": "Utazási tárgy",
    "TravelMapItem": "Térkép",
    "Currency": "Pénznem",
    "ItemCurrency": "Pénznem",
    "NoAutoUseCurrency": "Pénznem (kézi használat)",
    "LootGenItem": "Zsákmánycsomag",
    "LootGenItemAutoIdent": "Zsákmánycsomag (automatikus)",
    "QuestItem": "Küldetéstárgy",
    "TipsItem": "Küldetéslevél",
    "BankExtension": "Trezorbővítés",
    "InventoryExtension": "Eszköztárbővítés",
    "QuickbarExtension": "Gyorssáv-bővítés",
    "CharacterSlotExtension": "Karakterhely-bővítés",
    "PaymentItem": "Prémium tárgy",
    "ConsumablePaymentItem": "Prémium használati tárgy",
    "LotteryTicket": "Lottószelvény",
    "Selective": "Választható csomag",
    "Flag": "Zászló",
    "UnlockClass": "Kasztfeloldó",
}

# A kliens SLTP (felszerelési hely) értékeihez tartozó magyar feliratok.
SLOT_LABELS = {
    "HelmetSlot": "Sisak",
    "ShoulderSlot": "Vállpáncél",
    "TorsoSlot": "Mellkas",
    "GlovesSlot": "Kesztyű",
    "BootsSlot": "Csizma",
    "BeltSlot": "Öv",
    "CloakSlot": "Köpeny",
    "AmuletSlot": "Nyaklánc",
    "RingSlot": "Gyűrű",
    "WeaponModSlot": "Fegyver-kiegészítő",
    "LeftHandSlot": "Bal kéz",
    "RightHandSlot": "Jobb kéz",
    "RightHandSlot,LeftHandSlot": "Egy- vagy kétkezes",
    "AmmoSlot": "Lőszerhely",
    "EmblemSlot": "Jelvényhely",
    "AncientTrinketSlot": "Ősi trinket",
    "RuneTrinketSlot": "Rúna-trinket",
    "JewelTrinketSlot": "Ékkő-trinket",
    "MercenaryAmuletSlot": "Zsoldos nyaklánc",
    "MercenaryBeltSlot": "Zsoldos öv",
    "MercenaryCloakSlot": "Zsoldos köpeny",
    "MercenaryRingSlot": "Zsoldos gyűrű",
    "MercenaryWeaponModSlot": "Zsoldos fegyver-kiegészítő",
    "MercenaryHelmetSlot": "Zsoldos sisak",
    "ConsumableSlot": "Használati hely",
}

# A kliens DERA (DesignedRarity) értékei -> kulcs és magyar felirat.
RARITIES = [
    ("common", "Közönséges"),
    ("uncommon", "Nem gyakori"),
    ("magic", "Mágikus"),
    ("rare", "Ritka"),
    ("epic", "Epikus"),
    ("unique", "Egyedi"),
    ("set", "Szett"),
    ("mythic", "Mitikus"),
]
RARITY_LABELS = dict(RARITIES)

# A kliens kaszt-azonosítói (CHCL) -> magyar kasztnév (a `player.ert` kasztjai).
CLASS_NAMES = {
    "warrior": "Sárkányharcos",
    "mage": "Körmágus",
    "ranger": "Kalandvadász",
    "dwarf": "Törpemester",
    "necro": "Lélekmágus",
}

IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")
# Fejlesztői/QA helyőrző nevek (pl. „Dummy Quest Item", „DO NOT OFFER") kiszűrése.
PLACEHOLDER_RE = re.compile(
    r"(DO NOT (OFFER|LOCALIZE)|ONLY FOR TESTING|\bDummy\b|\bTBD\b|^qa\b)", re.IGNORECASE
)


def clean_text(value: str | None) -> str:
    """Kliens-szöveg tisztítása: üres, „Localize:..." és „# ..." helyőrzők eldobása."""
    text = (value or "").strip()
    if not text or text.startswith("Localize:") or text.startswith("#"):
        return ""
    return text


def load_language(lang: str) -> dict[str, str]:
    """Egy nyelv összes db.*.xml szövege: {kulcs: szöveg}."""
    strings: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(LANG_DIR, lang, "db.*.xml"))):
        root = ET.parse(path).getroot()
        for category in root:
            for item in category.findall("item"):
                key = item.get("name")
                text = clean_text(item.text)
                if key and text:
                    strings.setdefault(key, text)
    return strings


def parse_table(name: str) -> list[dict[str, str]]:
    """Egy .ert tábla sorai: [{oszlopkód: érték}, ...]."""
    path = os.path.join(TABLES_DIR, f"{name}.ert")
    if not os.path.exists(path):
        raise SystemExit(f"hiányzó tábla: {path} (futtasd az extract_client_data.py-t)")
    root = ET.parse(path).getroot()
    return [
        {cell.get("focc", ""): (cell.text or "").strip() for cell in row.findall("Cell")}
        for row in root.findall("Row")
    ]


def lookup_title(iden: str, loit: str, strings: dict[str, str]) -> str:
    """A tárgy nevének kulcsa: LoIT, majd az IDEN-ből képzett változatok."""
    candidates = []
    if loit:
        candidates.append(loit)
    candidates += [
        f"{iden}Title",
        f"{iden}_title",
        f"{iden}_Title",
        f"{iden}Name",
        f"{iden}_name",
    ]
    for key in candidates:
        text = strings.get(key)
        if text:
            return text
    return ""


def resolve_name(iden: str, loit: str, name_col: str, hu: dict[str, str], en: dict[str, str]):
    """A megjelenő név feloldása: magyar -> angol -> a tábla NAME mezője."""
    name_hu = lookup_title(iden, loit, hu)
    name_en = lookup_title(iden, loit, en)
    if name_hu:
        return name_hu, name_en, "hu"
    if name_en:
        return name_en, "", "en"
    fallback = clean_text(name_col)
    if (
        fallback
        and fallback.upper() != "DEBUG"
        and not fallback.startswith("#")
        and not IDENTIFIER_RE.fullmatch(fallback)
    ):
        return fallback, "", "en"
    return "", "", ""


def normalize_text(text: str) -> str:
    """A kliens szövegekben gyakori ``\\n`` escape-ek valódi sortörésre cserélése."""
    return text.replace("\\n", "\n").strip()


def description_keys(iden: str, loid: str, loit: str, baes: str) -> list[str]:
    """Lehetséges leírás-kulcsok sorrendben: LoID, a cím kulcsából képzett Desc,
    majd az IDEN-ből (és a BAES alap-varázslat-azonosítókból) képzett változatok."""
    keys: list[str] = []
    if loid:
        keys.append(loid)
    if loit:
        if loit.endswith("Title"):
            keys += [loit[: -len("Title")] + "Desc", loit[: -len("Title")] + "Description"]
        if loit.endswith("_title"):
            keys.append(loit[: -len("_title")] + "_desc")
        if loit.endswith("_Title"):
            keys.append(loit[: -len("_Title")] + "_Desc")
    keys += [f"{iden}{suffix}" for suffix in ("Desc", "_Desc", "_desc", "Description", "_Description")]
    for token in (baes or "").split(";"):
        token = token.strip()
        if token:
            keys += [f"{token}{suffix}" for suffix in ("Desc", "_Desc", "Description")]
    # ismétlődések kiszűrése, a sorrend megtartásával
    seen: set[str] = set()
    ordered: list[str] = []
    for key in keys:
        if key and key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def resolve_description(
    iden: str, loid: str, loit: str, baes: str, hu: dict[str, str], en: dict[str, str]
) -> tuple[str, str]:
    """A tárgy leírása: magyar -> angol, a leírás-kulcsok sorrendjében. (szöveg, nyelv)"""
    for key in description_keys(iden, loid, loit, baes):
        text_hu = clean_text(hu.get(key))
        if text_hu:
            return normalize_text(text_hu), "hu"
        text_en = clean_text(en.get(key))
        if text_en:
            return normalize_text(text_en), "en"
    return "", ""


def build_sets(hu: dict[str, str], en: dict[str, str]):
    """Tárgyszettek: {setId: {"name", "members", "effects"}} és tag -> setId térkép.

    A `STPA` `;`-vel tagolt darabjai `|`-vel tagolt változatokat is
    tartalmazhatnak (ugyanazon hely eltérő elemkészletű darabja); mindegyik a
    szett része. A kliensben lokalizált címmel nem rendelkező szett (pl.
    `set_all_rings`) az azonosítójából képzett névvel kerül be.
    """
    sets: dict[str, dict] = {}
    member_of: dict[str, str] = {}
    for row in parse_table("itemset"):
        set_id = row.get("IDEN", "")
        groups = parse_set_members(row.get("STPA", ""))
        members = [member for group in groups for member in group]
        if not set_id or not members:
            continue
        name = clean_text(hu.get(f"{set_id}Title")) or clean_text(en.get(f"{set_id}Title"))
        fallback = not name
        if fallback:
            name = fallback_set_name(set_id)
        sets[set_id] = {
            "name": name,
            "members": members,
            "effects": set_effect_tiers(row.get("MODI", "")),
        }
        if fallback:
            sets[set_id]["fallbackName"] = True
        for member in members:
            member_of.setdefault(member, set_id)
    return sets, member_of


def stat_label_of(key: str) -> str:
    """Egy stat-azonosító megjelenő magyar felirata (a set_effects térképéből)."""
    from set_effects import stat_label

    return stat_label(key)


def progression_table(used_factors: set[str]) -> dict[str, list[float]]:
    """A használt szintszorzók értékei szintenként (1..200), a kliens táblájából."""
    table = load_progressions()
    if not table:
        return {}
    levels = sorted(table)
    columns: dict[str, list[float]] = {}
    for factor in sorted(used_factors):
        columns[factor] = [round(table[level].get(factor, 1.0), 6) for level in levels]
    return columns


def build() -> int:
    hu = load_language("hu")
    en = load_language("en")
    sets, member_of = build_sets(hu, en)

    items_by_group: dict[str, list[dict]] = {key: [] for key, _label in GROUPS}
    seen_ids: set[str] = set()
    stats = collections.Counter()
    unknown_itca: collections.Counter = collections.Counter()
    used_types: set[str] = set()
    used_slots: set[str] = set()
    used_rarities: set[str] = set()
    used_stat_keys: set[str] = set()
    used_factors: set[str] = set()

    for table in TABLES:
        for row in parse_table(table):
            iden = row.get("IDEN", "")
            if not iden or iden in seen_ids:
                continue
            stats["rows"] += 1

            name, name_en, name_lang = resolve_name(iden, row.get("LoIT", ""), row.get("NAME", ""), hu, en)
            if (
                not name
                or PLACEHOLDER_RE.search(name)
                or PLACEHOLDER_RE.search(name_en or "")
            ):
                stats["skipped_no_name"] += 1
                continue

            itca = row.get("ITCA", "")
            group = ITCA_GROUP.get(itca) or TABLE_GROUP.get(table, "egyeb")
            if itca and itca not in ITCA_GROUP:
                unknown_itca[itca] += 1

            rarity_raw = row.get("DERA", "").lower()
            rarity = rarity_raw if rarity_raw in RARITY_LABELS else "common"

            slot = row.get("SLTP", "")
            try:
                lvl_min = int(float(row.get("MIDL", "") or 0))
            except ValueError:
                lvl_min = 0
            try:
                lvl_max = int(float(row.get("MADL", "") or 0))
            except ValueError:
                lvl_max = 0

            desc = ""
            desc_lang = ""
            desc, desc_lang = resolve_description(
                iden,
                row.get("LoID", ""),
                row.get("LoIT", ""),
                row.get("BAES", ""),
                hu,
                en,
            )
            if desc:
                stats[f"desc_{desc_lang}"] += 1

            # Az `UNMO` (UniqueModifier) mező: a tárgy egyedi/szett-hatásainak
            # lokalizált leírása és a numerikus stat-módosítói (pl. ékkövek,
            # rúnák, ősi trinketek, egyedi felszerelések). A leírás a szöveges
            # bejegyzésekből áll (a `#megjegyzés` kulcs szövege, állapothatások,
            # `Localize`, talent-szintek).
            mod_stats, mod_lines = describe_item_modifiers(
                row.get("UNMO", ""),
                scale_item_stats=(row.get("LESC", "") or "").strip().lower()
                not in ("", "noscaling"),
            )
            if mod_lines:
                mod_desc = "\n".join(mod_lines)
                desc = f"{desc}\n{mod_desc}".strip() if desc else mod_desc

            record: dict = {
                "id": iden,
                "name": name,
                "nameLang": name_lang,
                "type": itca,
                "rarity": rarity,
                "lvl": [lvl_min, lvl_max],
            }
            if name_en and name_en != name:
                record["nameEn"] = name_en
            if slot:
                record["slot"] = slot
                used_slots.add(slot)
            set_id = member_of.get(iden)
            if set_id:
                record["set"] = set_id
            if desc:
                record["desc"] = desc
            icon = row.get("ICON", "")
            if icon:
                record["icon"] = icon
            # Alapértékek (BAES) és további tulajdonságok (ENCH) – felszerelés és
            # drágakő csoportoknál; a varázslat-sablonok az enchantment táblákban.
            base_entries: list[dict] = []
            ench_entries: list[dict] = []
            gem_group = group == "gem"
            if gem_group or group == "felszereles":
                char_class = (row.get("CHCL", "") or "").strip().lower()
                if char_class:
                    record["cls"] = char_class
                class_factor = (
                    class_health_factors().get(char_class, 1.0) if char_class else 1.0
                )
                base_effects, ench_effects = resolve_item_stats(
                    row.get("BAES", ""), row.get("ENCH", "")
                )
                base_entries = [compact_effect(effect, class_factor) for effect in base_effects]
                for effect in ench_effects:
                    entry = compact_effect(effect)
                    if not gem_group and entry["op"] == "rel":
                        # az ENCH-ből származó relatív bónuszok a tárgyra
                        # érvényesek (x) – pl. „Sebzés (tárgyra): +28%”
                        if entry["k"].startswith("item_"):
                            entry["x"] = 1
                        ench_entries.append(entry)
                    else:
                        # drágakőnél (rúna, ékkő) az ENCH maga az alapérték
                        base_entries.append(entry)
            # A `UNMO` numerikus statjai: abszolút -> alapérték, relatív -> további
            # tulajdonság (az egyedi/szett effektek nem a tárgyra, hanem a
            # viselőre hatnak, ezért `x` jelölés nélkül); drágakőnél mindkettő az
            # alapértékek közé kerül.
            existing = set()

            def _signature(entry: dict) -> tuple:
                value = entry.get("v")
                return (
                    entry.get("k"),
                    entry.get("op"),
                    tuple(value) if isinstance(value, list) else value,
                    entry.get("f", ""),
                    tuple(entry.get("sc") or ()),
                    int(entry.get("hp") or 0),
                )

            for entry in base_entries + ench_entries:
                existing.add(_signature(entry))
            for effect in mod_stats:
                entry = compact_effect(effect)
                if _signature(entry) in existing:
                    continue
                existing.add(_signature(entry))
                if gem_group or entry["op"] != "rel":
                    base_entries.append(entry)
                else:
                    # az `Item*` relatív módosítók a tárgy saját értékére hatnak
                    if entry["k"].startswith("item_"):
                        entry["x"] = 1
                    ench_entries.append(entry)
            for key, entries in (("base", base_entries), ("ench", ench_entries)):
                if not entries:
                    continue
                record[key] = entries
                used_stat_keys.update(entry["k"] for entry in entries)
                used_factors.update(
                    entry.get("f", "") for entry in entries if entry.get("f")
                )

            seen_ids.add(iden)
            items_by_group[group].append(record)
            used_types.add(itca)
            used_rarities.add(rarity)
            stats[f"lang_{name_lang}"] += 1
            stats["kept"] += 1

    for group_items in items_by_group.values():
        group_items.sort(key=lambda item: (item["name"].lower(), item["id"]))

    os.makedirs(OUT_DIR, exist_ok=True)
    groups_meta = []
    for key, label in GROUPS:
        records = items_by_group[key]
        groups_meta.append({"id": key, "name": label, "count": len(records)})
        with open(os.path.join(OUT_DIR, f"{key}.json"), "w", encoding="utf-8") as fh:
            json.dump(records, fh, ensure_ascii=False, separators=(",", ":"))

    index = {
        "generated": dt.date.today().isoformat(),
        "source": "Drakensang Online kliens – export_win32/data/tables/db és export_win32/language/{hu,en}",
        "total": sum(len(v) for v in items_by_group.values()),
        "groups": groups_meta,
        "rarities": [{"id": key, "name": label} for key, label in RARITIES if key in used_rarities],
        "types": {code: ITCA_LABELS.get(code, code) for code in sorted(used_types) if code},
        "slots": {code: SLOT_LABELS.get(code, code) for code in sorted(used_slots)},
        "sets": {
            set_id: {
                "name": data["name"],
                "members": data["members"],
                "effects": data["effects"],
                **({"fallbackName": True} if data.get("fallbackName") else {}),
            }
            for set_id, data in sorted(sets.items())
        },
        # Az alapértékek megjelenítéséhez: stat-feliratok, szintszorzók
        # (progressions.ert, szintenként 1..200) és a UseClassHitpoints szorzók.
        "statLabels": {
            key: label
            for key in sorted(used_stat_keys)
            if (label := stat_label_of(key)) and label != key
        },
        "classNames": CLASS_NAMES,
        "classHealth": class_health_factors(),
        "progression": progression_table(used_factors),
    }
    index_path = os.path.join(OUT_DIR, "index.json")
    index = stable_generated(index, index_path)
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))

    print(f"tárgyak: {index['total']} (nyers sorok: {stats['rows']})")
    for key, label in GROUPS:
        print(f"  {label}: {len(items_by_group[key])}")
    print(
        f"nevek: magyar {stats['lang_hu']}, angol {stats['lang_en']}; "
        f"leírás: magyar {stats['desc_hu']}, angol {stats['desc_en']}; "
        f"kihagyva (nincs olvasható név): {stats['skipped_no_name']}"
    )
    print(f"szettek: {len(sets)}")
    if unknown_itca:
        print("ismeretlen ITCA (tartalék csoportba került):", dict(unknown_itca))
    print(f"kimenet: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(build())

