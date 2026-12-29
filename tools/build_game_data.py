#!/usr/bin/env python3
"""Játékrendszerek a kliens adataiból: bolt és árak, gyűjtőalbum, napi kihívások,
szezonbérlet, végtelen torony, becsület-szintek, VIP-szintek, foglalatbővítés.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/offer*.ert, shop.ert, itemcurrency.ert
    export_win32/data/tables/db/stickerbook.ert, stickerbookitem.ert
    export_win32/data/tables/db/dailychallenges.ert
    export_win32/data/tables/db/seasonpassmissions.ert, seasonpassrewards.ert
    export_win32/data/tables/db/endlesstower.ert
    export_win32/data/tables/db/honorlevels.xml, highscorerankrewards.ert,
        battlegroundsettings.ert
    export_win32/data/tables/db/viplevels.ert, veteranlevels.ert
    export_win32/data/tables/db/socketextensioncosts.ert
    export_win32/language/{hu,en}/db.*.xml, gui.*.xml, maps.xml
    public/data/targyadatbazis/*.json  – tárgynevek, ikonok, ritkaságok

Kimenet:
    public/data/bolt/           – bolt-ajánlatok tárgyak szerint (EntityDatabase)
    public/data/gyujtoalbum/    – gyűjtőalbum tételek (EntityDatabase)
    public/data/napi-kihivasok/ – napi kihívások (EntityDatabase)
    src/content/docs/szezonberlet/index.md
    src/content/docs/veg-telen-torony/index.md
    src/content/docs/becsulet-szintek/index.md
    src/content/docs/vip-szintek/index.md
    src/content/docs/foglalat-bovites/index.md

Használat:
    python tools/extract_client_data.py
    python tools/build_game_data.py
"""

from __future__ import annotations

import collections
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import parse_table, to_int  # noqa: E402
from build_extra_data import item_index, item_meta  # noqa: E402
from build_sale_pages import write_if_changed  # noqa: E402
from build_world_data import LANG_DIR, OUT_ROOT, strip_markup, write_dataset  # noqa: E402
import set_effects as se  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_DIR = os.path.join(ROOT, "src", "content", "docs")
TABLES_DIR = os.path.join(ROOT, ".client-cache", "export_win32", "data", "tables", "db")
SS_NS = "{urn:schemas-microsoft-com:office:spreadsheet}"


def fmt_num(value: int) -> str:
    """Szám ezres tagolással (nem törhető szóközzel)."""
    return f"{int(value):,}".replace(",", "\u00a0")


def label_of(mapping: dict[str, str], key: str, fallback: str = "") -> str:
    key = (key or "").strip()
    return mapping.get(key) or fallback or key or "Egyéb"


def parse_excel_xml(path: str) -> list[dict[str, str]]:
    """Excel-XML tábla (pl. honorlevels.xml) sorai: a fejlécsor után az adatsorok."""
    root = ET.parse(path).getroot()
    sheet = root.find(f".//{SS_NS}Worksheet")
    if sheet is None:
        return []
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for row in sheet.iter(f"{SS_NS}Row"):
        cells: list[str] = []
        index = 0
        for cell in row.findall(f"{SS_NS}Cell"):
            span = cell.get(f"{SS_NS}Index")
            if span:
                index = int(span) - 1
            while len(cells) < index:
                cells.append("")
            data = cell.find(f"{SS_NS}Data")
            cells.append((data.text or "").strip() if data is not None and data.text else "")
            index += 1
        if not cells or not cells[0]:
            continue
        if header is None:
            header = cells
            continue
        if re.fullmatch(r"-?\d+(\.\d+)?", cells[0]):
            rows.append({key: (cells[i] if i < len(cells) else "") for i, key in enumerate(header)})
    return rows


def parse_table_any(name: str) -> list[dict[str, str]]:
    """Tábla olvasása: `.ert` vagy Excel-XML (`.xml`) formátumból."""
    ert = os.path.join(TABLES_DIR, f"{name}.ert")
    if os.path.exists(ert):
        return parse_table(name)
    xml = os.path.join(TABLES_DIR, f"{name}.xml")
    if os.path.exists(xml):
        return parse_excel_xml(xml)
    raise SystemExit(f"hiányzó tábla: {name} (futtasd az extract_client_data.py-t)")


def load_maps_names(lang: str = "hu") -> dict[str, str]:
    """A `language/<lang>/maps.xml` (maps.names) szövegei: {térkép-azonosító vagy -név: név}."""
    path = os.path.join(LANG_DIR, lang, "maps.xml")
    if not os.path.exists(path):
        return {}
    out: dict[str, str] = {}
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return {}
    for category in root.findall("category"):
        for item in category.findall("item"):
            key = (item.get("name") or "").strip()
            text = (item.text or "").strip()
            if key and text:
                out.setdefault(key, text)
    return out


# ---------------------------------------------------------------------------
# Feliratok
# ---------------------------------------------------------------------------

