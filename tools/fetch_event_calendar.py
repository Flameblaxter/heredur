#!/usr/bin/env python3
"""Esemény-naptár a hivatalos fórum havi bejelentéseiből.

Forrás: https://board-en.drakensang.com/forums/event-announcements.120/
A fórumon havonta jelenik meg az „Events coming in <hónap>” bejelentés, amelyben
eseménynév + időponttartomány szerepel (CET, UTC+1), pl.:

    Desert of Essences
    19.12. 12:00 - 25.12. 23:59

A script az összes ilyen bejelentést (2023-tól) letölti, kinyeri az időpontokat,
és a `public/data/esemenyek/families.json` családjaihoz rendeli (angol/magyar név,
prefix/Substring egyezés és kézi átnevezések alapján).

Kimenet: public/data/esemenyek/calendar.json
    {
      "generated": "...",
      "source": "https://board-en.drakensang.com/forums/event-announcements.120/",
      "note": "...",
      "months": ["2023-01", ...],
      "families": {
         "<család-kulcs>": {
             "name": "<fórum-eseménynév>",
             "occurrences": [{"start": "2026-12-19T12:00", "end": "2026-12-25T23:59",
                              "month": "2026-12", "name": "Desert of Essences",
                              "thread": "threads/events-coming-in-december.89471/"}]
         }
      },
      "unmatched": [{"name": "...", "count": 19}]
    }

Használat:
    python tools/fetch_event_calendar.py            # 2023-tól napjainkig
    python tools/fetch_event_calendar.py --from 2024-01
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import html as htmlmod
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_world_data import OUT_ROOT, slugify  # noqa: E402

FORUM_URL = "https://board-en.drakensang.com/forums/event-announcements.120/"
EVENT_DIR = os.path.join(OUT_ROOT, "esemenyek")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120 Safari/537.36"
)
MONTHS = {
    name: index
    for index, name in enumerate(
        [
            "january", "february", "march", "april", "may", "june",
            "july", "august", "september", "october", "november", "december",
        ],
        1,
    )
}
MONTH_ABBR = {name[:3]: index for name, index in MONTHS.items()}

# A fórum-eseménynév -> család kézi megfeleltetései (ahol a név eltér).
MANUAL_ALIASES = {
    "happy hour": "tobb-andermantert",
    "defeat the undefeatables": "gyozd-le-a-legyozhetetlent",
    "terrifying shadow a new era": "szornyu-arnyak-uj-korszak",
    "ghost festival challenge return of the dead": "szellemek-unnepe-visszatero-holtak",
    "infested sewers of kingshill challenge": "kingshill-ferges-csatornai-merges-gazok",
}

# A Tél ünnepe (Winter Solstice) fő eseménye a kézi oldalhoz tartozik.
MANUAL_TARGETS = [
    (r"winter solstice", "tel-unnepe"),
]

# A Tél ünnepe mini eseményei: a fórum-név -> kliens esemény-azonosító.
# (A fórum a részeket „Kranparus' Terror 1/3”, „(1)” és „Frozen Field” alakban írja.)
WINTER_PART_PATTERNS = [
    (r"frozen\s*field", "e_chr_2015_challenge_04"),
    (r"kranparus[^0-9]*1(?:\s*/\s*3|\b)", "e_chr_2015_challenge_01"),
    (r"kranparus[^0-9]*2(?:\s*/\s*3|\b)", "e_chr_2015_challenge_02"),
    (r"kranparus[^0-9]*3(?:\s*/\s*3|\b)", "e_chr_2015_challenge_03"),
]

RANGE_RE = re.compile(
    r"(\d{1,2})\.(\d{1,2})\.\s*(\d{1,2}):(\d{2})\s*[-–]\s*(\d{1,2})\.(\d{1,2})\.\s*(\d{1,2}):(\d{2})"
)


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=45) as response:
        data = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data.decode("utf-8", "replace")


def parse_post_date(text: str) -> tuple[int, int, int] | None:
    """„Nov 30, 2026 at 6:36 PM” -> (2026, 11, 30)."""
    match = re.search(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", text or "")
    if not match:
        return None
    return int(match.group(3)), MONTH_ABBR.get(match.group(1).lower(), 0), int(match.group(2))


def list_threads() -> list[dict]:
    """A fórum Event Announcements szekciójának összes témája (cím, link, dátum)."""
    threads: list[dict] = []
    page = 1
    while True:
        url = FORUM_URL + ("" if page == 1 else f"page-{page}")
        html = fetch(url)
        blocks = re.split(r'<li id="thread-\d+"', html)[1:]
        if not blocks:
            break
        for block in blocks:
            match = re.search(r'href="(threads/[^"]+)"[^>]*>(.*?)</a>', block, re.S)
            if not match:
                continue
            date = re.search(r'<span class="DateTime"[^>]*title="([^"]+)"', block) or re.search(
                r'class="startDate">[^<]*<[^>]*>([^<]+)', block
            )
            threads.append(
                {
                    "title": htmlmod.unescape(re.sub(r"<[^>]+>", "", match.group(2))).strip(),
                    "href": match.group(1),
                    "date": date.group(1) if date else "",
                }
            )
        if not re.search(rf'page-{page + 1}"', html):
            break
        page += 1
        time.sleep(0.3)
    return threads




def monthly_threads(threads: list[dict], from_month: str) -> list[dict]:
    """A „Events coming in <hónap>” témák, a célhónappal (ÉÉÉÉ-HH) kiegészítve."""
    result = []
    for thread in threads:
        match = re.search(r"events? coming in ([a-z]+)", thread["title"], re.I)
        if not match:
            continue
        month_name = match.group(1).lower()
        if month_name not in MONTHS:
            continue
        posted = parse_post_date(thread["date"])
        if not posted:
            continue
        year, month, _day = posted
        target_month = MONTHS[month_name]
        target_year = year + 1 if target_month < month else year
        target = f"{target_year}-{target_month:02d}"
        if target < from_month:
            continue
        result.append({**thread, "target": target, "targetYear": target_year, "targetMonth": target_month})
    # Egy hónaphoz több téma is tartozhat (pl. javított bejelentés) – a legkésőbbit tartjuk meg.
    best: dict[str, dict] = {}
    for thread in sorted(result, key=lambda item: item["date"]):
        best[thread["target"]] = thread
    return [best[key] for key in sorted(best)]


def resolve_year(month: int, target_year: int, target_month: int) -> int:
    """A hónap-nap évéhez: a hónap a bejelentés hónapjához képest évhatáron átnyúlhat."""
    diff = month - target_month
    if diff > 6:
        return target_year - 1
    if diff < -6:
        return target_year + 1
    return target_year


def parse_entries(body: str, target_year: int, target_month: int) -> list[dict]:
    """A bejegyzés szövegéből az (eseménynév, kezdet, vég) hármasok."""
    body = re.sub(r"<br\s*/?>", "\n", body)
    body = re.sub(r"</(p|div|li)>", "\n", body)
    body = re.sub(r"<[^>]+>", "", body)
    body = htmlmod.unescape(body)
    lines = [re.sub(r"\s+", " ", line).strip() for line in body.split("\n")]
    lines = [line for line in lines if line]

    entries: list[dict] = []
    for index, line in enumerate(lines):
        match = RANGE_RE.search(line)
        if not match:
            continue
        name = ""
        for back in range(index - 1, max(-1, index - 4), -1):
            candidate = lines[back]
            if RANGE_RE.search(candidate):
                continue
            if re.search(r"heroes of dracania|below you can find|disclaimer|all times|^\d+$", candidate, re.I):
                break
            name = candidate
            break
        if not name:
            continue
        day1, mon1, hour1, min1, day2, mon2, hour2, min2 = (int(group) for group in match.groups())
        year1 = resolve_year(mon1, target_year, target_month)
        year2 = resolve_year(mon2, target_year, target_month)
        start = dt.datetime(year1, mon1, day1, hour1, min1)
        end = dt.datetime(year2, mon2, day2, hour2, min2)
        if end < start:
            end = end.replace(year=end.year + 1)
        entries.append(
            {
                "name": name,
                "start": start.strftime("%Y-%m-%dT%H:%M"),
                "end": end.strftime("%Y-%m-%dT%H:%M"),
            }
        )
    return entries



def fetch_month(thread: dict) -> list[dict]:
    """Egy havi bejelentés időpontjai."""
    html = fetch("https://board-en.drakensang.com/" + thread["href"])
    match = re.search(r'<blockquote class="messageText[^"]*">(.*?)</blockquote>', html, re.S)
    if not match:
        return []
    entries = parse_entries(match.group(1), thread["targetYear"], thread["targetMonth"])
    for entry in entries:
        entry["month"] = thread["target"]
        entry["thread"] = thread["href"]
    return entries


def normalize(text: str) -> str:
    """Kisbetűs, ékezet nélküli, zárójeles toldalékok nélküli összehasonlító kulcs."""
    value = unicodedata.normalize("NFKD", str(text or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.replace("’", "'").replace("–", "-").replace("—", "-")
    value = value.lower()
    value = re.sub(r"\([^)]*\)", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def loose(text: str) -> str:
    """Többes szám / birtokos eltérésekhez: a szavak végéről a „s” levágva."""
    return " ".join(
        word[:-1] if len(word) > 3 and word.endswith("s") else word for word in normalize(text).split()
    )


def load_families() -> list[dict]:
    path = os.path.join(EVENT_DIR, "families.json")
    if not os.path.exists(path):
        raise SystemExit(f"hiányzó adatfájl: {path} (futtasd a build_event_data.py-t)")
    with open(path, encoding="utf-8") as handle:
        return json.load(handle).get("families", [])


def winter_solstice_part(name: str) -> str | None:
    """Tél ünnepe név -> a mini esemény kliens-azonosítója (vagy a fő esemény kulcsa).

    None, ha a név nem a Tél ünepéhez tartozik. A „(1)” / „1/3” alakú részeket a
    nyers (zárójelet is tartalmazó) névből ismeri fel.
    """
    low = unicodedata.normalize("NFKD", str(name or ""))
    low = "".join(char for char in low if not unicodedata.combining(char)).lower()
    if "winter solstice" not in low:
        return None
    for pattern, event_id in WINTER_PART_PATTERNS:
        if re.search(pattern, low):
            return event_id
    return "tel-unnepe"


def match_family(name: str, families: list[dict]) -> str | None:
    """Fórum-eseménynév -> család kulcs (vagy None)."""
    winter = winter_solstice_part(name)
    if winter == "tel-unnepe":
        return "tel-unnepe"
    if winter:
        for family in families:
            if winter.lower() in {str(item).lower() for item in family.get("ids", [])}:
                return family["key"]
        return "tel-unnepe"

    key = normalize(name)
    if not key:
        return None
    if key in MANUAL_ALIASES:
        return MANUAL_ALIASES[key]
    for pattern, target in MANUAL_TARGETS:
        if re.search(pattern, key):
            return target

    exact = [
        family
        for family in families
        if key in {normalize(family["name"]), normalize(family.get("nameEn", ""))}
    ]
    if exact:
        return exact[0]["key"]

    loose_key = loose(name)
    loose_exact = [
        family
        for family in families
        if loose_key in {loose(family["name"]), loose(family.get("nameEn", ""))}
    ]
    if loose_exact:
        return loose_exact[0]["key"]

    # Prefix / substring egyezés (pl. „Dark Dwarf Heist” -> „Dark Dwarf Heist - Challenge 1 of 2”)
    candidates = []
    for family in families:
        for label in (family["name"], family.get("nameEn", "")):
            norm_label = normalize(label)
            if not norm_label:
                continue
            if norm_label.startswith(key) or key.startswith(norm_label):
                candidates.append((abs(len(norm_label) - len(key)), family["key"]))
            elif len(key) >= 8 and (key in norm_label or norm_label in key):
                candidates.append((abs(len(norm_label) - len(key)) + 20, family["key"]))
    if candidates:
        candidates.sort()
        return candidates[0][1]
    return None



def build_calendar(from_month: str = "2023-01", delay: float = 0.3) -> dict:
    """A fórum bejelentéseinek letöltése és a calendar.json kiírása."""
    families = load_families()
    print("Fórum témák letöltése…")
    threads = list_threads()
    monthly = monthly_threads(threads, from_month)
    print(f"  {len(threads)} téma, ebből {len(monthly)} havi bejelentés ({from_month}–)")

    occurrences: dict[str, dict[tuple[str, str, str], dict]] = {}
    months_done: list[str] = []
    for thread in monthly:
        try:
            entries = fetch_month(thread)
        except Exception as exc:  # hálózati hiba: kihagyjuk a hónapot
            print(f"  !! {thread['target']}: {exc}")
            continue
        months_done.append(thread["target"])
        for entry in entries:
            target = match_family(entry["name"], families)
            key = target or f"__unmatched__:{normalize(entry['name'])}"
            bucket = occurrences.setdefault(key, {})
            bucket[(entry["start"], entry["end"], entry["name"])] = entry
        print(f"  {thread['target']}: {len(entries)} időpont")
        time.sleep(delay)

    # A `dsoapi` csatorna (hivatalos DSO Discord-botok, pl. #event-calendar): a
    # pillanatkép frissítése a cache-ből (ha van), majd a fórum-adatokból HIÁNYZÓ
    # időpontok beillesztése – a fórumé az elsődleges, nincs duplikáció.
    try:
        import dsoapi_calendar

        dsoapi_calendar.refresh_snapshot()
        added, discord_months = dsoapi_calendar.merge_into(occurrences, families)
        if added:
            months_done = sorted(set(months_done) | discord_months)
            print(f"  dsoapi: +{added} időpont ({', '.join(sorted(discord_months))})")
    except Exception as exc:  # a naptár a fórum-adatokkal is működik
        print(f"  !! dsoapi: {exc}")

    calendar_families: dict[str, dict] = {}
    unmatched: dict[str, dict] = {}
    for key, bucket in occurrences.items():
        items = sorted(bucket.values(), key=lambda item: (item["start"], item["end"]))
        if key.startswith("__unmatched__:"):
            unmatched[items[0]["name"]] = {
                "name": items[0]["name"],
                "count": len(items),
                "last": items[-1]["start"],
            }
            continue
        display = items[-1]["name"]
        calendar_families[key] = {
            "name": display,
            "occurrences": [
                {
                    "start": item["start"],
                    "end": item["end"],
                    "month": item.get("month", item["start"][:7]),
                    "name": item["name"],
                    "thread": item.get("thread", ""),
                    **({"source": item["source"]} if item.get("source") else {}),
                }
                for item in items
            ],
        }

    payload = {
        "generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": FORUM_URL,
        "note": (
            "A hivatalos fórum havi esemény-bejelentései alapján; a fórum-adatokból "
            "hiányzó hónapokat a hivatalos Discord #event-calendar bot bejegyzései "
            "(dsoapi csatorna) töltik ki. Az időpontok CET (UTC+1) szerint értendők, "
            "és a fórum szerint változhatnak."
        ),
        "months": months_done,
        "families": calendar_families,
        "unmatched": sorted(unmatched.values(), key=lambda item: -item["count"]),
    }
    os.makedirs(EVENT_DIR, exist_ok=True)
    path = os.path.join(EVENT_DIR, "calendar.json")
    # Ha a tartalom nem változott, a korábbi `generated` időpont marad – így a fájl
    # változatlan (a napi automatikus frissítés nem hoz létre felesleges commitot).
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                previous = json.load(handle)
        except (OSError, ValueError):
            previous = None
        if isinstance(previous, dict):
            old_body = {key: value for key, value in previous.items() if key != "generated"}
            new_body = {key: value for key, value in payload.items() if key != "generated"}
            if old_body == new_body and previous.get("generated"):
                payload["generated"] = previous["generated"]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))

    total = sum(len(entry["occurrences"]) for entry in calendar_families.values())
    print(f"\n== Esemény-naptár\n  {len(calendar_families)} esemény, {total} időpont")
    print(f"  nem hozzárendelt nevek: {len(unmatched)}")
    print(f"kimenet: {path}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Esemény-naptár a fórum bejelentéseiből")
    parser.add_argument("--from", dest="from_month", default="2023-01", help="kezdő hónap (ÉÉÉÉ-HH)")
    parser.add_argument("--delay", type=float, default=0.3, help="várakozás a kérések között (mp)")
    args = parser.parse_args()
    build_calendar(args.from_month, args.delay)
    return 0


if __name__ == "__main__":
    sys.exit(main())
