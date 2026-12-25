#!/usr/bin/env python3
"""Bónuszkódok letöltése a dsofun.com-ról és az áttekintő oldal generálása.

A https://dsofun.com/en/bonus-codes/ oldal teljes listáját (a „Load more” lapozását
is) letölti, majd:

  * a jutalmak angol neveit a tárgyadatbázis (public/data/targyadatbazis) magyar
    neveire képezi le – a tárgy ID-jával együtt, hogy a felületen linkelhető legyen
    (`[[targy:ID]]` hivatkozás hover-kártyával);
  * a kódokat a `public/data/bonuszkodok/index.json` fájlba írja;
  * a Bónuszkódok „Áttekintés” oldalát (`src/content/docs/bonuszkodok/index.mdx`)
    újragenerálja: aktív és lejárt kódok táblázata, a végén a forrás megjelölése.

Ha a dsofun nem érhető el (hálózati hiba), a korábbi fájlok érintetlenül maradnak.
Változatlan adatnál a fájlok nem íródnak újra (a `generated` dátum sem változik),
így a napi automatizmus nem gyárt felesleges commitokat.

Használat:
    python tools/build_bonus_codes.py
"""

from __future__ import annotations

import datetime as dt
import html as html_lib
import json
import os
import re
import ssl
import sys
import unicodedata
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITEM_DIR = os.path.join(ROOT, "public", "data", "targyadatbazis")
OUT_DIR = os.path.join(ROOT, "public", "data", "bonuszkodok")
OUT_FILE = os.path.join(OUT_DIR, "index.json")
PAGE_FILE = os.path.join(ROOT, "src", "content", "docs", "bonuszkodok", "index.mdx")