# Ajánlat-típusok (az `OfCt` mező) magyar feliratai.
OFFER_TYPE_LABELS = {
    "Event": "Esemény-ajánlat",
    "Misc": "Egyéb",
    "Pakete": "Csomag",
    "Armor": "Páncél",
    "BuffItem": "Buff-tárgy",
    "Privileged": "Kiváltság-ajánlat",
    "PrivilegedDaily": "Napi kiváltság-ajánlat",
    "ItemGem": "Drágakő",
    "ItemGemCe55": "Drágakő (esemény)",
    "Tonic": "Tonik",
    "Mount": "Hátas",
    "SkinConsumable": "Kinézet-tárgy",
    "Potion": "Bájital",
    "Elixir": "Elixír",
    "OneHand": "Egykezes fegyver",
    "TwoHand": "Kétkezes fegyver",
    "Shield": "Pajzs",
    "Jewelry": "Ékszer",
    "Cloak": "Köpeny",
    "Glyph": "Jel (glyph)",
    "Pet": "Házi kedvenc",
    "LimitedOffers": "Limitált ajánlat",
    "Costume": "Kosztüm",
    "Essence": "Esszencia",
    "Color": "Színezék",
    "Emote": "Emote",
    "SeasonPassItem": "Szezonbérlet-tárgy",
    "TravelItem": "Utazási tárgy",
    "TravelItemParallelWorld": "Utazási tárgy (párhuzamos világ)",
    "TravelItemEvent": "Utazási tárgy (esemény)",
    "IngredientVC": "Alapanyag (arany)",
    "IngredientRC": "Alapanyag (andermant)",
    "IngredientDraken": "Alapanyag (sárkánypénz)",
    "IngredientHonor": "Alapanyag (dicsőségérme)",
    "IngredientMateriFragment": "Alapanyag (töredék)",
    "RecipeVC": "Recept (arany)",
    "RecipeRC": "Recept (andermant)",
    "RecipeDraken": "Recept (sárkánypénz)",
    "RecipeHonor": "Recept (dicsőségérme)",
    "RecipeMateriFragment": "Recept (töredék)",
    "ECOffers": "Esemény-pénz ajánlat",
    "GamblerBarter": "Csere-ajánlat",
}

# Bolt-családok: azonosító, felirat, bolt-azonosító előtagok.
SHOP_FAMILIES = [
    ("gyogyszeresz", "Gyógyszerész", ("alchemist_hub", "essence_hub", "essence_event")),
    ("kezmuves", "Kézműves és receptek", ("crafting_hub", "recipe_shop", "cooking_shop", "cooking_currency")),
    (
        "felszereles",
        "Felszerelés-kereskedő",
        ("equip_hub", "smith_hub", "simple_smith_hub", "tailor_hub", "priest_hub",
         "e_sum_npc_tailor", "e_sum_npc_tamer"),
    ),
    (
        "ekszeresz",
        "Ékszerész és szerencsejáték",
        ("jewelry_hub", "gambler_trader", "e_sum_gambler_trader", "shop_gambler_stage_goblin"),
    ),
    ("hatas", "Hátaskereskedő", ("mount_trader_hub",)),
    (
        "andermant",
        "Andermant- és kiváltság-bolt",
        ("global_rc_trader", "privileged_trader_hub_all", "arena_merchant_hub_all",
         "skilltree_pvp_trader", "skilltree_wisdom_trader", "e_sum_premium_trader"),
    ),
    ("esemeny", "Esemény-kereskedő", ("monger_", "e_sum_event_merchant", "e_sum_merchant_misc", "e_sar_merchant_jon")),
    ("toredek", "Töredék-kereskedő (Cardhun)", ("fragment_trader_hub",)),
    (
        "esemenypenz",
        "Esemény-pénz bolt",
        ("hal_2023_shop", "e_chr_2023", "dragon_blood_shop", "season_coin_shop",
         "endlesstower_progress_shop", "weimian_coin_shop", "community_coins_shop",
         "monger_community", "shop_cny_lantern_coin", "newyear_event_2024_shop",
         "e_chr_npc_frost_coin", "broken_golden_goose_shop", "golden_goose_feather_shop"),
    ),
]
SHOP_FAMILY_NAMES = {fid: label for fid, label, _ in SHOP_FAMILIES}
SHOP_FAMILY_NAMES["egyeb"] = "Egyéb bolt"

# Az ajánlatoknál használt pénznem-mezők és felirataik.
PRICE_FIELDS = [
    ("PRRC", "andermant"),
    ("PRVC", "érme"),
    ("PRGP", "arany"),
    ("PRAR", "különleges pénznem"),
]

# A jutalom-tokenekben használt pénznemek (`Loot:`-on kívül). Az RC = andermant,
# a VC = érme, a HC = dicsőségérme (a tárgyadatbázis `money_rc` / `money_vc` / `money_hc` tárgyai).
TOKEN_CURRENCIES = {"RC": "andermant", "VC": "érme", "HC": "dicsőségérme", "GC": "ősi tudás"}

RARITY_COLORS = {
    "Common": "common", "Uncommon": "uncommon", "Magic": "magic", "Rare": "rare",
    "Epic": "epic", "Set": "set", "Unique": "unique", "Mythic": "mythic",
}
RARITY_LABELS = {
    "Common": "Közönséges", "Uncommon": "Nem gyakori", "Magic": "Mágikus", "Rare": "Ritka",
    "Epic": "Epikus", "Set": "Szett", "Unique": "Egyedi", "Mythic": "Mitikus",
}
CLASS_LABELS = {
    "warrior": "Sárkányharcos", "ranger": "Kalandvadász", "mage": "Körmágus",
    "dwarf": "Törpemester", "necro": "Lélekmágus", "niwalk": "Lélekmágus",
}


# ---------------------------------------------------------------------------
# Bolt és árak (EntityDatabase: bolt)
# ---------------------------------------------------------------------------


def shop_family(shop_id: str) -> str:
    """Bolt-azonosító -> bolt-család azonosítója (pl. `alchemist_hub_duria` -> gyogyszeresz)."""
    low = (shop_id or "").lower()
    for family_id, _label, prefixes in SHOP_FAMILIES:
        if any(low.startswith(prefix) for prefix in prefixes):
            return family_id
    return "egyeb"


def discount_text(raw: str) -> str:
    """`DISC`/`CSTO` mező: „esemény:0.25;esemény:0.5” -> „esemény 25%, esemény 50%”."""
    parts: list[str] = []
    for token in (raw or "").split(";"):
        token = token.strip()
        if not token or ":" not in token:
            continue
        name, _, value = token.partition(":")
        try:
            percent = round(float(value) * 100)
        except ValueError:
            continue
        if percent:
            parts.append(f"{name} {percent}%")
    return ", ".join(parts)


