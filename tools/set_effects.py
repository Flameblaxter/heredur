#!/usr/bin/env python3
"""Tárgyszett-effektek és tárgy-alapértékek értelmezése a kliens tábláiból.

Közös modul a `build_extra_data.py` (Szettek adatbázis) és a
`build_item_database.py` (Tárgyadatbázis) számára.

A kliens `itemset.ert` `MODI` mezője darabszámhoz kötött „tier"-eket ír le::

    2)Speed:0.002702,absolute,Skills,LevelModifier,AttacksPerSecondFactorAbsolute;|3)…

Egy tier több effektet is tartalmazhat (`;`), és effekt-típusok keveredhetnek:

- stat módosító: `Stat:érték,abszolút|relatív[,hatókör…]`
    - `abszolút` + `LevelModifier` esetén az érték a `progressions.ert`
      megadott szorzó-oszlopa szerint skálázódik (a tárgy szintjén);
    - `relatív` esetén az érték tört (×100 = %);
- állapothatás: `ActorStatusEffect:addAE,effekt,…` /
  `SkillStatusEffect:addUE,skill,effekt,…` – a `#megjegyzés` kulcs a leírás
  lokalizációja (`gui.statuseffects.xml` / `db.statuseffect.xml`);
- talent-szint: `TalentLevelBonus:szint,talent,…`;
- egyéb (ActorVariable, Localize, QuestDropFactor, CoolDown, SkillDamage…).

A tárgy-alapértékek (`item_equip_*.ert` `BAES`/`ENCH` mezői) ugyanilyen
`Stat:érték[|érték],abszolút|relatív[,hatókör…]` formátumot használnak, de a
sablonok az `enchantment*.ert` tábláiban élnek.
"""

from __future__ import annotations

import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES_DIR = os.path.join(ROOT, ".client-cache", "export_win32", "data", "tables", "db")
LANG_DIR = os.path.join(ROOT, ".client-cache", "export_win32", "language")

# A kliens szövegeiben a sortörés backslash+n alakban szerepel.
_BACKSLASH_N = chr(92) + "n"
_NEWLINE = chr(10)
_NBSP = chr(160)

# A kliens `progressions.ert` oszlopa -> a modellben használt faktor-azonosító.
PROGRESSION_COLUMNS = {
    "DAFA": "damage_abs",
    "DAFR": "damage_rel",
    "HFAA": "health_abs",
    "HFAR": "health_rel",
    "ARFA": "armor_abs",
    "ARFR": "armor_rel",
    "REFA": "resistance_abs",
    "REFR": "resistance_rel",
    "CRFA": "critical_abs",
    "CRFR": "critical_rel",
    "BFAC": "block_abs",
    "BFAR": "block_rel",
    "APSF": "attackspeed_abs",
    "APSR": "attackspeed_rel",
    "MSFA": "movement_abs",
    "MSFR": "movement_rel",
    "MRFA": "resource_abs",
    "MRFR": "resource_rel",
}

# A kliens LevelModifier-faktornév -> a modell faktor-azonosítója.
FACTOR_NAMES = {
    "DamageFactorAbsolute": "damage_abs",
    "DamageFactorRelative": "damage_rel",
    "HealthPointsFactorAbsolute": "health_abs",
    "HealthPointsFactorRelative": "health_rel",
    "ArmorFactorAbsolute": "armor_abs",
    "ArmorFactorRelative": "armor_rel",
    "ResistanceFactorAbsolute": "resistance_abs",
    "ResistanceFactorRelative": "resistance_rel",
    "CriticalFactorAbsolute": "critical_abs",
    "CriticalFactorRelative": "critical_rel",
    "BlockFactorAbsolute": "block_abs",
    "BlockFactorRelative": "block_rel",
    "AttacksPerSecondFactorAbsolute": "attackspeed_abs",
    "AttacksPerSecondFactorRelative": "attackspeed_rel",
    "MovementSpeedFactorAbsolute": "movement_abs",
    "MovementSpeedFactorRelative": "movement_rel",
    "MaxResourceFactorAbsolute": "resource_abs",
    "MaxResourceFactorRelative": "resource_rel",
}

