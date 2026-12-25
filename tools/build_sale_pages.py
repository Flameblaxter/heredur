#!/usr/bin/env python3
"""„Akciók és esemény-boltok” oldal generálása a kliens esemény-adatából.

Bemenet:
    public/data/esemenyek/*.json        – a build_event_data.py kimenete (jutalmak referenciái)
    public/data/targyadatbazis/*.json   – a jutalmak linkeléséhez (létező tárgy-ID-k)
    .client-cache/export_win32/data/tables/db/events_sales.ert – a kedvezmény-események

Kimenet:
    src/content/docs/akciok/index.md    – generált oldal ([[targy:ID]] hivatkozásokkal)

A kereskedő-ajánlatok (Gnób ajánlatai, napi akciók, különleges kereskedő) a
`public/data/esemenyek/` rekordjaiból kerülnek be; a kedvezmények („Zuhanó árak”)
az `events_sales` tábla `EVCA = SALE` soraiból (a kedvezmény a `sale_event_*_<NN>`
azonosító végéről, a cél a `EOCA` mezőből).

Használat:
    python tools/build_event_data.py
    python tools/build_sale_pages.py
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import parse_table  # noqa: E402
from build_world_data import OUT_ROOT  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENT_DIR = os.path.join(OUT_ROOT, "esemenyek")
ITEM_DIR = os.path.join(OUT_ROOT, "targyadatbazis")
PAGE_FILE = os.path.join(ROOT, "src", "content", "docs", "akciok", "index.md")

OFFER_PATTERN = re.compile(
    r"^(gnob_offer_|event_merchant|sale_day_|christmas_coin_sale|support_bundle_|"
    r"cm_sale_|sale_srm_|ce2023_bundles|level_up_)",
    re.IGNORECASE,
)

# Az ajánlat-csoportok: id-előtag -> (csoport azonosító, felirat).
OFFER_GROUPS = [
    ("gnob_offer_", "gnob", "Gnób legújabb ajánlatai"),
    ("event_merchant_offer_", "gnob-limited", "Gnób limitált ajánlatai"),
    ("event_merchant_", "merchant", "A különleges kereskedő"),
    ("sale_day_", "napi-akcio", "Napi akciók – Zuhanó árak"),
]

OTHER_GROUP = ("egyeb", "Egyéb csomagok és ajánlatok")

# Az akciós kedvezmények célja (a kliens `EOCA` mezője).
SALE_TARGETS = {
    "gem": "Drágakövek",
    "essences": "Esszenciák",
    "potion": "Bájitalok",
    "dyes": "Színezékek",
    "buff": "Buffok",
    "xp": "Tapasztalat",
}

SALE_ID_RE = re.compile(r"^sale_event_([a-z]+)_all_(\d+)$", re.IGNORECASE)


def load_item_ids() -> set[str]:
    ids: set[str] = set()
    for path in sorted(glob.glob(os.path.join(ITEM_DIR, "*.json"))):
        if os.path.basename(path) == "index.json":
            continue
        with open(path, encoding="utf-8") as handle:
            for record in json.load(handle):
                item_id = record.get("id")
                if item_id:
                    ids.add(item_id)
    return ids


def load_offers() -> list[dict]:
    offers: list[dict] = []
    for path in sorted(glob.glob(os.path.join(EVENT_DIR, "*.json"))):
        name = os.path.basename(path)
        if name in ("index.json", "families.json", "calendar.json"):
            continue
        with open(path, encoding="utf-8") as handle:
            event = json.load(handle)
        if not event.get("rewards"):
            continue
        if event.get("source") != "sales" and not OFFER_PATTERN.search(event.get("id", "")):
            continue
        offers.append(event)
    return offers


def offer_group(event_id: str) -> tuple[str, str]:
    for prefix, group_id, label in OFFER_GROUPS:
        if event_id.startswith(prefix):
            return group_id, label
    return OTHER_GROUP


def reward_link(reward: dict, item_ids: set[str]) -> str:
    """Jutalom: [[targy:ID]] ha van a tárgyadatbázisban, különben `ID` (kódként)."""
    item_id = (reward.get("id") or "").strip()
    if item_id and item_id in item_ids:
        return f"[[targy:{item_id}]]"
    if item_id:
        return f"`{item_id}`"
    return (reward.get("name") or "?").strip()


def discounts_section() -> list[str]:
    rows = [row for row in parse_table("events_sales") if (row.get("EVCA") or "") == "SALE"]
    by_target: dict[str, list[tuple[int, str]]] = {}
    for row in rows:
        iden = (row.get("IDEN") or "").strip()
        match = SALE_ID_RE.match(iden)
        if not match:
            continue
        token = match.group(1).lower()
        target = SALE_TARGETS.get(token, token.title())
        by_target.setdefault(target, []).append((int(match.group(2)), iden))
    if not by_target:
        return []
    lines = [
        "## Kedvezmények",
        "",
        "A kliens kedvezmény-eseményei (`events_sales` tábla, `SALE` kategória): a cél és a",
        "kedvezmény mértéke az azonosítóból olvasható.",
        "",
        "| Mire szól | Kedvezmény | Azonosítók |",
        "| --- | --- | --- |",
    ]
    for target in sorted(by_target):
        entries = sorted(set(by_target[target]))
        percents = ", ".join(f"{percent}%" for percent, _ in entries)
        ids = ", ".join(f"`{iden}`" for _, iden in entries)
        lines.append(f"| {target} | {percents} | {ids} |")
    lines.append("")
    return lines


def render_page(offers: list[dict], item_ids: set[str]) -> str:
    grouped: dict[str, dict] = {}
    for event in offers:
        group_id, label = offer_group(event.get("id", ""))
        bucket = grouped.setdefault(group_id, {"id": group_id, "label": label, "events": []})
        bucket["events"].append(event)

    lines: list[str] = [
        "---",
        "title: Akciók és esemény-boltok",
        "description: A játék kliensének akciói és kereskedő-ajánlatai – kedvezmények és a megvásárolható tárgyak.",
        "sidebar:",
        "  hidden: true",
        "generated: true",
        "---",
        "",
        "A játék kliensében tárolt **akciók és kereskedő-ajánlatok**: a kedvezmények, valamint a",
        "Gnób és a különleges kereskedő ajánlatai a megvásárolható tárgyakkal (a tárgyak a",
        "[[Tárgyadatbázis]]ba mutatnak). Az, hogy éppen mi fut, az [[Eventek]] oldal",
        "eseménynaptárában és a játékban látszik – itt a kliensben tárolt kínálat szerepel.",
        "",
    ]
    lines += discounts_section()

    lines += [
        "## Kereskedő-ajánlatok",
        "",
        "A kliens esemény-adatából (`events_sales`, `events_legacy`): ajánlatonként a",
        "megszerezhető tárgyak listája.",
        "",
    ]
    for group_id in [gid for _, gid, _ in OFFER_GROUPS] + [OTHER_GROUP[0]]:
        group = grouped.get(group_id)
        if not group:
            continue
        lines.append(f"### {group['label']}")
        lines.append("")
        events = sorted(group["events"], key=lambda e: (e.get("name") or "", e.get("id") or ""))
        lines.append("| Ajánlat | Tárgyak |")
        lines.append("| --- | --- |")
        for event in events:
            links = [reward_link(reward, item_ids) for reward in event.get("rewards") or []]
            lines.append(f"| `{event['id']}` | {' · '.join(links)} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_if_changed(path: str, text: str) -> bool:
    """A fájl csak akkor íródik újra, ha a tartalma változott (a sorvégét megtartva)."""
    existing = None
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as handle:
            existing = handle.read()
    newline = "\r\n" if existing and "\r\n" in existing else "\n"
    content = text.replace("\n", newline)
    if existing == content:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(content)
    return True


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    print("== Akciók és esemény-boltok oldal")
    item_ids = load_item_ids()
    offers = load_offers()
    changed = write_if_changed(PAGE_FILE, render_page(offers, item_ids))
    print(
        f"  {len(offers)} ajánlat, {len(item_ids)} tárgy az adatbázisban – "
        + ("oldal frissítve." if changed else "nincs változás.")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
