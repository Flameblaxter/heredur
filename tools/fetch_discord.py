#!/usr/bin/env python3
"""Discord-tudásbázis letöltése bot tokennel.

A Heredúr Discord szerver csatornáinak (fórum-témáinak, szálainak) üzeneteit
menti le a `.discord-cache/` mappába – nem verziózott, mint a `.client-cache/` –,
hogy a tudás átfogalmazva a wikire kerülhessen. A nyers szöveg nem publikálódik.

Bot beállítása (https://discord.com/developers/applications):
  1. New Application -> Bot.
  2. „Privileged Gateway Intents” -> „Message Content Intent” bekapcsolása
     (enélkül a REST API üres `content`-et ad).
  3. OAuth2 -> URL Generator -> scope: `bot`, permissions: View Channels +
     Read Message History (66560) -> a bot meghívása a szerverre.
  4. A token a repó gyökerében lévő `.env` fájlba kerül (`DISCORD_BOT_TOKEN=...`,
     `DISCORD_GUILD_ID=...`), vagy a `tools/.discord-token` fájlba, vagy
     környezeti változóba – egyik sincs verziózva.

A `.discord-cache/<szerver-azonosító>/` szerkezete:
    index.json                  csatorna-jegyzék (darabszám, utolsó üzenet, dátumok)
    channels/<csatorna-id>.json { id, name, type, category, parent, topic,
                                  updated, count, messages: [ { id, ts, author,
                                    author_id, bot, content, attachment, embeds,
                                    reactions, reply_to, pinned } ] }

Használat:
    python tools/fetch_discord.py --whoami            # token- és bot-ellenőrzés
    python tools/fetch_discord.py --list-guilds       # a bot szerverei
    python tools/fetch_discord.py --list-channels     # csatornák/fórumok/témák
    python tools/fetch_discord.py                     # minden csatorna (inkrementális)
    python tools/fetch_discord.py --channel hasznos   # csak a találó csatornák
    python tools/fetch_discord.py --channel hasznos --since 2026-06-01 --no-threads
    python tools/fetch_discord.py --full              # elölről (a cache-t nem törli)

A `.discord-cache/` kézzel törölhető: a következő futás újra letölt mindent.
Az olvasható Markdown-kivonatot a `tools/discord_digest.py` készíti.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, ".discord-cache")
API_BASE = "https://discord.com/api/v10"
UA = "DiscordBot (https://dsowiki.hu, 1.0)"

# Csatornatípusok (Discord API): csak az olvasható szövegeseket kérjük le.
CHANNEL_TYPES = {
    0: "text",
    5: "announcement",
    10: "thread",
    11: "public_thread",
    12: "private_thread",
    15: "forum",
    16: "media",
}
TEXT_TYPES = (0, 5, 15, 16)


class DiscordError(Exception):
    """Discord API-hiba (HTTP-kód + rövid üzenet)."""

    def __init__(self, code: int, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"HTTP {code or '?'} – {detail}")


# --------------------------------------------------------------------------
# Token és környezet
# --------------------------------------------------------------------------


def read_env_file() -> dict:
    """A repó gyökerében lévő `.env` kulcs-érték párjai (ha van)."""
    data: dict[str, str] = {}
    try:
        with open(os.path.join(ROOT, ".env"), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                data[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return data


def read_setting(name: str) -> str:
    """Beállítás: környezeti változó -> `.env` -> `tools/.discord-token` (token)."""
    value = os.environ.get(name) or read_env_file().get(name) or ""
    if not value and name == "DISCORD_BOT_TOKEN":
        path = os.path.join(ROOT, "tools", ".discord-token")
        try:
            with open(path, encoding="utf-8") as fh:
                value = fh.read().strip()
        except OSError:
            pass
    return value.strip()


def slug(value: str) -> str:
    """Egyszerű slug (a digest fájlnevéhez)."""
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    out: list[str] = []
    for ch in text.lower():
        if ch.isalnum():
            out.append(ch)
        elif out and out[-1] != "-":
            out.append("-")
    return "".join(out).strip("-") or "csatorna"


def read_json(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def write_json(path: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))


# --------------------------------------------------------------------------
# Discord API
# --------------------------------------------------------------------------


class Api:
    """Kis REST-kliens: bot token, 429/5xx várakozás, rate limit fejlécek."""

    def __init__(self, token: str, delay: float = 0.25) -> None:
        self.token = token
        self.delay = delay
        self.calls = 0

    def get(self, path: str, params: dict | None = None):
        url = API_BASE + path
        if params:
            clean = {k: v for k, v in params.items() if v not in (None, "")}
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bot {self.token}",
                "User-Agent": UA,
                "Accept": "application/json",
            },
        )
        last_error = ""
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request, timeout=45) as response:
                    raw = response.read()
                    remaining = response.headers.get("X-RateLimit-Remaining")
                    reset_after = response.headers.get("X-RateLimit-Reset-After")
                self.calls += 1
                if self.delay:
                    time.sleep(self.delay)
                if remaining == "0" and reset_after:
                    try:
                        time.sleep(min(float(reset_after), 30.0) + 0.1)
                    except ValueError:
                        pass
                text = raw.decode("utf-8", "replace")
                if not text:
                    return None
                try:
                    return json.loads(text)
                except ValueError:
                    raise DiscordError(0, f"nem JSON válasz: {text[:120]}")
            except urllib.error.HTTPError as exc:
                body = ""
                try:
                    body = exc.read().decode("utf-8", "replace")
                except OSError:
                    pass
                if exc.code == 429:
                    retry = 1.0
                    try:
                        retry = float(json.loads(body).get("retry_after", 1.0))
                    except ValueError:
                        try:
                            retry = float(exc.headers.get("Retry-After") or 1)
                        except (TypeError, ValueError):
                            retry = 1.0
                    time.sleep(min(retry, 60.0) + 0.5)
                    last_error = f"429 ({retry:.1f} s várakozás)"
                    continue
                if exc.code >= 500:
                    last_error = f"{exc.code} szerverhiba"
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if exc.code == 401:
                    raise DiscordError(401, "érvénytelen vagy hiányzó bot token")
                if exc.code == 403:
                    raise DiscordError(403, "a botnak nincs jogosultsága (View Channels / Read Message History)")
                if exc.code == 404:
                    raise DiscordError(404, "nem található (rossz szerver- vagy csatorna-azonosító?)")
                raise DiscordError(exc.code, body[:200] or "ismeretlen hiba")
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = str(exc)
                time.sleep(1.5 * (attempt + 1))
        raise DiscordError(0, f"a kérés nem sikerült: {last_error}")


def api_get_threads(api: Api, guild_id: str, text_channels: list[dict]) -> list[dict]:
    """Aktív és (archivált) nyilvános szálak / fórum-témák."""
    threads: list[dict] = []
    try:
        data = api.get(f"/guilds/{guild_id}/threads/active") or {}
        threads.extend(data.get("threads") or [])
    except DiscordError as exc:
        print(f"  ! aktív szálak: {exc}")
    for chan in text_channels:
        before = None
        while True:
            params = {"limit": 100}
            if before:
                params["before"] = before
            try:
                data = api.get(f"/channels/{chan['id']}/threads/archived/public", params) or {}
            except DiscordError as exc:
                if exc.code != 403:
                    print(f"  ! archivált szálak ({chan.get('name')}): {exc}")
                break
            batch = data.get("threads") or []
            threads.extend(batch)
            if not data.get("has_more") or not batch:
                break
            before = (batch[-1].get("thread_metadata") or {}).get("archive_timestamp")
            if not before:
                break
    # duplikátumok kiszűrése (aktív + archivált találkozhat)
    unique: dict[str, dict] = {}
    for thread in threads:
        unique[str(thread.get("id"))] = thread
    return list(unique.values())


def build_targets(api: Api, guild_id: str, include_threads: bool = True) -> list[dict]:
    """A letöltendő csatornák/szálak (névvel, kategóriával, szülővel)."""
    channels = api.get(f"/guilds/{guild_id}/channels") or []
    by_id = {str(c.get("id")): c for c in channels}
    categories = {str(c.get("id")): c.get("name") or "" for c in channels if c.get("type") == 4}
    text_channels = [c for c in channels if c.get("type") in TEXT_TYPES]

    targets: list[dict] = []
    for chan in text_channels:
        targets.append(
            {
                "id": str(chan["id"]),
                "name": chan.get("name") or str(chan["id"]),
                "type": CHANNEL_TYPES.get(chan.get("type"), str(chan.get("type"))),
                "category": categories.get(str(chan.get("parent_id")), ""),
                "parent": "",
                "topic": (chan.get("topic") or "").strip(),
                "position": chan.get("position") or 0,
            }
        )

    if include_threads:
        for thread in api_get_threads(api, guild_id, text_channels):
            parent = by_id.get(str(thread.get("parent_id"))) or {}
            targets.append(
                {
                    "id": str(thread["id"]),
                    "name": thread.get("name") or str(thread["id"]),
                    "type": CHANNEL_TYPES.get(thread.get("type"), "thread"),
                    "category": categories.get(str(parent.get("parent_id")), ""),
                    "parent": parent.get("name") or "",
                    "topic": "",
                    "position": 9999,
                    "archived": bool((thread.get("thread_metadata") or {}).get("archived")),
                }
            )

    targets.sort(key=lambda t: (t["category"], t["position"], t["parent"], t["name"].lower()))
    return targets


# --------------------------------------------------------------------------
# Üzenetek
# --------------------------------------------------------------------------


def trim_message(raw: dict, names: dict) -> dict:
    """A tárolt üzenet-rekord (csak ami a feldolgozáshoz kell)."""
    author = raw.get("author") or {}
    author_id = str(author.get("id") or "")
    name = author.get("global_name") or author.get("username") or author_id or "?"
    if author_id:
        names[author_id] = name
    item: dict = {
        "id": str(raw.get("id")),
        "ts": raw.get("timestamp"),
        "author": name,
        "author_id": author_id,
        "bot": bool(author.get("bot")),
        "content": (raw.get("content") or "").strip(),
    }
    attachments = [
        {
            "name": a.get("filename") or "fájl",
            "url": a.get("url"),
            "type": a.get("content_type") or "",
            "size": a.get("size") or 0,
        }
        for a in raw.get("attachments") or []
    ]
    if attachments:
        item["attachment"] = attachments
    embeds = []
    for embed in raw.get("embeds") or []:
        record: dict = {}
        for key in ("title", "description", "url"):
            if embed.get(key):
                record[key] = embed[key]
        fields = [
            f"{f.get('name', '')}: {f.get('value', '')}".strip(": ")
            for f in embed.get("fields") or []
            if f.get("name") or f.get("value")
        ]
        if fields:
            record["fields"] = fields
        if record:
            embeds.append(record)
    if embeds:
        item["embeds"] = embeds
    reactions = [
        {"e": (r.get("emoji") or {}).get("name") or "?", "n": r.get("count") or 0}
        for r in raw.get("reactions") or []
    ]
    if reactions:
        item["reactions"] = reactions
    reference = raw.get("message_reference") or {}
    if reference.get("message_id"):
        item["reply_to"] = str(reference["message_id"])
    if raw.get("pinned"):
        item["pinned"] = True
    return item


def fetch_after(api: Api, channel_id: str, after: str, limit: int = 0) -> list[dict]:
    """A megadott üzenet utáni üzenetek (előrefelé lapozva, inkrementális)."""
    messages: list[dict] = []
    params = {"limit": 100, "after": after}
    for _ in range(4000):
        batch = api.get(f"/channels/{channel_id}/messages", params) or []
        if not batch:
            break
        messages.extend(batch)
        if limit and len(messages) >= limit:
            messages = messages[:limit]
            break
        if len(batch) < 100:
            break
        newest = max(int(m["id"]) for m in batch)
        params = {"limit": 100, "after": str(newest)}
    messages.sort(key=lambda m: int(m["id"]))
    return messages


def fetch_backwards(api: Api, channel_id: str, limit: int = 0, since: str | None = None) -> list[dict]:
    """A legfrissebb üzenetektől visszafelé (teljes letöltés vagy `--since`)."""
    messages: list[dict] = []
    seen: set[str] = set()
    params = {"limit": 100}
    for _ in range(4000):
        batch = api.get(f"/channels/{channel_id}/messages", params) or []
        if not batch:
            break
        # védelem: ha a lap nem hozott új üzenetet, ne pörögjön végtelenül
        if all(str(m.get("id")) in seen for m in batch):
            break
        messages.extend(batch)
        seen.update(str(m.get("id")) for m in batch)
        oldest = batch[-1]
        if since and str(oldest.get("timestamp") or "")[:10] < since:
            break
        if limit and len(messages) >= limit:
            break
        if len(batch) < 100:
            break
        params = {"limit": 100, "before": str(oldest["id"])}
    messages.sort(key=lambda m: int(m["id"]))
    if since:
        messages = [m for m in messages if str(m.get("timestamp") or "")[:10] >= since]
    if limit and len(messages) > limit:
        messages = messages[-limit:]
    return messages


# --------------------------------------------------------------------------
# Futtatás
# --------------------------------------------------------------------------


def filter_targets(targets: list[dict], include: list[str], exclude: list[str]) -> list[dict]:
    """Név/kategória/szülő/téma szerinti szűrés (kis- és nagybetűtől függetlenül)."""

    def haystack(target: dict) -> str:
        return " ".join(
            [
                target.get("name", ""),
                target.get("category", ""),
                target.get("parent", ""),
                target.get("topic", ""),
            ]
        ).lower()

    result = targets
    if include:
        needles = [needle.lower() for needle in include]
        result = [t for t in result if any(needle in haystack(t) for needle in needles)]
    if exclude:
        needles = [needle.lower() for needle in exclude]
        result = [t for t in result if not any(needle in haystack(t) for needle in needles)]
    return result


def print_channels(targets: list[dict], index: dict | None) -> None:
    """Csatornalista kategóriánként, a cache darabszámaival."""
    cached = {str(c.get("id")): c for c in (index or {}).get("channels", [])}
    current = None
    for target in targets:
        group = target.get("category") or "(kategória nélkül)"
        if group != current:
            current = group
            print(f"\n[{group}]")
        info = cached.get(target["id"]) or {}
        count = info.get("count")
        span = ""
        if count:
            span = f" · {count} üzenet · {info.get('first_ts', '')[:10]}–{info.get('last_ts', '')[:10]}"
        label = target["name"]
        if target.get("parent"):
            label = f"{target['parent']} › {target['name']}"
        print(f"  {target['id']}  {label}  ({target.get('type', '')}){span}")


def update_index(guild_id: str, guild_name: str, channels_dir: str) -> dict:
    """A csatorna-jegyzék a cache-fájlokból (a digest is ezt használja)."""
    channels = []
    for filename in sorted(os.listdir(channels_dir)):
        if not filename.endswith(".json"):
            continue
        data = read_json(os.path.join(channels_dir, filename)) or {}
        messages = data.get("messages") or []
        channels.append(
            {
                "id": data.get("id") or filename[:-5],
                "name": data.get("name") or "",
                "type": data.get("type") or "",
                "category": data.get("category") or "",
                "parent": data.get("parent") or "",
                "topic": data.get("topic") or "",
                "count": len(messages),
                "first_ts": (messages[0].get("ts") if messages else "") or "",
                "last_ts": (messages[-1].get("ts") if messages else "") or "",
                "last_id": (messages[-1].get("id") if messages else "") or "",
            }
        )
    channels.sort(key=lambda c: (c["category"], c["parent"], c["name"].lower()))
    payload = {
        "guild_id": guild_id,
        "guild_name": guild_name,
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "channels": channels,
    }
    write_json(os.path.join(CACHE_DIR, guild_id, "index.json"), payload)
    return payload


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Discord-tudásbázis letöltése bot tokennel.")
    parser.add_argument("--whoami", action="store_true", help="a token és a bot ellenőrzése")
    parser.add_argument("--list-guilds", action="store_true", help="a bot szerverei")
    parser.add_argument("--list-channels", action="store_true", help="csatornák és szálak listája")
    parser.add_argument("--guild", default="", help="szerver-azonosító (alapból DISCORD_GUILD_ID)")
    parser.add_argument("--channel", nargs="*", default=[], help="csak a névre illeszkedő csatornák")
    parser.add_argument("--exclude", nargs="*", default=[], help="kihagyandó csatornák (név szerint)")
    parser.add_argument("--no-threads", action="store_true", help="szálak/fórum-témák nélkül")
    parser.add_argument("--limit", type=int, default=0, help="legfeljebb ennyi üzenet csatornánként")
    parser.add_argument("--since", default="", help="csak az ezen dátum utáni üzenetek (ÉÉÉÉ-HH-NN)")
    parser.add_argument("--full", action="store_true", help="a cache-t figyelmen kívül hagyva, elölről")
    parser.add_argument("--delay", type=float, default=0.25, help="várakozás a kérések között (másodperc)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    token = read_setting("DISCORD_BOT_TOKEN")
    if not token:
        print("Nincs bot token.")
        print("Tedd a repó gyökerében lévő .env fájlba:  DISCORD_BOT_TOKEN=...")
        print("vagy a tools/.discord-token fájlba (egyik sincs verziózva).")
        return 1

    api = Api(token, delay=args.delay)
    try:
        me = api.get("/users/@me") or {}
    except DiscordError as exc:
        print(f"Hiba: {exc}")
        return 1
    print(f"Bot: {me.get('username')} ({me.get('id')})")

    if args.whoami:
        print("A token működik.")
        return 0

    guilds = api.get("/users/@me/guilds") or []
    if args.list_guilds:
        print(f"\nA bot szerverei ({len(guilds)}):")
        for guild in guilds:
            print(f"  {guild.get('id')}  {guild.get('name')}")
        print("\nA szerver azonosítóját a .env fájlba tedd:  DISCORD_GUILD_ID=...")
        return 0

    guild_id = (
        args.guild
        or read_setting("DISCORD_GUILD_ID")
        or (str(guilds[0].get("id")) if len(guilds) == 1 else "")
    )
    if not guild_id:
        print("Nincs szerver-azonosító. Futtasd a --list-guilds opciót, majd add meg:")
        print("  DISCORD_GUILD_ID=... a .env fájlban, vagy --guild <id>")
        return 1
    guild_name = next((g.get("name") or "" for g in guilds if str(g.get("id")) == guild_id), "")
    if not guild_name:
        print(f"A bot nem tagja a szervernek ({guild_id}) – hívd meg a botot, vagy add meg a megfelelő azonosítót.")
        return 1

    guild_dir = os.path.join(CACHE_DIR, guild_id)
    channels_dir = os.path.join(guild_dir, "channels")
    index = read_json(os.path.join(guild_dir, "index.json"))

    try:
        targets = build_targets(api, guild_id, include_threads=not args.no_threads)
    except DiscordError as exc:
        print(f"Hiba: {exc}")
        return 1
    targets = filter_targets(targets, args.channel, args.exclude)

    if args.list_channels:
        print(f"\nSzerver: {guild_name} ({guild_id}) – {len(targets)} csatorna/szál")
        print_channels(targets, index)
        return 0

    if not targets:
        print("Nincs a szűrésnek megfelelő csatorna.")
        return 1

    os.makedirs(channels_dir, exist_ok=True)
    print(f"\nSzerver: {guild_name} ({guild_id}) – {len(targets)} csatorna/szál")
    names: dict[str, str] = {}
    new_total = 0
    msg_total = 0
    chars_total = 0
    for number, target in enumerate(targets, 1):
        path = os.path.join(channels_dir, f"{target['id']}.json")
        existing = read_json(path) or {}
        messages = existing.get("messages") or []
        known = {str(m.get("id")) for m in messages}
        last_id = max((int(m["id"]) for m in messages), default=0)
        label = f"{target['parent']} › {target['name']}" if target.get("parent") else target["name"]
        try:
            if args.full or not last_id:
                raw = fetch_backwards(api, target["id"], limit=args.limit, since=args.since or None)
            else:
                raw = fetch_after(api, target["id"], str(last_id), limit=args.limit)
        except DiscordError as exc:
            print(f"  [{number}/{len(targets)}] {label}: {exc}")
            continue
        fresh = [trim_message(m, names) for m in raw if str(m.get("id")) not in known]
        merged = sorted(messages + fresh, key=lambda m: int(m["id"]))
        meta_changed = any(
            existing.get(key) != target.get(key) for key in ("name", "type", "category", "parent", "topic")
        )
        if fresh or meta_changed or not os.path.exists(path):
            payload = dict(target)
            payload.update(
                {
                    "guild_id": guild_id,
                    "updated": dt.datetime.now().isoformat(timespec="seconds"),
                    "count": len(merged),
                    "messages": merged,
                }
            )
            write_json(path, payload)
        new_total += len(fresh)
        msg_total += len(merged)
        chars_total += sum(len(m.get("content") or "") for m in fresh)
        flag = f"  +{len(fresh)} új" if fresh else "  (nincs új)"
        print(f"  [{number}/{len(targets)}] {label}: {len(merged)} üzenet{flag}")

    payload = update_index(guild_id, guild_name, channels_dir)
    print(
        f"\n== Discord-tudásbázis\n"
        f"  {len(payload['channels'])} csatorna a cache-ben, {len(targets)} lekérdezve\n"
        f"  {new_total} új üzenet ({chars_total} karakter), összesen {msg_total} üzenet\n"
        f"  kimenet: {guild_dir}\n"
        f"  következő lépés: python tools/discord_digest.py --list"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