# A kliens stat-azonosító -> (egyszerű azonosító, magyar felirat).
STAT_LABELS = {
    "ItemDamage": ("item_damage", "Sebzés"),
    "ItemArmor": ("item_armor", "Védelmi érték"),
    "ItemHealthPoints": ("item_health", "Életerőpont"),
    "ItemBlockValue": ("item_block", "Hárítási érték"),
    "ItemCritical": ("item_critical", "Kritikus találati érték"),
    "ItemCriticalValue": ("item_critical", "Kritikus találati érték"),
    "ItemSpeed": ("item_speed", "Támadási sebesség"),
    "ItemResistance": ("item_resistance", "Ellenállás"),
    "ItemRiftForce": ("item_riftforce", "Végső sebzés-csökkentés"),
    "Damage": ("damage", "Sebzés"),
    "Armor": ("armor", "Védelmi érték"),
    "HealthPoints": ("health", "Életerőpont"),
    "MaxHealthPoints": ("health", "Életerőpont"),
    "BlockValue": ("block", "Hárítási érték"),
    "Block": ("block", "Hárítási érték"),
    "CriticalValue": ("critical", "Kritikus találati érték"),
    "Critical": ("critical", "Kritikus érték"),
    "Speed": ("speed", "Sebesség"),
    "Resistance": ("resistance", "Ellenállás"),
    "MaxSkillResource": ("resource", "Max. erőforrás"),
    "HealthPointsRegeneration": ("hp_regen", "Életerő-regeneráció"),
    "SkillResourceRegeneration": ("resource_regen", "Erőforrás-regeneráció"),
    "DamageFactorPvE": ("damage_pve", "Sebzés szörnyek ellen"),
    "DamageFactorPvP": ("damage_pvp", "Sebzés játékosok ellen"),
    "QuestDropFactor": ("quest_drop", "Küldetéstárgy-esély"),
    "XPGain": ("xp_gain", "Tapasztalat"),
    "DropAmount": ("drop_amount", "Zsákmány-mennyiség"),
    "CoolDown": ("cooldown", "Töltési idő"),
    "SkillDamage": ("skill_damage", "Képességsebzés"),
    "SkillTiming": ("skill_timing", "Képesség-időzítés"),
    "SkillHitRange": ("skill_range", "Képesség-hatótáv"),
    "SkillSequence": ("skill_sequence", "Képesség-sorrend"),
    "SkillDamageType": ("skill_damage_type", "Sebzéstípus"),
    "ResourceCost": ("resource_cost", "Erőforrásköltség"),
    "AdditionalSkillCost": ("additional_cost", "Erőforrás-költség"),
    "IgnoreSkillCost": ("ignore_cost", "Ingyenes képesség"),
    "HealthGlobeBonus": ("health_globe", "Életerő-gömb bónusz"),
    "SummonAnotherMonsterAmount": ("summon_amount", "Idézett szörnyek száma"),
    "BulletVelocity": ("bullet_velocity", "Lövedék-sebesség"),
    "ReproductionCount": ("reproduction", "Ismétlődés"),
    "LifeLeech": ("life_leech", "Életerő-szívás"),
    "DamageReflection": ("reflection", "Sebzéstükrözés"),
    "HealingBonus": ("healing", "Gyógyítás-bónusz"),
    "ResistanceFire": ("resistance_fire", "Tűz-ellenállás"),
    "ResistanceIce": ("resistance_ice", "Jég-ellenállás"),
    "ResistanceLightning": ("resistance_lightning", "Villám-ellenállás"),
    "ResistancePoison": ("resistance_poison", "Méreg-ellenállás"),
    "ResistanceDarkMagic": ("resistance_darkmagic", "Fekete mágia ellenállás"),
    "ResistanceNetherMagic": ("resistance_nethermagic", "Alvilági mágia ellenállás"),
    "WeaponDamageFactor": ("weapon_damage", "Fegyver-sebzés"),
    "StatusEffectGroupDuration": ("status_duration", "Hatás időtartama"),
    "DamagePermeabilityPvP": ("pvp_permeability", "PvP sebzés-áthatolás"),
}

# A hatókör-tokenek magyar feliratai.
SCOPE_LABELS = {
    "Physical": "fizikai",
    "Fire": "tűz",
    "Ice": "jég",
    "Lightning": "villám",
    "Poison": "méreg",
    "DarkMagic": "fekete mágia",
    "NetherMagic": "alvilági mágia",
    "Andermagic": "fekete mágia",
    "Movement": "mozgás",
    "Skills": "képességek",
    "Rating": "érték",
    "DamageReduction": "sebzés-csökkentés",
    "HitPoints": "életerő",
    "Local": "helyi",
    "Repeatable": "ismételhető",
    "LargeWeapon": "kétkezes",
    "SmallWeapon": "egykezes",
}

# A `LevelModifier` és egyéb zászló-tokenek (nem hatókörök).
FLAG_TOKENS = {
    "levelmodifier",
    "useclasshitpoints",
    "noscaling",
    "nostaging",
    "hidecomparison",
    "forceshowaspercentage",
}

# A szint-előnézet szintjei (a részletpanelhez).
PREVIEW_LEVELS = (1, 20, 40, 60, 80, 100, 200)

_TABLES: dict[str, list[dict[str, str]]] = {}
_LANG: dict[str, dict[str, str]] = {}
_PROGRESSIONS: dict[int, dict[str, float]] | None = None
_CLASS_HEALTH: dict[str, float] | None = None
_ENCHANTMENTS: dict[str, dict] | None = None


# ---------------------------------------------------------------------------
# Tábla- és szöveg-betöltés (gyorsítótárazva)
# ---------------------------------------------------------------------------


