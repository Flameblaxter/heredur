#!/usr/bin/env python3
"""Esemény-adatbázis építése a kliensből: események, haladási sávok, jutalmak.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/events.ert          – események
    export_win32/data/tables/db/events_legacy.ert   – régi események
    export_win32/data/tables/db/events_sales.ert    – akciós események
    export_win32/data/tables/db/event_progressbar.ert – haladási sávok
    export_win32/data/tables/db/achievements.ert    – teljesítmények (ACCA kategóriához)
    export_win32/language/{hu,en}/db.event.xml      – eseményszövegek
    public/data/targyadatbazis/*.json               – tárgynevek, ikonok, ritkaságok
    public/data/szornyek|kuldetesek|teruletek/index.json – kapcsolódó tartalmak

Kimenet:
    public/data/esemenyek/index.json     – esemény-lista (összefoglaló)
    public/data/esemenyek/families.json  – oldalra kerülő események családokra
                                            csoportosítva (változatok, év, sorrend)
    public/data/esemenyek/<id>.json      – egy esemény teljes adata

Használat:
    python tools/extract_client_data.py
    python tools/build_event_data.py
    python tools/build_event_pages.py    – a hozzá tartozó oldalak generálása
"""

from __future__ import annotations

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
    LANG_DIR,
    clean_text,
    load_language,
    normalize_game_text,
    parse_table,
    stable_generated,
    to_int,
)
from build_extra_data import item_index, item_meta  # noqa: E402
from build_world_data import OUT_ROOT, slugify, strip_markup  # noqa: E402
from set_effects import summarize_base_stats, summarize_set_effects  # noqa: E402

EVENT_DIR = os.path.join(OUT_ROOT, "esemenyek")

# Az esemény-táblák: (tábla, forrás-jelölő)
EVENT_TABLES = [
    ("events", "events"),
    ("events_legacy", "legacy"),
    ("events_sales", "sales"),
]

DEFAULT_ICON = "ui/icon_event_default"

# A tárgy-ID kezdetéből felismerhető kasztok (a kaszt-specifikus szettek megkülönböztetéséhez).
ITEM_CLASS_LABELS = {
    "warrior": "Sárkányharcos",
    "ranger": "Kalandvadász",
    "mage": "Körmágus",
    "dwarf": "Törpemester",
    "necro": "Lélekmágus",
}

# Az esemény-kategóriák (EVCA) magyar feliratai; ismeretlen érték esetén az eredeti marad.
EVENT_CATEGORY_LABELS = {
    "ESSENCE EVENT": "Esszencia-esemény",
    "SEASONAL": "Szezonális esemény",
    "HAPPYHOUR": "Boldog óra",
    "PREMIUM DAY": "Prémium nap",
    "KINGSHILL SEWERS": "Kingshilli csatornák",
    "LEADERBOARD SEASON": "Ranglista-szezon",
    "MINI": "Mini-esemény",
    "PVP BATTLEGROUNDS": "PvP csatatér",
    "PARALLEL WORLD": "Párhuzamos világ",
    "WISDOM": "Bölcsesség",
    "GROUP": "Csoportos",
    "CURRENCY": "Pénznem",
    "LOOT EVENT": "Zsákmányesemény",
    "LOOT": "Zsákmányesemény",
    "LEVEL RALLYE": "Szint-rallye",
    "MOON EVENT": "Holdesemény",
    "SMALL RETENTION EVENTS": "Visszatérő mini-esemény",
    "PVP EVENTS": "PvP esemény",
    "ANNIVERSARY": "Évforduló",
    "STELLAR GOLD": "Csillagfény",
    "PIRATE EVENT": "Kalózesemény",
    "Boss Bonus Event": "Boss-bónusz esemény",
    "ESSENCE": "Esszencia-esemény",
    "LEGACY": "Korábbi esemény",
    "SALE": "Akció",
    "HIGHLIGHT SALE": "Kiemelt ajánlat",
    "GNOB": "Gnob kereskedő",
    "CM Trader": "CM kereskedő",
    "DRAGAN": "Dragan esemény",
    "REPEATABLE": "Ismételhető esemény",
    "LORTAC": "Lor'Tac esemény",
    "SARGON": "Sargon esemény",
    "BAG EXTENSION": "Táskabővítés",
    "CM": "Közösségi esemény",
}

