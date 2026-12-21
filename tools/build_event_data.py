#!/usr/bin/env python3
"""Esemény-adatbázis építése a kliensből: események, haladási sáv, jutalmak.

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
    public/data/esemenyek/index.json    – esemény-lista (összefoglaló)
    public/data/esemenyek/<id>.json     – egy esemény teljes adata

Használat:
    python tools/extract_client_data.py
    python tools/build_event_data.py
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import (  # noqa: E402
    clean_text,
    load_language,
    normalize_game_text,
    parse_table,
    to_int,
)
from build_extra_data import item_index, item_meta  # noqa: E402
from build_world_data import OUT_ROOT, strip_markup  # noqa: E402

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
}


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
    return {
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
        "lvl": record.get("lvl") or [0, 0],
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


def parse_progress_bar(row: dict, items: dict, meta: dict) -> dict:
    """Egy haladási sáv (event_progressbar.ert) értelmezése: gyűjthető tárgy + küszöbök."""
    collectibles: list[dict] = []
    for token in (row.get("EVCL") or "").split(";"):
        token = token.strip()
        if not token:
            continue
        page, _, item_id = token.partition("/")
        if not item_id:
            item_id, page = page, "0"
        ref = item_ref(item_id.strip(), items, meta)
        if ref:
            collectibles.append({**ref, "page": to_int(page)})

    steps: list[dict] = []
    for entry in (row.get("ERWD") or "").split(";"):
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        head, _, rest = entry.partition(":")
        page, _, threshold = head.partition("/")
        item_id, _, amount = rest.partition(":")
        reward = item_ref(item_id.strip(), items, meta)
        steps.append(
            {
                "page": to_int(page),
                "threshold": to_int(threshold),
                "amount": to_int(amount, 1),
                "reward": reward
                or {
                    "id": item_id.strip(),
                    "name": item_id.strip(),
                    "rarity": "",
                    "rarityLabel": "",
                    "typeLabel": "",
                    "icon": "",
                },
            }
        )
    steps.sort(key=lambda step: (step["page"], step["threshold"]))

    currencies: list[dict] = []
    for entry in (row.get("ECUR") or "").split(";"):
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        head, _, amount = entry.partition(":")
        page, _, threshold = head.partition("/")
        currencies.append(
            {
                "page": to_int(page),
                "threshold": to_int(threshold),
                "amount": to_int(amount, 1),
            }
        )
    currencies.sort(key=lambda step: (step["page"], step["threshold"]))

    return {
        "id": row.get("IDEN", ""),
        "pages": to_int(row.get("PBBS", ""), 1),
        "collectibles": collectibles,
        "steps": steps,
        "currencies": currencies,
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

    short_name, _ = first_text(hu, en, keys["shortKeys"])
    description_raw, description_en_raw = first_text(hu, en, keys["progressKeys"])
    description = normalize_bullets(normalize_game_text(description_raw)) if description_raw else ""
    description_en = (
        normalize_bullets(normalize_game_text(description_en_raw)) if description_en_raw else ""
    )

    iden = row.get("IDEN", "")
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
        ref = item_ref(token, items, meta)
        rewards.append(
            ref
            or {
                "id": token,
                "name": token,
                "nameEn": "",
                "type": "",
                "typeLabel": "",
                "rarity": "",
                "rarityLabel": "",
                "slot": "",
                "slotLabel": "",
                "icon": "",
                "lvl": [0, 0],
            }
        )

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
        maps.append({"id": token, "name": ctx["map_names"].get(token.lower(), token)})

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
        "counts": {
            "rewards": len(rewards),
            "progressSteps": sum(len(bar["steps"]) for bar in progress),
            "achievements": len(achievements),
            "monsters": len(monsters),
            "quests": len(quests),
        },
    }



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

    map_names = {
        str(record.get("id", "")).lower(): record.get("name") or record.get("id", "")
        for record in load_dataset_index("teruletek").get("records", [])
    }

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
    for old in glob.glob(os.path.join(EVENT_DIR, "*.json")):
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
                "counts": record["counts"],
            }
        )

    payload = {
        "generated": dt.date.today().isoformat(),
        "source": "Drakensang Online kliens – events*.ert, event_progressbar.ert, db.event.xml",
        "total": len(index_entries),
        "events": index_entries,
    }
    with open(os.path.join(EVENT_DIR, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))

    with_progress = sum(1 for record in records if record["progress"])
    with_rewards = sum(1 for record in records if record["rewards"])
    print(f"== Események\n  {len(records)} esemény ({with_progress} haladási sávval, {with_rewards} jutalomlistával)")
    print(f"kimenet: {EVENT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

