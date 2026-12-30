#!/usr/bin/env python3
"""Kasztadatok építése a kliensből: képességek, talentek, tulajdonságok.

Bemenet (a .client-cache mappában, az extract_client_data.py kimenete):
    export_win32/data/tables/db/player.ert             – kaszt alapértékek
    export_win32/data/tables/db/skill_player.ert       – képességek (warrior, mage, ranger, dwarf)
    export_win32/data/tables/db/skill_newclass.ert     – képességek (necro)
    export_win32/data/tables/db/skilltalent.ert        – képesség- és kaszt-talentek
    export_win32/data/tables/db/talents.ert            – tudás-/csoport-talentek
    export_win32/data/tables/db/trait.ert              – hírnév-tulajdonságok (Fame)
    export_win32/data/tables/db/startequipment.ert     – kezdő felszerelés és kezdő képesség
    export_win32/language/{hu,en}/db.*.xml, gui.*.xml  – szövegek
    public/data/targyadatbazis/*.json                  – kezdő tárgyak neveihez

Kimenet:
    public/data/kasztok/index.json   – kasztlista
    public/data/kasztok/<id>.json    – kaszt adatai (képességek, talentek, leírások, ikonok)

Használat:
    python tools/extract_client_data.py
    python tools/build_class_data.py
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".client-cache", "export_win32")
TABLES_DIR = os.path.join(CACHE, "data", "tables", "db")
LANG_DIR = os.path.join(CACHE, "language")
ITEM_DATA_DIR = os.path.join(ROOT, "public", "data", "targyadatbazis")
OUT_DIR = os.path.join(ROOT, "public", "data", "kasztok")

# A játék öt játszható kasztja (a kliens CHCL kódjaival); a kliensben lévő
# "niwalk" (belső, nem lokalizált) kaszt kimarad.
CLASS_IDS = ["warrior", "ranger", "mage", "dwarf", "necro"]

# A kaszt erőforrásának neve a charsheet szövegei alapján
# (rage → Dühpont, mana → Manapont, concentration → Koncentrációpont, gőz → Gőz).
CLASS_RESOURCES = {
    "warrior": "Düh",
    "ranger": "Koncentráció",
    "mage": "Mana",
    "dwarf": "Gőz",
    "necro": "Mana",
}

# Sebzéstípusok (DATY) magyar feliratai a kliens szövegei alapján.
DAMAGE_TYPES = {
    "Physical": "Fizikai",
    "Fire": "Tűz",
    "Ice": "Jég",
    "Lightning": "Villám",
    "Poison": "Méreg",
    "DarkMagic": "Fekete mágia",
    "NetherMagic": "Alvilági mágia",
}

# Képességtípusok (SKTY) magyar feliratai.
SKILL_TYPES = {
    "Melee": "Közelharc",
    "MeleeTarget": "Célzott közelharc",
    "Ranged": "Távoli harc",
    "RangedTarget": "Célzott távoli harc",
    "RangedTargetPoint": "Területre célzott távoli harc",
    "Charge": "Roham",
    "Jump": "Ugrás",
    "Teleport": "Teleport",
    "Shifted": "Különleges",
}

# Fegyverstílus (ARMS) feliratai.
WEAPON_STYLES = {
    "TwoHand": "Kétkezes fegyverek",
    "OneHandLarge": "Egykezes fegyverek (nagy)",
    "OneHandSmall": "Egykezes fegyverek (kis)",
}

DESC_LABEL_RE = re.compile(r"\s*(Előny|Hátrány|Harcmód|Erősségek|Gyengeségek|Harci stílus):\s*")
TOKEN_RE = re.compile(r"\{[^}]+\}")
CATEGORY_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")

def clean_text(value: str | None) -> str:
    text = (value or "").strip()
    if not text or text.startswith("Localize:") or text.startswith("#"):
        return ""
    return text


def load_language(lang: str) -> dict[str, str]:
    """A megadott nyelv db.*.xml és gui.*.xml szövegei: {kulcs: szöveg}."""
    strings: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(LANG_DIR, lang, "*.xml"))):
        name = os.path.basename(path)
        if not (name.startswith("db.") or name.startswith("gui.")):
            continue
        root = ET.parse(path).getroot()
        for category in root:
            for item in category.findall("item"):
                key = item.get("name")
                text = clean_text(item.text)
                if key and text:
                    strings.setdefault(key, text)
    return strings


def parse_table(name: str) -> list[dict[str, str]]:
    path = os.path.join(TABLES_DIR, f"{name}.ert")
    if not os.path.exists(path):
        raise SystemExit(f"hiányzó tábla: {path} (futtasd az extract_client_data.py-t)")
    root = ET.parse(path).getroot()
    return [
        {cell.get("focc", ""): (cell.text or "").strip() for cell in row.findall("Cell")}
        for row in root.findall("Row")
    ]


def normalize_description(text: str) -> str:
    """Kasztleírás: a kliens `\\n` és `\\` elválasztóiból sortörés, címkék új sorba."""
    value = text.replace("\\n", "\n")
    value = re.sub(r"\\+", "\n", value)
    value = DESC_LABEL_RE.sub(lambda match: f"\n{match.group(1)}: ", value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{2,}", "\n", value)
    return value.strip()


def normalize_game_text(text: str) -> str:
    """Képesség-/talentleírás: sortörések, a `{0:t:…}` értékhelyek „X” jelölése."""
    value = text.replace("\\n", "\n")
    value = re.sub(r"\\+", "\n", value)
    value = TOKEN_RE.sub("X", value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def pick_title(row: dict[str, str], hu: dict[str, str], en: dict[str, str]) -> str:
    for base in (row.get("IDEN", ""), row.get("NAME", "")):
        if not base:
            continue
        for suffix in ("Title", "_title"):
            text = clean_text(hu.get(base + suffix)) or clean_text(en.get(base + suffix))
            if text:
                return text
    return ""


def pick_description(row: dict[str, str], hu: dict[str, str], en: dict[str, str]) -> str:
    for base in (row.get("IDEN", ""), row.get("NAME", "")):
        if not base:
            continue
        for suffix in ("Description", "Desc", "_desc"):
            text = clean_text(hu.get(base + suffix)) or clean_text(en.get(base + suffix))
            if text:
                return normalize_game_text(text)
    return ""


def pick_extra_descriptions(row: dict[str, str], hu: dict[str, str], en: dict[str, str]) -> dict[str, str]:
    """A magasabb talentumszintekhez tartozó leírások (`…Description2`, `…Description3`…).

    A kliens nyelvenként több szintet is leír (pl. „Elérhetővé válik a 2. szinten: …”,
    „Növekedés talentumszintenként: …”) – ezek `description2`, `description3` kulccsal
    kerülnek az adatba.
    """
    for base in (row.get("IDEN", ""), row.get("NAME", "")):
        if not base:
            continue
        extras: dict[str, str] = {}
        for index in range(2, 5):
            text = clean_text(hu.get(f"{base}Description{index}")) or clean_text(
                en.get(f"{base}Description{index}")
            )
            if text:
                extras[f"description{index}"] = normalize_game_text(text)
        if extras:
            return extras
    return {}


def to_int(value: str, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def to_float(value: str, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def stable_generated(payload: dict, path: str) -> dict:
    """A payload „generated” dátumának megőrzése, ha a többi tartalom nem változott.

    Így a változatlan kliens melletti újraépítés nem módosítja a fájlt, és nem
    keletkezik felesleges commit (a `refresh_site.py` csak valódi változásra commitol).
    """
    if not payload.get("generated") or not os.path.exists(path):
        return payload
    try:
        with open(path, encoding="utf-8") as fh:
            previous = json.load(fh)
    except (OSError, ValueError):
        return payload
    if not isinstance(previous, dict):
        return payload
    old_body = {key: value for key, value in previous.items() if key != "generated"}
    new_body = {key: value for key, value in payload.items() if key != "generated"}
    if old_body == new_body and previous.get("generated"):
        payload["generated"] = previous["generated"]
    return payload


def load_item_names() -> dict[str, str]:
    """Tárgy-ID -> megjelenő név a generált tárgyadatbázisból (kezdő felszereléshez)."""
    names: dict[str, str] = {}
    for path in glob.glob(os.path.join(ITEM_DATA_DIR, "*.json")):
        if os.path.basename(path) == "index.json":
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                records = json.load(fh)
        except (OSError, ValueError):
            continue
        for record in records:
            if record.get("id"):
                names[record["id"]] = record.get("name") or record["id"]
    return names



def build() -> int:
    hu = load_language("hu")
    en = load_language("en")
    item_names = load_item_names()

    skill_rows = parse_table("skill_player") + parse_table("skill_newclass")
    skill_talents = parse_table("skilltalent")
    talent_rows = parse_table("talents")
    trait_rows = parse_table("trait")
    start_rows = {row.get("IDEN", ""): row for row in parse_table("startequipment")}

    skills_by_class: dict[str, list[dict[str, str]]] = {}
    for row in skill_rows:
        cls = row.get("CHCL", "")
        if cls:
            skills_by_class.setdefault(cls, []).append(row)
    talents_by_class: dict[str, list[dict[str, str]]] = {}
    for row in skill_talents:
        cls = row.get("CHCL", "")
        if cls:
            talents_by_class.setdefault(cls, []).append(row)
    wisdom_by_class: dict[str, list[dict[str, str]]] = {}
    for row in talent_rows:
        cls = row.get("CHCL", "")
        if cls:
            wisdom_by_class.setdefault(cls, []).append(row)

    os.makedirs(OUT_DIR, exist_ok=True)
    classes_meta = []

    for cls in CLASS_IDS:
        name = clean_text(hu.get(f"charClass_{cls}")) or clean_text(en.get(f"charClass_{cls}")) or cls
        name_en = clean_text(en.get(f"charClass_{cls}"))
        slogan = clean_text(hu.get(f"charslogan_{cls}")) or clean_text(en.get(f"charslogan_{cls}"))
        slogan_en = clean_text(en.get(f"charslogan_{cls}"))
        raw_desc = clean_text(hu.get(f"chardesc_{cls}")) or clean_text(en.get(f"chardesc_{cls}"))
        description = normalize_description(raw_desc) if raw_desc else ""
        role = description.split("\n", 1)[0].strip().rstrip(" .\\") if description else ""

        # --- képességek + képesség-talentek ---------------------------------
        talent_by_skill: dict[str, dict[str, str]] = {}
        class_talents_raw: list[dict[str, str]] = []
        for row in talents_by_class.get(cls, []):
            if row.get("cICT") == "Skill" and row.get("SGID"):
                talent_by_skill.setdefault(row["SGID"].lower(), row)
            elif row.get("cICT") == "Talent":
                class_talents_raw.append(row)

        skills = []
        for row in skills_by_class.get(cls, []):
            iden = row.get("IDEN", "")
            title = pick_title(row, hu, en)
            desc = pick_description(row, hu, en)
            if not iden or not title or not desc:
                continue
            slot_match = re.search(r"(\d+)$", row.get("CDCA", ""))
            talent_row = talent_by_skill.get(iden.lower())
            talent = None
            if talent_row:
                talent = {
                    "id": talent_row.get("IDEN", ""),
                    "name": pick_title(talent_row, hu, en) or title,
                    "icon": talent_row.get("cIIC", ""),
                    "unlock": to_int(talent_row.get("UNLE", "")),
                    "maxXp": to_int(talent_row.get("MxXP", "")),
                    "description": pick_description(talent_row, hu, en),
                    **pick_extra_descriptions(talent_row, hu, en),
                }
            skills.append(
                {
                    "id": iden,
                    "name": title,
                    "icon": row.get("ICON", ""),
                    "slot": int(slot_match.group(1)) if slot_match else 0,
                    "unlock": to_int(row.get("UNLE", "")),
                    "maxLevel": to_int(row.get("MADX", "")),
                    "cooldown": to_float(row.get("CODO", "")),
                    "damageType": DAMAGE_TYPES.get(row.get("DATY", ""), row.get("DATY", "")),
                    "skillType": SKILL_TYPES.get(row.get("SKTY", ""), row.get("SKTY", "")),
                    "description": desc,
                    **({"talent": talent} if talent else {}),
                }
            )
        skills.sort(key=lambda s: (s["slot"] or 99, s["unlock"], s["name"]))


        # --- kaszt-talentek --------------------------------------------------
        class_talents = []
        for row in class_talents_raw:
            iden = row.get("IDEN", "")
            title = pick_title(row, hu, en)
            desc = pick_description(row, hu, en)
            if not iden or not title or not desc:
                continue
            class_talents.append(
                {
                    "id": iden,
                    "name": title,
                    "icon": row.get("cIIC", ""),
                    "unlock": to_int(row.get("UNLE", "")),
                    "maxXp": to_int(row.get("MxXP", "")),
                    "description": desc,
                    **pick_extra_descriptions(row, hu, en),
                }
            )
        class_talents.sort(key=lambda t: (t["unlock"], t["name"]))

        # --- hírnév-tulajdonságok (Fame) ------------------------------------
        fame_traits = []
        for row in trait_rows:
            iden = row.get("IDEN", "")
            if not iden.startswith(f"{cls}_fame_trait"):
                continue
            title = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
            desc = clean_text(hu.get(f"{iden}Description")) or clean_text(
                en.get(f"{iden}Description")
            )
            if not title or not desc:
                continue
            fame_traits.append(
                {
                    "id": iden,
                    "name": title,
                    "icon": row.get("cIIC", ""),
                    "unlock": to_int(row.get("UNLE", "")),
                    "description": normalize_game_text(desc),
                    **pick_extra_descriptions(row, hu, en),
                }
            )
        fame_traits.sort(key=lambda t: (t["unlock"], t["name"]))

        # --- tudás- és csoport-talentek -------------------------------------
        wisdom_talents = []
        for row in wisdom_by_class.get(cls, []):
            iden = row.get("IDEN", "")
            title = clean_text(hu.get(f"{iden}Title")) or clean_text(en.get(f"{iden}Title"))
            desc = (
                clean_text(hu.get(f"{iden}Description"))
                or clean_text(en.get(f"{iden}Description"))
                or clean_text(hu.get(f"{iden}Desc"))
                or clean_text(en.get(f"{iden}Desc"))
            )
            if not iden or not title or not desc:
                continue
            category_key = row.get("CATE", "")
            category = clean_text(hu.get(f"{category_key}Title")) or clean_text(
                en.get(f"{category_key}Title")
            )
            category = CATEGORY_SUFFIX_RE.sub("", category).strip()
            wisdom_talents.append(
                {
                    "id": iden,
                    "name": title,
                    "icon": row.get("cIIC", ""),
                    "unlock": to_int(row.get("UNLE", "")),
                    "category": category,
                    "description": normalize_game_text(desc),
                    **pick_extra_descriptions(row, hu, en),
                }
            )
        wisdom_talents.sort(key=lambda t: (t["unlock"], t["name"]))

        # --- kezdő felszerelés és kezdő képesség ----------------------------
        start_row = start_rows.get(f"{cls}_default_equipment", {})
        starting_equipment = [
            {"id": item_id, "name": item_names.get(item_id, item_id)}
            for item_id in (part.strip() for part in start_row.get("ITMS", "").split(";"))
            if item_id
        ]
        starting_skill = None
        if "|" in start_row.get("QUSL", ""):
            skill_id = start_row["QUSL"].split("|", 1)[1].strip()
            skill_match = next((s for s in skills if s["id"].lower() == skill_id.lower()), None)
            starting_skill = {
                "id": skill_id,
                "name": skill_match["name"] if skill_match else skill_id,
            }

        record = {
            "id": cls,
            "name": name,
            "nameEn": name_en,
            "slogan": slogan,
            "sloganEn": slogan_en,
            "role": role,
            "description": description,
            "resource": CLASS_RESOURCES.get(cls, ""),
            "weaponStyle": WEAPON_STYLES.get(start_row.get("ARMS", ""), start_row.get("ARMS", "")),
            "startingSkill": starting_skill,
            "startingEquipment": starting_equipment,
            "skills": skills,
            "classTalents": class_talents,
            "fameTraits": fame_traits,
            "wisdomTalents": wisdom_talents,
        }
        with open(os.path.join(OUT_DIR, f"{cls}.json"), "w", encoding="utf-8") as fh:
            json.dump(record, fh, ensure_ascii=False, separators=(",", ":"))
        classes_meta.append({"id": cls, "name": name, "nameEn": name_en})
        print(
            f"{name} ({cls}): {len(skills)} képesség, {len(class_talents)} kaszt-talent, "
            f"{len(fame_traits)} hírnév-tulajdonság, {len(wisdom_talents)} tudás-talent"
        )

    index = {
        "generated": dt.date.today().isoformat(),
        "source": "Drakensang Online kliens – export_win32/data/tables/db és language/{hu,en}",
        "classes": classes_meta,
    }
    index_path = os.path.join(OUT_DIR, "index.json")
    index = stable_generated(index, index_path)
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"kimenet: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(build())