# A „legutóbbi változás” becsléséhez: az esemény saját tartalmában (azonosító, jutalmak,
# küldetések, szörnyek, teljesítmények) talált évszámok. A kliens nem tárol dátumokat,
# ezért a legfrissebb ilyen évszám az esemény utolsó ismert frissítési éve.
MIN_CONTENT_YEAR = 2023  # ennél régebbi évjelölésű esemény „régi eseménynek” számít

# Szezonális hónap-becslés a név/azonosító alapján (a visszamenőleges időrendhez).
SEASON_PATTERNS = [
    (r"valentin|valentine", 2),
    (r"ujev|uj ev|new year|newyear|raketa|szilveszter|event_new_year|new_year", 2),
    (r"tel unnepe|teli unnep|teli ajanlat|karacsony|christmas|winter", 12),
    (r"husvet|tavasz|easter|spring", 4),
    (r"nyar|summer", 7),
    (r"halloween|szellem|e_hal|hal_", 10),
    (r"haladas|thanksgiving", 11),
    (r"evfordul|anniversary|szuletesnap", 6),
    (r"aprilis|april|kobold", 4),
]



def load_map_names(lang: str = "hu") -> dict[str, str]:
    """A `language/<lang>/maps.xml` (maps.names) térképnevei: {azonosító vagy név: név}."""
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