def table(name: str) -> list[dict[str, str]]:
    """Egy .ert tábla sorai (gyorsítótárazva); hiányzó tábla -> üres lista."""
    if name not in _TABLES:
        path = os.path.join(TABLES_DIR, f"{name}.ert")
        rows: list[dict[str, str]] = []
        if os.path.exists(path):
            root = ET.parse(path).getroot()
            rows = [
                {cell.get("focc", ""): (cell.text or "").strip() for cell in row.findall("Cell")}
                for row in root.findall("Row")
            ]
        _TABLES[name] = rows
    return _TABLES[name]


def strings(lang: str) -> dict[str, str]:
    """Egy nyelv összes db.*.xml és gui.*.xml szövege (gyorsítótárazva)."""
    if lang not in _LANG:
        texts: dict[str, str] = {}
        for path in sorted(glob.glob(os.path.join(LANG_DIR, lang, "*.xml"))):
            name = os.path.basename(path)
            if not (name.startswith("db.") or name.startswith("gui.")):
                continue
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError:
                continue
            for category in root:
                for item in category.findall("item"):
                    key = item.get("name")
                    text = (item.text or "").strip()
                    if key and text and not text.startswith("Localize:"):
                        texts.setdefault(key, text)
        _LANG[lang] = texts
    return _LANG[lang]


def loc(key: str) -> str:
    """Lokalizált szöveg: magyar, ha nincs, angol (ha egyik sincs: üres)."""
    if not key:
        return ""
    return strings("hu").get(key) or strings("en").get(key) or ""


def load_progressions() -> dict[int, dict[str, float]]:
    """Szint -> {faktor-azonosító: érték} a progressions.ert alapján (1. szint = 1.0)."""
    global _PROGRESSIONS
    if _PROGRESSIONS is None:
        data: dict[int, dict[str, float]] = {}
        for row in table("progressions"):
            try:
                level = int(float(row.get("LEVL", "") or 0))
            except ValueError:
                continue
            if level <= 0:
                continue
            factors: dict[str, float] = {}
            for column, key in PROGRESSION_COLUMNS.items():
                try:
                    factors[key] = float(row.get(column, "") or 1.0)
                except ValueError:
                    factors[key] = 1.0
            data[level] = factors
        _PROGRESSIONS = data
    return _PROGRESSIONS


def progression_factor(level: int, factor_key: str) -> float:
    """Egy faktor értéke a megadott szinten (hiányzó szint: legközelebbi)."""
    data = load_progressions()
    if not data or not factor_key:
        return 1.0
    level = max(1, int(level))
    row = data.get(level)
    if row is None:
        nearest = min(data, key=lambda candidate: (abs(candidate - level), candidate))
        row = data[nearest]
    return max(0.0, float(row.get(factor_key, 1.0)))


def class_health_factors() -> dict[str, float]:
    """Kaszt -> UseClassHitpoints szorzó (player.ert CHPF oszlopa)."""
    global _CLASS_HEALTH
    if _CLASS_HEALTH is None:
        factors: dict[str, float] = {}
        for row in table("player"):
            char_class = (row.get("CHCL", "") or "").strip().lower()
            if not char_class:
                continue
            try:
                factors[char_class] = float(row.get("CHPF", "") or 1.0)
            except ValueError:
                factors[char_class] = 1.0
        _CLASS_HEALTH = factors
    return _CLASS_HEALTH


def format_number(value: float) -> str:
    """Emberi számformátum: 12345.5 -> „12 346”, 1240.4 -> „1240”, 0.484 -> „0,48”
    (a magyar helyesírás szerint a négyjegyű számok nem kapnak ezres elválasztót;
    nagyon kicsi értékeknél – pl. „támadási sebesség” 0,0016 – több tizedesjegy)."""
    if abs(value) >= 100:
        rounded = round(value)
        return f"{rounded:,}".replace(",", _NBSP) if abs(rounded) >= 10000 else str(rounded)
    if value == int(value):
        return str(int(value))
    magnitude = abs(value)
    decimals = 4 if magnitude < 0.01 else 3 if magnitude < 0.1 else 2
    return f"{value:.{decimals}f}".rstrip("0").rstrip(".").replace(".", ",")


def format_percent(fraction: float, decimals: int | None = None) -> str:
    """Tört -> százalék szöveg (0.284 -> „28,4%”, 0.00005 -> „0,005%”).

    `decimals` nélkül a nagyságrendhez igazítjuk a tizedesjegyeket, hogy a
    nagyon kicsi értékek (pl. ékkövek ezrelék-közeli bónuszai) ne kereklődjenek
    nullára.
    """
    value = fraction * 100
    if decimals is None:
        magnitude = abs(value)
        if magnitude == 0 or magnitude >= 0.1:
            decimals = 2
        elif magnitude >= 0.01:
            decimals = 3
        else:
            decimals = 4
    rounded = round(value, decimals)
    if rounded == int(rounded):
        return f"{int(rounded)}%"
    return f"{rounded:.{decimals}f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


# ---------------------------------------------------------------------------
# Effekt-bejegyzések értelmezése
# ---------------------------------------------------------------------------