def load_offers() -> tuple[dict[str, dict], dict[str, str], dict[str, set[str]], dict[str, str]]:
    """Ajánlatok, táblanevek, ajánlat -> boltok, bolt -> pénznem neve."""
    items = item_index()
    offer_shops: dict[str, set[str]] = collections.defaultdict(set)
    for row in parse_table("shop"):
        shop_id = (row.get("IDEN") or "").strip()
        if not shop_id:
            continue
        text = (row.get("SpOf") or "").replace("\\n", "\n")
        for token in text.split("\n"):
            token = token.strip().rstrip(";").strip()
            if token:
                offer_shops[token].add(shop_id)

    shop_currency: dict[str, str] = {}
    for row in parse_table("itemcurrency"):
        shop_id = (row.get("IDEN") or "").strip()
        currency_id = (row.get("CURI") or "").strip()
        name = str((items.get(currency_id.lower()) or {}).get("name") or "").strip()
        if shop_id and name:
            shop_currency[shop_id] = name

    offers: dict[str, dict] = {}
    table_of: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(TABLES_DIR, "offer*.ert"))):
        table = os.path.basename(path)[:-4]
        if table == "offergroup":
            continue
        for row in parse_table(table):
            iden = (row.get("IDEN") or "").strip()
            if iden and iden not in offers:
                offers[iden] = row
                table_of[iden] = table
    return offers, table_of, offer_shops, shop_currency


def price_text(row: dict, currency: str) -> str:
    """Egy ajánlat ára (andermant / érme / arany / tárgy-pénznem / esemény-pénznem)."""
    parts: list[str] = []
    for field_name, label in PRICE_FIELDS:
        amount = to_int(row.get(field_name))
        if amount:
            parts.append(f"{fmt_num(amount)} {label}")
    for field_name, fallback in (("PRIC", "tárgy-pénznem"), ("PREC", "esemény-pénznem")):
        amount = to_int(row.get(field_name))
        if amount:
            parts.append(f"{fmt_num(amount)} {currency or fallback}")
    return ", ".join(parts)


def build_shop() -> int:
    """Bolt-ajánlatok tárgyak szerint: ár, bolt, darabszám, kedvezmény."""
    items = item_index()
    offers, table_of, offer_shops, shop_currency = load_offers()
    skip_tables = {"offer_legacy", "offer_QA", "offer_packagecontent"}

    by_item: dict[str, list[str]] = collections.defaultdict(list)
    for iden, row in offers.items():
        in_shop = iden in offer_shops
        priced = bool(
            any(to_int(row.get(field)) for field, _ in PRICE_FIELDS)
            or to_int(row.get("PRIC"))
            or to_int(row.get("PREC"))
        )
        if not in_shop and (table_of[iden] in skip_tables or row.get("HIDE") == "True" or not priced):
            continue
        record = items.get((row.get("ITEM") or "").strip().lower())
        if not record:
            continue
        by_item[str(record["id"])].append(iden)

    def currency_of(offer_id: str) -> str:
        for shop_id in sorted(offer_shops.get(offer_id, ())):
            if shop_currency.get(shop_id):
                return shop_currency[shop_id]
        return ""

    records: list[dict] = []
    for item_id, offer_ids in sorted(by_item.items()):
        record = items.get(item_id.lower()) or {}
        rows = [offers[oid] for oid in offer_ids]
        kind = collections.Counter((r.get("OfCt") or "").strip() for r in rows).most_common(1)[0][0] or "Misc"
        families = collections.Counter()
        for oid in offer_ids:
            for shop_id in offer_shops.get(oid, ()):
                families[shop_family(shop_id)] += 1
        group = families.most_common(1)[0][0] if families else "egyeb"

        rarity = (rows[0].get("RARE") or "").strip()
        entries: list[dict] = []
        for oid in sorted(offer_ids, key=lambda x: (offers[x].get("OfCt") or "", x)):
            row = offers[oid]
            amount = max(1, to_int(row.get("Amou"), 1))
            bits = [price_text(row, currency_of(oid)) or "–"]
            if amount > 1:
                bits.append(f"{amount} db")
            shop_labels = sorted({SHOP_FAMILY_NAMES[shop_family(s)] for s in offer_shops.get(oid, ())})
            if shop_labels:
                bits.append(" / ".join(shop_labels))
            extra = discount_text(row.get("DISC") or row.get("CSTO") or "")
            if extra:
                bits.append(f"kedvezmény: {extra}")
            entries.append({"name": " — ".join(bits), "meta": oid})

        classes = sorted({t for r in rows for t in (r.get("CHCL") or "").split(";") if t.strip()})
        details: list[list[str]] = [["Típus", OFFER_TYPE_LABELS.get(kind, kind)]]
        if rarity in RARITY_LABELS:
            details.append(["Ritkaság", RARITY_LABELS[rarity]])
        if len(classes) >= 5:
            details.append(["Kasztok", "Minden kaszt"])
        elif classes:
            details.append(["Kasztok", ", ".join(CLASS_LABELS.get(c, c) for c in classes)])
        if families:
            details.append(["Bolt", ", ".join(SHOP_FAMILY_NAMES[f] for f in sorted(families))])
        details.append(["Azonosító", item_id])

        lvl = record.get("lvl") or [0, 0]
        # Legkisebb kérhető ár (andermant, ha van; különben bármelyik pénznem) és akció-jelző.
        prices: list[int] = []
        on_sale = False
        for oid in offer_ids:
            row = offers[oid]
            amount = to_int(row.get("PRRC")) or to_int(row.get("PRIC")) or to_int(row.get("PREC")) or to_int(row.get("PRVC"))
            if amount:
                prices.append(amount)
            if (row.get("DISC") or row.get("CSTO") or "").strip():
                on_sale = True
        entry: dict = {
            "id": item_id,
            "name": record.get("name") or item_id,
            "kind": kind,
            "group": group,
            "level": [int(lvl[0] or 0), int(lvl[1] or 0)],
            "summary": " · ".join(
                part for part in (OFFER_TYPE_LABELS.get(kind, kind), entries[0]["name"] if entries else "") if part
            )[:180],
            "color": RARITY_COLORS.get(rarity, "common"),
            "details": details,
            "sections": [{"title": f"Ajánlatok ({len(entries)})", "items": entries}],
        }
        if prices:
            entry["price"] = min(prices)
        if on_sale:
            entry["sale"] = True
        if record.get("nameEn"):
            entry["nameEn"] = record["nameEn"]
        if record.get("icon"):
            entry["icon"] = record["icon"]
        records.append(entry)

    return write_dataset(
        "bolt",
        "Bolt és árak",
        records,
        {key: OFFER_TYPE_LABELS.get(key, key) for key in {r["kind"] for r in records}},
        {key: SHOP_FAMILY_NAMES.get(key, key) for key in {r["group"] for r in records}},
        "Drakensang Online kliens – offer* / shop / itemcurrency táblák és a tárgyadatbázis",
    )