def load_dataset_index(name: str) -> dict:
    """Egy generált adatbázis index.json fájlja (pl. szornyek, kuldetesek)."""
    path = os.path.join(OUT_ROOT, name, "index.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def fold_text(value: str) -> str:
    """Ékezet nélküli, kisbetűs szöveg (összehasonlításhoz)."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text).strip().lower()


def _clean_item_text(value: str, limit: int = 260) -> str:
    text = re.sub(r"\s+", " ", strip_markup(value or "")).strip()
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "…"
    return text


def item_ref(item_id: str, items: dict, meta: dict) -> dict | None:
    """Egy tárgy megjelenítési adatai a tárgyadatbázisból (feloldás nélkül None)."""
    record = items.get(str(item_id or "").strip().lower())
    if not record:
        return None
    rarity = record.get("rarity") or ""
    slot = record.get("slot") or ""
    item_type = record.get("type") or ""
    item_id = str(record["id"])
    class_label = ITEM_CLASS_LABELS.get(item_id.split("_", 1)[0].lower(), "")
    set_id = str(record.get("set") or "")
    lvl = record.get("lvl") or [0, 0]
    level = max(1, int(lvl[1] or lvl[0] or 1))
    base_summary = summarize_base_stats(
        record.get("base") or [], level, meta.get("statLabels") or {}
    )
    set_effects = summarize_set_effects((meta.get("setEffects") or {}).get(set_id) or [])
    ref = {
        "id": item_id,
        "name": record.get("name") or item_id,
        "nameEn": record.get("nameEn") or "",
        "type": item_type,
        "typeLabel": meta["types"].get(item_type, item_type),
        "rarity": rarity,
        "rarityLabel": meta["rarities"].get(rarity, ""),
        "classLabel": class_label,
        "slot": slot,
        "slotLabel": meta["slots"].get(slot, ""),
        "icon": record.get("icon") or "",
        "lvl": lvl,
        "desc": _clean_item_text(record.get("desc") or ""),
        "setLabel": meta.get("sets", {}).get(set_id, ""),
    }
    if base_summary:
        ref["baseSummary"] = base_summary
    if set_effects:
        ref["setEffects"] = set_effects
    return ref


def item_fallback(item_id: str) -> dict:
    """Feloldható tárgy híján a nyers azonosítóból képzett helyettesítő adat."""
    raw = str(item_id or "").strip()
    label = re.sub(r"[_\s]+", " ", raw).strip()
    return {
        "id": raw,
        "name": label or raw,
        "nameEn": "",
        "type": "",
        "typeLabel": "",
        "rarity": "",
        "rarityLabel": "",
        "classLabel": "",
        "slot": "",
        "slotLabel": "",
        "icon": "",
        "lvl": [0, 0],
        "desc": "",
        "setLabel": "",
    }


def category_label(raw: str) -> str:
    value = (raw or "").strip()
    return EVENT_CATEGORY_LABELS.get(value, value)


def normalize_bullets(text: str) -> str:
    """A kliens ` • ` felsorolásjeleit egységes sor eleji `• ` formára hozza."""
    if not text:
        return text
    lines = []
    for line in text.split("\n"):
        line = line.strip()
        if line.startswith("•"):
            line = "• " + line[1:].strip()
        lines.append(line)
    return "\n".join(lines)


def first_text(hu: dict[str, str], en: dict[str, str], keys: list[str]) -> tuple[str, str]:
    """Az első létező magyar (vagy angol) szöveg a megadott kulcsokból."""
    for key in keys:
        if not key:
            continue
        text_hu = clean_text(hu.get(key))
        text_en = clean_text(en.get(key))
        if text_hu or text_en:
            return text_hu or text_en, text_en
    return "", ""



def parse_page_threshold(head: str) -> tuple[int, int]:
    """„1/2500” -> (1, 2500); „2500” -> (0, 2500)."""
    head = (head or "").strip()
    if "/" in head:
        page, _, threshold = head.partition("/")
        return to_int(page), to_int(threshold)
    return 0, to_int(head)


def parse_reward_spec(spec: str, items: dict, meta: dict) -> tuple[dict | None, list[dict]]:
    """Jutalom-leírás: „item” vagy „warrior|item,Ranger|item,...” (kaszt-változatok)."""
    spec = (spec or "").strip()
    if not spec:
        return None, []
    if "|" in spec or "," in spec:
        variants: list[dict] = []
        for part in spec.split(","):
            part = part.strip()
            if not part:
                continue
            _, _, variant_id = part.partition("|")
            ref = item_ref(variant_id.strip() if variant_id else part, items, meta)
            if ref:
                variants.append(ref)
        if variants:
            return variants[0], variants
        return None, []
    return item_ref(spec, items, meta), []


def parse_progress_bar(row: dict, items: dict, meta: dict) -> dict:
    """Egy haladási sáv (event_progressbar.ert) értelmezése: gyűjthető tárgy + küszöbök.

    A kliens két formátumot használ a küszöböknél:
        „oldal/küszöb:tárgy:darab”  (pl. 0/44:e_chr_2012_event_currency:50)
        „küszöb:tárgy:darab”        (pl. 70000:elemental_dungeon_key:6 – ilyenkor 0. oldal)
    """
    collectibles: list[dict] = []
    seen_collectibles: set[str] = set()
    for token in (row.get("EVCL") or "").split(";"):
        token = token.strip().strip(",")
        if not token:
            continue
        page_raw, _, item_id = token.partition("/")
        if not item_id:
            item_id, page_raw = page_raw, "0"
        ref = item_ref(item_id.strip(), items, meta)
        if not ref:
            continue
        dedupe_key = fold_text(ref["name"]) or ref["id"].lower()
        if dedupe_key in seen_collectibles:
            continue
        seen_collectibles.add(dedupe_key)
        collectibles.append({**ref, "page": to_int(page_raw)})

    steps: list[dict] = []
    for token in (row.get("ERWD") or "").split(";"):
        token = token.strip().strip(",")
        if not token or ":" not in token:
            continue
        parts = token.split(":")
        page, threshold = parse_page_threshold(parts[0])
        spec = parts[1].strip() if len(parts) > 1 else ""
        amount = to_int(parts[2], 1) if len(parts) > 2 else 1
        if amount <= 0:
            amount = 1
        reward, variants = parse_reward_spec(spec, items, meta)
        steps.append(
            {
                "page": page,
                "threshold": threshold,
                "amount": amount,
                "reward": reward or item_fallback(spec),
                "classVariants": len(variants),
            }
        )
    steps.sort(key=lambda step: (step["page"], step["threshold"]))

    currencies: list[dict] = []
    for token in (row.get("ECUR") or "").replace(",", ";").split(";"):
        token = token.strip()
        if not token or ":" not in token:
            continue
        head, _, amount = token.partition(":")
        page, threshold = parse_page_threshold(head)
        value = to_int(amount, 0)
        if value <= 0:
            continue
        currencies.append({"page": page, "threshold": threshold, "amount": value})
    currencies.sort(key=lambda entry: (entry["page"], entry["threshold"]))

    pages = 1
    for entry in steps + currencies:
        pages = max(pages, entry["page"] + 1)

    return {
        "id": row.get("IDEN", ""),
        "pages": pages,
        "pageBlocks": to_int(row.get("PBBS", ""), 0),
        "collectibles": collectibles,
        "steps": steps,
        "currencies": currencies,
        "maxThreshold": max((step["threshold"] for step in steps), default=0),
    }


def event_candidates(row: dict, table: str, source: str) -> dict:
    """Egy esemény-sor kulcsai a szövegek feloldásához."""
    iden = row.get("IDEN", "")
    return {
        "titleKeys": [f"{iden}Title", row.get("LoIT", "")],
        "shortKeys": [f"{iden}ShortTitle", f"{iden}Title"],
        "progressKeys": [f"{iden}Progress", row.get("LoID", "")],
        "source": source,
        "table": table,
    }



def resolve_event(row, keys, hu, en, items, meta, ctx) -> dict | None:
    """Egy esemény-sor teljes, megjeleníthető rekordja (cím nélkül None)."""
    name, name_en = first_text(hu, en, keys["titleKeys"])
    if not name:
        return None

    iden = row.get("IDEN", "")
    # A kliensben a PvP-szezon sora is „PvE szezon” címmel szerepel; a leírása PvP.
    if iden.lower().startswith("pvp") and "PvE" in name:
        name = name.replace("PvE", "PvP")
        if name_en:
            name_en = name_en.replace("PvE", "PvP")

    short_name, _ = first_text(hu, en, keys["shortKeys"])
    description_raw, description_en_raw = first_text(hu, en, keys["progressKeys"])
    description = normalize_bullets(normalize_game_text(description_raw)) if description_raw else ""
    description_en = (
        normalize_bullets(normalize_game_text(description_en_raw)) if description_en_raw else ""
    )

    category_raw = (row.get("EVCA") or "").strip()

    icon = row.get("ICON") or ""
    banner = row.get("BAIC") or ""
    if icon == DEFAULT_ICON:
        icon = ""
    if banner == DEFAULT_ICON:
        banner = ""

    progress: list[dict] = []
    for token in (row.get("EPGB") or "").split(";"):
        token = token.strip()
        if not token:
            continue
        bar_row = ctx["progress_bars"].get(token)
        if bar_row:
            progress.append(parse_progress_bar(bar_row, items, meta))

    rewards: list[dict] = []
    seen_rewards: set[str] = set()
    for token in (row.get("AVIT") or "").split(","):
        token = token.strip()
        if not token or token.lower() in seen_rewards:
            continue
        seen_rewards.add(token.lower())
        rewards.append(item_ref(token, items, meta) or item_fallback(token))

    # Helyszín (TETA: „térkép:horgony”) és a megjelenítési térképek (EXMP)
    location = None
    terulet = row.get("TETA") or ""
    if terulet:
        map_id, _, anchor = terulet.partition(":")
        location = {
            "id": map_id.strip(),
            "name": ctx["map_names"].get(map_id.strip().lower(), map_id.strip()),
            "anchor": anchor.strip(),
        }
    maps: list[dict] = []
    seen_maps: set[str] = set()
    for token in (row.get("EXMP") or "").split(";"):
        token = token.strip()
        if not token or token.lower() in seen_maps:
            continue
        seen_maps.add(token.lower())
        maps.append(
            {
                "id": token,
                "name": ctx["map_names"].get(token.lower(), token),
                "known": token.lower() in ctx["territory_ids"],
            }
        )

    # Kapcsolódó tartalmak: teljesítmények (ACCA kategória), szörnyek és küldetések (CMET előtag)
    acca = (row.get("ACCA") or "").strip()
    achievements = list(ctx["achievements"].get(acca, [])) if acca else []
    achievements.sort(key=lambda entry: entry["name"].lower())

    cmet = (row.get("CMET") or "").strip().lower()
    monsters: list[dict] = []
    quests: list[dict] = []
    if cmet:
        monsters = ctx["monsters"].get(cmet, [])
        quests = ctx["quests"].get(cmet.replace("_", "-"), [])

    return {
        "id": iden,
        "name": name,
        "nameEn": name_en if name_en and name_en != name else "",
        "shortName": short_name if short_name and short_name != name else "",
        "category": category_raw,
        "categoryLabel": category_label(category_raw),
        "source": keys["source"],
        "level": [to_int(row.get("MNPL", "")), to_int(row.get("MXPL", ""))],
        "icon": icon,
        "banner": banner,
        "description": description,
        "descriptionEn": "" if description_en == description else description_en,
        "progress": progress,
        "rewards": rewards,
        "location": location,
        "maps": maps,
        "achievements": achievements,
        "monsters": monsters,
        "quests": quests,
        "acca": acca,
        "cmet": cmet,
        "counts": {
            "rewards": len(rewards),
            "progressSteps": sum(len(bar["steps"]) for bar in progress),
            "achievements": len(achievements),
            "monsters": len(monsters),
            "quests": len(quests),
        },
    }



YEAR_RE = re.compile(r"(?<!\d)(20\d\d)(?!\d)")
CHRISTMAS_ID_RE = re.compile(r"(?:^|[^a-z])chr(?:[^a-z]|$)|christmas")

# A Tél ünnepe (Winter Solstice) eseményei egy közös családba kerülnek – a kézi
# oldalához (src/content/docs/eventek/teli-fesztival.md) és a fórum-naptár
# kulcsához (calendar.json: „tel-unnepe”) igazodva.
CHRISTMAS_FAMILY = {
    "key": "tel-unnepe",
    "name": "A tél ünnepe",
    "nameEn": "Winter Solstice",
}


def level_label(level: list | None) -> str:
    low, high = (level + [0, 0])[:2] if level else [0, 0]
    if not low and not high:
        return ""
    if high and high != low:
        return f"{low}–{high}. szint"
    return f"{low or high}. szint"


def record_years(record: dict) -> set[int]:
    """Az esemény saját tartalmában talált, legalább MIN_CONTENT_YEAR évszámok."""
    years: set[int] = set()

    def add(text: str) -> None:
        years.update(int(y) for y in YEAR_RE.findall(str(text or "")))

    add(record.get("id", ""))
    add(record.get("name", ""))
    for item in record.get("rewards", []):
        add(item.get("id", ""))
    for quest in record.get("quests", []):
        add(quest.get("id", ""))
    for monster in record.get("monsters", []):
        add(monster.get("id", ""))
    for achievement in record.get("achievements", []):
        add(achievement.get("id", ""))
    for bar in record.get("progress", []):
        for collectible in bar.get("collectibles", []):
            add(collectible.get("id", ""))
        for step in bar.get("steps", []):
            add(step.get("reward", {}).get("id", ""))
    return {year for year in years if year >= MIN_CONTENT_YEAR}


def id_year(record: dict) -> int:
    """Az esemény-azonosítóban szereplő év (pl. christmas_2012 -> 2012), ha van."""
    match = YEAR_RE.search(record.get("id", ""))
    return int(match.group(1)) if match else 0


def season_month(record: dict) -> int:
    """Szezonális esemény becsült hónapja (0, ha nem szezonális)."""
    haystack = fold_text(f"{record.get('id', '')} {record.get('name', '')}")
    for pattern, month in SEASON_PATTERNS:
        if re.search(pattern, haystack):
            return month
    return 0


def is_christmas_event(record: dict) -> bool:
    """A Tél ünnepe (karácsonyi) esemény-család: közös családba (tel-unnepe) kerülnek."""
    name = fold_text(record.get("name", ""))
    id_low = (record.get("id", "") or "").lower()
    if "tel unnepe" in name or "teli unnep" in name or "teli ajanlat" in name or "karacsony" in name:
        return True
    if "christmas" in id_low or CHRISTMAS_ID_RE.search(id_low):
        return True
    return False


def is_page_candidate(record: dict) -> bool:
    """Oldalra kerülő (aktuális, látható) esemény: nem régi, nem rejtett.

    A Tél ünnepe eseményei külön szabály szerint kerülnek be: egy közös családot
    alkotnak (tel-unnepe), és a régi azonosítójuk (pl. `e_chr_2015_…`) ellenére is
    aktuálisak, mert minden évben megismétlődnek.
    """
    if record.get("source") != "events":
        return False
    if (record.get("category") or "").strip().upper() == "SILENT":
        return False
    if is_christmas_event(record):
        return True
    year = id_year(record)
    if year and year < MIN_CONTENT_YEAR:
        return False
    return True


def record_has_content(record: dict) -> bool:
    """Van-e az eseménynek megjeleníthető tartalma (lépés, jutalom, leírás…)."""
    counts = record.get("counts", {})
    if any(
        counts.get(key, 0)
        for key in ("progressSteps", "rewards", "achievements", "quests", "monsters")
    ):
        return True
    return bool((record.get("description") or "").strip())



def record_score(record: dict) -> tuple:
    counts = record.get("counts", {})
    total = (
        counts.get("progressSteps", 0)
        + counts.get("rewards", 0)
        + counts.get("achievements", 0)
        + counts.get("monsters", 0)
        + counts.get("quests", 0)
    )
    return (total, len(record.get("description", "")), -len(record.get("id", "")))


def enrich_record(record: dict) -> None:
    """Év-/hónap-becslés és a család-jelölők felvétele a rekordra."""
    years = record_years(record)
    record["year"] = max(years) if years else 0
    record["month"] = season_month(record)
    record["sorrend"] = record["year"] * 100 + record["month"] if record["year"] else record["month"]
    record["candidate"] = is_page_candidate(record)
    record["family"] = ""


def propagate_years(records: list[dict]) -> None:
    """A teljesítmény-kategórián (ACCA) osztozó események átveszik egymás évszámát.

    Pl. a „Szellemek ünnepe – Visszatérő holtak” kihívás ugyanabba a
    `events_halloween` kategóriába tartozik, mint az alap Halloween-esemény.
    """
    acca_years: dict[str, int] = {}
    for record in records:
        if record.get("candidate") and record.get("year") and record.get("acca"):
            acca_years[record["acca"]] = max(acca_years.get(record["acca"], 0), record["year"])
    for record in records:
        if not record.get("candidate") or record.get("year"):
            continue
        inherited = acca_years.get(record.get("acca", ""))
        if inherited:
            record["year"] = inherited
            record["sorrend"] = inherited * 100 + record["month"]


def build_families(records: list[dict]) -> list[dict]:
    """Az oldalra kerülő események családokba (azonos című változatok) rendezése.

    Egy család = egy oldal. Ha a kliensben több azonos című változat van (pl. kasztonkénti
    vagy időtartam szerinti), a legtartalmasabb lesz a fő változat, a többi „Változatok”.
    """
    grouped: dict[str, list[dict]] = {}
    for record in records:
        if not record.get("candidate"):
            continue
        if is_christmas_event(record):
            # A Tél ünnepe fő eseménye (és a hozzá tartozó ajándékok, ajánlat) egy család;
            # a mini események (Kranparusz rémségei 1–3/3, Fagyott mező) külön oldalt
            # kapnak, a fő eseményhez kapcsolva (`parent: tel-unnepe`).
            if record["id"].startswith("e_chr_2015_challenge"):
                grouped.setdefault(fold_text(record["name"]), []).append(record)
            else:
                grouped.setdefault(CHRISTMAS_FAMILY["key"], []).append(record)
            continue
        grouped.setdefault(fold_text(record["name"]), []).append(record)

    families: list[dict] = []
    for group_key, members in grouped.items():
        is_christmas = group_key == CHRISTMAS_FAMILY["key"]
        primary = max(members, key=record_score)
        if not record_has_content(primary):
            # Csak technikai sorok (pl. a Tél ünnepe 25 ajándék-pusztítása) – nincs oldal.
            continue
        ordered = [primary] + sorted(
            (record for record in members if record is not primary),
            key=lambda record: (-record_score(record)[0], record["id"]),
        )
        key = CHRISTMAS_FAMILY["key"] if is_christmas else slugify(primary["name"])
        for record in ordered:
            record["family"] = key
        variant_records = (
            [record for record in ordered if record_has_content(record)] if is_christmas else ordered
        )
        year = max(record["year"] for record in ordered)
        month = max((record["month"] for record in ordered), default=0)
        icon = next((record["icon"] for record in ordered if record.get("icon")), "")
        banner = next((record["banner"] for record in ordered if record.get("banner")), "")
        summary = re.sub(r"\s+", " ", strip_markup(primary.get("description", ""))).strip()
        if len(summary) > 160:
            summary = summary[:157].rstrip() + "…"
        if not summary:
            summary = " · ".join(
                bit
                for bit in (primary.get("categoryLabel", ""), level_label(primary.get("level")))
                if bit
            )
        is_mini = is_christmas_event(primary) and not is_christmas
        family_entry = {
            "key": key,
            "name": CHRISTMAS_FAMILY["name"] if is_christmas else primary["name"],
            "nameEn": (
                CHRISTMAS_FAMILY["nameEn"] if is_christmas else primary.get("nameEn", "")
            ),
            "primaryId": primary["id"],
            "ids": [record["id"] for record in ordered],
            "year": year,
            "month": month,
            "sorrend": year * 100 + month if year else month,
            "category": primary.get("category", ""),
            "categoryLabel": primary.get("categoryLabel", ""),
            "level": primary.get("level", [0, 0]),
            "icon": icon,
            "banner": banner,
            "summary": summary,
            "counts": primary.get("counts", {}),
            "variants": [
                {
                    "id": record["id"],
                    "level": record.get("level", [0, 0]),
                    "year": record.get("year", 0),
                    "counts": record.get("counts", {}),
                }
                for record in variant_records
            ],
        }
        if is_mini:
            # A Tél ünnepe mini eseménye (pl. Kranparusz rémségei 1/3) – a fő eseményhez tartozik.
            family_entry["parent"] = CHRISTMAS_FAMILY["key"]
        families.append(family_entry)
    families.sort(key=lambda family: (-family["sorrend"], fold_text(family["name"])))
    return families



def build_context(hu: dict[str, str], en: dict[str, str], event_rows: list) -> dict:
    """A kapcsolódó tartalmak előkészítése: haladási sávok, teljesítmények, szörnyek, küldetések."""
    progress_bars = {row.get("IDEN", ""): row for row in parse_table("event_progressbar")}

    achievements: dict[str, list[dict]] = {}
    for row in parse_table("achievements"):
        category = (row.get("cICT") or "").strip()
        iden = row.get("IDEN", "")
        if not category or not iden:
            continue
        name = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
        if not name:
            continue
        achievements.setdefault(category, []).append(
            {
                "id": iden,
                "name": name,
                "points": to_int(row.get("POIN", "")),
            }
        )

    territory_records = load_dataset_index("teruletek").get("records", [])
    map_names = {
        str(record.get("id", "")).lower(): record.get("name") or record.get("id", "")
        for record in territory_records
    }
    # A területek-adatbázison kívüli térképnevek (pl. esemény- és torony-térképek) a
    # `maps.xml`-ből (maps.names) – csak a hiányzó kulcsokra.
    territory_ids = set(map_names)
    for key, value in load_map_names("hu").items():
        map_names.setdefault(key.lower(), value)

    cmet_values = {(row.get("CMET") or "").strip().lower() for row, _table, _source in event_rows}
    cmet_values.discard("")

    monsters_by_cmet: dict[str, list[dict]] = {}
    monster_records = load_dataset_index("szornyek").get("records", [])
    for cmet in cmet_values:
        monsters_by_cmet[cmet] = [
            {"id": record["id"], "name": record["name"], "kind": record.get("kind", "")}
            for record in monster_records
            if record["id"].lower().startswith(cmet)
        ]

    quests_by_cmet: dict[str, list[dict]] = {}
    quest_records = load_dataset_index("kuldetesek").get("records", [])
    for cmet in cmet_values:
        normalized = cmet.replace("_", "-")
        quests_by_cmet[normalized] = [
            {"id": record["id"], "name": record["name"]}
            for record in quest_records
            if normalized in record["id"].lower().replace("_", "-")
        ]

    return {
        "progress_bars": progress_bars,
        "achievements": achievements,
        "monsters": monsters_by_cmet,
        "quests": quests_by_cmet,
        "map_names": map_names,
        "territory_ids": territory_ids,
    }


def main() -> int:
    hu = load_language("hu")
    en = load_language("en")
    items = item_index()
    meta = item_meta()

    event_rows: list[tuple[dict, str, str]] = []
    for table, source in EVENT_TABLES:
        for row in parse_table(table):
            event_rows.append((row, table, source))

    ctx = build_context(hu, en, event_rows)

    os.makedirs(EVENT_DIR, exist_ok=True)
    # A naptár (calendar.json) és az oldal-nyilvántartás (pages.json) külön lépések
    # kimenetei – ezeket nem töröljük, csak az esemény-adatokat írjuk újra.
    keep_files = {"calendar.json", "pages.json"}
    for old in glob.glob(os.path.join(EVENT_DIR, "*.json")):
        if os.path.basename(old) in keep_files:
            continue
        os.remove(old)

    seen: set[str] = set()
    records: list[dict] = []
    for row, table, source in event_rows:
        iden = row.get("IDEN", "")
        if not iden or iden.lower() in seen:
            continue
        record = resolve_event(
            row, event_candidates(row, table, source), hu, en, items, meta, ctx
        )
        if not record:
            continue
        seen.add(iden.lower())
        records.append(record)

    for record in records:
        enrich_record(record)
    propagate_years(records)
    families = build_families(records)

    for record in records:
        file_name = re.sub(r"[^a-z0-9_.-]+", "_", record["id"].lower()) + ".json"
        with open(os.path.join(EVENT_DIR, file_name), "w", encoding="utf-8") as fh:
            json.dump(record, fh, ensure_ascii=False, separators=(",", ":"))

    index_entries: list[dict] = []
    for record in sorted(records, key=lambda entry: (entry["name"].lower(), entry["id"])):
        summary = re.sub(r"\s+", " ", strip_markup(record["description"])).strip()
        if len(summary) > 160:
            summary = summary[:157].rstrip() + "…"
        index_entries.append(
            {
                "id": record["id"],
                "name": record["name"],
                "nameEn": record["nameEn"],
                "shortName": record["shortName"],
                "category": record["category"],
                "categoryLabel": record["categoryLabel"],
                "source": record["source"],
                "level": record["level"],
                "icon": record["icon"],
                "banner": record["banner"],
                "summary": summary,
                "year": record["year"],
                "sorrend": record["sorrend"],
                "family": record["family"],
                "counts": record["counts"],
            }
        )

    payload = {
        "generated": dt.date.today().isoformat(),
        "source": "Drakensang Online kliens – events*.ert, event_progressbar.ert, db.event.xml",
        "total": len(index_entries),
        "events": index_entries,
    }
    index_path = os.path.join(EVENT_DIR, "index.json")
    payload = stable_generated(payload, index_path)
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))

    families_payload = {
        "generated": dt.date.today().isoformat(),
        "source": payload["source"],
        "total": len(families),
        "families": families,
    }
    families_path = os.path.join(EVENT_DIR, "families.json")
    families_payload = stable_generated(families_payload, families_path)
    with open(families_path, "w", encoding="utf-8") as fh:
        json.dump(families_payload, fh, ensure_ascii=False, separators=(",", ":"))

    with_progress = sum(1 for record in records if record["progress"])
    with_rewards = sum(1 for record in records if record["rewards"])
    multi_variant = sum(1 for family in families if len(family["variants"]) > 1)
    print(f"== Események\n  {len(records)} esemény ({with_progress} haladási sávval, {with_rewards} jutalomlistával)")
    print(f"  {len(families)} oldalra kerülő esemény ({multi_variant} több változattal)")
    print(f"kimenet: {EVENT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

