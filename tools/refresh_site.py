#!/usr/bin/env python3
"""Az oldal frissítése: fórum-naptár és/vagy játék kliens.

Ez az egylépéses belépési pont, ha frissítés érkezik:

  * fórum  – a hivatalos fórum havi esemény-bejelentéseinek letöltése és a
             `public/data/esemenyek/calendar.json` frissítése, valamint a
             „Patch Notes and Maintenance” szekció bejegyzéseinek letöltése,
             magyar fordítása és oldalainak generálása (`public/data/frissitesek/`,
             `src/content/docs/frissitesek/`). Nem igényel játék klienst, ezért a
             GitHub Actions naponta automatikusan is futtatja
             (`.github/workflows/deploy.yml`), és csak változás esetén commitol;
  * bónuszkódok – a dsofun.com bónuszkód-listájának letöltése és a Bónuszkódok
             „Áttekintés” oldal újragenerálása (`public/data/bonuszkodok/`,
             `src/content/docs/bonuszkodok/index.mdx`), szintén kliens nélkül;
  * játék  – a kliens adatainak teljes újraépítése (`update_item_database.py`:
             kinyerés, adatbázisok, eseményoldalak, ikonok);
  * jelentés – mi változott (új események, új időpontok, új oldalak, fájlok);
  * opcionálisan `npm run build`, majd `git commit` és `git push` – a GitHub
    Actions ezután automatikusan publikálja az oldalt.

Használat:
    python tools/refresh_site.py                 # fórum + bónuszkódok + játék (ha van kliens)
    python tools/refresh_site.py --forum         # csak a fórum-naptár (+ patchnotes, bónuszkódok)
    python tools/refresh_site.py --bonuscodes    # csak a bónuszkódok (dsofun.com)
    python tools/refresh_site.py --game          # csak a játék kliens adatai
    python tools/refresh_site.py --build         # + npm run build ellenőrzés
    python tools/refresh_site.py --commit --push # + commit és push (publikáláshoz)
    python tools/refresh_site.py --source "C:\\Users\\...\\Temp\\DSOClient"
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_event_calendar  # noqa: E402
from extract_client_assets import DEFAULT_SOURCE  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CALENDAR_PATH = os.path.join(ROOT, "public", "data", "esemenyek", "calendar.json")
PREVIEW_LIMIT = 12


def load_calendar(path: str = CALENDAR_PATH) -> dict | None:
    """A jelenlegi calendar.json betöltése (összehasonlításhoz)."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def calendar_diff(before: dict | None, after: dict | None) -> dict:
    """A fórum-naptár változásai: új/eltűnt események és időpontok."""
    diff = {
        "new_events": [],
        "removed_events": [],
        "new_occurrences": [],
        "removed_occurrences": [],
        "changed": False,
    }
    old = (before or {}).get("families", {})
    new = (after or {}).get("families", {})
    for key in sorted(set(new) - set(old)):
        diff["new_events"].append(f"+ {new[key]['name']} ({key})")
    for key in sorted(set(old) - set(new)):
        diff["removed_events"].append(f"- {old[key]['name']} ({key})")
    for key in sorted(set(old) & set(new)):
        name = new[key]["name"]
        old_occ = {(item["start"], item["end"]) for item in old[key].get("occurrences", [])}
        new_occ = {(item["start"], item["end"]) for item in new[key].get("occurrences", [])}
        for start, end in sorted(new_occ - old_occ):
            diff["new_occurrences"].append(f"+ {name}: {start} – {end}")
        for start, end in sorted(old_occ - new_occ):
            diff["removed_occurrences"].append(f"- {name}: {start} – {end}")
    diff["changed"] = any(
        diff[key]
        for key in ("new_events", "removed_events", "new_occurrences", "removed_occurrences")
    )
    return diff


def print_lines(title: str, lines: list[str]) -> None:
    if not lines:
        return
    print(f"  {title} ({len(lines)}):")
    for line in lines[:PREVIEW_LIMIT]:
        print(f"    {line}")
    if len(lines) > PREVIEW_LIMIT:
        print(f"    … és még {len(lines) - PREVIEW_LIMIT} további")


def print_calendar_diff(diff: dict) -> bool:
    """A naptár változásainak kiírása; True, ha történt változás."""
    if not diff["changed"]:
        print("  nincs változás – a fórum-naptár naprakész.")
        return False
    print_lines("új esemény", diff["new_events"])
    print_lines("eltűnt esemény", diff["removed_events"])
    print_lines("új időpont", diff["new_occurrences"])
    print_lines("törölt időpont", diff["removed_occurrences"])
    print("  (az „most fut” állapot az oldal buildjekor számolódik az aktuális időből)")
    return True