SOURCE_PAGE = "https://dsofun.com/en/bonus-codes/"
SOURCE_API = "https://dsofun.com/en/wp-json/dso-bonus/v1/codes?lang=en"
SOURCE_LABEL = "DSOFUN – Bonus-codes"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; heredur-bot)", "Accept": "*/*"}
MAX_PAGES = 80

# A jutalom neve (angol) -> magyar név, ha a tárgyadatbázisban nincs hozzá tárgy.
REWARD_HU = {
    "Dragan's Weapons": "Dragan fegyverei",
    "Soul Essence": "Lélekesszencia",
}

# A jutalom neve (angol) -> tárgy-ID, ahol a név több tárgyra is illik (vagy csak a
# magyar név alapján található meg). A feliratot a tárgy magyar neve adja.
REWARD_ITEM = {
    "Andermant": "money_rc",
    "Anniversary Event Attire (3 Hours)": "costume_event_pass_anniversary_dwarf_3h",
    "Big Game Hunt Event Attire (3 Hours)": "costume_event_pass_bgh_dwarf_3h",
    "Colorful Essence": "e_colour_ammunition_normal",
    "Crystal of Truth": "e_anniversary_cot",
    "Deluxe (1 day)": "deluxe_teaser_one_day",
    "Deluxe (3 days)": "deluxe_teaser_three_days",
    "Dragan Event Attire (3 Hours)": "costume_event_pass_dragan_dwarf_3h",
    "Dragon Blood Essence": "dragon_blood_essence",
    "Essence of Vigor": "ammunition_damage_common",
    "Light Essence": "ammunition_ammotype_light_common",
    "Mark of Mortis": "mortis_key",
    "Premium (3 days)": "premium_teaser_three_days",
    "Travel Ration to Blazing Inferno": "e_bgh_boss_all_travelitem",
}

CARD_RE = re.compile(r'<article class="dso-bonus-card"[^>]*>(.*?)</article>', re.S)
CODE_RE = re.compile(r'data-bonus-copy="([^"]+)"')
PUBLISHED_RE = re.compile(r'dso-bonus-meta-published.*?<time datetime="([^"]*)"', re.S)
VALID_RE = re.compile(
    r'dso-bonus-meta-valid" data-state="([^"]*)".*?<time datetime="([^"]*)"', re.S
)
CURSOR_RE = re.compile(r'data-bonus-cursor="([^"]*)"')
REWARD_RE = re.compile(r'<li class="dso-bonus-reward">(.*?)</li>', re.S)
REWARD_NAME_RE = re.compile(r'dso-bonus-reward-name">(.*?)</span>', re.S)
REWARD_QTY_RE = re.compile(r'dso-bonus-reward-quantity">(.*?)</span>', re.S)


def fetch(url: str) -> str:
    """Egy URL letöltése; lejárt/érvénytelen tanúsítvány esetén ellenőrzés nélkül újrapróbálja."""
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.URLError as error:
        if "CERTIFICATE_VERIFY_FAILED" not in str(error):
            raise
        context = ssl._create_unverified_context()
        with urllib.request.urlopen(request, timeout=60, context=context) as response:
            return response.read().decode("utf-8", "replace")


def plain_text(value: str) -> str:
    """HTML-tagek nélküli, egysoros szöveg."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()


def parse_cards(markup: str) -> list[dict]:
    """A kártyák (article.dso-bonus-card) értelmezése."""
    entries = []
    for card in CARD_RE.findall(markup):
        code = CODE_RE.search(card)
        if not code:
            continue
        published = PUBLISHED_RE.search(card)
        valid = VALID_RE.search(card)
        rewards = []
        for block in REWARD_RE.findall(card):
            name = REWARD_NAME_RE.search(block)
            qty = REWARD_QTY_RE.search(block)
            rewards.append(
                {
                    "en": html_lib.unescape(plain_text(name.group(1))) if name else "",
                    "qty": plain_text(qty.group(1)).lstrip("×xX ").strip() if qty else "",
                }
            )
        entries.append(
            {
                "code": html_lib.unescape(code.group(1)),
                "published": published.group(1) if published else "",
                "valid": valid.group(2) if valid else "",
                "state": valid.group(1) if valid else "",
                "rewards": rewards,
            }
        )
    return entries


def collect() -> list[dict]:
    """A teljes kódlista letöltése: a nyitó oldal + a „Load more” API lapjai."""
    page = fetch(SOURCE_PAGE)
    markup = page
    cursor_match = CURSOR_RE.search(page)
    cursor = cursor_match.group(1) if cursor_match else ""
    pages = 0
    while cursor and pages < MAX_PAGES:
        data = json.loads(fetch(f"{SOURCE_API}&before={cursor}"))
        markup += data.get("html") or ""
        cursor = data.get("next") or ""
        pages += 1
    codes: list[dict] = []
    seen: set[str] = set()
    for entry in parse_cards(markup):
        key = entry["code"].upper()
        if not key or key in seen:
            continue
        seen.add(key)
        codes.append(entry)
    return codes


def normalize(value: str) -> str:
    """Kisbetűs, ékezet nélküli, csak betű/szám kulcs az összehasonlításhoz."""
    text = unicodedata.normalize("NFD", value or "")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = text.replace("\u2019", "'").replace("\u00b4", "'")
    return re.sub(r"[^a-z0-9]+", " ", text).lower().strip()


def load_items() -> tuple[dict, dict]:
    """Tárgyak a tárgyadatbázisból: id -> rekord, illetve (magyar/angol) név -> [id]."""
    by_id: dict[str, dict] = {}
    by_name: dict[str, list[str]] = {}
    for filename in sorted(os.listdir(ITEM_DIR)):
        if not filename.endswith(".json") or filename == "index.json":
            continue
        with open(os.path.join(ITEM_DIR, filename), encoding="utf-8") as handle:
            records = json.load(handle)
        for record in records:
            item_id = record.get("id")
            if not item_id:
                continue
            by_id[item_id] = record
            for label in (record.get("nameEn"), record.get("name")):
                key = normalize(label or "")
                if key:
                    by_name.setdefault(key, []).append(item_id)
    return by_id, by_name


def resolve_rewards(codes: list[dict], by_id: dict, by_name: dict) -> list[str]:
    """A jutalmak magyar neve és tárgy-ID-ja; visszatér a le nem fordított angol nevekkel."""
    missing: list[str] = []
    for entry in codes:
        resolved = []
        for reward in entry["rewards"]:
            en_name = reward["en"]
            item_id = REWARD_ITEM.get(en_name)
            if not item_id:
                candidates = by_name.get(normalize(en_name)) or []
                if len(candidates) == 1:
                    item_id = candidates[0]
                elif len(candidates) > 1:
                    # több változat (pl. osztályonkénti viselet): a 3 órás ID-t részesítjük
                    # előnyben, ha a név ezt jelzi, egyébként az ábécésorrend elsőjét
                    shortlist = [item for item in candidates if item.endswith("_3h")] or candidates
                    item_id = sorted(shortlist)[0]
            record = by_id.get(item_id) if item_id else None
            if record:
                name = record.get("name") or record.get("nameEn") or item_id
            else:
                item_id = None
                name = REWARD_HU.get(en_name) or en_name
                if en_name not in REWARD_HU:
                    missing.append(en_name)
            try:
                qty = int(reward["qty"])
            except (TypeError, ValueError):
                qty = 1
            resolved.append({"name": name, "en": en_name, "qty": qty, "id": item_id})
        entry["rewards"] = resolved
    return sorted(set(missing))


def hu_date(iso: str) -> str:
    """„2026. 12. 24.” alakú dátum; hiányzó értéknél „–”."""
    parts = (iso or "").split("-")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        return "–"
    return f"{parts[0]}. {int(parts[1]):02d}. {int(parts[2]):02d}."


def reward_cell(rewards: list[dict]) -> str:
    """A jutalom oszlop: tárgy-hivatkozás (ha van) és darabszám, soronként.

    A `[[targy:ID]]` felirat nélküli alakot használjuk: a feliratot a hivatkozás a
    tárgy magyar nevéből adja (a táblázat celláiban a `|` elválasztóként működne).
    """
    parts = []
    for reward in rewards:
        label = f"[[targy:{reward['id']}]]" if reward.get("id") else reward["name"]
        parts.append(f"{label} ×{reward['qty']}")
    return "<br />".join(parts) if parts else "–"


def table(codes: list[dict]) -> list[str]:
    """Markdown táblázat a kódokból."""
    lines = ["| Kód | Jutalom | Kiadva | Érvényes |", "| --- | --- | --- | --- |"]
    for entry in codes:
        lines.append(
            "| `{code}` | {rewards} | {published} | {valid} |".format(
                code=entry["code"],
                rewards=reward_cell(entry["rewards"]),
                published=hu_date(entry["published"]),
                valid=hu_date(entry["valid"]),
            )
        )
    return lines


def has_manual_entries() -> bool:
    """Vannak-e kézzel szerkesztett bejegyzések a Bónuszkódok gyűjteményben (az index-en kívül)."""
    folder = os.path.dirname(PAGE_FILE)
    if not os.path.isdir(folder):
        return False
    for name in os.listdir(folder):
        if name in ("index.mdx", "index.md"):
            continue
        if name.endswith((".md", ".mdx")):
            return True
    return False


def render_page(data: dict) -> str:
    """Az áttekintő oldal (MDX) tartalma."""
    live = [entry for entry in data["codes"] if entry["state"] == "live"]
    expired = [entry for entry in data["codes"] if entry["state"] != "live"]
    generated = hu_date(data["generated"])
    lines = [
        "---",
        "title: Bónuszkódok",
        "description: Aktív és lejárt bónuszkódok a játékhoz, a jutalmakkal és az érvényességgel.",
        "sidebar:",
        "  hidden: true",
        "generated: true",
        "---",
        "",
    ]
    lines.append("import BonusCodeTools from '../../../components/BonusCodeTools.astro';")
    if has_manual_entries():
        lines.append("import CollectionList from '../../../components/CollectionList.astro';")
    lines.append("")
    lines += [
        "A játékhoz kiadott bónuszkódok gyűjteménye: a kód, a hozzá tartozó jutalom és az",
        "érvényesség. A jutalmak magyar nevét a Tárgyadatbázis adja – a névre mutatva előjön",
        "a tárgy kártyája, kattintva a részletek. A lista a",
        f"[{SOURCE_LABEL}]({SOURCE_PAGE}) gyűjtéséből származik, és az oldal építésekor frissül",
        f"(legutóbb: **{generated}**).",
        "",
        f"Jelenleg **{len(live)} aktív** és **{len(expired)} lejárt** kód szerepel a listában. A",
        "*Kiadva* a kód megjelenésének napja, az *Érvényes* pedig a forrás szerinti utolsó",
        "felhasználási nap (a játékban ettől eltérhet). A kódok mellett a **Másolás** gomb a",
        "vágólapra teszi a kódot; a lejárt kódok alapból csukva vannak.",
        "",
        f"<BonusCodeTools live={{{len(live)}}} expired={{{len(expired)}}} />",
        "",
        f"## Aktív kódok ({len(live)})",
        "",
    ]
    lines += table(live)
    lines += ["", f"## Lejárt kódok ({len(expired)})", ""]
    lines += table(expired)
    if has_manual_entries():
        lines += ["", "## Kézi bejegyzések", "", '<CollectionList folder="bonuszkodok" />']
    lines += [
        "",
        "---",
        "",
        f"**Forrás:** [{SOURCE_LABEL}]({SOURCE_PAGE}) – a jutalmak magyar neve és linkje a",
        "játék kliens-adatiból származik (Tárgyadatbázis).",
        "",
    ]
    return "\n".join(lines)


def write_if_changed(path: str, text: str, newline: str | None = None) -> bool:
    """A fájl csak akkor íródik újra, ha a tartalma változott.

    A sorvégét a meglévő fájlhoz igazítja (ha van): így a Windows-os CRLF és a
    Linux-os (CI) LF munkakönyvtár között nem keletkezik felesleges átírás.
    """
    existing = None
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as handle:
            existing = handle.read()
    style = newline or ("\r\n" if existing and "\r\n" in existing else "\n")
    content = text.replace("\n", style)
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

    print("== Bónuszkódok (dsofun.com)")
    try:
        codes = collect()
    except Exception as error:  # hálózati hiba: marad a korábbi állapot
        print(f"  !! a letöltés nem sikerült: {error}")
        print("  a korábbi fájlok érintetlenül maradnak.")
        return 1
    if not codes:
        print("  !! nem találtam bónuszkódot (változott az oldal szerkezete?)")
        return 1
    print(f"  {len(codes)} kód letöltve.")

    by_id, by_name = load_items()
    missing = resolve_rewards(codes, by_id, by_name)
    if missing:
        print("  !! magyar név nélkül maradt jutalmak: " + ", ".join(missing))
    rewards = [reward for entry in codes for reward in entry["rewards"]]
    linked = sum(1 for reward in rewards if reward.get("id"))
    print(f"  {len(rewards)} jutalom-bejegyzés, ebből {linked} linkelt tárgy.")

    today = dt.date.today().isoformat()
    previous = None
    if os.path.exists(OUT_FILE):
        try:
            with open(OUT_FILE, encoding="utf-8") as handle:
                previous = json.load(handle)
        except (OSError, json.JSONDecodeError):
            previous = None
    unchanged = bool(previous) and previous.get("codes") == codes
    generated = previous.get("generated", today) if unchanged else today

    data = {
        "generated": generated,
        "source": SOURCE_PAGE,
        "counts": {
            "total": len(codes),
            "live": sum(1 for entry in codes if entry["state"] == "live"),
            "expired": sum(1 for entry in codes if entry["state"] != "live"),
        },
        "codes": codes,
    }
    json_changed = write_if_changed(
        OUT_FILE, json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    page_changed = write_if_changed(PAGE_FILE, render_page(data))
    print(
        f"  aktív: {data['counts']['live']}, lejárt: {data['counts']['expired']} – "
        + ("frissítve." if (json_changed or page_changed) else "nincs változás.")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