# ---------------------------------------------------------------------------
# Gyűjtőalbum (EntityDatabase: gyujtoalbum)
# ---------------------------------------------------------------------------

STICKER_RARITY_TOKENS = {
    "common": "Közönséges", "uncommon": "Nem gyakori", "magic": "Mágikus", "rare": "Ritka",
    "epic": "Epikus", "set": "Szett", "unique": "Egyedi", "mythic": "Mitikus",
}


def sticker_points(raw: str) -> str:
    """`RUIT`: „tárgy_magic:5;tárgy_rare:25”→ „Mágikus 5, Ritka 25” (csak a ritkaság-jelek)."""
    parts: list[str] = []
    for token in (raw or "").split(";"):
        token = token.strip()
        if ":" not in token:
            continue
        key, _, value = token.partition(":")
        label = STICKER_RARITY_TOKENS.get(key.rsplit("_", 1)[-1].lower())
        if label and value.strip().isdigit():
            parts.append(f"{label} {value.strip()}")
    return ", ".join(parts)


def build_stickerbook() -> int:
    """Gyűjtőalbum: szettek tételei, fejezetek, pontok és a szett-jutalmak."""
    hu = se.strings("hu")
    items = item_index()
    sets = parse_table("stickerbook")
    chapter_by_index = {r.get("SBCI"): r["IDEN"] for r in sets if r.get("SBSI") == "-1"}
    chapter_of = {
        r["IDEN"]: chapter_by_index.get(r.get("SBCI"), "") for r in sets if r.get("SBSI") != "-1"
    }
    rewards_of = {r["IDEN"]: (r.get("SRWD") or "") for r in sets}

    def title_of(key: str) -> str:
        return (hu.get(f"{key}Title") or key).strip()

    records: list[dict] = []
    seen: set[str] = set()
    for row in parse_table("stickerbookitem"):
        iden = (row.get("IDEN") or "").strip()
        if not iden or iden in seen:
            continue
        seen.add(iden)
        set_id = (row.get("SIDS") or "").strip()
        item_id = (row.get("ITMS") or "").strip()
        record = items.get(item_id.lower()) or {}
        name = str(record.get("name") or "").strip() or (row.get("NAME") or "").strip() or item_id
        chapter = chapter_of.get(set_id, "") or "sb_frontpage"

        details: list[list[str]] = [
            ["Fejezet", title_of(chapter)],
            ["Szett", title_of(set_id)],
        ]
        points = sticker_points(row.get("RUIT") or "")
        if points:
            details.append(["Pont (ritkaság szerint)", points])
        if item_id:
            details.append(["Tárgy", item_id])
        details.append(["Azonosító", iden])

        entries: list[dict] = []
        for token in rewards_of.get(set_id, "").split(";"):
            token = token.strip()
            if token.count(":") < 2:
                continue
            threshold, reward_id, amount = token.split(":", 2)
            reward_name = str((items.get(reward_id.strip().lower()) or {}).get("name") or reward_id.strip())
            entries.append(
                {"name": f"{threshold.strip()} pont — {reward_name} ×{amount.strip()}", "meta": reward_id.strip()}
            )
        sections = [{"title": f"A szett jutalmai ({len(entries)})", "items": entries}] if entries else []

        entry: dict = {
            "id": iden,
            "name": name,
            "kind": chapter,
            "group": set_id or "egyeb",
            "level": [0, 0],
            "summary": f"{title_of(chapter)} · {title_of(set_id)}",
            "color": "common",
            "details": details,
            "sections": sections,
        }
        if record.get("nameEn"):
            entry["nameEn"] = record["nameEn"]
        if record.get("icon"):
            entry["icon"] = record["icon"]
        records.append(entry)

    kind_names = {key: title_of(key) for key in {r["kind"] for r in records}}
    group_names = {key: title_of(key) for key in {r["group"] for r in records}}
    return write_dataset(
        "gyujtoalbum",
        "Gyűjtőalbum",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – stickerbook / stickerbookitem táblák (db.stickerbookcategory)",
    )


# ---------------------------------------------------------------------------
# Napi kihívások (EntityDatabase: napi-kihivasok)
# ---------------------------------------------------------------------------

CHALLENGE_KINDS = {
    "Boss": "Boss-kihívás",
    "Generic": "Általános kihívás",
    "PvP": "PvP-kihívás",
    "Cooking": "Főzős kihívás",
    "BonusReward": "Bónuszjutalom",
    "CamebackDaily1": "Visszatérő – 1. nap",
    "CamebackDaily2": "Visszatérő – 2. nap",
    "CamebackDaily3": "Visszatérő – 3. nap",
}

