#!/usr/bin/env python3
"""Hasadékerő-kalkulátor adatai a kliensből.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/item_equip_unique.ert
        – rift_force_lvNNN sorok: ikon (ICON), ritkaság (DERA), tárgy-szint (MIDL), UNMO
          (RiftEchoChance, RiftEcho és a leírás kulcsa: rift_force_skill_lvNNN)
    export_win32/data/tables/db/enchantment.ert
        – item_rift_force_lvNNN: MODI „ItemRiftForce:x” = alapérték (végső sebzés csökkentése)
    export_win32/data/tables/db/craftingrecipes_equip_creation.ert
        – rift_force_lvNNN recept: előző szint + Hasadékesszencia (+ Megtört mag);
          a PRRC a recept andermant ára
    export_win32/language/{hu,en}/gui.statuseffects.xml – rift_force_skill_lvNNN (egyedi érték)
    export_win32/language/{hu,en}/gui.window.xml – feliratok (emblem, tooltipRarity_Common,
          itemLevel, riftForceStringInfo)
    public/data/targyadatbazis/*.json – nevek, ikonok (Hasadékerő, költség-tárgyak)

Kimenet:
    public/data/hasadekero/index.json – a 100 szint adatai (alapérték, egyedi érték, költségek)

A költségek a kliens receptjéből: Hasadékesszencia (IgI2) és – a 11. szinttől minden
tizediknél – 500 Megtört mag (IgI3). Az arany a recept andermant árának (PRRC = 1000)
arany-egyenértéke (1 andermant = 100 arany): 100 000 arany. Az első szinthez nem kell
fejlesztés (nincs receptje).

Használat:
    python tools/extract_client_data.py
    python tools/build_riftforce.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import stable_generated  # noqa: E402
from build_world_data import OUT_ROOT  # noqa: E402
import set_effects as se  # noqa: E402

ITEM_DIR = os.path.join(OUT_ROOT, "targyadatbazis")
DATASET = "hasadekero"
LEVEL_RE = re.compile(r"^rift_force_lv(\d+)$")
MODI_RE = re.compile(r"ItemRiftForce:([0-9.]+)")
UNMO_RE = re.compile(r"RiftEchoChance:([0-9.]+),absolute#([^;]+);RiftEcho:([0-9.]+),absolute")

GOLD_ID = "money_vc_gold"
ESSENCE_ID = "item_ingredient_fractured_rift_essence"
CORE_ID = "item_ingredient_fractured_core"
# 1 andermant = 100 arany a munkapadon (a recept PRRC értéke az andermant ár).
GOLD_PER_ANDERMANT = 100

SOURCE = (
    "Drakensang Online kliens – item_equip_unique.ert, enchantment.ert, "
    "craftingrecipes_equip_creation.ert"
)


def load_items() -> dict[str, dict]:
    """Tárgyak a tárgyadatbázisból: id -> rekord (név, ritkaság, ikon, típus)."""
    items: dict[str, dict] = {}
    for filename in sorted(os.listdir(ITEM_DIR)):
        if not filename.endswith(".json") or filename == "index.json":
            continue
        with open(os.path.join(ITEM_DIR, filename), encoding="utf-8") as handle:
            for record in json.load(handle):
                if record.get("id"):
                    items[record["id"]] = record
    return items


def fmt_percent(value: float) -> str:
    """Százalék magyar tizedesvesszővel, két tizedessel (pl. 0.05 -> „5,00”)."""
    return f"{value * 100:.2f}".replace(".", ",")


def resource(item_id: str, items: dict[str, dict]) -> dict:
    """Egy költség-tétel a felülethez (azonosító, név, ikon)."""
    record = items.get(item_id) or {}
    return {
        "id": item_id,
        "name": record.get("name") or record.get("nameEn") or item_id,
        "icon": record.get("icon") or "",
    }


def recipe_costs(row: dict | None) -> dict:
    """A fejlesztés költsége a receptből: arany, Hasadékesszencia, Megtört mag, andermant."""
    if not row:
        return {"gold": 0, "essence": 0, "core": 0, "andermant": 0}
    essence = 0
    core = 0
    for slot in range(1, 5):
        raw = (row.get(f"IgI{slot}") or "").strip()
        if not raw:
            continue
        item_id, _, count = raw.partition(":")
        try:
            qty = max(1, int(count))
        except ValueError:
            qty = 1
        if item_id.strip() == ESSENCE_ID:
            essence += qty
        elif item_id.strip() == CORE_ID:
            core += qty
    try:
        andermant = int(float(row.get("PRRC") or 0))
    except ValueError:
        andermant = 0
    return {
        "gold": andermant * GOLD_PER_ANDERMANT,
        "essence": essence,
        "core": core,
        "andermant": andermant,
    }


def build() -> int:
    items = load_items()
    hu = se.strings("hu")
    en = se.strings("en")

    enchant = {
        row["IDEN"]: row
        for row in se.table("enchantment")
        if (row.get("IDEN") or "").startswith("item_rift_force_lv")
    }
    unique = {
        row["IDEN"]: row
        for row in se.table("item_equip_unique")
        if LEVEL_RE.match(row.get("IDEN") or "")
    }
    recipes = {
        row["TaII"]: row
        for row in se.table("craftingrecipes_equip_creation")
        if LEVEL_RE.match(row.get("TaII") or "")
    }

    def label(key: str, fallback: str) -> str:
        """Felirat a kliens nyelvi fájljaiból (magyar, ha van; különben angol)."""
        return hu.get(key) or en.get(key) or fallback

    base_format = label(
        "riftForceStringInfo", "+<c1AC71AFF>{0:s}%</> végső sebzés csökkentése"
    )

    levels: list[dict] = []
    totals = {"gold": 0, "essence": 0, "core": 0, "andermant": 0}
    for iden in sorted(unique, key=lambda key: int(LEVEL_RE.match(key).group(1))):
        level_no = int(LEVEL_RE.match(iden).group(1))
        row = unique[iden]
        enchant_row = enchant.get(f"item_{iden}") or {}
        match = MODI_RE.search(enchant_row.get("MODI") or "")
        if not match:
            print(f"  figyelem: {iden} – nincs ItemRiftForce alapérték, kihagyva")
            continue
        base = float(match.group(1))
        unmo = UNMO_RE.search(row.get("UNMO") or "")
        echo_chance = float(unmo.group(1)) if unmo else 0.0
        echo = float(unmo.group(3)) if unmo else 0.0
        text_key = unmo.group(2) if unmo else f"rift_force_skill_lv{level_no:03d}"
        text = hu.get(text_key) or en.get(text_key) or ""
        record = items.get(iden) or {}
        costs = recipe_costs(recipes.get(iden))
        for key, value in costs.items():
            totals[key] += value
        levels.append(
            {
                "level": level_no,
                "id": iden,
                "name": record.get("name") or label("rift_forcetTitle", "Hasadékerő"),
                "rarity": record.get("rarity") or "common",
                "icon": record.get("icon") or "",
                "base": base,
                "baseText": base_format.replace("{0:s}", fmt_percent(base)),
                "echoChance": echo_chance,
                "echo": echo,
                "text": text,
                **costs,
            }
        )

    item_level = 0
    if levels:
        first = unique.get(levels[0]["id"]) or {}
        try:
            item_level = int(first.get("MIDL") or 0)
        except ValueError:
            item_level = 0

    payload = {
        "dataset": DATASET,
        "title": label("rift_forcetTitle", "Hasadékerő"),
        "kind": label("tooltipRarity_Common", "Gyakori tárgy"),
        "category": label("emblem", "Arkántároló"),
        "itemLevel": item_level,
        "generated": dt.date.today().isoformat(),
        "source": SOURCE,
        "goldPerAndermant": GOLD_PER_ANDERMANT,
        "resources": {
            "gold": resource(GOLD_ID, items),
            "essence": resource(ESSENCE_ID, items),
            "core": resource(CORE_ID, items),
        },
        "total": {"levels": len(levels), **totals},
        "levels": levels,
    }

    out_dir = os.path.join(OUT_ROOT, DATASET)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "index.json")
    payload = stable_generated(payload, path)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
    return path

def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Hasadékerő-kalkulátor")
    path = build()
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    total = data["total"]
    print(
        f"  {data['title']}: {total['levels']} szint ({data['itemLevel']}. tárgy-szint), "
        f"1→{total['levels']}: {total['gold']:,} arany, {total['essence']:,} "
        f"{data['resources']['essence']['name']}, {total['core']:,} "
        f"{data['resources']['core']['name']} ({os.path.getsize(path) / 1024:.0f} KB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