def refresh_forum() -> dict:
    """A fórum-naptár letöltése és a változások jelentése."""
    print("== Fórum-naptár frissítése (board-en.drakensang.com)")
    before = load_calendar()
    try:
        fetch_event_calendar.build_calendar()
    except Exception as exc:  # hálózati hiba: marad a korábbi calendar.json
        print(f"  !! a fórum-naptár frissítése nem sikerült: {exc}")
        return {"changed": False, "error": True}
    after = load_calendar()
    diff = calendar_diff(before, after)
    print_calendar_diff(diff)
    return diff


def refresh_patchnotes() -> bool:
    """A fórum-frissítések (patchnotes, karbantartás) letöltése, fordítása és oldalai."""
    print("\n== Fórum-frissítések (patchnotes) frissítése")
    env = dict(os.environ)
    env.setdefault("PYTHONUNBUFFERED", "1")
    steps = [
        ("fetch_patch_notes.py", "letöltés", False),
        ("translate_patch_notes.py", "magyar fordítás", False),
        ("build_patch_pages.py", "oldalak generálása", True),
    ]
    ok = True
    for script, label, required in steps:
        cmd = [sys.executable, os.path.join(ROOT, "tools", script)]
        if subprocess.run(cmd, cwd=ROOT, env=env).returncode != 0:
            print(f"  !! {label} ({script}) hibával állt le.")
            if required:
                return False
            ok = False
    return ok


def refresh_bonuscodes() -> bool:
    """A bónuszkódok (dsofun.com) letöltése és az áttekintő oldal generálása."""
    print("\n== Bónuszkódok frissítése (dsofun.com)")
    cmd = [sys.executable, os.path.join(ROOT, "tools", "build_bonus_codes.py")]
    env = dict(os.environ)
    env.setdefault("PYTHONUNBUFFERED", "1")
    if subprocess.run(cmd, cwd=ROOT, env=env).returncode != 0:
        print("  !! a bónuszkódok frissítése nem sikerült (marad a korábbi lista).")
        return False
    return True


def refresh_game(source: str, skip_calendar: bool = False) -> bool:
    """A játék kliens adatainak teljes újraépítése (update_item_database.py)."""
    print("\n== Játék kliens adatainak frissítése")
    cmd = [
        sys.executable,
        os.path.join(ROOT, "tools", "update_item_database.py"),
        "--source",
        source,
    ]
    if skip_calendar:
        cmd.append("--skip-calendar")
    env = dict(os.environ)
    env.setdefault("PYTHONUNBUFFERED", "1")
    return subprocess.run(cmd, cwd=ROOT, env=env).returncode == 0


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def repo_changes() -> dict:
    """A munkakönyvtár változásai a `git status --porcelain` alapján, csoportosítva."""
    result = git("status", "--porcelain")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    groups: dict[str, int] = {}
    added_pages: list[str] = []
    removed_pages: list[str] = []
    added_news: list[str] = []
    for line in lines:
        status = line[:2]
        path = line[3:].strip().strip('"')
        parts = path.split("/")
        if path.startswith("public/data/") and len(parts) >= 3:
            group = f"public/data/{parts[2]}"
        elif path.startswith("public/media/icons"):
            group = "public/media/icons"
        elif path.startswith("src/content/docs/") and len(parts) >= 4:
            group = f"src/content/docs/{parts[3]}"
        elif len(parts) > 1:
            group = "/".join(parts[:2])
        else:
            group = path
        groups[group] = groups.get(group, 0) + 1
        if path.startswith("src/content/docs/eventek/") and path.endswith(".md"):
            name = os.path.splitext(os.path.basename(path))[0]
            if "D" in status:
                removed_pages.append(name)
            else:
                added_pages.append(name)
        elif path.startswith("src/content/docs/frissitesek/") and path.endswith(".md"):
            if "D" not in status:
                added_news.append(os.path.splitext(os.path.basename(path))[0])
    return {
        "total": len(lines),
        "groups": groups,
        "added_pages": sorted(added_pages),
        "removed_pages": sorted(removed_pages),
        "added_news": sorted(added_news),
    }


def print_repo_changes(changes: dict) -> bool:
    """A munkakönyvtár változásainak kiírása; True, ha van változás."""
    if changes["total"] == 0:
        print("  nincs változás – minden naprakész.")
        return False
    print(f"  {changes['total']} érintett fájl:")
    for group, count in sorted(changes["groups"].items(), key=lambda item: (-item[1], item[0])):
        print(f"    {group}: {count}")
    print_lines("új eseményoldal", [f"+ {name}" for name in changes["added_pages"]])
    print_lines("törölt eseményoldal", [f"- {name}" for name in changes["removed_pages"]])
    print_lines("új/ módosult frissítés-oldal", [f"+ {name}" for name in changes["added_news"]])
    return True


def run_build() -> bool:
    print("\n== Az oldal buildjének ellenőrzése (npm run build)")
    return subprocess.run("npm run build", cwd=ROOT, shell=True).returncode == 0