def _stat_key(stat: str) -> str:
    return STAT_LABELS.get(stat, (stat, ""))[0]


def _default_factor(stat: str, operation: str, lowered_scopes: set[str]) -> str:
    """Ha a kliens nem nevez meg faktort, a stat és művelet alapján kitaláljuk."""
    suffix = "rel" if operation == "relative" else "abs"
    key = _stat_key(stat)
    if key in ("item_damage", "damage"):
        return f"damage_{suffix}"
    if key in ("item_armor", "armor"):
        return f"armor_{suffix}"
    if key in ("item_health", "health"):
        return f"health_{suffix}"
    if key in ("item_resistance", "resistance") or key.startswith("resistance_"):
        return f"resistance_{suffix}"
    if key in ("item_critical", "critical"):
        return f"critical_{suffix}"
    if key in ("item_block", "block"):
        return f"block_{suffix}"
    if key in ("item_speed", "speed"):
        return f"attackspeed_{suffix}" if "skills" in lowered_scopes else f"movement_{suffix}"
    if key == "resource":
        return f"resource_{suffix}"
    return ""


def parse_stat_entry(entry: str, *, force_scaled: bool = False) -> dict | None:
    """`Stat:érték[,művelet][,hatókör…][#megjegyzés]` -> effekt-leírás.

    Visszatérés: {stat, key, op, value:[lo,hi], scope:[…], scopeRaw:[…],
    factor, scaled, hpClass, label} vagy None, ha nem numerikus stat.
    """
    stat, separator, rest = (entry or "").partition(":")
    stat = stat.strip()
    if not separator or not stat:
        return None
    if "#" in rest:
        body, _, label = rest.rpartition("#")
    else:
        body, label = rest, ""
    tokens = [token.strip() for token in body.split(",")]
    if not tokens or not tokens[0]:
        return None
    numbers: list[float] = []
    for token in tokens[0].split("|"):
        token = token.strip()
        if not token:
            continue
        try:
            numbers.append(float(token))
        except ValueError:
            return None
    if not numbers:
        return None
    operation = "absolute"
    if len(tokens) > 1:
        candidate = tokens[1].split("&", 1)[0].strip().lower()
        if candidate in ("absolute", "relative"):
            operation = candidate
    scopes = [token for token in tokens[2:] if token]
    lowered = {scope.split("#", 1)[0].strip().lower() for scope in scopes}
    level_mod = "levelmodifier" in lowered
    hp_class = "useclasshitpoints" in lowered
    factor_key = ""
    for scope in scopes:
        raw_scope = scope.split("#", 1)[0].strip()
        if raw_scope in FACTOR_NAMES:
            factor_key = FACTOR_NAMES[raw_scope]
            break
    scaled = level_mod or force_scaled
    if not factor_key and scaled:
        factor_key = _default_factor(stat, operation, lowered)
    if not scaled:
        factor_key = ""
    scope_labels: list[str] = []
    for scope in scopes:
        raw_scope = scope.split("#", 1)[0].strip()
        if not raw_scope or raw_scope in FACTOR_NAMES or raw_scope.lower() in FLAG_TOKENS:
            continue
        if raw_scope in ("Min", "Max"):
            continue
        if raw_scope in SCOPE_LABELS and SCOPE_LABELS[raw_scope] not in scope_labels:
            scope_labels.append(SCOPE_LABELS[raw_scope])
    low, high = (min(numbers), max(numbers)) if len(numbers) > 1 else (numbers[0], numbers[0])
    return {
        "stat": stat,
        "key": _stat_key(stat),
        "op": operation,
        "value": [low, high],
        "scope": scope_labels,
        "scopeRaw": [scope.split("#", 1)[0].strip() for scope in scopes],
        "factor": factor_key,
        "scaled": bool(factor_key),
        "hpClass": hp_class,
        "label": label.strip() if label else "",
    }



def stat_value_at(effect: dict, level: int = 1, class_factor: float = 1.0) -> tuple[float, float]:
    """Egy stat-effekt értéktartománya a megadott tárgy-szinten."""
    low, high = effect["value"]
    if effect.get("factor"):
        multiplier = progression_factor(level, effect["factor"])
        low *= multiplier
        high *= multiplier
    if effect.get("hpClass") and class_factor != 1.0:
        low *= class_factor
        high *= class_factor
    return low, high


def stat_label(key: str) -> str:
    """Az egyszerű stat-azonosító magyar felirata."""
    for _raw, (simple, label) in STAT_LABELS.items():
        if simple == key:
            return label
    return key


def effect_label(effect: dict) -> str:
    """Egy effekt megjelenő címkéje (a hatókörök alapján pontosítva)."""
    key = effect.get("key", "")
    scopes = effect.get("scope") or []
    if key in ("resistance", "item_resistance"):
        if scopes == ["fizikai"]:
            return "Védelmi érték"
        if scopes:
            return f"Ellenállás ({', '.join(scopes)})"
        return "Ellenállás"
    if key in ("speed", "item_speed"):
        if "mozgás" in scopes:
            return "Mozgási sebesség"
        if "képességek" in scopes:
            return "Támadási sebesség"
        return "Sebesség"
    return stat_label(key)