# Cél-típusok (az `AcOb` mező) magyar feliratai.
OBJECTIVE_LABELS = {
    "SpecificMonsterKilled": "Adott szörny legyőzése",
    "ChampionsAndLeadersKilled": "Bajnokok és vezetők legyőzése",
    "MonstersKilled": "Szörnyek legyőzése",
    "ItemCollected": "Tárgyak begyűjtése",
    "BossesKilled": "Bossok legyőzése",
    "SentinelKilled": "Őrszemek legyőzése",
    "ItemsCrafted": "Tárgyak elkészítése",
    "ItemsSalvaged": "Tárgyak olvasztása",
    "QuestsClosed": "Küldetések teljesítése",
    "ConsumablesCrafted": "Használati tárgyak készítése",
    "ItemsCraftedCooking": "Főzés",
    "ChallengesSolved": "Kihívások teljesítése",
    "PlayersKilled": "Játékosok legyőzése",
    "MatchesWon": "Megnyert mérkőzések",
    "BattlegroundsPlayed": "Csatatér-mérkőzések",
    "DailyChallengeClosed": "Napi kihívás teljesítése",
    "DailyLogin": "Napi bejelentkezés",
    "EnterMap": "Belépés a térképre",
    "UseDungeonKeys": "Kulcsok használata",
    "SpendEventCurrency": "Esemény-pénz elköltése",
    "SpendRealCurrency": "Valódi pénz elköltése",
    "BookPayment": "Könyv-kifizetés",
    "PropInteractionCookingBox": "Főzőláda használata",
}


def dataset_records(name: str) -> list[dict]:
    """Egy generált adatbázis index.json rekordjai (pl. szornyek)."""
    import json

    path = os.path.join(OUT_ROOT, name, "index.json")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle).get("records", [])
    except (OSError, ValueError):
        return []


def reward_text(spec: str) -> str:
    """Jutalom-token: „Loot:tárgy,10” / „VC:5000,CharacterLevel” / „HC:…”."""
    spec = (spec or "").strip()
    if not spec:
        return ""
    head, _, rest = spec.partition(":")
    if head == "Loot":
        item_id, _, amount = rest.partition(",")
        name = str((item_index().get(item_id.strip().lower()) or {}).get("name") or item_id.strip())
        return f"{name} ×{amount.strip()}" if amount.strip() else name
    currency = TOKEN_CURRENCIES.get(head)
    if currency:
        amount, _, qualifier = rest.partition(",")
        suffix = " (karakterszinttel skálázódik)" if qualifier.strip() == "CharacterLevel" else ""
        return f"{fmt_num(to_int(amount))} {currency}{suffix}"
    return spec


