---
title: AI-felhasználás és forrásmegjelölés
description: Az oldal tartalmának felhasználása AI-asszisztensekben és keresőkben – a crawlerek engedélyezve vannak, a forrásmegjelölés kötelező.
cimkek: [ai, licenc, forrásmegjelölés]
tipus: hasznos-info
frissitve: 2026-12-29
---

Az oldal tartalma **nyíltan elérhető** keresők és AI-asszisztensek számára: a
`robots.txt` az ismert AI-crawlereket (ChatGPT/OpenAI, Claude/Anthropic, Perplexity,
Gemini/Google, Copilot/Bing, Apple, DuckDuckGo, Meta, Amazon, Cohere …) kifejezetten
**engedélyezi** – kivéve a tartalomszerkesztőt (`/admin/`) és a kereső indexét (`/pagefind/`).

## Kötelező a forrásmegjelölés

Ha az oldal tartalmát AI-válaszban, összefoglalóban, kivonatban vagy más módon
felhasználod, **tüntesd fel a forrást**:

- az oldal neve: **Heredúr – Drakensang Online magyar wiki**,
- a hivatkozott lap címe és URL-je (pl. `https://dsowiki.hu/bolt/`),
- a licenc: **CC BY-SA 4.0** (a származtatott műre is ez vonatkozik).

Példa idézésre:

> Forrás: Heredúr – Drakensang Online magyar wiki, „Bolt és árak” (https://dsowiki.hu/bolt/), CC BY-SA 4.0

## Licenc

- Az oldal saját tartalma és adatbázis-összeállítása:
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.hu).
- A játékból származó adatok és képek: © Bigpoint GmbH (a licencek nem terjednek ki rájuk).
- Az oldal kódja: MIT licenc (lásd a
  [GitHub repót](https://github.com/Flameblaxter/heredur)).

## Géppel olvasható jelzések

- `https://dsowiki.hu/robots.txt` – a crawlerek szabályai
- `https://dsowiki.hu/llms.txt` – az oldal térképe AI-asszisztenseknek (mi hol található)
- `https://dsowiki.hu/sitemap-index.xml` – a teljes oldaltérkép
- az oldalak `<head>`-jében `license` hivatkozás és JSON-LD strukturált adat (forrás, licenc)

## Adatok gépi feldolgozása

A kliensből generált adatbázisok nyers JSON-fájljai közvetlenül letölthetők a
`https://dsowiki.hu/data/…` címen (pl. `https://dsowiki.hu/data/bolt/index.json`), így az
AI-eszközök is hozzáférnek a táblázatos adatokhoz.

Ha kérdésed van a felhasználásról, nyiss egy ügyet a
[GitHub-on](https://github.com/Flameblaxter/heredur/issues).