def format_stat_value(effect: dict, level: int | None = None) -> str:
    """Egy stat-effekt értéke szövegként (relatív: %; abszolút: szám)."""
    low, high = stat_value_at(effect, level or 1)
    sign = "+" if (low >= 0 and high >= 0) else ""
    if effect.get("op") == "relative":
        low_text = format_percent(low)
        high_text = format_percent(high)
    else:
        low_text = format_number(low)
        high_text = format_number(high)
    if low_text == high_text:
        return f"{sign}{low_text}"
    return f"{sign}{low_text}–{high_text}"


def format_stat_line(effect: dict, level: int | None = None) -> str:
    """Egy stat-effekt teljes magyar sora: „Sebzés: +2 859”."""
    label = effect_label(effect)
    key = effect.get("key", "")
    scopes = effect.get("scope") or []
    # az ellenállás/„fizikai” és a sebesség hatókörét a címke már tartalmazza
    drop_scope = key in ("resistance", "item_resistance", "speed", "item_speed")
    scope = f" ({', '.join(scopes)})" if scopes and not drop_scope else ""
    value = format_stat_value(effect, level)
    suffix = " – szinttől függő" if effect.get("scaled") and level is None else ""
    return f"{label}{scope}: {value}{suffix}"


# ---------------------------------------------------------------------------
# Szett-effektek (itemset.ert MODI) szöveges leírása
# ---------------------------------------------------------------------------

# Azok a stat-típusok, amelyeket általános (kliens-szöveg nélküli) sorrá
# alakítunk; a többi (ActorVariable, SkillSequence, belső triggerek) csak
# akkor jelenik meg, ha a `#megjegyzés` kulcshoz tartozik leírás.
GENERIC_STATS = {
    "Damage",
    "Armor",
    "Resistance",
    "CriticalValue",
    "Critical",
    "MaxHealthPoints",
    "HealthPoints",
    "MaxSkillResource",
    "Speed",
    "BlockValue",
    "Block",
    "HealthGlobeBonus",
    "AdditionalSkillCost",
    "IgnoreSkillCost",
    "DamageFactorPvE",
    "DamageFactorPvP",
    "LifeLeech",
    "DamageReflection",
    "HealthPointsRegeneration",
    "SkillResourceRegeneration",
}

STATUS_KINDS = ("actorstatuseffect", "skillstatuseffect")

# A szett-bónuszok szintfüggő értékeinek referencia-szintje (a szetteknek
# nincs saját szintjük; a kliens a játékos szintjén számol).
SET_REFERENCE_LEVEL = 100


def normalize_game_text(text: str) -> str:
    """Kliens szöveg: backslash+n -> sortörés, többszörös szóköz összevonása."""
    value = (text or "").replace(_BACKSLASH_N, _NEWLINE)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(_NEWLINE + r"{3,}", _NEWLINE * 2, value)
    return value.strip()


def _skill_name(token: str) -> str:
    """Képesség-/csoport-token lokalizált neve (ha van)."""
    if not token:
        return ""
    for key in (f"{token}Title", f"{token}_defaultTitle", f"{token}_title"):
        text = loc(key)
        if text:
            return text
    return ""


def _fill_placeholders(
    text: str,
    *,
    skill_tokens: list[str] | None = None,
    effect: dict | None = None,
) -> str:
    """`{0:s:skillname}` / `{0:s:value}` / `{N:s}` helyek kitöltése, a többi „…” lesz.

    A `{N:s}` (indexszámos, típus nélküli) helyőrzők az effekt értékét kapják
    (az ékkövek leírásaiban, pl. `{5:s}%-kal csökkenti…`); relációnál százalék
    (ha a szövegben közvetlenül `%` követi, `%` nélkül), abszolútnál szám.
    """
    skill = ""
    for token in list(skill_tokens or []):
        skill = _skill_name(token)
        if skill:
            break

    def value_text(match: re.Match) -> str:
        if effect is None:
            return "…"
        low, _high = effect["value"]
        scopes = {str(scope).lower() for scope in effect.get("scopeRaw") or []}
        if effect.get("op") == "relative" or "forceshowaspercentage" in scopes:
            if text[match.end() : match.end() + 1] == "%":
                return format_percent(abs(low)).rstrip("%")
            return format_percent(abs(low))
        return format_number(abs(low))

    def replace(match: re.Match) -> str:
        token = match.group(1).lower()
        if "skillname" in token:
            return skill or "a képesség"
        if token.endswith((":value", ":damage", ":number")) or re.fullmatch(r"\d+:s", token):
            return value_text(match)
        return "…"

    return re.sub(r"\{([^}]*)\}", replace, text)


