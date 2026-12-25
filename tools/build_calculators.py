#!/usr/bin/env python3
"""Drágakő- és rúnafejlesztés kalkulátor adatai a kliens receptjeiből.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/craftingrecipes_gem.ert           – drágakő/rúna/ékkő fejlesztés
    export_win32/data/tables/db/craftingrecipes_gem_combined.ert  – drágakő-egyesítés (nagyobb láncok)
    public/data/targyadatbazis/*.json                             – nevek, ritkaság, ikon

Kimenet:
    public/data/dragako/index.json – drágakő-fejlesztési láncok (Fényes por / Érték ékköve)
    public/data/runa/index.json    – rúnafejlesztési láncok (Rúnapor / Az érték rúnája) és az
                                     egyesített (több rúnából készülő) rúnák receptjei

A láncok a kliens receptjeiből épülnek: egy lépés = az előző szint darabja + por (vagy 1 db
„érték” tárgy). A gyökér (legkisebb szint) darabnak nincs receptje – az a kiinduló darab.
A több rúnát igénylő (kombinált) receptek külön `combos` bejegyzésként szerepelnek, az
alapanyag-totáljukkal (alap rúnák + rúnapor) együtt.

Használat:
    python tools/extract_client_data.py
    python tools/build_calculators.py
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import parse_table  # noqa: E402
from build_world_data import OUT_ROOT  # noqa: E402

ITEM_DIR = os.path.join(OUT_ROOT, "targyadatbazis")

# A két kalkulátor adatkészlete. A `tier_style` a szintek jelölése a felületen:
#   letter – a, b, c… (drágakövek), number – 00, 01, 02… (rúnák).
DATASETS = [
    {
        "id": "dragako",
        "title": "Drágakő-kalkulátor",
        "kind": "EquipmentGem",
        "kind_label": "Drágakő",
        "tier_style": "letter",
        "material": "ingredient_gem_dust",
        "ticket": "gem_crafting",
        "tables": ("craftingrecipes_gem", "craftingrecipes_gem_combined"),
        "source": "Drakensang Online kliens – craftingrecipes_gem.ert, craftingrecipes_gem_combined.ert",
    },
    {
        "id": "runa",
        "title": "Rúna-fejlesztés kalkulátor",
        "kind": "EquipmentRune",
        "kind_label": "Rúna",
        "tier_style": "number",
        "material": "ingredient_rune_dust",
        "ticket": "unique_gem_crafting",
        "tables": ("craftingrecipes_gem",),
        "source": "Drakensang Online kliens – craftingrecipes_gem.ert",
    },
]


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


def parse_tokens(row: dict) -> list[tuple[str, int]]:
    """A recept összetevői (IgI1–IgI4): „tárgy_id:darab” -> [(id, darab), …]."""
    tokens: list[tuple[str, int]] = []
    for slot in range(1, 5):
        raw = (row.get(f"IgI{slot}", "") or "").strip()
        if not raw:
            continue
        item_id, _, count = raw.partition(":")
        try:
            qty = max(1, int(count))
        except ValueError:
            qty = 1
        item_id = item_id.strip()
        if item_id:
            tokens.append((item_id, qty))
    return tokens


def recipe_rows(tables: tuple[str, ...]) -> list[dict]:
    """A megadott táblák receptjei: eredmény (TaII) és az összetevők tokenjei."""
    rows: list[dict] = []
    for table in tables:
        for row in parse_table(table):
            target = (row.get("TaII", "") or "").split(":")[0].strip()
            if not target:
                continue
            rows.append(
                {
                    "iden": (row.get("IDEN", "") or "").strip(),
                    "to": target,
                    "tokens": parse_tokens(row),
                }
            )
    return rows


def item_ref(item_id: str, qty: int, items: dict[str, dict]) -> dict:
    """Egy hivatkozott tárgy a felülethez (név, ritkaság, ikon, darab)."""
    record = items.get(item_id) or {}
    return {
        "id": item_id,
        "name": record.get("name") or record.get("nameEn") or item_id,
        "rarity": record.get("rarity") or "common",
        "icon": record.get("icon") or "",
        "qty": qty,
    }


def build_dataset(spec: dict, items: dict) -> dict:
    """Egy kalkulátor adatkészlete: láncok (szintek) és kombinált receptek."""
    kind = spec["kind"]
    by_target: dict[str, list[dict]] = collections.defaultdict(list)
    for row in recipe_rows(spec["tables"]):
        target = items.get(row["to"])
        if target and target.get("type") == kind:
            by_target[row["to"]].append(row)

    # Lánc-lépések: azonos típusú forrás + por vagy érték-tárgy; a több forrású receptek
    # kombinált (egyesített) receptek.
    parent: dict[str, str] = {}
    step_cost: dict[str, dict] = {}
    combos: list[dict] = []
    for target_id, rows in by_target.items():
        sources: list[tuple[str, int]] | None = None
        others: list[tuple[str, int]] = []
        for row in rows:
            row_sources = [t for t in row["tokens"] if (items.get(t[0]) or {}).get("type") == kind]
            row_others = [t for t in row["tokens"] if (items.get(t[0]) or {}).get("type") != kind]
            if len(row_sources) == 1:
                sources = row_sources
                others.extend(row_others)
            else:
                combos.append({"to": target_id, "sources": row_sources, "others": row_others})
        if sources:
            parent[target_id] = sources[0][0]
            cost = {"dust": 0, "ticket": 0}
            for item_id, qty in others:
                if item_id == spec["material"]:
                    cost["dust"] = qty
                elif item_id == spec["ticket"]:
                    cost["ticket"] = qty
            step_cost[target_id] = cost

    # Láncok a gyökerektől (recept nélküli darabok) az utolsó szintig.
    children: dict[str, list[str]] = collections.defaultdict(list)
    for target_id, source_id in parent.items():
        children[source_id].append(target_id)
    roots = sorted(
        (
            item_id
            for item_id, record in items.items()
            if record.get("type") == kind and item_id not in parent
        ),
        key=lambda item_id: ((items[item_id].get("name") or "").lower(), item_id),
    )

    chains: list[dict] = []
    chain_of: dict[str, dict] = {}  # tárgy-id -> lánc-információ (az összesítéshez)
    for root in roots:
        tiers: list[dict] = []
        current: str | None = root
        seen: set[str] = set()
        while current and current not in seen:
            seen.add(current)
            record = items.get(current) or {}
            tier = {
                "id": current,
                "name": record.get("name") or record.get("nameEn") or current,
                "rarity": record.get("rarity") or "common",
                "icon": record.get("icon") or "",
            }
            cost = step_cost.get(current)
            if cost:
                if cost["dust"]:
                    tier["dust"] = cost["dust"]
                if cost["ticket"]:
                    tier["ticket"] = cost["ticket"]
            tiers.append(tier)
            next_ids = [child for child in children.get(current, []) if child not in seen]
            current = sorted(next_ids)[0] if next_ids else None
        chain = {"id": root, "tiers": tiers}
        sum_dust = 0
        sum_ticket = 0
        for index, tier in enumerate(tiers):
            sum_dust += tier.get("dust", 0)
            sum_ticket += tier.get("ticket", 0)
            chain_of[tier["id"]] = {
                "root": root,
                "sum_dust": sum_dust,
                "sum_ticket": sum_ticket,
                "steps": index,
            }
        chains.append(chain)

    # Kombinált receptek: bemeneti darabok (az alap szintjükkel) + alapanyagok.
    combo_records: list[dict] = []
    for combo in combos:
        target_id = combo["to"]
        record = items.get(target_id) or {}
        base: collections.Counter = collections.Counter()
        dust = 0
        ticket = 0
        steps = 0
        for item_id, qty in combo["sources"]:
            info = chain_of.get(item_id)
            if info:
                base[info["root"]] += qty
                dust += info["sum_dust"] * qty
                ticket += info["sum_ticket"] * qty
                steps += info["steps"] * qty
            else:
                base[item_id] += qty
        combo_records.append(
            {
                "id": target_id,
                "name": record.get("name") or record.get("nameEn") or target_id,
                "rarity": record.get("rarity") or "common",
                "icon": record.get("icon") or "",
                "inputs": [item_ref(item_id, qty, items) for item_id, qty in combo["sources"]],
                "mats": [item_ref(item_id, qty, items) for item_id, qty in combo["others"]],
                "base": [
                    {
                        "id": item_id,
                        "name": (items.get(item_id) or {}).get("name") or item_id,
                        "qty": qty,
                    }
                    for item_id, qty in sorted(base.items())
                ],
                "dust": dust,
                "ticket": ticket,
                "steps": steps,
            }
        )
    combo_records.sort(key=lambda entry: (entry["name"].lower(), entry["id"]))
    chains.sort(key=lambda chain: (chain["tiers"][0]["name"].lower(), chain["id"]))

    material_record = items.get(spec["material"]) or {}
    ticket_record = items.get(spec["ticket"]) or {}
    return {
        "dataset": spec["id"],
        "title": spec["title"],
        "kind": spec["kind_label"],
        "tierStyle": spec["tier_style"],
        "generated": dt.date.today().isoformat(),
        "source": spec["source"],
        "material": {
            "id": spec["material"],
            "name": material_record.get("name") or spec["material"],
            "icon": material_record.get("icon") or "",
        },
        "ticket": {
            "id": spec["ticket"],
            "name": ticket_record.get("name") or spec["ticket"],
            "icon": ticket_record.get("icon") or "",
        },
        "total": {
            "chains": len(chains),
            "tiers": sum(len(chain["tiers"]) for chain in chains),
            "combos": len(combo_records),
        },
        "chains": chains,
        "combos": combo_records,
    }


def write_dataset(dataset: str, data: dict) -> str:
    """Egy adatkészlet kiírása: public/data/<dataset>/index.json (egysoros JSON)."""
    out_dir = os.path.join(OUT_ROOT, dataset)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "index.json")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
    return path


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Fejlesztés-kalkulátorok (drágakő, rúna)")
    items = load_items()
    for spec in DATASETS:
        data = build_dataset(spec, items)
        path = write_dataset(spec["id"], data)
        size = os.path.getsize(path)
        print(
            f"  {spec['kind_label']}: {data['total']['chains']} lánc, "
            f"{data['total']['tiers']} szint, {data['total']['combos']} kombinált recept "
            f"({size / 1024:.0f} KB)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

