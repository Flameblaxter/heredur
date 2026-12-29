---
title: Az adatbázisok használata
description: Hogyan keresd, szűrd és oszd meg az oldal adatbázisait – tárgyak, szörnyek, bolt, kalkulátorok, hivatkozások.
cimkek: [útmutató, adatbázis, keresés]
tipus: hasznos-info
frissitve: 2026-12-29
---

Az oldal adatbázisai a játék klienséből kinyert adatokból épülnek. Mindegyik ugyanazzal a
böngészővel működik: **keresés** (az ékezet és a kis-/nagybetű nem számít), **szűrők**
(csoport, típus, szint), **rendezés** és **lapozás**. Az elemre kattintva a részletes panel
jelenik meg.

## Megosztható linkek

- A szűrők és a rendezés bekerülnek a cím sávjába, pl.
  `/bolt/?g=gyogyszeresz&sale=1` – ezt a címet másolva ugyanaz a nézet nyílik meg másnál is.
- A **Link másolása** gomb a fejlécben a jelenlegi állapotot másolja a vágólapra.
- Egy konkrét elemre is lehet hivatkozni: a cím végére kerül a horgony (`#<_id>`, illetve a
  tárgyaknál `#item=<_id>`). A wikikben a `[[targy:ID]]`, `[[szorny:ID]]`, `[[boss:ID]]`,
  `[[hatas:ID]]`, `[[szett:ID]]`, `[[recept:ID]]`, `[[kuldetes:ID]]`, `[[terulet:ID]]`
  alak hivatkozik rájuk – az oldalakon a hivatkozás fölé állva **kártya** mutatja az elem
  fő adatait.

## Mit érdemes tudni adatbázisonként

- [[Tárgyadatbázis]] – 13 455 tárgy: alapértékek (szintfüggő skálázással), szett-bónuszok,
  leírás. A részletes panelen a **Hol szerezhető** szakasz felsorolja, hogy melyik boltban
  (árral), melyik esemény jutalmaként, melyik receptből vagy a gyűjtőalbumból kapható meg.
- [[Bolt és árak]] – tárgyak szerint összevont ajánlatok: ár (andermant, érme, arany, tárgy-
  vagy esemény-pénz), darabszám, bolt, kedvezmény. **Ár szerint rendezhető**, és a
  **Csak akciós** szűrő csak a kedvezményes tételeket mutatja.
- [[Szörnyek]], [[Bossok]], [[NPC-k]] – rang, szint, régió, ellenállások, képességek,
  illetve szerep, helyszín, bolt és portré.
- [[Szettek]], [[Kézműves receptek]], [[Teljesítmények]] – szett-bónuszok darabszám szerint,
  receptek összetevőkkel, teljesítmények jutalmakkal és jelvénnyel.
- [[Állapothatások]] – 2 326 buff, debuff és közmetikai hatás; a jelleg (pozitív/negatív,
  kinézet, kedvenc, aura) és a PvP-tiltás is látszik.
- [[Térképek és Kazamaták]], [[Küldetések]] – szinttartományok, fejezetek, küldetésszövegek
  és célok.
- [[Bolt és árak]], [[Gyűjtőalbum]], [[Napi kihívások]] – a játék rendszereihez tartozó
  adatok; a táblázatos oldalak a [[Szezonbérlet]], [[A végtelen torony szintjei]],
  [[Becsület-szintek és PvP rangok]], [[VIP- és veteránszintek]] és
  [[Foglalatbővítés költségei]].

## Kalkulátorok

- [[Drágakő-kalkulátor]] és [[Rúna-fejlesztés kalkulátor]] – a fejlesztési lánc lépései és a
  szükséges anyagok (Fényes por / Rúnapor, illetve érték-tárgyak), darabszámra is.
- [[Hasadékerő-kalkulátor]] – a Hasadékerő 1–100. szintjének értékei és költsége.

## Adatok gépi feldolgozása

Minden adatbázis nyers JSON-fájljai a `/data/…` címen érhetők el (pl.
`/data/bolt/index.json`), az oldal térképe pedig az `llms.txt`-ben van. A hírek és a
játékfrissítések Atom-hírfolyamban (`/feed.xml`), az események naptárba importálható
fájlban (`/esemenyek.ics`) is elérhetők. A felhasználásra a
[[AI-felhasználás és forrásmegjelölés]] lap vonatkozik.