def describe_status_entry(kind: str, value: str) -> str:
    """`addAE,effekt,…#megjegyzés` -> „Név: leírás” (vagy üres, ha belső)."""
    if "#" in value:
        body, _, label = value.rpartition("#")
    else:
        body, label = value, ""
    tokens = [token.strip() for token in body.split(",")]
    if not tokens:
        return ""
    if kind.lower() == "actorstatuseffect":
        skill_token = ""
        effect_id = tokens[1] if len(tokens) > 1 else ""
    else:
        skill_token = tokens[1] if len(tokens) > 1 else ""
        effect_id = tokens[2] if len(tokens) > 2 else ""
    label = label.strip()
    description = ""
    for key in ([label] if label and label != "~" else []) + [effect_id]:
        description = loc(key)
        if description:
            break
    if not description:
        return ""
    description = normalize_game_text(
        _fill_placeholders(description, skill_tokens=[skill_token] if skill_token else [])
    )
    name = loc(f"{effect_id}Title") if effect_id else ""
    if name and name != description:
        return f"{name}: {description}"
    return description


def describe_talent_entry(value: str) -> str:
    """`TalentLevelBonus:5,talent_id,…` -> „Talent neve: +5 szint”."""
    tokens = [token.strip() for token in value.split(",")]
    if len(tokens) < 2:
        return ""
    level = tokens[0]
    talent_id = tokens[1]
    name = loc(f"{talent_id}Title")
    if not name:
        for row in table("skilltalent"):
            if row.get("IDEN") == talent_id:
                name = _skill_name(row.get("SGID", ""))
                break
    name = name or talent_id
    try:
        level_text = f"+{int(float(level))} szint"
    except ValueError:
        level_text = f"{level} szint"
    return f"{name} talent: {level_text}"


def describe_set_entry(entry: str) -> str:
    """Egy szett-effekt bejegyzés magyar sora (üres, ha nem megjeleníthető)."""
    kind, separator, value = (entry or "").partition(":")
    kind = kind.strip()
    if not separator or not kind:
        return ""
    lowered = kind.lower()
    if lowered in STATUS_KINDS:
        return describe_status_entry(kind, value)
    if lowered == "talentlevelbonus":
        return describe_talent_entry(value)
    if lowered == "localize":
        key = value.lstrip("#").strip()
        return normalize_game_text(loc(key)) if key else ""
    parsed = parse_stat_entry(entry)
    if parsed is None:
        return ""
    label = parsed.get("label", "")
    if label and label != "~":
        text = loc(label)
        if not text:
            return ""
        return normalize_game_text(
            _fill_placeholders(text, skill_tokens=parsed.get("scopeRaw") or [], effect=parsed)
        )
    if label == "~":
        return ""
    if parsed["stat"] not in GENERIC_STATS:
        return ""
    # a szinttől függő értékeket a referencia-szinten mutatjuk
    level = SET_REFERENCE_LEVEL if parsed.get("scaled") else None
    return format_stat_line(parsed, level=level)


def parse_set_members(stpa: str) -> list[list[str]]:
    """Szett-darabok az `itemset.ert` `STPA` mezőjéből.

    A `;` a darabokat (helyeket) választja el, a `|` ugyanazon darab
    változatait (pl. a Templomőrök szívének tűz/jég/víz/élet/halál változata,
    vagy a Dűnék ékszereinek 01–04 változata). Visszatérés: csoportok listája,
    csoporton belül a változatok azonosítóival.
    """
    groups: list[list[str]] = []
    for raw_group in (stpa or "").split(";"):
        variants = [token.strip() for token in raw_group.split("|") if token.strip()]
        if variants:
            groups.append(variants)
    return groups


def fallback_set_name(set_id: str) -> str:
    """Lokalizált cím nélküli szett olvasható neve az azonosítójából.

    Pl. `set_all_rings` -> „All rings” (a kliensben nincs `set_all_ringsTitle`).
    """
    name = re.sub(r"^(?:pr)?set_", "", (set_id or "").strip())
    label = name.replace("_", " ").strip()
    return label[:1].upper() + label[1:] if label else (set_id or "")


# A kliens az `UniqueModifier` `Item*` attribútumait a tárgy szintjével
# skálázza (a szerver `_SCALED_ITEM_ATTRIBUTES` szabálya); a többi UNMO-stat fix.
SCALED_MODIFIER_STATS = frozenset({
    "ItemDamage",
    "ItemCriticalValue",
    "ItemArmor",
    "ItemResistance",
    "ItemHealthPoints",
    "ItemBlockValue",
    "ItemSpeed",
})


