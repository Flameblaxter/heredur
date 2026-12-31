#!/usr/bin/env python3
"""Markdown-kivonat a Discord cache-ből (átfogalmazáshoz, olvasáshoz).

A `tools/fetch_discord.py` által mentett nyers üzenetekből csatornánként egy
tömör, olvasható Markdown-fájlt készít a `.discord-cache/digest/` mappába:
    <sorszám>-<slug>.md   (cím, téma, dátumtartomány, üzenetek szerzővel/idővel)

A kivonat **nem** kerül a repóba (a `.discord-cache/` nem verziózott): ez a
munkaanyag, amiből a lényeg átfogalmazva a wiki oldalaira kerül.

Használat:
    python tools/discord_digest.py --list                 # a cache csatornái (méret)
    python tools/discord_digest.py                        # minden csatorna kivonata
    python tools/discord_digest.py --channel hasznos      # csak a találó csatornák
    python tools/discord_digest.py --since 2026-06-01 --max-chars 40000
    python tools/discord_digest.py --channel hasznos --print   # egy csatorna a képernyőre
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_discord import CACHE_DIR, read_json, slug, write_json  # noqa: E402

DIGEST_DIR = os.path.join(CACHE_DIR, "digest")

# A kimenet tetejére kerülő emlékeztető (a wiki szabályokhoz igazodva).
HEADER = (
    "> Munkaanyag a Heredúr Discord szerveréről – nem publikálható szöveg.\n"
    "> A lényeget **át kell fogalmazni** a wiki stílusában (magyar, tárgyilagos,\n"
    "> saját megfogalmazás; a linkek `[[targy:ID]]` stb.).\n"
    "> Szerző/idő csak a forrás követéséhez van feltüntetve.\n"
)


def message_lines(message: dict, max_chars: int = 0) -> list[str]:
    """Egy üzenet Markdown-sorai (időpont, szerző, szöveg, mellékletek)."""
    stamp = (message.get("ts") or "")[:16].replace("T", " ")
    author = message.get("author") or "?"
    if message.get("bot"):
        author += " [bot]"
    text = (message.get("content") or "").strip()
    if max_chars and len(text) > max_chars:
        text = text[:max_chars].rstrip() + " …"
    lines: list[str] = []
    head = f"**{stamp} · {author}**"
    if message.get("reply_to"):
        head += f" *(válasz: {message['reply_to']})*"
    if message.get("pinned"):
        head += " 📌"
    lines.append(head)
    for paragraph in text.splitlines() or [""]:
        lines.append(f"> {paragraph}".rstrip())
    for attach in message.get("attachment") or []:
        kind = attach.get("type") or "fájl"
        lines.append(f"> 📎 {attach.get('name')} ({kind}) – {attach.get('url')}")
    for embed in message.get("embeds") or []:
        title = embed.get("title") or ""
        description = embed.get("description") or ""
        lines.append(f"> 🔗 {title}".rstrip())
        for paragraph in description.splitlines():
            lines.append(f">   {paragraph}".rstrip())
        for field in embed.get("fields") or []:
            lines.append(f">   – {field}")
        if embed.get("url"):
            lines.append(f">   ({embed['url']})")
    reactions = message.get("reactions") or []
    if reactions:
        lines.append("> " + " ".join(f"{r['e']}×{r['n']}" for r in reactions))
    lines.append("")
    return lines


def render_channel(data: dict, since: str = "", max_chars: int = 0) -> str:
    """A csatorna kivonata Markdownban."""
    messages = data.get("messages") or []
    if since:
        messages = [m for m in messages if str(m.get("ts") or "")[:10] >= since]
    title = data.get("name") or "csatorna"
    if data.get("parent"):
        title = f"{data['parent']} › {title}"
    lines = [f"# {title}", ""]
    lines.append(f"- Csatorna: `{data.get('id')}` ({data.get('type') or '?'}), kategória: {data.get('category') or '–'}")
    if data.get("topic"):
        lines.append(f"- Téma: {data['topic']}")
    if messages:
        lines.append(
            f"- Időszak: {str(messages[0].get('ts') or '')[:10]} – {str(messages[-1].get('ts') or '')[:10]} "
            f"({len(messages)} üzenet)"
        )
    else:
        lines.append("- Nincs üzenet a megadott szűréssel.")
    lines.append("")
    lines.append(HEADER)
    for message in messages:
        lines.extend(message_lines(message, max_chars=max_chars))
    return "\n".join(lines).rstrip() + "\n"


def load_guilds() -> list[dict]:
    """A cache-ben lévő szerverek indexei (legfrissebb elöl)."""
    guilds: list[dict] = []
    if not os.path.isdir(CACHE_DIR):
        return guilds
    for guild_id in sorted(os.listdir(CACHE_DIR)):
        data = read_json(os.path.join(CACHE_DIR, guild_id, "index.json"))
        if not data:
            continue
        data["_dir"] = os.path.join(CACHE_DIR, guild_id)
        guilds.append(data)
    guilds.sort(key=lambda g: g.get("generated", ""), reverse=True)
    return guilds


def channel_data(guild_dir: str, channel_id: str) -> dict | None:
    return read_json(os.path.join(guild_dir, "channels", f"{channel_id}.json"))


def matches(channel: dict, needles: list[str]) -> bool:
    haystack = " ".join(
        [channel.get("name", ""), channel.get("category", ""), channel.get("parent", ""), channel.get("topic", "")]
    ).lower()
    return any(needle.lower() in haystack for needle in needles)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Markdown-kivonat a Discord cache-ből.")
    parser.add_argument("--channel", nargs="*", default=[], help="csak a névre illeszkedő csatornák")
    parser.add_argument("--exclude", nargs="*", default=[], help="kihagyandó csatornák (név szerint)")
    parser.add_argument("--since", default="", help="csak az ezen dátum utáni üzenetek (ÉÉÉÉ-HH-NN)")
    parser.add_argument("--max-chars", type=int, default=0, help="üzenetenként ennyi karakterig (0 = mind)")
    parser.add_argument("--min-chars", type=int, default=0, help="ennél rövidebb csatornák kihagyása")
    parser.add_argument("--list", action="store_true", help="a cache csatornái és méretük")
    parser.add_argument("--print", dest="show", action="store_true", help="a kivonat a képernyőre is")
    args = parser.parse_args(argv)

    guilds = load_guilds()
    if not guilds:
        print("Üres a Discord cache. Előbb: python tools/fetch_discord.py")
        return 1
    guild = guilds[0]
    guild_dir = guild["_dir"]
    channels = guild.get("channels") or []

    selected = [
        c
        for c in channels
        if (not args.channel or matches(c, args.channel)) and not (args.exclude and matches(c, args.exclude))
    ]

    if args.list:
        print(f"Szerver: {guild.get('guild_name')} ({guild.get('guild_id')}), frissítve: {guild.get('generated')}")
        print(f"{len(channels)} csatorna, {sum(c.get('count') or 0 for c in channels)} üzenet\n")
        current = None
        for chan in channels:
            group = chan.get("category") or "(kategória nélkül)"
            if group != current:
                current = group
                print(f"[{group}]")
            label = f"{chan['parent']} › {chan['name']}" if chan.get("parent") else chan["name"]
            text = channel_data(guild_dir, str(chan["id"])) or {}
            chars = sum(len(m.get("content") or "") for m in text.get("messages") or [])
            print(
                f"  {chan['id']}  {label}  – {chan.get('count')} üzenet, {chars} karakter  "
                f"({str(chan.get('first_ts') or '')[:10]}–{str(chan.get('last_ts') or '')[:10]})"
            )
        return 0

    if not selected:
        print("Nincs a szűrésnek megfelelő csatorna.")
        return 1

    os.makedirs(DIGEST_DIR, exist_ok=True)
    index_rows = []
    total_chars = 0
    for number, chan in enumerate(selected, 1):
        data = channel_data(guild_dir, str(chan["id"]))
        if not data:
            continue
        text = render_channel(data, since=args.since, max_chars=args.max_chars)
        body_chars = len(text) - len(HEADER)
        if args.min_chars and body_chars < args.min_chars:
            continue
        filename = f"{number:02d}-{slug(str(chan.get('name') or 'csatorna'))}.md"
        path = os.path.join(DIGEST_DIR, filename)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        total_chars += body_chars
        index_rows.append(
            {
                "file": filename,
                "id": chan["id"],
                "name": chan["name"],
                "category": chan.get("category") or "",
                "count": chan.get("count") or 0,
                "chars": body_chars,
            }
        )
        print(f"{filename}: {chan.get('count')} üzenet, {body_chars} karakter")
        if args.show:
            print("\n" + text)

    write_json(
        os.path.join(DIGEST_DIR, "index.json"),
        {"generated": guild.get("generated", ""), "guild": guild.get("guild_name", ""), "files": index_rows},
    )
    print(f"\n{len(index_rows)} kivonat, összesen {total_chars} karakter -> {DIGEST_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
