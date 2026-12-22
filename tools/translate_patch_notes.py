#!/usr/bin/env python3
"""A fórum-frissítések magyar fordítása (gép támogatással + játék-szókincssel).

Bemenet:  public/data/frissitesek/forum.json  (a fetch_patch_notes.py kimenete)
Kimenet:  public/data/frissitesek/translations.json
            { generated, source, translations: { <slug>: { title, description, body } } }

A fordítás a Google fordító nyilvános (gtx) végpontjával készül, de előtte a szövegben
a játék saját magyar szókincséből származó kifejezéseket (kasztok, tárgyak, területek,
események, NPC-k, képességek, valamint a kliens nyelvi fájljainak rövid szövegei)
kanonikus magyar megfelelőjükre cseréljük, így a fordítás a játék kánonját követi.
A már lefordított bejegyzések a translations.json-ban maradnak (inkrementális futás).

Használat:
    python tools/translate_patch_notes.py              # csak az új bejegyzések
    python tools/translate_patch_notes.py --force      # minden bejegyzés újrafordítása
    python tools/translate_patch_notes.py --only <slug>
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import stable_generated  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "public", "data")
FORUM_PATH = os.path.join(DATA_DIR, "frissitesek", "forum.json")
TRANSLATIONS_PATH = os.path.join(DATA_DIR, "frissitesek", "translations.json")
LANG_DIR = os.path.join(ROOT, ".client-cache", "export_win32", "language")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
MT_URL = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=hu&dt=t&q="
CHUNK_LIMIT = 3500

# A játék szókincséből hiányzó, gyakori patchnotes-kifejezések (kanonikus magyar alak).
EXTRA_TERMS = {
    "Shadow of the Immortals": "A halhatatlanok árnyéka",
    "Shadow Corruption": "Árnyrontás",
    "Shadow Erosion": "Árnyék-mállás",
    "Immortal Realm": "Halhatatlanok birodalma",
    "Immortal Life Essence": "halhatatlan életesszencia",
    "World Tree": "Világfa",
    "Crimsontide Isle": "Vérvörös árapály szigete",
    "Karkinos' Lair": "Karkinos búvóhelye",
    "Grayshade": "Szürkeárny",
    "Whispering Vale": "Suttogó-völgy",
    "Ashen Plains": "Hamusíkság",
    "Homunculi": "Homunculusok",
    "Season Pass": "szezonbérlet",
    "Heroes of Dracania": "Dracania hősei",
    "Your Drakensang Online Team": "A Drakensang Online csapat",
    "Alchemy Circle": "Alkímiai kör",
    "progress bar": "haladási sáv",
    "Progress bar": "Haladási sáv",
    "New class": "Új kaszt",
    "New area": "Új terület",
    "New dungeon": "Új kazamata",
    "New map": "Új térkép",
    "New maps": "Új térképek",
    "Boss map": "Boss-térkép",
    "Dungeon map": "Kazamata-térkép",
    "Main city/hub": "Főváros / központ",
    "dungeon": "kazamata",
    "dungeons": "kazamata",
    "cooldown": "töltési idő",
    "Cooldown": "Töltési idő",
    "maintenance": "karbantartás",
    "Maintenance": "Karbantartás",
    "Changes": "Változások",
    "Mount": "Hátas",
    "Pet": "Kedvenc",
    "Trails": "Nyomvonalak",
    "Chest": "Láda",
    "Bundle": "Csomag",
    "Reward": "Jutalom",
    "Challenge": "Kihívás",
    "Event": "Esemény",
    "Quest": "Küldetés",
    "Quests": "Küldetések",
    "quest": "küldetés",
    "quests": "küldetések",
    "Loot": "Zsákmány",
}


def load_json(path: str, fallback):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return fallback


def load_language_pairs() -> dict[str, str]:
    """A kliens angol–magyar szövegpárjai (rövid, név jellegű szövegek)."""
    strings: dict[str, dict[str, str]] = {"en": {}, "hu": {}}
    for lang in ("en", "hu"):
        for path in sorted(glob.glob(os.path.join(LANG_DIR, lang, "*.xml"))):
            try:
                root = ET.parse(path).getroot()
            except (ET.ParseError, OSError):
                continue
            for category in root:
                for item in category.findall("item"):
                    key = item.get("name")
                    text = (item.text or "").strip()
                    if key and text:
                        strings[lang].setdefault(key, text)
    pairs: dict[str, str] = {}
    for key, english in strings["en"].items():
        hungarian = strings["hu"].get(key)
        if not hungarian or not english or english.lower() == hungarian.lower():
            continue
        if len(english) > 70 or "{" in english or "<" in english or "\n" in english:
            continue
        if not english[0].isupper():
            continue
        # Csak több szóból álló kifejezések (a rövid, egyszavas címkéknél a kliens
        # több jelentésű is lehet – azokat az EXTRA_TERMS kezeli).
        if " " not in english:
            continue
        pairs.setdefault(english.strip(), hungarian.strip())
    return pairs


def build_glossary() -> list[tuple[str, str]]:
    """(angol, magyar) párok, hosszú kifejezésektől a rövidek felé."""
    pairs: dict[str, str] = {}

    def add(english: str, hungarian: str) -> None:
        english = (english or "").strip()
        hungarian = (hungarian or "").strip()
        if not english or not hungarian or english.lower() == hungarian.lower():
            return
        if len(english) < 3 or not english[0].isupper():
            return
        pairs.setdefault(english, hungarian)

    for path in glob.glob(os.path.join(DATA_DIR, "targyadatbazis", "*.json")):
        if path.endswith("index.json"):
            continue
        for record in load_json(path, []):
            add(record.get("nameEn"), record.get("name"))
    for dataset in ("szornyek", "npck", "szettek", "receptek", "teljesitmenyek", "teruletek", "kuldetesek"):
        data = load_json(os.path.join(DATA_DIR, dataset, "index.json"), {})
        for record in data.get("records", []):
            add(record.get("nameEn"), record.get("name"))
    for path in glob.glob(os.path.join(DATA_DIR, "kasztok", "*.json")):
        if path.endswith("index.json"):
            continue
        data = load_json(path, {})
        entries = [data] + data.get("skills", []) + data.get("classTalents", []) + data.get(
            "fameTraits", []
        ) + data.get("wisdomTalents", [])
        for entry in entries:
            add(entry.get("nameEn"), entry.get("name"))
    families = load_json(os.path.join(DATA_DIR, "esemenyek", "families.json"), {}).get("families", [])
    for family in families:
        add(family.get("nameEn"), family.get("name"))

    for english, hungarian in load_language_pairs().items():
        pairs.setdefault(english, hungarian)
    for english, hungarian in EXTRA_TERMS.items():
        pairs[english] = hungarian

    return sorted(pairs.items(), key=lambda item: -len(item[0]))


def glossary_value(hungarian: str) -> str:
    """A magyar megfelelő a fordításban (a névelő marad, ahogy a kliensben van)."""
    return (hungarian or "").strip()


TOKEN_RE = re.compile(r"QQ(\d+)QQ(?:-[a-záéíóöőúüű]+)?")


def tokenize_terms(text: str, glossary: list[tuple[str, str]], pattern_cache: dict, tokens: dict) -> str:
    """A szótár kifejezéseit semleges helyőrzőkre (QQ1QQ) cseréli a fordítás előtt.

    Így a fordító a teljes szöveget lefordítja, a helyőrzők pedig érintetlenül
    maradnak; a fordítás után a `restore_terms` teszi vissza a kanonikus magyar
    megfelelőket (esetleges magyar toldalékkal együtt, azt levágva).
    """
    token_by_term: dict[str, str] = {}
    # A fórum tipográfiai aposztrófot használ (’); a szótár írásmódjához igazítjuk.
    text = text.replace("\u2019", "'").replace("\u2018", "'")

    def token_for(english: str, hungarian: str) -> str:
        token = token_by_term.get(english)
        if token is None:
            token = f"QQ{len(tokens) + 1}QQ"
            token_by_term[english] = token
            tokens[token] = glossary_value(hungarian)
        return token

    for english, hungarian in glossary:
        if english not in text:
            continue
        pattern = pattern_cache.get(english)
        if pattern is None:
            pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(english)}(?![A-Za-z0-9])")
            pattern_cache[english] = pattern
        text = pattern.sub(lambda _match, en=english, hu=hungarian: token_for(en, hu), text)
    return text


def restore_terms(text: str, tokens: dict) -> str:
    """A helyőrzők visszahelyettesítése a magyar kifejezésekkel."""

    def replace(match: re.Match) -> str:
        token = f"QQ{match.group(1)}QQ"
        value = tokens.get(token)
        if not value:
            return match.group(0)
        before = text[max(0, match.start() - 4) : match.start()]
        # „a A szellemek ünnepe” helyett „a Szellemek ünnepe” (a névelő már ott van)
        if re.search(r"(?:^|\W)(?:a|az)\s+$", before, re.I) and re.match(
            r"^(?:A|Az|a|az)\s+", value
        ):
            value = re.sub(r"^(?:A|Az|a|az)\s+", "", value)
        return value

    return TOKEN_RE.sub(replace, text)



def translate_chunk(text: str, attempts: int = 3) -> str:
    """Egy szövegrész fordítása a Google fordító nyilvános végpontjával."""
    url = MT_URL + urllib.parse.quote(text)
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))
            return "".join(part[0] for part in data[0] if part and part[0])
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(2 * (attempt + 1))
    return ""


def translate_text(text: str, delay: float = 0.25) -> str:
    """A szöveg fordítása sorhatárokon vágott darabokban."""
    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for line in text.split("\n"):
        if length + len(line) + 1 > CHUNK_LIMIT and current:
            chunks.append("\n".join(current))
            current = []
            length = 0
        current.append(line)
        length += len(line) + 1
    if current:
        chunks.append("\n".join(current))

    translated: list[str] = []
    for index, chunk in enumerate(chunks):
        translated.append(translate_chunk(chunk).strip("\n") if chunk.strip() else "")
        if index < len(chunks) - 1:
            time.sleep(delay)
    return "\n".join(translated)


def make_description(body: str) -> str:
    """Rövid kivonat a fordításból (a lista-kártyákhoz)."""
    for line in body.split("\n"):
        text = re.sub(r"\*\*", "", line).strip().lstrip("#>-* ").strip()
        if not text or text.lower().startswith("dracania hősei"):
            continue
        if len(text) < 25:
            continue
        return text[:157].rstrip() + "…" if len(text) > 160 else text
    return ""


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="minden bejegyzés újrafordítása")
    parser.add_argument("--only", default="", help="csak ez a slug fordítása")
    parser.add_argument("--delay", type=float, default=0.25, help="várakozás a kérések között (mp)")
    args = parser.parse_args()

    forum = load_json(FORUM_PATH, {})
    threads = forum.get("threads", [])
    if not threads:
        print(f"hiányzó vagy üres: {FORUM_PATH} (futtasd a fetch_patch_notes.py-t)", file=sys.stderr)
        return 1

    previous = load_json(TRANSLATIONS_PATH, {}).get("translations", {})
    print("Szótár építése a játék adataiból és a kliens nyelvi fájljaiból…")
    glossary = build_glossary()
    pattern_cache: dict = {}
    print(f"  {len(glossary)} kifejezés")

    translations: dict[str, dict] = {}
    todo: list[dict] = []
    for thread in threads:
        slug = thread["slug"]
        if not args.force and slug in previous and previous[slug].get("body"):
            translations[slug] = previous[slug]
        else:
            todo.append(thread)
    if args.only:
        todo = [thread for thread in todo if thread["slug"] == args.only] or todo
    print(f"  {len(translations)} már lefordítva, {len(todo)} fordítandó")

    for index, thread in enumerate(todo, 1):
        slug = thread["slug"]
        print(f"  [{index}/{len(todo)}] {thread['title'][:70]}")
        try:
            tokens: dict[str, str] = {}
            title_source = tokenize_terms(thread["title"], glossary, pattern_cache, tokens)
            body_source = tokenize_terms(thread["body"], glossary, pattern_cache, tokens)
            title = restore_terms(translate_text(title_source, args.delay), tokens).strip()
            body = restore_terms(translate_text(body_source, args.delay), tokens).strip()
        except Exception as exc:
            print(f"     !! a fordítás nem sikerült: {exc}")
            if slug in previous:
                translations[slug] = previous[slug]
            continue
        if not body:
            print("     !! üres fordítás – kihagyva")
            continue
        translations[slug] = {
            "title": title or thread["title"],
            "description": make_description(body),
            "body": body,
        }

    payload = {
        "generated": dt.date.today().isoformat(),
        "source": "Google Translate (gtx) + a játék kliensének magyar szókincse",
        "total": len(translations),
        "translations": {key: translations[key] for key in sorted(translations)},
    }
    payload = stable_generated(payload, TRANSLATIONS_PATH)
    with open(TRANSLATIONS_PATH, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"\n== Fordítások\n  {len(translations)} bejegyzés")
    print(f"kimenet: {TRANSLATIONS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