def describe_item_modifiers(
    unmo: str, *, scale_item_stats: bool = False
) -> tuple[list[dict], list[str]]:
    """Egy tárgy `UNMO` (UniqueModifier) mezőjének értelmezése.

    Visszatérés: (stats, lines)
      stats: [parse_stat_entry, …] – a numerikus, felirattal le nem fedett
             stat-módosítók (az „alapértékekhez”/további tulajdonságokhoz);
      lines: [magyar szövegsor, …] – a lokalizált leírások (`#megjegyzés`
             szövegek, állapothatások, `Localize`, talent-szintek).

    A `#~` jelölésű (rejtett) bejegyzések kimaradnak; a felirat nélküli vagy
    ismeretlen feliratú numerikus statok a `stats` listába kerülnek, ha a
    stat-típus ismert (`STAT_LABELS`).
    """
    stats: list[dict] = []
    lines: list[str] = []
    for entry in (unmo or "").split(";"):
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        kind, _, value = entry.partition(":")
        lowered = kind.strip().lower()
        if lowered in STATUS_KINDS:
            line = describe_status_entry(kind, value)
            if line and line not in lines:
                lines.append(line)
            continue
        if lowered == "talentlevelbonus":
            line = describe_talent_entry(value)
            if line and line not in lines:
                lines.append(line)
            continue
        if lowered == "localize":
            key = value.lstrip("#").strip()
            line = normalize_game_text(loc(key)) if key else ""
            if line and line not in lines:
                lines.append(line)
            continue
        parsed = parse_stat_entry(entry)
        if parsed is None:
            continue
        label = parsed.get("label", "")
        if label == "~":
            continue
        if label:
            text = loc(label)
            if text:
                line = normalize_game_text(
                    _fill_placeholders(
                        text, skill_tokens=parsed.get("scopeRaw") or [], effect=parsed
                    )
                )
                if line and line not in lines:
                    lines.append(line)
                continue
        if parsed["stat"] not in STAT_LABELS:
            continue
        if scale_item_stats and parsed["stat"] in SCALED_MODIFIER_STATS:
            scaled = parse_stat_entry(entry, force_scaled=True)
            if scaled is not None:
                parsed = scaled
        stats.append(parsed)
    return stats, lines


def parse_set_modi(modi: str) -> list[tuple[int, list[str]]]:
    """`MODI` -> [(darabszám, [nyers bejegyzés, …]), …] darabszám szerint."""
    tiers: list[tuple[int, list[str]]] = []
    for raw_part in (modi or "").split("|"):
        part = raw_part.strip()
        if not part:
            continue
        match = re.match(r"^(\d+)\)(.*)$", part)
        if not match:
            continue
        count = int(match.group(1))
        entries = [entry.strip() for entry in match.group(2).split(";") if entry.strip()]
        if entries:
            tiers.append((count, entries))
    tiers.sort(key=lambda item: item[0])
    return tiers


def set_effect_tiers(modi: str) -> list[dict]:
    """`MODI` -> [{"tier": darabszám, "lines": [magyar sor, …], "scaled": bool}, …].

    A `scaled` jelzi, hogy a tier tartalmaz-e szinttől függő (LevelModifier)
    értéket – ilyenkor a sorok a referencia-szinten (100) vannak kiszámolva.
    """
    result: list[dict] = []
    for count, entries in parse_set_modi(modi):
        lines: list[str] = []
        scaled = False
        for entry in entries:
            if "levelmodifier" in entry.lower():
                scaled = True
            line = describe_set_entry(entry)
            if line and line not in lines:
                lines.append(line)
        if lines:
            result.append({"tier": count, "lines": lines, "scaled": scaled})
    return result


def describe_set_modi(modi: str) -> list[tuple[int, list[str]]]:
    """`MODI` -> [(darabszám, [magyar effekt-sor, …]), …] (ismétlődés nélkül)."""
    return [(tier["tier"], tier["lines"]) for tier in set_effect_tiers(modi)]


# ---------------------------------------------------------------------------
# Tárgy-alapértékek (enchantment*.ert sablonok feloldása)
# ---------------------------------------------------------------------------


def load_enchantments() -> dict[str, dict]:
    """Minden enchantment-sablon (base + item + gem + legacy) értelmezve.

    Visszatérés: {IDEN: {"effects": [parse_stat_entry, …], "scaling": "…"}}
    A `scaling` a kliens SCMO mezője: Absolute / Relative / NoScaling.
    """
    global _ENCHANTMENTS
    if _ENCHANTMENTS is not None:
        return _ENCHANTMENTS
    rows: dict[str, dict[str, str]] = {}
    for name in ("enchantment", "enchantment_gem", "enchantment_legacy"):
        for row in table(name):
            iden = row.get("IDEN", "")
            if iden and iden not in rows:
                rows[iden] = row
    result: dict[str, dict] = {}
    for iden, row in rows.items():
        scaling = (row.get("SCMO", "") or "").strip()
        force_scaled = scaling in ("Absolute", "Relative")
        effects: list[dict] = []
        for entry in (row.get("MODI", "") or "").split(";"):
            entry = entry.strip()
            if not entry:
                continue
            parsed = parse_stat_entry(entry, force_scaled=force_scaled)
            if parsed is not None:
                effects.append(parsed)
        if effects:
            result[iden] = {"effects": effects, "scaling": scaling}
    _ENCHANTMENTS = result
    return result