def short_text(text: str, limit: int = 96) -> str:
    """Hosszú leírásból rövid, egymondatos cím (szóhatáron vágva)."""
    plain = " ".join(strip_markup(text or "").split())
    if len(plain) <= limit:
        return plain
    cut = plain[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def build_dailychallenges() -> int:
    """Napi kihívások: cél, tier, szinttartomány, nehézség- és jutalomváltozatok."""
    hu = se.strings("hu")
    monster_names = {str(r.get("id", "")).lower(): r.get("name", "") for r in dataset_records("szornyek")}
    rows = parse_table("dailychallenges")
    groups: dict[tuple[str, str, str], list[dict]] = collections.defaultdict(list)
    for row in rows:
        key = (
            (row.get("LcID") or "").strip(),
            (row.get("Tier") or "").strip(),
            (row.get("AObV") or "").strip(),
        )
        groups[key].append(row)

    records: list[dict] = []
    used: set[str] = set()
    for (lcid, tier, aobv), group_rows in sorted(groups.items()):
        group_rows.sort(key=lambda r: (r.get("IDEN") or ""))
        challenge_id = (group_rows[0].get("IDEN") or "").strip()
        if not challenge_id or challenge_id in used:
            continue
        used.add(challenge_id)
        first = group_rows[0]
        kind = (first.get("cICT") or "").strip() or "Generic"
        description = se.normalize_game_text(hu.get(lcid) or "") if lcid else ""
        name = short_text(description) or challenge_id

        objective = (first.get("AcOb") or "").strip()
        objective_label = OBJECTIVE_LABELS.get(objective, objective or "Cél")
        if aobv.isdigit():
            target = f"{objective_label}: {aobv} db"
        elif aobv:
            names = [monster_names.get(tok.strip().lower(), "") for tok in aobv.split("|") if tok.strip()]
            names = [n for n in names if n]
            if len(names) > 4:
                target = f"{objective_label}: {', '.join(names[:4])} és további {len(set(names)) - 4} szörny"
            elif names:
                target = f"{objective_label}: {', '.join(dict.fromkeys(names))}"
            else:
                target = f"{objective_label}: {aobv}"
        else:
            target = objective_label

        min_level = to_int(first.get("MNPL"))
        max_level = to_int(first.get("MXPL"))
        details: list[list[str]] = [
            ["Típus", CHALLENGE_KINDS.get(kind, kind)],
            ["Szint", tier or "–"],
            ["Cél", target],
        ]
        if min_level:
            details.append(["Szinttartomány", f"{min_level}–{max_level}" if max_level else str(min_level)])
        details.append(["Azonosító", challenge_id])

        variants: list[dict] = []
        seen_variants: set[str] = set()
        for row in group_rows:
            difficulty = (row.get("CHDI") or "").strip()
            reward = reward_text((row.get("AcRw") or "").strip())
            label = "bármilyen nehézség" if difficulty.lower() == "any" else f"{difficulty}. nehézség"
            name_text = f"{label} — {reward}" if reward else label
            if name_text in seen_variants:
                continue
            seen_variants.add(name_text)
            variants.append({"name": name_text, "meta": (row.get("IDEN") or "").strip()})

        entry: dict = {
            "id": challenge_id,
            "name": name,
            "kind": kind,
            "group": f"szint-{tier or '0'}",
            "level": [min_level, max_level],
            "summary": " · ".join(part for part in (CHALLENGE_KINDS.get(kind, kind), target) if part)[:180],
            "color": "unique" if kind == "Boss" else "rare",
            "details": details,
            "sections": [{"title": f"Változatok ({len(variants)})", "items": variants}] if variants else [],
        }
        if description:
            entry["sections"].insert(0, {"title": "Leírás", "items": [{"name": "", "text": description}]})
        records.append(entry)

    kind_names = {key: CHALLENGE_KINDS.get(key, key) for key in {r["kind"] for r in records}}
    group_names = {key: f"{key.split('-')[-1]}. szint" for key in {r["group"] for r in records}}
    return write_dataset(
        "napi-kihivasok",
        "Napi kihívások",
        records,
        kind_names,
        group_names,
        "Drakensang Online kliens – dailychallenges tábla és a gui.window szövegek",
    )


# ---------------------------------------------------------------------------
# Generált tábla-oldalak (markdown)
# ---------------------------------------------------------------------------

_item_ids: set[str] | None = None


def item_ids() -> set[str]:
    global _item_ids
    if _item_ids is None:
        _item_ids = {str(record.get("id")) for record in item_index().values()}
    return _item_ids


def item_link(item_id: str, qty: str = "") -> str:
    """Tárgy-hivatkozás: [[targy:ID]] ha van a tárgyadatbázisban, különben kód."""
    item_id = (item_id or "").strip()
    if not item_id:
        return ""
    label = f"[[targy:{item_id}]]" if item_id in item_ids() else f"`{item_id}`"
    qty = (qty or "").strip()
    return f"{label} ×{qty}" if qty and qty not in ("1", "0") else label


def reward_link(spec: str) -> str:
    """Jutalom-token markdown linkkel: „Loot:tárgy,10” / „VC:5000,CharacterLevel”."""
    spec = (spec or "").strip()
    if not spec:
        return ""
    head, _, rest = spec.partition(":")
    if head == "Loot":
        item_id, _, amount = rest.partition(",")
        return item_link(item_id, amount)
    currency = TOKEN_CURRENCIES.get(head)
    if currency:
        amount, _, qualifier = rest.partition(",")
        suffix = " (karakterszinttel)" if qualifier.strip() == "CharacterLevel" else ""
        return f"{fmt_num(to_int(amount))} {currency}{suffix}"
    return f"`{spec}`"


def loot_links(spec: str) -> str:
    """`Loot:a,50&RC:50&Loot:b,10` – a tokenek linkelt felsorolása."""
    parts: list[str] = []
    for token in (spec or "").split("&"):
        token = token.strip()
        if token:
            parts.append(reward_link(token))
    return ", ".join(part for part in parts if part)


def md_cell(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def md_table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(md_cell(cell) for cell in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(md_cell(cell) for cell in row) + " |")
    return lines


def page_head(title: str, description: str) -> list[str]:
    return [
        "---",
        f"title: {title}",
        f"description: {description}",
        "sidebar:",
        "  hidden: true",
        "generated: true",
        "---",
        "",
    ]


def page_seasonpass() -> bool:
    """Szezonbérlet: küldetések és a 60 szint három jutalom-sávja."""
    hu = se.strings("hu")
    mission_rows: list[list[str]] = []
    for row in sorted(
        parse_table("seasonpassmissions"), key=lambda r: (to_int(r.get("PRIO")), to_int(r.get("IDEN")))
    ):
        title = (hu.get(f"{row.get('IDEN')}Title") or "").strip() or (row.get("IDEN") or "")
        points = to_int(row.get("SSPE"))
        mission_rows.append([title, str(points) if points else "–"])

    lines = page_head(
        "Szezonbérlet",
        "A szezonbérlet küldetései és a 60 szint jutalom-sávjai (ingyenes, arany és vörös bérlet) a játék klienséből.",
    )
    lines += [
        "A **szezonbérlet** küldetései és jutalom-szintjei a játék kliensének `seasonpassmissions` és",
        "`seasonpassrewards` tábláiból származnak. A bérletnek három sávja van: **ingyenes bérlet**,",
        "**arany bérlet** és **vörös bérlet** – szintenként mindhárom sáv ad jutalmat. A küldetések",
        "pontot (`SSPE`) adnak, a pontokból léptethető a bérlet szintje (a kliens 60 szintig számol).",
        "",
        "## Küldetések",
        "",
    ]
    lines += md_table(["Küldetés", "Pont"], mission_rows)
    lines += ["", "## Jutalom-szintek", ""]

    reward_rows: list[list[str]] = []
    for row in sorted(
        parse_table("seasonpassrewards"), key=lambda r: to_int(r.get("SSPL") or r.get("IDEN"))
    ):
        reward_rows.append(
            [
                str(to_int(row.get("SSPL") or row.get("IDEN"))),
                str(to_int(row.get("SSPE"))),
                reward_link(row.get("SPAF") or ""),
                reward_link(row.get("SPAI") or ""),
                reward_link(row.get("SPAS") or ""),
            ]
        )
    lines += md_table(["Szint", "Pont", "Ingyenes bérlet", "Arany bérlet", "Vörös bérlet"], reward_rows)
    lines += [
        "",
        ":::note[Az oszlopokról]",
        "A `seasonpassrewards` tábla két, csaknem azonos jutalom-oszlopcsoportot tartalmaz",
        "(`SPAO`/`SPAT`/`SPAH` és `SPAF`/`SPAI`/`SPAS`): a 60 szintből 56-nál a kettő teljesen azonos.",
        "A táblázat a három sávot az `SPAF`/`SPAI`/`SPAS` oszlopokból jeleníti meg",
        "(ingyenes / arany / vörös bérlet sorrendben).",
        ":::",
    ]
    return write_if_changed(
        os.path.join(DOCS_DIR, "szezonberlet", "index.md"), "\n".join(lines).rstrip() + "\n"
    )


def page_endless_tower() -> bool:
    """A végtelen torony (Ancestral Ruins) 100 szintje és jutalmai."""
    maps = load_maps_names("hu")
    rows: list[list[str]] = []
    for row in sorted(parse_table("endlesstower"), key=lambda r: to_int(r.get("IDEN"))):
        floor = to_int(row.get("IDEN"))
        map_name = (row.get("MAPN") or "").strip()
        name = maps.get(map_name) or maps.get((row.get("MAPA") or "").strip()) or map_name or str(floor)
        rows.append([str(floor), name, loot_links(row.get("FCRD") or "")])

    lines = page_head(
        "A végtelen torony szintjei",
        "Az Ősi romok (Ancestral Ruins) 100 szintje és szintenkénti jutalmai a játék klienséből.",
    )
    lines += [
        "A **végtelen torony** (a kliensben *Ancestral Ruins*) 100 szintje az `endlesstower` táblából.",
        "A szint neve a `maps.xml` magyar térképneve, a jutalmak a tábla `FCRD` mezőjéből jönnek",
        "(tárgyak a [[Tárgyadatbázis]]ba mutató hivatkozásokkal, a pénznemek nevével).",
        "A torony-bossok a [[Bossok]] adatbázisában a *Torony-boss* ranggal szerepelnek.",
        "",
    ]
    lines += md_table(["Szint", "Név", "Jutalom"], rows)
    return write_if_changed(
        os.path.join(DOCS_DIR, "veg-telen-torony", "index.md"), "\n".join(lines).rstrip() + "\n"
    )


def page_honor() -> bool:
    """Becsület-szintek, PvP rangok, ranglista-jutalmak és PvP módok."""
    hu = se.strings("hu")
    maps = load_maps_names("hu")

    level_rows: list[list[str]] = []
    for row in sorted(parse_table_any("honorlevels"), key=lambda r: to_int(r.get("HonorLevel"))):
        title_key = (row.get("HonorLevelTitleTemplate") or "").strip()
        level_rows.append(
            [
                str(to_int(row.get("HonorLevel"))),
                fmt_num(to_int(row.get("HonorLevelPoints"))),
                (hu.get(title_key) or title_key or "–").strip(),
            ]
        )

    ranking_rows: list[list[str]] = []
    for table, label in (
        ("highscorerankrewards", "Pontverseny"),
        ("overallrankingrewards", "Összesített ranglista"),
        ("overallpvprankingrewards", "PvP ranglista"),
    ):
        for row in parse_table(table):
            start = to_int(row.get("ROPF"))
            end = to_int(row.get("RKPO"))
            place = f"{start}." if end in (0, start) else (f"{start}+" if end >= 999 else f"{start}–{end}.")
            reward = (row.get("ITMS") or "").strip()
            item_id, _, amount = reward.partition(":")
            ranking_rows.append([label, place, item_link(item_id, amount) if item_id else "–"])

    mode_rows: list[list[str]] = []
    seen_modes: set[str] = set()
    for row in parse_table("battlegroundsettings"):
        title = (hu.get((row.get("LoIT") or "").strip()) or "").strip()
        if not title or title.startswith("#"):
            continue
        if title in seen_modes:
            continue
        seen_modes.add(title)
        map_name = (row.get("MAPN") or "").strip()
        map_label = maps.get(map_name) or map_name
        rules = se.normalize_game_text(hu.get((row.get("LcID") or "").strip()) or "")
        rules = strip_markup(rules).replace("\n", "<br />")
        mode_rows.append([title, map_label, rules or "–"])

    lines = page_head(
        "Becsület-szintek és PvP rangok",
        "Becsület-szintek, PvP rangok, ranglista-jutalmak és csatatér-módok a játék klienséből.",
    )
    lines += [
        "A **becsület-szintek** (PvP-szintek) és rangok a kliens `honorlevels.xml` táblájából, a rangok",
        "neve a `db.honorlevels.xml` szövegeiből (`pvptitleXX`). A ranglista-jutalmak a",
        "`highscorerankrewards`, `overallrankingrewards` és `overallpvprankingrewards` táblákból,",
        "a PvP módok és csataterek a `battlegroundsettings` táblából.",
        "",
        "## Becsület-szintek és rangok",
        "",
    ]
    lines += md_table(["Szint", "Becsületpont", "Rang"], level_rows)
    lines += [
        "",
        "## Ranglista-jutalmak",
        "",
        "A `ROPF` a helyezés kezdete, a `RKPO` a vége (`999` = a lista végéig).",
        "",
    ]
    lines += md_table(["Ranglista", "Helyezés", "Jutalom"], ranking_rows)
    lines += ["", "## PvP módok és csataterek", ""]
    lines += md_table(["Mód", "Térkép", "Szabályok"], mode_rows)
    return write_if_changed(
        os.path.join(DOCS_DIR, "becsulet-szintek", "index.md"), "\n".join(lines).rstrip() + "\n"
    )


def page_vip() -> bool:
    """VIP-szintek (andermant-küszöb, ajándék, XP-bónusz) és veteránszintek."""
    hu = se.strings("hu")
    privileges = {r["IDEN"]: r for r in parse_table("privileges")}
    rows: list[list[str]] = []
    for row in sorted(parse_table("viplevels"), key=lambda r: to_int((r.get("IDEN") or "").replace("VIP", ""))):
        level_id = (row.get("IDEN") or "").strip()
        level = to_int(level_id.replace("VIP", ""))
        gift = (row.get("Gift") or "").strip()
        xp_raw = (privileges.get(level_id) or {}).get("XPBo") or ""
        xp_text = "–"
        try:
            if xp_raw and float(xp_raw):
                xp_text = f"+{round(float(xp_raw) * 100)}%"
        except ValueError:
            xp_text = "–"
        rows.append([str(level), fmt_num(to_int(row.get("UNLE"))), item_link(gift) if gift else "–", xp_text])

    veteran_rows: list[list[str]] = []
    for row in sorted(parse_table("veteranlevels"), key=lambda r: to_int(r.get("INDX"))):
        title = (hu.get((row.get("LoIT") or "").strip()) or "").strip() or (row.get("IDEN") or "")
        veteran_rows.append([str(to_int(row.get("INDX"))), title])

    lines = page_head(
        "VIP- és veteránszintek",
        "VIP-szintek andermant-küszöbbel, ajándékkal és tapasztalat-bónusszal, valamint a veteránszintek.",
    )
    lines += [
        "A **VIP-szintek** a kliens `viplevels` táblájából (`UNLE` = a szinthez szükséges andermant,",
        "`Gift` = a szint ajándéka), a tapasztalat-bónusz a `privileges` tábla `XPBo` oszlopából",
        "(0,05 = +5%). A **veteránszintek** a `veteranlevels` táblából, a rangok nevével.",
        "",
        "## VIP-szintek",
        "",
    ]
    lines += md_table(["Szint", "Andermant", "Ajándék", "Tapasztalat-bónusz"], rows)
    lines += [
        "",
        ":::note[A tábla oszlopairól]",
        "A kliens `privileges` táblája a VIP-szintekhez további belső kiváltság-oszlopokat is tárol",
        "(`XPBo`, `HPBo`, `CrDi`, `PLDR` …), ezek jelentése a kliensben nincs megnevezve – ezért itt",
        "csak a tapasztalat-bónusz (`XPBo`) szerepel.",
        ":::",
        "",
        "## Veteránszintek",
        "",
    ]
    lines += md_table(["Szint", "Rang"], veteran_rows)
    return write_if_changed(
        os.path.join(DOCS_DIR, "vip-szintek", "index.md"), "\n".join(lines).rstrip() + "\n"
    )


SOCKET_COLUMNS = [
    ("Racm", "Közönséges"),
    ("Raun", "Nem gyakori"),
    ("Rama", "Mágikus"),
    ("Rara", "Ritka"),
    ("Raep", "Epikus"),
    ("Rast", "Szett"),
    ("Rauq", "Egyedi"),
    ("Ramy", "Mitikus"),
]


def page_socket() -> bool:
    """Foglalatbővítés költségei foglalat-szintenként és ritkaságonként."""
    rows: list[list[str]] = []
    for row in sorted(parse_table("socketextensioncosts"), key=lambda r: to_int(r.get("Amou"))):
        rows.append(
            [str(to_int(row.get("Amou")))] + [fmt_num(to_int(row.get(column))) for column, _ in SOCKET_COLUMNS]
        )

    lines = page_head(
        "Foglalatbővítés költségei",
        "A drágakőfoglalat-bővítés költségei foglalat-szintenként és tárgy-ritkaságonként a játék klienséből.",
    )
    lines += [
        "A tárgyak **foglalatbővítésének** (socket extension) költségei a kliens",
        "`socketextensioncosts` táblájából, foglalat-szintenként (1–10) és a tárgy ritkasága szerint.",
        "A drágakövek és rúnák fejlesztését a [[Drágakő-kalkulátor]] és a [[Rúna-fejlesztés kalkulátor]] oldal",
        "számolja ki.",
        "",
    ]
    lines += md_table(["Foglalat", *[label for _, label in SOCKET_COLUMNS]], rows)

    # Kumulált költség: az 1..N foglalat-szint költségeinek összege ritkaságonként.
    cumulative: list[list[str]] = []
    running = {column: 0 for column, _ in SOCKET_COLUMNS}
    for row in sorted(parse_table("socketextensioncosts"), key=lambda r: to_int(r.get("Amou"))):
        cells: list[str] = [str(to_int(row.get("Amou")))]
        for column, _ in SOCKET_COLUMNS:
            running[column] += to_int(row.get(column))
            cells.append(fmt_num(running[column]))
        cumulative.append(cells)
    lines += [
        "",
        "## Kumulált költség (1. foglalattól)",
        "",
        "Az alábbi táblázat a fenti költségek összegét mutatja: mennyibe kerül a foglalatok",
        "bővítése az elsőtől a megadott szintig (a kliens táblájának soronkénti összege).",
        "",
    ]
    lines += md_table(["Foglalat", *[label for _, label in SOCKET_COLUMNS]], cumulative)
    lines += [
        "",
        ":::note[A pénznemről]",
        "A tábla csak a számokat tartalmazza, a pénznemet nem nevezi meg (a kliens más ártáblái",
        "andermantban, aranyban vagy érmében számolnak).",
        ":::",
    ]
    return write_if_changed(
        os.path.join(DOCS_DIR, "foglalat-bovites", "index.md"), "\n".join(lines).rstrip() + "\n"
    )


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Játékrendszerek (bolt, gyűjtőalbum, napi kihívások, szezonbérlet, torony, PvP, VIP)")
    print(f"  bolt: {build_shop()} tárgy ajánlattal")
    print(f"  gyűjtőalbum: {build_stickerbook()} tétel")
    print(f"  napi kihívások: {build_dailychallenges()} kihívás")
    for label, builder in (
        ("szezonbérlet", page_seasonpass),
        ("végtelen torony", page_endless_tower),
        ("becsület-szintek", page_honor),
        ("VIP-szintek", page_vip),
        ("foglalatbővítés", page_socket),
    ):
        print(f"  {label} oldal: {'frissítve' if builder() else 'nincs változás'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