def commit_and_push(message: str, push: bool) -> bool:
    """A változások commitolása (és opcionálisan feltöltése)."""
    print("\n== Git commit")
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("  nincs commitolnivaló.")
        return False
    result = git("commit", "-m", message)
    if result.returncode != 0:
        print("  !! a commit nem sikerült:")
        print((result.stdout + result.stderr).strip()[:600])
        return False
    print(f"  commit: {message}")
    if not push:
        print("  (feltöltés: git push, vagy python tools/refresh_site.py --push)")
        return True
    os.environ.setdefault("GIT_TERMINAL_PROMPT", "0")
    if subprocess.run(["git", "push", "origin", "HEAD"], cwd=ROOT).returncode != 0:
        print("  !! a push nem sikerült.")
        return False
    print("  push kész – a GitHub Actions automatikusan publikálja az oldalt.")
    return True


def main() -> int:
    # A kimenet ne álljon meg olyan karaktereken, amit a konzol kódlapja nem ismer.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--forum", action="store_true", help="csak a fórum-naptár frissítése")
    parser.add_argument("--patchnotes", action="store_true", help="csak a fórum-frissítések (patchnotes) frissítése")
    parser.add_argument("--skip-patchnotes", action="store_true", help="a fórum-frissítések (patchnotes) kihagyása")
    parser.add_argument("--bonuscodes", action="store_true", help="csak a bónuszkódok (dsofun.com) frissítése")
    parser.add_argument("--skip-bonuscodes", action="store_true", help="a bónuszkódok (dsofun.com) kihagyása")
    parser.add_argument("--game", action="store_true", help="csak a játék kliens adatainak frissítése")
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="kliens mappa (bundles_*.nb.* fájlokkal)")
    parser.add_argument("--build", action="store_true", help="az oldal buildjének ellenőrzése (npm run build)")
    parser.add_argument("--commit", action="store_true", help="a változások commitolása")
    parser.add_argument("--push", action="store_true", help="a commit feltöltése (a publikáláshoz)")
    parser.add_argument("--message", default="", help="a commit üzenete (alapértelmezés: automatikus)")
    args = parser.parse_args()

    started = time.time()
    source = os.path.abspath(args.source)
    has_client = os.path.isdir(source)

    explicit = args.forum or args.game or args.patchnotes or args.bonuscodes
    do_forum = args.forum or not explicit
    do_game = args.game or not explicit
    do_patchnotes = args.patchnotes or (do_forum and not args.skip_patchnotes)
    do_bonuscodes = args.bonuscodes or (do_forum and not args.skip_bonuscodes)

    if do_game and not has_client:
        if args.game and not args.forum:
            print(f"kliens mappa nem található: {source}", file=sys.stderr)
            print('Add meg a --source opcióval (pl. --source "%LOCALAPPDATA%\\Temp\\DSOClient").', file=sys.stderr)
            return 1
        print(f"Játék kliens mappa nem található ({source}) – csak a fórum-adatok frissülnek.\n")
        do_game = False

    forum_diff: dict = {"changed": False}
    if do_forum:
        forum_diff = refresh_forum()
    if do_patchnotes:
        refresh_patchnotes()
    if do_bonuscodes:
        refresh_bonuscodes()
    if do_game:
        if not refresh_game(source, skip_calendar=do_forum):
            print("A kliens adatainak frissítése hibával zárult.", file=sys.stderr)
            return 1

    changes = repo_changes()
    print("\n== Változások a repóban")
    print_repo_changes(changes)

    if args.build:
        if not run_build():
            print("A build nem sikerült – nézd meg a fenti hibaüzenetet.", file=sys.stderr)
            return 1
        print("  a build sikeres.")

    if args.commit or args.push:
        parts = []
        if forum_diff.get("changed"):
            bits = []
            if forum_diff["new_events"]:
                bits.append(f"+{len(forum_diff['new_events'])} esemeny")
            if forum_diff["removed_events"]:
                bits.append(f"-{len(forum_diff['removed_events'])} esemeny")
            if forum_diff["new_occurrences"]:
                bits.append(f"+{len(forum_diff['new_occurrences'])} idopont")
            if forum_diff["removed_occurrences"]:
                bits.append(f"-{len(forum_diff['removed_occurrences'])} idopont")
            parts.append("forum-naptar (" + ", ".join(bits) + ")")
        if do_patchnotes:
            parts.append("forum-frissitesek")
        if do_bonuscodes:
            parts.append("bonuszkodok")
        if do_game:
            parts.append("kliens adatok")
        message = args.message or ("Oldal frissitese: " + "; ".join(parts or ["adatok"]))
        commit_and_push(message, push=args.push)
    else:
        print("\nKövetkező lépések:")
        print("  git status; git add -A; git commit -m \"...\"; git push")
        print("  (vagy egy lépésben: python tools/refresh_site.py --commit --push)")

    print(f"\nKész, összesen {time.time() - started:.1f} s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