def _merge_effects(effects: list[dict]) -> list[dict]:
    """Azonos statú bejegyzések összevonása (a kliens többször is felsorolhatja
    ugyanazt a sablont – ilyenkor a stat-többszörösen adódik hozzá)."""
    merged: dict[tuple, dict] = {}
    order: list[tuple] = []
    for effect in effects:
        key = (
            effect["key"],
            effect["op"],
            tuple(effect.get("scope") or []),
            effect.get("factor", ""),
            bool(effect.get("hpClass")),
        )
        if key not in merged:
            entry = dict(effect)
            entry["value"] = list(effect["value"])
            merged[key] = entry
            order.append(key)
        else:
            merged[key]["value"][0] += effect["value"][0]
            merged[key]["value"][1] += effect["value"][1]
    return [merged[key] for key in order]


def resolve_item_stats(base_tokens: str, ench_tokens: str) -> tuple[list[dict], list[dict]]:
    """Egy tárgy `BAES` (alapértékek) és `ENCH` (további tulajdonságok) mezője.

    A `BAES` sablonok abszolút alapértékeket adnak (a kliens a tárgy szintjén
    skálázza őket); az `ENCH` relatív, százalékos bónuszok. A `|`-t tartalmazó
    (legacyfix) bejegyzéseket kihagyjuk – ezeket a játék stat-motorja nem
    használja. Az azonos statú bejegyzések összeadódnak (a kliens néha
    ugyanazt a sablont többször sorolja fel).

    Visszatérés: (base_effects, ench_effects) – `parse_stat_entry` elemek.
    """
    enchantments = load_enchantments()
    base: list[dict] = []
    for token in (base_tokens or "").split(";"):
        template = enchantments.get(token.strip())
        if not template:
            continue
        for effect in template["effects"]:
            base.append(dict(effect))
    ench: list[dict] = []
    for token in (ench_tokens or "").split(";"):
        token = token.strip()
        if not token or "|" in token:
            continue
        template = enchantments.get(token)
        if not template:
            continue
        for effect in template["effects"]:
            if effect["op"] != "relative":
                continue
            ench.append(dict(effect))
    return _merge_effects(base), _merge_effects(ench)


def compact_effect(effect: dict, class_factor: float = 1.0) -> dict:
    """Egy stat-effekt tömör JSON-alakja (a weboldal adatfájljaihoz)."""
    low, high = effect["value"]
    if effect.get("hpClass") and class_factor != 1.0:
        low *= class_factor
        high *= class_factor
    entry: dict = {"k": effect["key"], "op": "rel" if effect["op"] == "relative" else "abs"}
    if low == high:
        entry["v"] = round(low, 6)
    else:
        entry["v"] = [round(low, 6), round(high, 6)]
    if effect.get("factor"):
        entry["f"] = effect["factor"]
    if effect.get("hpClass"):
        entry["hp"] = 1
    if effect.get("scope"):
        entry["sc"] = list(effect["scope"])
    return entry


def summarize_base_stats(entries: list[dict], level: int, stat_labels: dict[str, str]) -> str:
    """A hover-kártya alapérték-sora a tömör (compact) effekt-listából."""
    if not entries:
        return ""
    parts: list[str] = []
    for entry in entries[:4]:
        key = entry.get("k", "")
        scopes = entry.get("sc") or []
        label = stat_labels.get(key, key)
        if key in ("item_resistance", "resistance"):
            if scopes == ["fizikai"]:
                label = "Védelmi érték"
            elif scopes:
                label = f"Ellenállás ({', '.join(scopes)})"
        elif key in ("item_speed", "speed"):
            if "mozgás" in scopes:
                label = "Mozgási sebesség"
            elif "képességek" in scopes:
                label = "Támadási sebesség"
        elif scopes:
            label = f"{label} ({', '.join(scopes)})"
        raw = entry.get("v", 0)
        low, high = (raw[0], raw[1]) if isinstance(raw, list) else (raw, raw)
        factor = entry.get("f")
        if factor:
            multiplier = progression_factor(level, factor)
            low *= multiplier
            high *= multiplier
        if entry.get("op") == "rel":
            low_text = format_percent(low)
            high_text = format_percent(high)
        else:
            low_text = format_number(low)
            high_text = format_number(high)
        sign = "+" if (low >= 0 and high >= 0) else ""
        value = f"{sign}{low_text}" if low_text == high_text else f"{sign}{low_text}–{high_text}"
        parts.append(f"{label} {value}")
    scaled = any(entry.get("f") for entry in entries[:4])
    prefix = f"Alapértékek ({level}. szinten)" if scaled else "Alapértékek"
    return f"{prefix}: " + " · ".join(parts)


def summarize_set_effects(effects: list[dict]) -> str:
    """A hover-kártya szett-effekt sora (darabszám szerint, rövidítve)."""
    if not effects:
        return ""
    parts = []
    for tier in effects:
        lines = "; ".join(line.replace(_NEWLINE, " ") for line in tier.get("lines", []))
        parts.append(f"{tier.get('tier')} db: {lines}")
    text = " · ".join(parts)
    return text if len(text) <= 240 else text[:237].rstrip() + "…"

