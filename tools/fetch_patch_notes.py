#!/usr/bin/env python3
"""Hivatalos patchnotes és karbantartási bejegyzések a fórumról.

Forrás: https://board-en.drakensang.com/forums/patchnotes-and-maintenance.119/

A fórum „Patch Notes and Maintenance” szekciójából letölti az utolsó N év (alapból 3)
bejegyzéseit (patchnotes, tartalmi frissítések, karbantartások), az első bejegyzést
Markdownná alakítja, és eltárolja:

    public/data/frissitesek/forum.json
      { generated, source, years, total,
        threads: [ { slug, title, date, kind, version, url, body } ] }

A magyar fordítások a `tools/patch_translations.json` fájlban vannak (slug -> {title,
description, body}); a `tools/build_patch_pages.py` ezekből készíti a Frissítések
oldalakat (ha egy bejegyzéshez még nincs fordítás, az angol szöveg jelenik meg).

Használat:
    python tools/fetch_patch_notes.py              # utolsó 3 év
    python tools/fetch_patch_notes.py --years 5
    python tools/fetch_patch_notes.py --since 2024-01-01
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
import urllib.request
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_class_data import stable_generated  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "public", "data", "frissitesek")
FORUM_URL = "https://board-en.drakensang.com/forums/patchnotes-and-maintenance.119/"
BASE_URL = "https://board-en.drakensang.com/"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120 Safari/537.36"
)
MONTH_ABBR = {
    name: index
    for index, name in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        1,
    )
}


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=45) as response:
        data = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data.decode("utf-8", "replace")


def parse_date(text: str) -> dt.date | None:
    """„Nov 28, 2026 at 8:31 PM” -> date(2026, 11, 28)."""
    match = re.search(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", text or "")
    if not match:
        return None
    month = MONTH_ABBR.get(match.group(1))
    if not month:
        return None
    return dt.date(int(match.group(3)), month, int(match.group(2)))


def list_threads() -> list[dict]:
    """A szekció összes témája (cím, link, dátum) – az összes találati oldalról."""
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


def thread_slug(href: str) -> str:
    """„threads/release-261-patchnote.88679/” -> „release-261-patchnote”."""
    match = re.match(r"threads/(.+?)\.(\d+)/?$", href.strip())
    return match.group(1) if match else re.sub(r"[^a-z0-9]+", "-", href.lower()).strip("-")


def thread_kind(title: str) -> str:
    if re.search(r"maintenance", title, re.I):
        return "maintenance"
    if re.search(r"patch|hotfix|changelog", title, re.I):
        return "patch"
    if re.search(r"release", title, re.I):
        return "release"
    return "content"


def thread_version(title: str) -> str:
    """A címből kiolvasott kiadás-szám (pl. „Release 261 …” -> „261”)."""
    match = re.search(r"release\s+r?(\d{3})", title, re.I)
    if match:
        return match.group(1)
    match = re.search(r"patch\s+(\d{3})", title, re.I)
    return match.group(1) if match else ""


class MarkdownConverter(HTMLParser):
    """Az első bejegyzés HTML-jéből egyszerű Markdown (bekezdések, listák, linkek)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.lists: list[list] = []
        self.links: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        if tag == "br":
            self.parts.append("\n")
        elif tag in ("b", "strong"):
            self.parts.append("**")
        elif tag in ("i", "em"):
            self.parts.append("*")
        elif tag == "a":
            href = attributes.get("href", "")
            if href.startswith("/"):
                href = BASE_URL + href.lstrip("/")
            self.links.append(href)
            self.parts.append("[")
        elif tag == "img":
            src = attributes.get("src", "")
            if src.startswith("/"):
                src = BASE_URL + src.lstrip("/")
            self.parts.append(f"![]({src})")
        elif tag in ("ul", "ol"):
            self.lists.append([tag, 0])
        elif tag == "li":
            depth = max(0, len(self.lists) - 1)
            marker = "- "
            if self.lists and self.lists[-1][0] == "ol":
                self.lists[-1][1] += 1
                marker = f"{self.lists[-1][1]}. "
            self.parts.append("\n" + "  " * depth + marker)
        elif tag in ("p", "div", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if tag in ("b", "strong"):
            self.parts.append("**")
        elif tag in ("i", "em"):
            self.parts.append("*")
        elif tag == "a":
            href = self.links.pop() if self.links else ""
            self.parts.append(f"]({href})" if href else "]")
        elif tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            self.parts.append("\n")
        elif tag in ("p", "div", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        text = data.replace("\xa0", " ").replace("\u200b", "").replace("\u200e", "")
        self.parts.append(text)


def post_to_markdown(fragment: str) -> str:
    """A bejegyzés HTML-töredékéből olvasható Markdown."""
    converter = MarkdownConverter()
    converter.feed(fragment)
    converter.close()
    text = "".join(converter.parts).replace("\r", "")
    lines: list[str] = []
    pending_bold = False
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if line == "**":
            # A <b> belsejében lévő sortörés miatt magában álló jelölő: a következő
            # sor elejére kerül, hogy a félkövér rész ott nyíljon (és záródjon).
            pending_bold = True
            continue
        if pending_bold and line:
            line = "**" + line
            pending_bold = False
        if line in ("*", "[]", "![]"):
            continue
        lines.append(line)
    result: list[str] = []
    blank = 0
    for line in lines:
        if not line:
            blank += 1
            if blank <= 1 and result:
                result.append("")
            continue
        blank = 0
        result.append(line)
    return "\n".join(result).strip()


def fetch_thread(thread: dict) -> dict | None:
    """Egy téma első bejegyzésének letöltése és Markdownná alakítása."""
    html = fetch(BASE_URL + thread["href"])
    match = re.search(r'<blockquote class="messageText[^"]*">(.*?)</blockquote>', html, re.S)
    if not match:
        return None
    body = post_to_markdown(match.group(1))
    if not body:
        return None
    date = parse_date(thread["date"])
    return {
        "slug": thread_slug(thread["href"]),
        "title": thread["title"],
        "date": date.isoformat() if date else "",
        "kind": thread_kind(thread["title"]),
        "version": thread_version(thread["title"]),
        "url": BASE_URL + thread["href"],
        "body": body,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--years", type=int, default=3, help="hány évre visszamenőleg (alapértelmezés: 3)")
    parser.add_argument("--since", default="", help="kezdődátum (ÉÉÉÉ-HH-NN); felülírja a --years-t")
    parser.add_argument("--delay", type=float, default=0.3, help="várakozás a kérések között (mp)")
    args = parser.parse_args()

    if args.since:
        cutoff = dt.date.fromisoformat(args.since)
    else:
        cutoff = dt.date.today() - dt.timedelta(days=365 * args.years + args.years // 4)

    print("Fórum-témák letöltése (Patch Notes and Maintenance)…")
    threads = list_threads()
    selected = []
    for thread in threads:
        date = parse_date(thread["date"])
        if date and date >= cutoff:
            selected.append(thread)
    print(f"  {len(threads)} téma, ebből {len(selected)} a {cutoff} utáni")

    records: list[dict] = []
    for index, thread in enumerate(selected, 1):
        try:
            record = fetch_thread(thread)
        except Exception as exc:
            print(f"  !! {thread['title']}: {exc}")
            continue
        if record:
            records.append(record)
            print(
                f"  [{index}/{len(selected)}] {record['date']} {record['kind']:11} "
                f"{record['title'][:60]} ({len(record['body'])} kar.)"
            )
        time.sleep(args.delay)

    records.sort(key=lambda item: (item["date"], item["slug"]), reverse=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "forum.json")
    payload = {
        "generated": dt.date.today().isoformat(),
        "source": FORUM_URL,
        "years": args.years,
        "total": len(records),
        "threads": records,
    }
    payload = stable_generated(payload, path)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))

    total_chars = sum(len(record["body"]) for record in records)
    print(f"\n== Fórum-frissítések\n  {len(records)} bejegyzés, {total_chars} karakter")
    print(f"kimenet: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

