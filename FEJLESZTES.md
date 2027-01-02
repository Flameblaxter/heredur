# Heredúr – fejlesztői és szerkesztői útmutató

> Ez a fájl azoknak szól, akik az oldalt **fejlesztik, karbantartják vagy a tartalmát
> szerkesztik**: build és publikálás, adat-pipeline és scriptek, oldalszerkezet,
> wiki-hivatkozások, szerkesztőfelület (CMS), források és licenc.
>
> Az oldal bemutatása, a használati tudnivalók és a linkek: [README.md](README.md).
>
> **Licenc:** a kód **MIT** ([LICENSE](LICENSE)), a saját szöveges tartalom és az
> adatbázisok összeállítása **CC BY-SA 4.0**, a játékból származó elemek **© Bigpoint
> GmbH** – részletek a [Licenc](#licenc) szakaszban.

## Források és jóváírások

Az oldal adatai, szövegei és képei a következő forrásokból származnak:

| Forrás | Mit ad az oldalhoz | Hogyan kerül be |
| --- | --- | --- |
| **Drakensang Online játék kliens** (Bigpoint GmbH) | tárgyak, szettek, szörnyek, NPC-k, receptek, teljesítmények, térkép- és küldetésadatok, kasztok és képességek, események, ikonok, szövegek, kliensverzió | a helyi kliens bundle-jeiből kinyerve (`tools/extract_client_data.py`, `.client-cache/`); játékfrissítéskor újragenerálható |
| **Hivatalos fórum** – <https://board-en.drakensang.com/> | eseménynaptár (a havi „Events coming in …” bejelentésekből), Patch Notes és karbantartási bejegyzések magyar fordítása | `tools/fetch_event_calendar.py`, `fetch_patch_notes.py`, `translate_patch_notes.py`, `build_patch_pages.py` |
| **DSOFUN** – <https://dsofun.com/en/bonus-codes/> | a bónuszkódok listája (kód, jutalom, dátumok) | `tools/build_bonus_codes.py`; a jutalmak magyar neve a tárgyadatbázisból |
| **Közösségi és szerkesztői tartalom** | wiki szócikkek, útmutatók, hírek, kézi esemény- és bónuszkód-oldalak | Sveltia CMS (`/admin`) vagy közvetlenül a `src/content/docs/` fájljai; a **Heredúr Discord** csatornáinak tudása átfogalmazva (`tools/fetch_discord.py`, `tools/discord_digest.py` – a nyers szöveg nem publikálódik) |
| **Fejlesztői eszközök** | [Astro](https://astro.build/), [Starlight](https://starlight.astro.build/), [Pagefind](https://pagefind.app/), [Sveltia CMS](https://sveltiacms.app/) | MIT licencű, nyílt forráskódú projektek |

- Az oldal **nem hivatalos rajongói oldal**; semmilyen kapcsolatban nem áll a Bigpoint
  GmbH-val, és nem kereskedelmi célú.
- A játékból származó nevek, képek, ikonok és adatok a **Bigpoint GmbH** (és jogutódai)
  tulajdonát képezik; itt rajongói, nem kereskedelmi célú felhasználásra szerepelnek.
  A rövid jogi nyilatkozat minden oldal legalján is olvasható
  (`src/components/Footer.astro`).
- Ha valamelyik jogtulajdonos a tartalom eltávolítását vagy módosítását kéri, a
  [GitHub-űrlapon](https://github.com/Flameblaxter/heredur/issues) jelezve rendezzük.

## Tartalom

- [Gyors indítás](#gyors-indítás) · [GitHub Pages beállítás](#github-pages-beállítás) ·
  [Tartalom szerkesztése (Sveltia CMS)](#tartalom-szerkesztése-sveltia-cms)
- [Oldalszerkezet és gyűjtemények](#oldalszerkezet-és-gyűjtemények) ·
  [Wiki-hivatkozások](#wiki-hivatkozások) ·
  [Képek és videók a kliensből](#képek-és-videók-a-kliensből)
- [Tárgyadatbázis](#tárgyadatbázis-kliensből-generált-adatok) ·
  [Kasztoldalak](#kasztoldalak-kliensből-generált-adatok) ·
  [Világ-adatbázisok](#világ-adatbázisok-szörnyek-területek-küldetések) ·
  [Kiegészítő adatbázisok](#kiegészítő-adatbázisok-teljesítmények-szettek-receptek-npc-k)
- [Események](#események-kliensből-generált-eseményoldalak) ·
  [Frissítés (fórum vagy játék)](#frissítés-fórum-vagy-játék) ·
  [Bónuszkódok (dsofun.com)](#bónuszkódok-dsofuncom) ·
  [Discord-tudásbázis](#discord-tudásbázis-átfogalmazandó-nyersanyag) · [Licenc](#licenc)

## Gyors indítás

```powershell
npm install
npm run dev      # http://localhost:4321/
npm run build    # statikus oldal a dist/ mappába
npm run preview  # a build eredményének előnézete
```

## GitHub Pages beállítás és saját domain

A repó: **[Flameblaxter/heredur](https://github.com/Flameblaxter/heredur)** – az oldal címe:
**`https://dsowiki.hu/`** (saját domain, a `.hu`-t a Forpsi kezeli; a régi
`https://flameblaxter.github.io/heredur/` cím ide irányít át).

1. A repó **publikus**, a `main` ágra pusholt kód automatikusan buildel és publikál
   (`.github/workflows/deploy.yml`).
2. A repóban: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. A repóban: **Settings → Pages → Custom domain: `dsowiki.hu` → Save**. (Actions-es
   publikálásnál a GitHub nem hoz létre `CNAME` fájlt, és a meglévőt is figyelmen kívül
   hagyja – a domain a beállításban él.)
4. A DNS-nél (a domain szolgáltatójánál) a GitHub Pages rekordjai:

| Név | Típus | Érték |
| --- | --- | --- |
| `@` (gyökérdomain) | **A** | `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153` |
| `@` (gyökérdomain) | **AAAA** | `2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153`, `2606:50c0:8003::153` |
| `www` | **CNAME** | `flameblaxter.github.io` |

   (Ha a szolgáltatónál van ALIAS/ANAME a gyökérre, az is jó: `@ → flameblaxter.github.io`.
   A `www` **ne** a `dsowiki.hu`-ra mutasson CNAME-nel – a GitHub szerint így a HTTPS
   kényszerítése nem működik.)
5. Ha a DNS átvált (akár 24 óra), a **Settings → Pages → Enforce HTTPS** bekapcsolható
   (a tanúsítvány kiadása után, ami szintén igénybe vehet néhány órát).
6. Ajánlott a `dsowiki.hu` **igazolása** is (Settings → Pages → Verified domains), hogy
   más ne használhassa a domaint: ehhez a DNS-ben egy `_github-pages-challenge-Flameblaxter`
   **TXT** rekord kell, amit a GitHub ad meg.

Az `astro.config.mjs`-ben az oldal címe és a `base`:

```js
export const SITE = 'https://dsowiki.hu';
export const BASE = '/'; // saját domain (gyökér) vagy user-oldal; projekt-oldalnál: '/<repo>'
```

A `BASE` értékét a Markdown-linkeket átíró remark plugin is megkapja, így a tartalomban
bátran írhatsz `/wiki/...` vagy `/media/...` útvonalat – a build automatikusan a helyes
előtaggal látja el őket. Ha később mégis projekt-oldal (github.io/&lt;repo&gt;) alá kerül:
`SITE = 'https://<felhasznalo>.github.io'` és `BASE = '/<repo>'`.

## Tartalom szerkesztése (Sveltia CMS)

- Az admin felület: `https://dsowiki.hu/admin/`
- A beállítások: `public/admin/config.yml` – a `repo:` és a `site_url:` már a repóra van
  állítva; más fiókra másolásnál ezeket kell átírni.
- **Bejelentkezés GitHub Pages-en: „Sign In with Token” gombbal.** A Sveltia alapértelmezett
  „Sign In with GitHub” OAuth-ja a Netlify szolgáltatását használná (`api.netlify.com`), ami
  GitHub Pages-en 404-et ad, ezért a `config.yml`-ben `auth_methods: [token]` szerepel.
  A token-oldalt a felugró ablak linkje nyitja meg, a szükséges jogosultságokkal előre
  bejelölve (fine-grained token: **Contents: Read and write**, illetve ha később Editorial
  workflow kell: **Pull requests: Read and write**). A tokent a böngésző tárolja (localStorage).
- Ha később mégis a GitHub-os „Sign In with GitHub” gomb kell: telepíts egy OAuth klienst
  (pl. [Sveltia CMS Authenticator](https://github.com/sveltia/sveltia-cms-auth) Cloudflare
  Workerre), írd be a `backend.base_url`-t, és állítsd vissza az
  `auth_methods: [oauth, token]` sort.
- A mentés egyenesen a `main` ágra commitol, a GitHub Actions 1–2 perc alatt újrapublikálja
  az oldalt.
- A szerkesztő megjelenése a DSO színeit követi (`app_title`, `logo`, `theme` a
  `config.yml`-ben); a Sveltia CMS verziója a `public/admin/index.html`-ben rögzítve van
  (`@sveltia/cms@5.15.1`), így egy új kiadás nem töri el a szerkesztőt.

### Gyorsgombok a szerkesztőben

A tartalommezők (minden gyűjtemény `body` mezője) közös eszköztár-beállítást kapnak
(`buttons` / `editor_components` a `config.yml`-ben, YAML-anchorral átvéve):

- **Bekezdés, címsorok, listák, idézet, kódblokk** – a szerkesztő *blokk-típus*
  választójában (Bekezdés / Címsor 2–4 / Felsorolás / Számozott lista / Feladatlista /
  Idézet / Kódblokk). Az `H1` szándékosan nincs engedélyezve, mert az oldalcím a Starlightban.
- **Formázás:** félkövér, dőlt, áthúzott, inline kód, hivatkozás.
- **Kiemelt doboz** (saját gomb) – Starlight-aside: `:::tip[Cím] … :::` típusokkal
  (Megjegyzés / Tipp / Figyelem / Veszély) és opcionális címmel.
- **Adatbázis-hivatkozás** (saját gomb) – hivatkozás beszúrása **bármelyik generált
  adatbázis** elemére: `[[targy:<ID>]]`, `[[szorny:<ID>]]`, `[[npc:<ID>]]`, `[[szett:<ID>]]`,
  `[[recept:<ID>]]`, `[[teljesitmeny:<ID>]]`, `[[terulet:<ID>]]`, `[[kuldetes:<ID>]]`.
  A dialógusban adatbázist lehet választani, majd név, angol név vagy játék-ID alapján
  keresni (a tárgyaknál ikonnal); kattintásra bekerül a hivatkozás. A felirat opcionális
  (üresen az elem neve látszik). Szöveg kijelölése után a kijelölt szöveg lesz a felirat.
  A választó a `public/admin/db-search.js` modult használja, amely ugyanazokat a
  `public/data/*` adatokat olvassa, mint a wiki-hivatkozások.
- **Wiki-hivatkozás** (Beszúrás menü) – `[[Cél]]`, `[[Cél#Szakasz|felirat]]`; a meglévő
  wiki-linkek a szerkesztőben kattintható chipekként jelennek meg.
- **Táblázat**, **Elválasztó vonal**, **Kép**, **Kódblokk** – a Beszúrás menüből, illetve
  a kép külön gombként.

Az egyéni komponensek a `public/admin/editor-components.js`-ben vannak regisztrálva a
Sveltia `CMS.registerEditorComponent` / `CMS.registerFieldType` API-jával; a mintáik
(`pattern`, `toBlock`, `toInline`) az oldal saját szintaxisát követik (Starlight-aside,
wiki-link, tárgy-hivatkozás).

> **Dátum mezők:** a Sveltia a dátumokat idézőjel nélkül írja (YAML 1.2), az Astro
> YAML-parsere viszont `Date` objektummá alakítja őket. A `src/content.config.ts`
> szöveges és dátum-sémái (`textString`, `dateValue`) ezért mindkét formát elfogadják,
> és ISO-szöveggé alakítják – így a CMS-ből mentett tartalom is buildelhető.

## Oldalszerkezet és gyűjtemények

A tartalom gyűjteményekbe (mappákba) rendezve él a `src/content/docs/` alatt; mindegyiknek van
saját nyitóoldala (`index.mdx`), amely automatikusan listázza a bejegyzéseket
(`src/components/CollectionList.astro`).

| gyűjtemény (mappa) | Mit tartalmaz | CMS kiterjesztés |
| --- | --- | --- |
| `hirek/` | **Hírek** – az oldal és a közösség hírei (dátum, szerző) | `.md` |
| `frissitesek/` | **Frissítések** – változáslisták (dátum, verzió) | `.md` |
| `bonuszkodok/` | **Bónuszkódok** – kód, jutalom, érvényesség; a nyitólap („Áttekintés”) a dsofun.com listájából generált (aktív/lejárt táblázat), mellette kézi bejegyzések | `.md` |
| `eventek/` | **Eventek** – események (kezdet, vége, helyszín, jutalom) | `.md` |
| `hasznos-informaciok/` | **Hasznos információk** – útmutatók, tippek, GYIK | `.md` |
| `kasztok/` | **Kasztok** – szerep, bonyolultság, játékstílus | `.md` |
| `targyadatbazis/` | **Tárgyadatbázis** – tárgyak infoboxszal, ritkasággal | `.mdx` |
| `szornyek/` | **Szörnyek** – kliensből generált adatbázis (EntityDatabase) | – |
| `npck/` | **NPC-k** – kliensből generált adatbázis | – |
| `szettek/` | **Szettek** – kliensből generált adatbázis | – |
| `hatasok/` | **Állapothatások** – buffok/debuffok/közmetikai hatások (EntityDatabase, `public/data/hatasok`) | – |
| `bossok/` | **Bossok** – boss-rangú szörnyek (EntityDatabase, `public/data/bossok`) | – |
| `akciok/` | **Akciók és esemény-boltok** – generált `.md` (`tools/build_sale_pages.py`) | – |
| `bolt/` | **Bolt és árak** – tárgyak bolt-ajánlatai árral (EntityDatabase, `public/data/bolt`) | – |
| `gyujtoalbum/` | **Gyűjtőalbum** – a gyűjtőalbum szettjei és tételei, szett-jutalmakkal (EntityDatabase, `public/data/gyujtoalbum`) | – |
| `napi-kihivasok/` | **Napi kihívások** – célok, szinttartomány, nehézségenkénti jutalmak (EntityDatabase, `public/data/napi-kihivasok`) | – |
| `szezonberlet/`, `veg-telen-torony/`, `becsulet-szintek/`, `vip-szintek/`, `foglalat-bovites/` | **Játékrendszerek** – generált `.md` tábla-oldalak (`tools/build_game_data.py`) | – |
| `receptek/` | **Kézműves receptek** – kliensből generált adatbázis | – |
| `dragako-kalkulator/`, `runa-kalkulator/`, `hasadekero-kalkulator/` | **Kalkulátorok** – drágakő- és rúnafejlesztés (`UpgradeCalculator.astro`, `public/data/dragako`, `public/data/runa`), valamint a Hasadékerő szintjei és fejlesztési költsége (`RiftForceCalculator.astro`, `public/data/hasadekero`) | – |
| `teljesitmenyek/` | **Teljesítmények** – kliensből generált adatbázis | – |
| `terkep-kazamata/` | **Térképek és Kazamaták** – típus, szint, helyszín | `.md` |
| `kuldetesek/` | **Küldetések** – szint, fejezet, térkép, jutalom | `.md` |
| `wiki/` | **Wiki** – szócikkek, fogalmak, szereplők, valamint az útmutatók (*Az adatbázisok használata*, *AI-felhasználás és forrásmegjelölés*); a **Frissítések** lap az oldal saját változásainak naplója | `.mdx` |
| `index.mdx` | kezdőlap (hero + `HomePage.astro`: futó események, adatbázisok, kasztok, hírek) | – |

**Változásnapló (Wiki → Frissítések).** Az oldal saját fejlesztéseit a
`src/content/docs/wiki/frissitesek.mdx` lap naplózza (dátum szerint, legfrissebb elöl,
magyarul). Minden látható újítás vagy javítás után ide is be kell írni egy jegyzetet –
így a látogatók is nyomon követhetik, min dolgozunk. A játék hivatalos frissítései
(patch notes) külön gyűjteményben vannak: `frissitesek/`, „Játék frissítései”.

Az oldalsávon a kliensből generált adatbázisok egyetlen **Adatbázisok** fül alatt,
közvetlen linkekként jelennek meg (`astro.config.mjs` `sidebar`): Tárgyadatbázis,
Szörnyek, Bossok, NPC-k, Szettek, Állapothatások, Kézműves receptek, Teljesítmények,
Térképek és Kazamaták, Küldetések. Az **Eventek** fül alatt van az „Akciók és boltok”
oldal is. Külön **Kalkulátorok** fül alatt vannak a fejlesztés-kalkulátorok:
Drágakő-kalkulátor, Rúna-fejlesztés, Hasadékerő-kalkulátor.

A **kezdőlap** (`src/components/HomePage.astro`) valós adatokból épül: a fórum-naptár
szerint éppen futó események (bannerrel, időponttal), az adatbázisok elemszámai és
gyorslinkjei, a kasztok ikonnal/szereppel, a legfrissebb hírek és frissítések, az aktív
bónuszkódok (a `public/data/bonuszkodok/index.json`-ból: a 4 legfrissebb aktív kód jutalommal
és érvényességgel), valamint a kezdő lépések. A hero gombjai a Tárgyadatbázisra, az Eventekre és a
Kezdő útmutatóra mutatnak.

**Tartalomjegyzék („Ezen az oldalon”).** A Starlight a tartalomjegyzéket a Markdown-fejlécek
alapján építi; a `src/components/Head.astro` override ezt egészíti ki: a lista élén a lap
**h1**-je (az oldal címe) szerepel, utána a sablonok által renderelt **h2** szakaszok
(`src/lib/page-toc.mjs`: eseményoldalakon Időpontok, Mini események, Haladási sáv, Lehetséges
jutalmak, Változatok, Érintett térképek, Kapcsolódó küldetések/teljesítmények/szörnyek;
kasztoldalakon Főbb tulajdonságok, Képességek, Kaszt-talentek, Hírnév-tulajdonságok, Tudás- és
csoport-talentek), végül a Markdown-szócikk h2/h3 fejlécei. Minden hivatkozás az adott
szakasz horgonyára (`#idopontok`, `#kepessegek`, `#_top`…) mutat, és a Starlight saját
görgetéskövetése működik rajta.

A jobb oldalsávban a tartalomjegyzék **becsukható, alapértelmezetten csukott**
(`src/components/TableOfContents.astro`, Starlight `TableOfContents` override): egy
`<details>` nyitó gombja a könyv ikonos, feltűnő „Ezen az oldalon” `<summary>` (nyíl
forgatással jelzi az állapotát), alatta a Starlight saját listája jelenik meg. A kinyitott
állapot nem tárolódik (minden oldalon/lapon újra csukott). Mobilon a Starlight lenyíló
tartalomjegyzék-sávja szintén csukott, és ugyanezt a könyv ikont kapja (CSS-maszk,
`--dso-book-icon` a `custom.css`-ben).

Asztali nézetben (≥ 72rem) a jobb oldalsáv **nem foglal helyet** (`custom.css`): a középső
tartalom középre igazítva a teljes szélességet használhatja, és a szokásos 45rem helyett a
rendelkezésre álló szélességig (legfeljebb 56rem) tágul (`--sl-content-width:
clamp(45rem, 100% - 3rem, 56rem)`), a „Ezen az oldalon” gomb pedig a jobb felső sarokban
lebeg – nyitva a panel alatta, a tartalom fölött jelenik meg (nem tolja el). Keskenyebb
asztali nézetben (≤ 92rem) a csukott gomb csak a könyv ikont és a nyilat mutatja, hogy ne
takarja a tartalmat.

További mappák: `src/components/` (SiteTitle, Hero, Footer, Head, Infobox, YouTube, LinkCard,
CollectionList, HomePage, EventList, EventTemplate, EventTiming, ItemCard, ItemDatabase,
EntityDatabase, UpgradeCalculator, RiftForceCalculator, BonusCodeTools, ClassTemplate,
MarkdownContent, TableOfContents),
`src/lib/` (`event-calendar.mjs`, `game-text.mjs`, `page-toc.mjs`),
`src/plugins/` (`remark-wikilink.mjs`, `remark-dso-links.mjs`), `src/styles/custom.css`
(DSO-téma), `public/admin/` (Sveltia CMS), `public/media/` (képek), `tools/` (Python
scriptek a kliens assetjeihez).

## SEO (keresőoptimalizálás)

- **`public/robots.txt`** – mindent enged, kivéve a szerkesztőt (`/admin/`) és a kereső
  indexét (`/pagefind/`); a `Sitemap:` sor a `https://dsowiki.hu/sitemap-index.xml`-re mutat
  (a sitemapot a Starlight `@astrojs/sitemap` integrációja generálja a build során).
- **Open Graph / Twitter** – a Starlight adja az `og:title` / `og:description` / `og:url` /
  `og:locale` / `og:site_name` és a `twitter:card` címkét; az `astro.config.mjs`
  `starlight({ head: [...] })` blokkja teszi be az **OG-képet** (`/media/dso-og.png`,
  1200×630), a `theme-color`-t és az `apple-touch-icon`-t. Az OG-képet a
  `tools/build_site_media.py` állítja elő (`build_og_image`: sötét gradiens, sárkány-logó,
  felirat; a betűtípus a rendszerből, ha nincs, a felirat kimarad).
- **Strukturált adat (JSON-LD)** – a `src/components/Head.astro` override teszi be
  (`src/lib/seo.mjs` `buildJsonLd`): `@graph` a Szervezettel, a Webhellyel, az oldallal
  (`WebPage`, illetve a `datum:` mezővel rendelkező cikkeknél `Article` `datePublished` /
  `dateModified` értékkel) és a **morzsamenüvel** (`BreadcrumbList`; a szakasznevek a
  `src/content/docs/<szakasz>/index.*` `title` mezőjéből jönnek). A `frissitve:` / `datum:`
  frontmatter-dátumok a `dateModified`-be kerülnek.
- **Címszerkezet** – minden oldalon pontosan egy `<h1>` van (a Starlight címe); a
  dokumentum `<title>` alakja „<oldal címe> | Heredúr”. A kezdőlap `title:` mezője ezért
  „Drakensang Online wiki”, a nagy címsor a `hero.title`-ből jön (márkanév).
- **AI-asszisztensek és forrásmegjelölés** – a `robots.txt` külön csoportban engedélyezi a
  kereső- és AI-crawlereket (GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-User,
  Claude-SearchBot, PerplexityBot, Perplexity-User, Google-Extended, Applebot(-Extended),
  CCBot, Bytespider, Amazonbot, cohere-ai, DuckAssistBot, Meta-ExternalAgent,
  Meta-ExternalFetcher, YouBot, MistralAI-User, AI2Bot) `Allow: /` szabállyal, a `/admin/`
  és `/pagefind/` tiltásával. A **forrásmegjelölés kötelező** – a szabályt a
  `src/content/docs/wiki/ai-felhasznalas.mdx` lap írja le (CC BY-SA 4.0,
  a játékadatok © Bigpoint). Gépi belépők: `public/llms.txt` (az oldal térképe, a
  `/data/*.json` végpontokkal), `<link rel="license">` és `<link rel="describedby">` a
  `<head>`-ben, valamint `license` + `isAccessibleForFree` a JSON-LD-ben.
- **Hírfolyam (Atom)** – a `tools/build_feed.py` a `src/content/docs/hirek/*.md` és
  `src/content/docs/frissitesek/*.md` frontmatteréből állítja elő a `public/feed.xml`-t
  (40 legutóbbi bejegyzés, `datum:` szerint); a `<head>`-ben `rel="alternate"
  type="application/atom+xml"`. A workflow a build előtt futtatja.
- **Eseménynaptár (iCalendar)** – a `tools/build_ics.py` a `calendar.json`-ból írja a
  `public/esemenyek.ics`-t (max. 400 időpont, a legfrissebbek), `rel="alternate"
  type="text/calendar"` a `<head>`-ben; az Eventek lap hivatkozza.
- **Tárgy-források („Hol szerezhető”)** – a `tools/build_item_sources.py` a bolt-, esemény-,
  recept- és gyűjtőalbum-adatokból `public/data/forrasok/index.json`-t ír (`{ tárgy-id: [{k, n,
  d, u}] }`); az `ItemDatabase` a részletpanel megnyitásakor lustán tölti be és szakaszként
  jeleníti meg.
- **Adatbázis-böngésző (URL-állapot)** – az `EntityDatabase` a szűrőket és a rendezést az
  URL-be írja (`?q=…&g=…&k=…&lmin=…&lmax=…&s=…&sale=1`), megnyitáskor visszaolvassa, és
  „Link másolása” gombbal másolható a megosztandó cím.
- **Statikus listák az adatbázis-oldalakon** – az `EntityDatabase` (12 oldal) és az
  `ItemDatabase` a build során, szerver-oldalon renderel egy becsukható **tételes listát**
  (`details.dso-dbstatic`): 300, illetve 400 tétel névvel, típussal/csoporttal és a rekordra
  mutató horgonnyal (`#<id>`, illetve `#item=<id>`), valamint a csoportok darabszámával. Így a
  keresők és az AI-crawlerek is látják az adatbázis tartalmát (a HTML szövege 1,3–1,8 ezer
  karakterről 11–18 ezerre nő oldalanként). A lista a teljes adatbázis egy szelete.
- **Korlát** – a teljes rekordkészlet (13 455 tárgy, 2 972 szörny…) továbbra sem kerül a
  HTML-be: a böngésző JavaScripttel tölti be, az egyedi elemek `#<azonosító>` horgonnyal
  érhetők el (nincs külön URL). A nyers adat a `/data/…` JSON-okban mindenki (és minden
  AI-eszköz) számára elérhető, az `llms.txt` ezeket fel is sorolja.

## Wiki-hivatkozások

A Markdown/MDX tartalomban a következő szintaxis működik:

| Írás | Eredmény |
| --- | --- |
| `[[Heredúr]]` | link a cím vagy az `aliasok` alapján |
| `[[Heredúr\|a sárkány]]` | saját felirat |
| `[[Kezdő útmutató#Első lépések]]` | szakaszra mutató link |
| `[[targy:gem_amethyst_a]]` | tárgy a Tárgyadatbázisban, játék-ID alapján (felirat: a tárgy neve) |
| `[[targy:gem_amethyst_a\|Ametiszt]]` | tárgy saját felirattal |
| `[[targy:Aranyozott lóhere]]` | tárgy név alapján, ha a név egyértelmű |
| `[[szorny:g0012_normal_Herold]]` | szörny a Szörnyek adatbázisban (játék-ID alapján) |
| `[[npc:a0101_smith]]` | NPC az NPC-k adatbázisban |
| `[[szett:set_dwarf_undefeatables]]` | szett a Szettek adatbázisban |
| `[[recept:gem_amethyst_a_to_b]]` | recept a Kézműves receptek adatbázisban |
| `[[teljesitmeny:general_kill_heredur_01]]` | teljesítmény a Teljesítmények adatbázisban |
| `[[terulet:a0200_kingscity]]` | térkép vagy fejezet a Területek adatbázisban |
| `[[kuldetes:k0001-power-from-within]]` | küldetés a Küldetések adatbázisban |
| `[[video:adXg_nm3TfQ]]` | YouTube-videó beágyazása (ID; opcionális felirat: `[[video:ID – cím]]`) |
| `jatekId` | a frontmatter `jatekId` mezőjére is lehet hivatkozni |

Minden adatbázis-előtaghoz tartoznak magyar és angol változatok is (`szörny`, `monster`,
`set`, `recipe`, `achievement`, `area`, `quest`, `tárgy`), és a név alapján is működik, ha
egyértelmű (pl. `[[szorny:A romlás hírnöke]]`). A hivatkozott név a játék színét kapja
(tárgynál ritkaság, szörnynél rang, térképnél típus stb.), és hoverre **kártya** jelenik meg
a jellemző adatokkal, ugyanúgy, mint a tárgyaknál.

Az ismeretlen cél „törött linkként” (szaggatott, pirosas) jelenik meg, és a build naplójában
figyelmeztetés jelzi. A tárgyhivatkozások (`targy:` előtag) a generált
`public/data/targyadatbazis/*.json` adatokból oldódnak fel, és a
`/targyadatbazis/#item=<játék-ID>` horgonyra mutatnak (a részletpanel megnyitja a tárgyat).
A tárgyhivatkozás neve a játék **ritkasági színében** jelenik meg (közönséges, nem gyakori,
mágikus, ritka, epikus, egyedi, szett, mitikus), és az egérrel ráhúzva **hover-kártya**
(tooltip) nyílik: ikon, név, ritkaság, típus, szinttartomány, szett, leírás és egy
„Kattints a részletekhez” hivatkozás. A kártya a viewporton belülre igazodik (a
`src/components/Footer.astro` apró szkriptje tolja el, ha kilógna).
Ha egy tárgynév több tárgyra is illik, a build figyelmeztet, és a játék-ID-t kell használni
(a játék-ID és a kész `[[targy:…]]` hivatkozás a tárgy részletpanelének alján látható).
A frontmatterben használható mezők: `title`, `description`, `cimkek`,
`aliasok`, `tipus`, `jatekId`, `ikon`, `nehezseg`, `allapot`, `frissitve`, `generated`.

## Képek és videók a kliensből

A logó, a favicon és a festett hátterek az eredeti kliens csomagjaiból (`bundles_*.nb.*`)
lettek kinyerve – a forrást a `tools/` scriptek reprodukálják:

```powershell
# a kliens mappa alapértelmezés: %LOCALAPPDATA%\Temp\DSOClient
python tools/extract_client_assets.py --list "textures/ui/.*\.dds$"
python tools/extract_client_assets.py --match "textures/effects/dso_logo_01\.dds$" --out .client-cache
python tools/build_site_media.py   # -> public/media/*.webp, public/favicon.png
```

A kinyert nyers fájlok (`.client-cache/`) nincsenek a repóban, csak a kis méretű, webre
optimalizált kimenet. A színpaletta a kliens UI-textúráiból lett mintázva
(`src/styles/custom.css` fejlécében a források).

Videó beágyazása MDX-ben:

```mdx
import YouTube from '../../components/YouTube.astro';
<YouTube id="VIDEO_ID" title="Videó címe" />
```

## Tárgyadatbázis (kliensből generált adatok)

A **Tárgyadatbázis** adatai a játék klienséből generálódnak (nem kézzel szerkesztett MDX):

```powershell
python tools/extract_client_data.py    # item*.ert táblák + hu/en db.*.xml szövegek
python tools/build_item_database.py    # -> public/data/targyadatbazis/*.json
python tools/build_item_icons.py       # -> public/media/icons/*.webp (inventory ikonok)
```

- `public/data/targyadatbazis/index.json` – csoportok, ritkaságok, típusok, felszerelési
  helyek és tárgyszettek (metaadatok).
- `public/data/targyadatbazis/<csoport>.json` – az adott csoport tárgyai (név, angol név,
  típus, ritkaság, szinttartomány, szett, leírás, kliens ikon-útvonal).
- `public/media/icons/<ikon-út>.webp` – a tárgyak inventory ikonjai 64×64-es WebP-ben, a
  kliens 128×128-as DDS textúráiból (`export_win32/textures/<ICON>.dds`); a kliensben nem
  létező ikonokhoz átlátszó helyőrző kerül, hogy ne legyen 404.
- `tools/item_icons_manifest.json` – nyilvántartja, melyik kliens-bundle-ből készült az
  adott ikon (az inkrementális ikonfrissítéshez).
- A böngésző (`src/components/ItemDatabase.astro`) ezeket tölti be és kliens oldalon
  keres, szűr (csoport, típus, ritkaság, hely, szint), rendez és lapoz; a kiválasztott
  tárgy részletei az oldalsó panelen jelennek meg (`#item=<IDEN>` horgonnyal linkelhető).
  Az ikonok a listában, a részletpanelben és a szett tagjainál is látszanak. A lap tetején
  **kategória-áttekintő** (csoportonkénti darabszám, kattintásra szűrés), alján a statikus
  tételes lista (lásd az SEO szakaszt).
- **Alapértékek** (`base`) és **további tulajdonságok** (`ench`): a felszerelések
  (és a drágakövek) `BAES`/`ENCH` mezőjében az `enchantment*.ert` varázslat-sablonok
  azonosítói állnak (pl. `item_base_damage_boots`, `gem_healthpoints_a`). A builder
  ezeket a `MODI` mezőjükből oldja fel: a stat-összetevőt, az abszolút/relatív műveletet,
  a hatókört és a szintszorzó faktort (`damage_abs`, `health_abs`, `armor_abs`…).
  A **szinttől függő** abszolút értékek a kliens `progressions.ert` szorzótáblájából
  számolódnak; a panel három referencia-szinten mutatja őket: **100. (hivatkozási), 145.
  (a játék jelenlegi maximális tárgyszintje) és 200. (a kliens felső határa)** – pl.
  `+48–81 / +93–158 / +124–207`. Az
  `UseClassHitpoints` életerő-értékek a `player.ert` kaszt-szorzójával (sárkányharcos ×3,
  kalandvadász ×2,3, törpemester ×1,75, körmágus/lélekmágus ×1). A szükséges táblák
  (`enchantment*`, `progressions`, `player`, `itemset`) a `extract_client_data.py`
  `EXTRA_TABLES` listájában szerepelnek, a metaadatokat (stat-feliratok, szintszorzók,
  kaszt-szorzók) az `index.json` tartalmazza (`statLabels`, `progression`, `classHealth`,
  `classNames`).
- **Szett-effekt**: a szett-tag tárgy (pl. a `set_warrior_norselands_01` szett tagja)
  részletpanelén a szett darabszámhoz kötött bónuszai is megjelennek (a `Szettek`
  adatbázissal közös értelmezéssel). A szettek `MODI` mezőjét a közös
  `tools/set_effects.py` modul fordítja magyarra: stat-sorok (`Sebzés: +2859`,
  `Ellenállás (tűz, jég, …)`, `Védelmi érték`), állapothatás-leírások a kliens
  lokalizációjából (`gui.statuseffects.xml`, `db.statuseffect.xml`), talent-szintek,
  valamint a `#megjegyzés` kulcsú sorok. A hover-kártya (`ItemCard.astro` /
  `remark-wikilink.mjs`) is mutat egy rövid alapérték- és szett-effekt-összefoglalót.
- **Egyedi módosítók (`UNMO`) – leírás és alapértékek**: a tárgyak `UNMO`
  (UniqueModifier) mezőjét a `set_effects.describe_item_modifiers()` értelmezi
  (`#megjegyzés` szövegek, állapothatások, `Localize`, talent-szintek → **leírás**;
  a felirat nélküli numerikus statok → **alapértékek**). Így leírása/alapértéke lett
  az **ékköveknek** (`EquipmentJewel`), **ősi trinketeknek** (`EquipmentAncient`),
  **rúnáknak** (`EquipmentRune` – az `ENCH` statjaik is az alapértékek közé kerülnek)
  és az **egyedi felszereléseknek** (pl. mítikus évfordulós fegyverek, `*_undefeatables`
  fegyver-kiegészítők). A feliratos szövegekben a `{0:s}` / `{5:s}` / `{0:s:value}`
  helyek az effekt értékével töltődnek (`forceShowAsPercentage` → százalék; a nagyon
  kicsi százalékok 3–4 tizedesjeggyel jelennek meg, pl. `+0,005%`).
  A relatív `Item*` módosítók „(tárgyra)” jelölést kapnak (`x: 1`), az `UNMO`-ból
  származó viselőre ható bónuszok nem. Az `UNMO` `Item*` statjai a tárgy
  szintjével skálázódnak (`progressions.ert`, ha a tárgy nem `NoScaling`).
- A szett-tagság az `itemset.ert` `STPA` mezőjéből jön: a `;` a darabokat (helyeket),
  a `|` ugyanazon darab **változatait** választja el (pl. a Templomőrök szívének
  tűz/jég/víz/élet/halál változata, a Dűnék ékszereinek 01–04 változata, a
  `set_all_zahir_01` 28 tétele). Mindegyik változat a szett része; a `Szettek`
  oldalon egy darabként, „N változat” jelöléssel szerepelnek, a darabszám a
  helyek (nem a változatok) száma. A kliensben lokalizált cím nélküli szett (pl.
  a két mítikus gyűrűt, `all_mythic_ring_life` / `all_mythic_ring_death` tételeket
  tartalmazó `set_all_rings`) az azonosítójából képzett névvel (`All rings`) és
  „nincs lokalizálva” jelöléssel kerül be.
- A **nem szett ritkaságú, de szett-tag tárgyak** (jelenleg 52 mítikus darab, pl. a
  Vörös Draco készlet tagjai, a Fagyos hideg és az Elfeledett dicsőség darabjai) külön
  bejegyzésként is bekerülnek a `Szettek` adatbázisba (`kind: targy`, a „Típus” szűrőben
  *Szett effektes tárgy*): a bejegyzés a tárgy nevét/ritkaságát, típusát, helyét és
  szinttartományát, valamint a szettjének bónuszait és darabjait mutatja; a csoportja a
  szettjéével azonos. A `Tárgyadatbázis`-ban ugyanezek a tételek `set` mezővel és a
  szett-effekt blokkal szerepelnek.

### Frissítés játékfrissítés után

Ha a játék kliens frissül (új vagy módosított bundle-ök a `%LOCALAPPDATA%\Temp\DSOClient`
mappában), egy paranccsal újraépíthető az egész adatbázis:

```powershell
python tools/update_item_database.py            # adatok + ikonok frissítése
python tools/update_item_database.py --build    # + az oldal buildjének ellenőrzése
```

(A fórum-naptárral együtt, jelentéssel és opcionális commit/push-sal: lásd lentebb a
[Frissítés (fórum vagy játék)](#frissítés-fórum-vagy-játék) szakaszt – `tools/refresh_site.py`.)

A script végigfuttatja a fenti pipeline-t, és kiírja, mi változott az előző adatbázishoz
képest (új/törölt/átnevezett tárgyak, szettek, ikonok). Az ikonok **inkrementálisan**
frissülnek: csak az új vagy változott ikonok konvertálódnak újra, a már nem használtak
törlődnek. További opciók: `--skip-icons` (csak adatok), `--force-icons` (minden ikon
újraépítése), `--source <mappa>` (másik kliens mappa).
- Névfeloldás: magyar fordítás (`language/hu`), ha nincs, angol (`language/en`), ha az
  sincs, a tábla `NAME` mezője (ha olvasható). A magyar nélküli tételek a listában `EN`
  jelölést kapnak; a leírásoknál ugyanez a sorrend.
- Leírások: elsődlegesen a tábla `LoID` kulcsa, ha az nincs, a cím kulcsából képzett
  `…Desc` (`LoIT` → `Desc`), majd az `<IDEN>Desc` / `_Desc` / `Description` (illetve a
  `BAES` alap-varázslat-azonosítók) változatai. Így a tárgyak mintegy 5000 leírása kerül
  be (a kliensben az alapfelszereléseknek és a hagyományos drágaköveknek nincs szöveges
  leírása). A játék színkódjai (`<cRRGGBBFF>`, `<Rarity…Start>`, `</>`, `</n>`, `<i>`) a
  részletpanelben színes/kiemelt szövegként jelennek meg.
- A feldolgozás kihagyja a belső/elavult táblákat (`itemlegacy*`, `item_unused`,
  `item_debug`, `item_templates`, `item_event_old`, `qa_items`).

## Kasztoldalak (kliensből generált adatok)

A kasztok adatlapjai közös sablont használnak (`src/components/ClassTemplate.astro`),
amit a `src/components/MarkdownContent.astro` Starlight-override tesz be minden kasztoldalra
a frontmatter `kasztId` mezője alapján (`warrior`, `ranger`, `mage`, `dwarf`, `necro`).
A sablon a következőket jeleníti meg a kliens adataiból: szlogen, leírás (szerep, előny,
hátrány, harcmód), „Főbb tulajdonságok” táblázat (erőforrás, bonyolultság, fegyverstílus,
kezdő képesség és felszerelés), **képességek** ikonnal, leírással, szinttel, max. szinttel,
töltési idővel, típussal és sebzéstípussal, valamint képesség-talenttel; továbbá a
kaszt-talentek, a hírnév-tulajdonságok (Fame) és a tudás-/csoport-talentek.

```powershell
python tools/extract_client_data.py    # kaszt-táblák + hu/en db.* és gui.* szövegek
python tools/build_class_data.py       # -> public/data/kasztok/*.json
python tools/build_item_icons.py       # a képesség-/talentikonok is ide kerülnek
```

- `public/data/kasztok/<id>.json` – kasztnév (hu/en), szlogen, szerep, leírás, erőforrás,
  fegyverstílus, kezdő képesség és felszerelés, képességek, kaszt-talentek,
  hírnév-tulajdonságok, tudás-/csoport-talentek (mind ikon-útvonallal). A talenteknél a
  **magasabb talentumszintek leírása** (`…Description2`, pl. „Elérhetővé válik a 2. szinten: …”,
  „Növekedés talentumszintenként: …”) `description2` mezőként kerül az adatba, és a
  képesség-/talentkártyán a fő leírás alatt, elválasztóvonallal jelenik meg (100 talent
  érintett a magyar szövegekben).
- A képességleírásokban a kliens `{0:t:…}` értékhelyei `X` jelölést kapnak; a játék
  színkódjait a `src/lib/game-text.mjs` `renderGameText` függvénye alakítja HTML-re
  (a tárgyadatbázis és a kasztoldalak is ezt használják).
- A `tools/update_item_database.py` játékfrissítésnél a tárgyak mellett a kasztadatokat is
  újraépíti, az ikonokat pedig a közös ikon-manifest kezeli.

## Világ-adatbázisok (szörnyek, területek, küldetések)

A tárgyak mellett a kliensből kinyert adatokból három további adatbázis épül, közös
böngészővel (`src/components/EntityDatabase.astro`):

| Adatbázis | Oldal | Tartalom |
| --- | --- | --- |
| Szörnyek | `/szornyek/` | rang (szörny, bajnok, vezető, őrző, boss…), régió, szint, életerő, páncél, ellenállások, képességek (típus, sebzéstípus, célzás, hatótáv, töltési idő), rang-szorzók, **szörny-típus** (`ViTy`), **méret** (`ASID`), pajzs (`SHLD`), **szint-skálázás** (`SCTY`), modell (`GRFX`) és modell-azonosító (`ChrS`) |
| Területek | `/terkep-kazamata/` | térképek (típus, régió, szinttartomány, fejezet, utazási pont) és történeti fejezetek |
| Küldetések | `/kuldetesek/` | küldetésszövegek (ajánlat, folyamat, befejezés) és célok, helyszín szerint csoportosítva |

## Kiegészítő adatbázisok (teljesítmények, szettek, receptek, NPC-k)

Ugyanazzal a böngészővel, a kliens adataiból (`tools/build_extra_data.py`):

| Adatbázis | Oldal | Tartalom |
| --- | --- | --- |
| Teljesítmények | `/teljesitmenyek/` | kategóriák és alkategóriák, teljesítménypont, cél, leírás, jutalom-titulusok; **jelvény** (`ICCO`) és **jelvény-ikon** (`cIIC` → `public/media/icons/achievements/…`), **jutalom-tárgyak** (`ITMT`/`ITAM`), előfeltétel (`PREQ`), esemény (`EvId`) |
| Szettek | `/szettek/` | tárgy-szettek kaszt szerint: darabok (a tárgyadatbázisból feloldva) és a darabszámhoz kötött bónuszok (stat-értékek a szintszorzóval, állapothatás-leírások a kliens lokalizációjából); a nem szett ritkaságú, de szett effektes tárgyak (pl. mítikus darabok) külön bejegyzéssel (`Szett effektes tárgy`) |
| Kézműves receptek | `/receptek/` | drágakő-fejlesztés/-egyesítés, bájitalfőzés, lőszerkészítés, küldetés-receptek, hasadékerő-fejlesztés: összetevők és eredmény; az eljárás (`TaRu`) magyarul (tárgy fejlesztése, speciális tárgy készítése…) |
| NPC-k | `/npck/` | név, szerep (kereskedő, kovács, képző, küldetésadó…), helyszín, **foglalkozás** (`PRLI` lokalizálva / `PROF`), **bolt** (`SHID`), esemény (`EvId`), modell és **portré** (`PORT` → `public/media/icons/npc_portraits/…`, a `wip` helyőrző kihagyva) |

A böngésző kliens oldalon keres, szűr (csoport, típus, szint), rendez és lapoz; a kiválasztott
elem részletei az oldalsó panelen jelennek meg, és `#<azonosító>` horgonnyal linkelhető.
A lapokról a `[[szorny:<ID>]]`, `[[terulet:<ID>]]`, `[[kuldetes:<ID>]]`,
`[[teljesitmeny:<ID>]]`, `[[szett:<ID>]]`, `[[recept:<ID>]]` és `[[npc:<ID>]]`
wiki-hivatkozások mutathatnak rájuk (név alapján is, ha egyértelmű), ugyanazzal a
hover-kártyával, mint a tárgyaknál.

```powershell
python tools/extract_client_data.py    # tárgy-, kaszt-, világ-, kiegészítő és esemény táblák + szövegek
python tools/build_world_data.py       # -> public/data/szornyek, teruletek, kuldetesek
python tools/build_bosses.py           # -> public/data/bossok (boss-rangú szörnyek)
python tools/build_extra_data.py       # -> public/data/teljesitmenyek, szettek, receptek, npck
python tools/build_status_effects.py   # -> public/data/hatasok (állapothatások, 15 tábla)
python tools/build_calculators.py      # -> public/data/dragako, runa (fejlesztés-kalkulátorok)
python tools/build_riftforce.py        # -> public/data/hasadekero (Hasadékerő-kalkulátor)
python tools/build_game_data.py        # -> public/data/bolt, gyujtoalbum, napi-kihivasok + 5 tábla-oldal
python tools/build_event_data.py       # -> public/data/esemenyek
python tools/build_sale_pages.py       # -> src/content/docs/akciok/index.md (akciók és boltok)
python tools/fetch_event_calendar.py   # -> public/data/esemenyek/calendar.json (fórum-naptár)
python tools/build_event_pages.py      # -> src/content/docs/eventek/*.md (generált eseményoldalak)
python tools/build_item_sources.py     # -> public/data/forrasok/index.json („hol szerezhető”)
python tools/build_feed.py             # -> public/feed.xml (Atom hírfolyam)
python tools/build_ics.py              # -> public/esemenyek.ics (iCalendar naptár)
```

A kliens verziója: az `extract_client_data.py` a kliens futtatható fájljából
(`dlcache/dro_client64.exe`, ill. `dro_client.exe`) olvassa ki a játékban is látható
release-verziót (`release261_240` → **release261.240**), a mellette lévő build-dátumot
(`Dec 16 2026 12:33:49` → **2026-12-16 12:33**) és az architektúrát (`64-bit`); emellett a
launcher `dlcache/manifest2.xml` build-számát (`131` → 1.131) és a `dlcache/__root.txt`
adat-azonosítóját. Mindez a `public/data/kliens.json` fájlba kerül, és a lábléc jogi
nyilatkozata (`Footer.astro`) jeleníti meg:
„A játékadatok a Drakensang Online kliens **release261.240** verziójából származnak
(64-bit · 2026-12-16 12:33 · adat-azonosító: 4312d8db).”
A `tools/update_item_database.py` a frissítéskor ezt is újraírja.

- `public/data/<adatbázis>/index.json` – metaadatok (csoportok, típusok) és a keresőindex.
- `public/data/<adatbázis>/<csoport>.json` – a csoport teljes rekordjai (részletek, szakaszok).
- A `tools/update_item_database.py` játékfrissítésnél ezeket is újraépíti.

## Állapothatások, Bossok, Akciók

Három további adatkészlet (`EntityDatabase`-böngészővel, illetve generált oldallal):

| Adatbázis | Oldal | Script | Tartalom |
| --- | --- | --- | --- |
| Állapothatások | `/hatasok/` | `tools/build_status_effects.py` | 15 hatás-tábla (`statuseffect`, `_player`, `_events`, `_newclass`, `_mounts`, `_stickerbook`, `_talents`, `_buff`, `_pvp`, `_quest`, `_shrines`, `_talents_group`, `_talents_wisdom`, `_newclass_talents`, `_asia`) sorai, amelyeknek van lokalizált neve (2 326): név (`LcID` vagy `IDEN`+„Title”), leírás (`IDEN` / `…Desc`), ikon (ha van a `public/media/icons`-ban), **Jelleg** a `GROU` jelzőkből (negatív: Debuff/DebuffUI/CrowdControl/DamageOverTime; pozitív: Buff/BuffUI/Heal; kinézet: Costume/Skin/Vanity; kedvenc: Pet; aura; egyéb), **Csoport** (`DisabledMatchPvP` → PvP-ben tiltott / általános). `[[hatas:<ID>]]` hivatkozás rá. |
| Bossok | `/bossok/` | `tools/build_bosses.py` | a `szornyek` adatbázis boss-rangú rekordjai (Boss, Főboss, Torony-boss; 164), a részletekkel és a „Képességek” szakasszal. `[[boss:<ID>]]` hivatkozás. |
| Akciók és esemény-boltok | `/akciok/` | `tools/build_sale_pages.py` | generált `.md`: kedvezmények az `events_sales` `SALE` soraiból (cél a `sale_event_<cél>_all_<NN>` azonosítóból), kereskedő-ajánlatok (Gnób ajánlatai, limitált ajánlatok, különleges kereskedő, napi akciók) a `public/data/esemenyek/` jutalom-referenciáival (`[[targy:ID]]`, ha van a tárgyadatbázisban, különben `ID` kódként). |

Az `EntityDatabase` az opcionális `icon` mezőt a listában és a részletes fejlécben is
megjeleníti, és elrejti a Szint szűrőt, ha egyik rekordnak sincs szinttartománya
(pl. állapothatások).

## Játékrendszerek (bolt, gyűjtőalbum, napi kihívások, szezonbérlet, torony, PvP, VIP)

A `tools/build_game_data.py` a kliens játékrendszer-tábláiból állít elő három
`EntityDatabase`-adatbázist és öt generált tábla-oldalt. A táblákat az
`extract_client_data.py` `EXTRA_TABLES` listája nyeri ki (`offer*`, `shop*`, `itemcurrency`,
`stickerbook*`, `dailychallenges`, `seasonpass*`, `endlesstower*`, `honorlevels.xml`,
`highscorerankrewards`, `overall*rankingrewards`, `battlegroundsettings`, `viplevels`,
`privileges`, `veteranlevels`, `xplevels`, `xpfactors`, `talentxplevel*`, `stacksize`,
`socketextensioncosts`, `difficultyfactors`, `travelcosts`, `equipmentskin`,
`ingredient_bag`, `wishingwell`, `hatcheggs`, `craftingcakes`, `equipmentcolor`), valamint a
`language/{hu,en}/maps.xml` (térképnevek).

- `public/data/bolt/` – bolt-ajánlatok **tárgyak szerint** (2123): `kind` = ajánlat-típus
  (`OfCt`, pl. páncél, bájital, hátas, esemény-ajánlat), `group` = bolt-család
  (`alchemist_hub*` → gyógyszerész, `crafting_hub*` → kézműves, `equip_hub`/`smith_hub` →
  felszerelés, `gambler_trader`/`jewelry_hub` → ékszerész, `monger_*` → esemény-kereskedő,
  `global_rc_trader`/`privileged_trader_hub_all` → andermant-bolt …). A `sections` az ajánlatokat
  sorolja (ár, darabszám, bolt, kedvezmény). Ár: `PRRC` = andermant, `PRVC` = érme,
  `PRGP` = arany, `PRIC`/`PREC` = a bolt pénzneme (az `itemcurrency` `CURI` tárgya) vagy
  „tárgy-pénznem” / „esemény-pénznem”, `PRAR` = különleges pénznem; a kedvezmény a
  `DISC`/`CSTO` `esemény:0.x` párjaiból (%). Kihagyva: `offer_legacy`, `offer_QA`,
  `offer_packagecontent` (kivéve ha bolt hivatkozik rá), a `HIDE = True` ajánlatok és azok,
  amelyeknek a tárgya nincs a tárgyadatbázisban.
- `public/data/gyujtoalbum/` – a `stickerbookitem` 813 tétele: `kind` = fejezet
  (`sb_costume`, `sb_emotes` … a `SBCI`/`SBSI` szerint), `group` = szett (`SIDS`), a részletekben
  a `RUIT` ritkaság szerinti pontjai, a `sections`-ben a szett jutalom-létrája (`SRWD`
  `pont:tárgy:darab`). A nevek a tárgyadatbázisból (`ITMS`), a fejezet-/szettnevek a
  `db.stickerbookcategory` `…Title` kulcsaiból.
- `public/data/napi-kihivasok/` – a `dailychallenges` 1541 sora `(LcID, Tier, AObV)` szerint
  összevonva (123 kihívás): `kind` = `cICT` (boss/általános/PvP/főzős/visszatérő), `group` =
  tier, `level` = `MNPL`–`MXPL`; a `sections` „Változatok” a nehézségenkénti (`CHDI`) jutalmakat
  sorolja (`VC` = érme, `RC` = andermant, `HC` = dicsőségérme, `Loot:` = tárgy; a
  `,CharacterLevel` = karakterszinttel skálázódó). A leírás a `gui.window` `…_desc` kulcsaiból, a
  célok szörnyei a `szornyek` adatbázisból.
- Generált `.md` oldalak (`write_if_changed`, `generated: true`): `szezonberlet/` (küldetések a
  `seasonpassmissions` + a 60 szint három jutalom-sávja: `SPAF`/`SPAI`/`SPAS` = ingyenes/arany/
  vörös bérlet), `veg-telen-torony/` (az `endlesstower` 100 szintje, a név a `maps.xml`-ből, a
  jutalom az `FCRD` `Loot:`/`RC:` tokenjeiből), `becsulet-szintek/` (`honorlevels.xml` szintek és
  `pvptitleXX` rangok, `highscorerankrewards`/`overallrankingrewards`/`overallpvprankingrewards`
  helyezés-jutalmak `ROPF`–`RKPO`, `battlegroundsettings` PvP módok), `vip-szintek/`
  (`viplevels` `UNLE`/`Gift` + `privileges` `XPBo`, `veteranlevels`), `foglalat-bovites/`
  (`socketextensioncosts` foglalat-szintenként, `Racm`…`Ramy` ritkaság-oszlopokkal).
- A `update_item_database.py` a pipeline részeként futtatja (`build_game_data.main()`).

## Fejlesztés-kalkulátorok (drágakő, rúna)

A `tools/build_calculators.py` a kliens recepttábláiból (`craftingrecipes_gem.ert`,
`craftingrecipes_gem_combined.ert`) fejlesztési **láncokat** és **kombinált recepteket** állít
elő; ezeket az `UpgradeCalculator.astro` jeleníti meg a Drágakő-kalkulátor és a
Rúna-fejlesztés kalkulátor lapon.

- `public/data/dragako/index.json` – drágakő-láncok: `chains[]` (`id`, `tiers[]`: `id`, `name`,
  `rarity`, `icon`, valamint a lépés költsége: `dust` és `ticket` – az első szinten nincs),
  továbbá `material` (Fényes por) és `ticket` (Érték ékköve).
- `public/data/runa/index.json` – ugyanaz rúnákra (`material`: Rúnapor, `ticket`: Az érték
  rúnája) és `combos[]`: a több rúnából készülő (kombinált) receptek (`inputs`, `mats`,
  valamint az alapokig visszabontott `base` + `dust` + `ticket` + `steps`).
- A láncok a receptekből épülnek: egy lépés = az előző szint darabja + por (vagy 1 érték-tárgy);
  a gyökér (legkisebb szint) darabnak nincs receptje. A drágaköveknél 378 lánc (4270 szint), a
  rúnáknál 32 lánc (148 szint) és 5 kombinált recept; a kombinált rúnák egyben a saját láncuk
  00. szintjét is adják.
- A felület: kereső (névre és azonosítóra, ékezet nélkül is), találati lista, részletpanel a
  lánc lépéseivel (`#`, Eredmény, Alapanyag, por, érték-tárgy, Σ por) és az összesített
  szükséglettel; darabszám-mező a többszörözéshez; `Tárgyadatbázis →` link.

```powershell
python tools/build_calculators.py      # -> public/data/dragako, public/data/runa
```

## Hasadékerő-kalkulátor

A `tools/build_riftforce.py` a Hasadékerő (Rift Force) 100 szintjét állítja elő a kliensből; a
`RiftForceCalculator.astro` jeleníti meg a Hasadékerő-kalkulátor lapon.

- `public/data/hasadekero/index.json` – `title`, `kind` (Gyakori tárgy), `category`
  (Arkántároló), `itemLevel` (100), `goldPerAndermant` (100), `resources` (a költség-tételek:
  arany, Hasadékesszencia, Megtört mag – név, ikon), `total` (1→100 összesen) és `levels[]`:
  `level`, `id`, `name`, `rarity`, `icon`, `base` + `baseText` (végső sebzés csökkentése),
  `echoChance` + `echo` (hasadékvisszhang), `text` (a kliens leírása színkódokkal), valamint a
  lépés költsége: `gold`, `essence`, `core`, `andermant` (az 1. szinten mind 0).
- Az értékek forrása: `enchantment.ert` (`ItemRiftForce` → alapérték), `item_equip_unique.ert`
  (`UNMO`: `RiftEchoChance`, `RiftEcho`, a leírás kulcsa `rift_force_skill_lvNNN`),
  `craftingrecipes_equip_creation.ert` (`rift_force_lvNNN` recept: előző szint +
  Hasadékesszencia + Megtört mag; a `PRRC` = 1000 az andermant ár), a szövegek a
  `gui.statuseffects.xml`-ből. Az arany a recept andermant árának arany-egyenértéke
  (1 andermant = 100 arany → 100 000 arany lépésenként).
- A felület: kártya (név, típus, kategória, **Szint** mező és nyilak, alapérték, egyedi érték,
  ikon, a szint költsége és az andermantos fizetés), **Fejlesztés-kalkulátor** (jelenlegi és cél
  szint → összesített arany / Hasadékesszencia / Megtört mag / andermant), valamint egy
  becsukható **teljes szinttáblázat** (1–100).
- A Hasadékerő-receptek a Kézműves receptek oldalra is bekerülnek (`build_extra_data.py`
  `RECIPE_FAMILIES`: `craftingrecipes_equip_creation` szűrve a `rift_force_lv` előtagra,
  „Hasadékerő-fejlesztés” csoport).

```powershell
python tools/build_riftforce.py        # -> public/data/hasadekero
```

## Események (kliensből generált eseményoldalak)

A kliens `events.ert`, `events_legacy.ert`, `events_sales.ert` és `event_progressbar.ert`
tábláiból, valamint a `db.event.xml` szövegeiből a `tools/build_event_data.py` esemény-adatokat
állít elő; ezeket az `EventTemplate.astro` jeleníti meg az esemény oldalán.

- `public/data/esemenyek/index.json` – a 389 esemény összefoglalója (név, kategória,
  szinttartomány, ikon, darabszámok, év, sorrend, család).
- `public/data/esemenyek/families.json` – az **oldalra kerülő** események családokba
  (azonos című változatok) rendezve: fő változat (`primaryId`), változatok listája, év,
  hónap, sorrend, összefoglaló. Egy család = egy oldal.
- `public/data/esemenyek/<id>.json` – egy esemény teljes adata: leírás (a kliens `Progress`
  szövege a játék színkódjaival), kategória (`EVCA`), szinttartomány, banner/ikon,
  haladási sávok (gyűjthető tárgy + küszöbök és jutalmak, oldalakra bontva), jutalom-tárgyak
  (`AVIT`, leírással és szettnévvel a hover-kártyához), belépési helyszín (`TETA`), térképek
  (`EXMP`; a nevük a `teruletek` adatbázisból, ha ott nincs, a `language/hu/maps.xml`
  `maps.names` szövegeiből – és ha a térkép a területek között sincs, a név link nélkül
  jelenik meg), valamint a kapcsolódó küldetések, teljesítmények (`ACCA`) és szörnyek (`CMET`).

**Mely események kapnak oldalt?** Csak a kliens aktuális eseménytáblájából (`events.ert`)
származó, látható események: a `SILENT` (rejtett/technikai) sorok és a régi események
(`events_legacy.ert`, `events_sales.ert`) kimaradnak. A kliens nem tárol dátumokat, ezért a
„legutóbbi változás” becslése az esemény saját tartalmában (azonosító, jutalmak, küldetések,
szörnyek, teljesítmények) talált legfrissebb évszámon alapul (2023 előtti évjelölésű
azonosító → régi esemény). A visszamenőleges időrendhez az évszám és szezonális eseményeknél
a szezon (hónap) adja a `sorrend` értéket; a teljesítmény-kategórián (`ACCA`) osztozó
események átveszik egymás évszámát.

A **Tél ünnepe** (`tel-unnepe`) külön szabály: a fő esemény (`christmas_2012`, a téli
ajánlattal és az ajándék-sorokkal) egy család, a **mini eseményei** – a *Kranparusz
rémségei* 1/3, 2/3, 3/3 (`e_chr_2015_challenge_01…03`) és a *Fagyott mező*
(`e_chr_2015_challenge_04`) – külön oldalt kapnak, `parent: tel-unnepe` jelöléssel. A régi
azonosítójuk ellenére is aktuálisak (minden évben megismétlődnek). A fő eseményhez a kézi
oldal tartozik (`teli-fesztival.md`, `eventId: christmas_2012`); annak „Mini események”
szakasza a négy rész kártyáját mutatja saját időponttal és állapottal (most fut / következő /
várható), a mini esemény oldalán pedig a „Része” sor linkel vissza a Tél ünepére. A fórum
naptárában a részek külön családként szerepelnek (`Kranparus' Terror 1/3` → 1/3 stb.),
ezért a jelenleg futó rész az oldalsávban és a kezdőlapon is „most fut” kiemelést kap.

**Generált és kézi tartalom ugyanazon az oldalon.** Az eseményoldalak kétfélék:

- **Generált oldal** (`generated: true`, ill. a `pages.json` szerint generált): a frontmatter
  kezelt mezőit (`title`, `description`, `eventId`, `sorrend`, `aliasok`, `sidebar`) a
  `build_event_pages.py` frissíti az adatokból, de a **Markdown-törzs és a nem kezelt
  frontmatter-mezők** (pl. `kezdet`, `vege`, `helyszin`, `jutalom`, saját `cimkek`) érintetlenül
  megmaradnak. Így a CMS-ben bármelyik generált eseményoldalhoz hozzáadható kézi leírás, és a
  következő adatfrissítés sem törli. (A `generated: false` beírásával az oldal teljesen kézivé
  tehető: onnantól a generátor nem nyúl hozzá.)
- **Kézi oldal** (pl. `esszencia-sivatag.md`, `teli-fesztival.md`): a generátor soha nem írja
  felül. Ha van `eventId`-ja, a kézi törzs fölé a sablon teszi be a kliens-adatokat
  (leírás, időpontok, haladási sávok, jutalmak, kapcsolódó tartalmak) – így a kézi leírás és a
  generált adat együtt jelenik meg.

- `tools/build_event_pages.py` a `families.json` alapján létrehozza/frissíti a
  `src/content/docs/eventek/<slug>.md` oldalakat (`eventId`, `sorrend`, `generated: true`,
  `sidebar: hidden: true`), a kézi oldalakat kihagyja, a már nem létező generált oldalakat
  törli. A `public/data/esemenyek/pages.json` tartja nyilván, mely oldal generált (`manual:
  false`) és melyik kézi (`manual: true`), valamint az oldal → esemény-család megfeleltetést.
- Az `Eventek` nyitóoldal (`EventList.astro`) a `families.json` és a tartalomgyűjtemény
  alapján kártyákat jelenít meg, **év szerinti csoportokban, visszamenőleges sorrendben**
  (a kézzel szerkesztett oldalak a `kezdet` dátumuk szerint sorolódnak be).
- A sablon (`EventTemplate.astro`) a játékbeli eseményablak mintájára jeleníti meg a
  **haladási sávokat**: függőleges sín, váltakozva jobbra-balra lévő jutalom-buborékok a
  mennyiséggel, alattuk a küszöb, a sáv alján az oldal gyűjthető tárgya és a `0 / max`
  pontállás. Egy eseménynek **több sávja** és egy sávnak **több oldala** lehet – ezeket
  fülek váltják. A **lehetséges jutalmak** ikonos csempékként jelennek meg.
- A haladási sávok jutalmain, a jutalom-csempéken és a gyűjthető tárgyakon **hoverre a
  tárgy kártyája** (tooltip) jelenik meg (`ItemCard.astro`, a wiki-hivatkozások kártyájának
  stílusával, leírással és szettnévvel) – minden eseményoldalon.
- A sablon minden hivatkozást a meglévő adatbázisokba tesz: tárgyak →
  `/targyadatbazis/#item=<ID>`, küldetések → `/kuldetesek/#<ID>`, teljesítmények →
  `/teljesitmenyek/#<ID>`, szörnyek → `/szornyek/#<ID>`, helyszín/térképek →
  `/terkep-kazamata/#<ID>`.
- Az esemény ikonjai/bannerjei a `textures/ui_event/…` textúrákból WebP-ként kerülnek a
  `public/media/icons/` mappába (a közös ikon-manifest részeként).
- **Dátumok nincsenek a kliensben** (kezdet/vége): ezeket a `kezdet`/`vege` frontmatter
  mezőkben kézzel kell megadni, ha ismertek.

### Esemény-naptár (a hivatalos fórum alapján)

A kliens nem tartalmaz dátumokat, ezért az időpontok a hivatalos fórum havi
esemény-bejelentéseiből származnak:
<https://board-en.drakensang.com/forums/event-announcements.120/> („Events coming in
&lt;hónap&gt;” témák, CET / UTC+1 időpontokkal).

```powershell
python tools/fetch_event_calendar.py            # 2023-tól napjainkig (hálózat)
python tools/fetch_event_calendar.py --from 2024-01
```

- `public/data/esemenyek/calendar.json` – esemény-családonként az összes hirdetett időpont
  (`start`, `end`, hónap, fórum-téma), valamint a nem hozzárendelt fórum-nevek listája.
  A fórum-eseménynév a család angol/magyar nevéhez illeszkedik (prefix/substring és kézi
  átnevezések, pl. `Happy Hour` → *Több andermantért*, `Winter Solstice` → *A tél ünnepe*).
- `public/data/esemenyek/pages.json` – eseményoldal (slug) → család-kulcs megfeleltetés
  (a `build_event_pages.py` írja; a kézi oldalakat is tartalmazza, pl. `teli-fesztival` →
  `tel-unnepe`).
- `src/lib/event-calendar.mjs` – build idejű segédek: éppen fut-e (`current`), következő
  hirdetett időpont (`next`), legutóbbi (`last`), a korábbi időpontok medián ismétlődési
  idejéből becsült várható időpont (`estimate`), ismétlődés-jelleg (havonta / évente / …).
- **Az eseményoldalakon** (`EventTiming.astro`) az „Időpontok” szakasz mutatja: *Most fut* /
  *Következő* / *Várható* / *Legutóbb*, valamint az összes hirdetett időpont lenyitható
  listáját; éppen futó eseménynél a fejlécben „most fut” címke és zöld kiemelés van.
  A kézi eseményoldalakon (pl. *A tél ünnepe*) is megjelenik (a `MarkdownContent` override
  a `pages.json` alapján).
- **Az Eventek lista** (`EventList.astro`) a legutóbbi hirdetett időpont szerint,
  visszamenőleges időrendben csoportosít (év szerint), és kiemeli az éppen futó kártyákat.
- **Oldalsáv**: az „Eventek” fül alatt, az Áttekintés alatt az **éppen futó események**
  jelennek meg „most fut” jelvénnyel és zöld kiemeléssel (az `astro.config.mjs` a
  `calendar.json` + `pages.json` alapján, build időben állítja össze).
- A `tools/update_item_database.py` a frissítéskor a naptárt is letölti
  (`--skip-calendar` kihagyja; hálózati hiba esetén a korábbi `calendar.json` marad).

#### Discord-forrás (`dsoapi` csatorna)

A Heredúr Discord szerver `dsoapi` csatornájára a hivatalos Drakensang Online
Discord-botok továbbítják a bejelentéseket – köztük a **#event-calendar** havi
posztját (`EVENTS COMING IN <hónap>`). A `tools/dsoapi_calendar.py` ezt dolgozza fel:

```powershell
python tools/dsoapi_calendar.py        # a pillanatkép frissítése a .discord-cache-ből + próba
```

- A kinyert időpontok a **`public/data/esemenyek/calendar-dsoapi.json`** pillanatképbe
  kerülnek (ez **verziózott** – a `.discord-cache/` nincs a repóban, a CI-ban sincs).
- A `fetch_event_calendar.py` minden futáskor: (1) ha van friss `dsoapi` cache,
  újraírja a pillanatképet; (2) a pillanatkép időpontjait beilleszti a naptárba –
  **csak a fórum-adatokból hiányzókat** (a fórum az elsődleges forrás; egyező család +
  kezdő + vég esetén a Discord-adat kimarad, tehát nincs duplikáció).
- A Discord-forrású időpontok `"source"` mezőt kapnak; a naptár `note` szövege is
  jelzi a két forrást.
- Így a Discord-gyorsabb adat akkor is bekerül, ha a fórum-bejegyzés még nem jelent meg
  (pl. január 2027 eseményei 2027-01-01-én a Discordról, a fórum még nem hozta).

## Frissítés (fórum vagy játék)

Ha új havi bejelentés jelenik meg a fórumon, vagy frissül a játék kliens, az oldal
adatbázisai és eseményoldalai egy lépésben frissíthetők:

```powershell
python tools/refresh_site.py                  # fórum (naptár + patchnotes) + játék (ha van kliens) + jelentés
python tools/refresh_site.py --forum          # csak a fórum-adatok (gyors, kliens nélkül is)
python tools/refresh_site.py --patchnotes     # csak a fórum-frissítések (patchnotes) frissítése
python tools/refresh_site.py --skip-patchnotes
python tools/refresh_site.py --game           # csak a játék kliens adatai
python tools/refresh_site.py --build          # + npm run build ellenőrzés
python tools/refresh_site.py --commit --push  # + git commit és push (a publikáláshoz)
python tools/refresh_site.py --source "C:\Users\...\Temp\DSOClient"
```

- **Fórum:** letölti a havi „Events coming in …” bejelentéseket, frissíti a
  `calendar.json`-t, és jelenti az új/eltűnt eseményeket, valamint az új/törölt
  időpontokat. Ha nem változott semmi, a fájl érintetlen marad (a `generated` időpont
  megőrzésével), így nem keletkezik felesleges commit.
- **Játék:** a `tools/update_item_database.py`-t futtatja (kinyerés, adatbázisok,
  eseményoldalak, ikonok, `kliens.json`), a saját változásjelentésével (új/törölt/átnevezett
  tárgyak, szettek, ikonok).
- **Jelentés:** a végén csoportosítva kiírja, mely fájlok változtak (`public/data/…`,
  `public/media/icons`, `src/content/docs/…`), és felsorolja az új/törölt eseményoldalakat.
- **Automatikus fórum-frissítés:** a `.github/workflows/deploy.yml` naponta (05:17 UTC)
  lefut, a build előtt letölti a fórum-naptárt; ha a `calendar.json` változott,
  visszacommitolja (`github-actions[bot]`, `contents: write`), majd újraépíti és publikálja
  az oldalt. Ha a fórum elérhetetlen, a build a korábbi naptárral fut tovább
  (`continue-on-error`). A játék kliens csak helyben érhető el, ezért a kliens-adatok
  frissítése helyi futtatást igényel (`refresh_site.py`), utána a push indítja a deployt.
- A játék kliens verziója (`release261.240`, build, architektúra, adat-azonosító) a
  frissítéskor a `public/data/kliens.json`-ba kerül, és a lábléc jogi részében jelenik meg.

### Fórum-frissítések (Patchnotes és karbantartások)

A hivatalos fórum „Patch Notes and Maintenance” szekciójából
(<https://board-en.drakensang.com/forums/patchnotes-and-maintenance.119/>) az utolsó
**3 év** bejegyzései kerülnek a **Frissítések** gyűjteménybe, magyar fordítással.

```powershell
python tools/fetch_patch_notes.py        # letöltés -> public/data/frissitesek/forum.json
python tools/translate_patch_notes.py    # fordítás -> public/data/frissitesek/translations.json
python tools/build_patch_pages.py        # oldalak -> src/content/docs/frissitesek/<slug>.md
```

- **Letöltés (`fetch_patch_notes.py`):** a szekció összes témájából kiválasztja az utolsó
  3 év (vagy `--since ÉÉÉÉ-HH-NN`) bejegyzéseit (patchnotes, kiadások, tartalmi frissítések,
  karbantartások), az első bejegyzést Markdownná alakítja (bekezdések, listák, linkek,
  képek), és eltárolja a `forum.json`-ba (`slug`, `title`, `date`, `kind`, `version`,
  `url`, `body`).
- **Fordítás (`translate_patch_notes.py`):** a szöveget a Google fordító nyilvános (gtx)
  végpontjával fordítja magyarra, de előtte a játék saját szókincséből származó
  kifejezéseket **helyőrzőkre** cseréli, majd a fordítás után a **kanonikus magyar**
  megfelelőket teszi vissza. A szótár forrásai: a tárgyadatbázis és a többi generált
  adatbázis `nameEn` → `name` párjai (kb. 8 700 név), a kliens nyelvi fájljainak
  angol–magyar szövegpárjai (több szóból álló kifejezések), valamint egy kézi
  kiegészítő lista (`EXTRA_TERMS`: pl. *Shadow of the Immortals* → „A halhatatlanok
  árnyéka”, *Grayshade* → „Szürkeárny”, *Whispering Vale* → „Suttogó-völgy”,
  *Ashen Plains* → „Hamusíkság”, *Shadow Corruption* → „Árnyrontás”, *Crafting* stb.).
  A fordítások a `translations.json`-ban tárolódnak, így a következő futás csak az új
  bejegyzéseket fordítja (`--force` mindet újra, `--only <slug>` egyet).
- **Oldalak (`build_patch_pages.py`):** bejegyzésenként egy `.md` oldal a
  `src/content/docs/frissitesek/` mappában (`title`, `description`, `datum`, `verzio`,
  `cimkek`: frissites + forum + típus, `tipus: frissites`, `forras` = fórum-URL,
  `generated: true`, `sidebar: hidden: true`), a törzsben a magyar fordítás, a végén a
  fórum-link. Ha egy bejegyzéshez még nincs fordítás, az angol szöveg jelenik meg
  figyelmeztetéssel. A kézi oldalakat (pl. `2026-decemberi-frissites.md`) nem érinti.
- **A Frissítések lista** (`frissitesek/index.mdx`, `CollectionList`) a `datum` szerint
  csökkenő sorrendben jeleníti meg a bejegyzéseket.
- **Automatizálás:** a napi deploy workflow a fórum-naptár mellett a patchnotes
  bejegyzéseket is letölti, lefordítja és legenerálja az oldalakat, majd ha bármi
  változott (`calendar.json`, `public/data/frissitesek/`, `src/content/docs/frissitesek/`),
  visszacommitolja és publikálja az oldalt. Az új bejegyzés tehát külön munka nélkül
  megjelenik (angol szöveggel is, ha a fordítás épp nem elérhető).

### Bónuszkódok (dsofun.com)

A Bónuszkódok gyűjtemény **Áttekintés** oldala (`src/content/docs/bonuszkodok/index.mdx`)
a <https://dsofun.com/en/bonus-codes/> teljes kódlistájából generálódik:

```powershell
python tools/build_bonus_codes.py      # letöltés -> public/data/bonuszkodok/index.json + az Áttekintés oldal
```

- **Letöltés:** a nyitó oldal és a „Load more” lapozása (`/en/wp-json/dso-bonus/v1/codes?lang=en&before=…`);
  ha a tanúsítvány érvénytelen, a szkript ellenőrzés nélkül próbálja újra. Hálózati hiba
  esetén a korábbi fájlok érintetlenül maradnak; változatlan adatnál nem ír újra semmit
  (a `generated` dátum is megmarad), így nem keletkezik felesleges commit.
- **Jutalmak magyarul:** a jutalom angol neve → a tárgyadatbázis (`public/data/targyadatbazis`)
  magyar neve és ID-ja (`nameEn` alapján; ha nincs, a magyar név alapján). Ahol a név több
  tárgyra illik (pl. `Essence of Vigor` – 5 változat) vagy nincs a kliensben (`Soul Essence`,
  `Dragan's Weapons`), a `REWARD_ITEM` / `REWARD_HU` táblák a szkript elején adják meg a
  feloldást.
- **Oldal:** `## Aktív kódok (N)` és `## Lejárt kódok (N)` táblázat (`Kód | Jutalom | Kiadva |
  Érvényes`), a jutalmak `[[targy:ID]]` hivatkozásként (hover-kártyával a Tárgyadatbázisból),
  alul a **Forrás** megjelölése; ha van kézi bejegyzés a gyűjteményben (a `index.mdx`-en
  kívül más `.md`/`.mdx`), akkor a „Kézi bejegyzések” szakasz (`CollectionList`) is
  bekerül. A fájl frontmattere `generated: true` – kézzel ne szerkeszd, futtasd a buildert.
- **Eszközök (`BonusCodeTools.astro`):** a generált táblázatok fölé kerülő eszköztár – kereső
  (kódra és jutalomra, ékezet nélkül is), **Mind / Aktív / Lejárt** szűrő, soronként **Másolás**
  gomb (vágólapra), a **lejárt szakasz alapból csukva** (gombbal nyitható; keresésnél
  automatikusan kinyílik, ha van találat). A komponens a DOM-ot alakítja (a fejlécek a
  Starlight `.sl-heading-wrapper` burkolójában vannak).
- **Adat:** `public/data/bonuszkodok/index.json` (`generated`, `source`, `counts`,
  `codes[]`: `code`, `published`, `valid`, `state` = `live`/`expired`, `rewards[]`:
  `name` (magyar), `en`, `qty`, `id`).
- **Automatizálás:** a napi deploy workflow a patchnotes után lefuttatja, és változás esetén
  visszacommitolja (`public/data/bonuszkodok/`, `src/content/docs/bonuszkodok/index.mdx`).
  Helyben: `python tools/refresh_site.py --bonuscodes` (a `--forum` és az alapértelmezett
  futás is tartalmazza; `--skip-bonuscodes` kihagyja).

## Discord-tudásbázis (átfogalmazandó nyersanyag)

A Heredúr Discord szerver csatornáin összegyűlt tudás (esemény-mechanikák, tippek,
számítások) a wikire kerül – **átfogalmazva**, saját megfogalmazásban. A nyers üzeneteket
egy bot tokenjével letöltő és kivonatoló két szkript segíti; a letöltött szöveg **nem**
verziózott és nem publikálódik.

```powershell
python tools/fetch_discord.py --whoami          # token és bot ellenőrzése
python tools/fetch_discord.py --list-guilds     # a bot szerverei (itt látszik a szerver-azonosító)
python tools/fetch_discord.py --list-channels   # csatornák, fórum-témák, szálak
python tools/fetch_discord.py                   # mindent letölt (inkrementális)
python tools/discord_digest.py --list           # a cache csatornái, méretekkel
python tools/discord_digest.py --channel event  # Markdown-kivonat a találó csatornákból
```

### Bot beállítása (egyszeri)

1. <https://discord.com/developers/applications> → **New Application** → **Bot**.
2. **Privileged Gateway Intents** → **Message Content Intent** bekapcsolása (enélkül a REST
   API üres `content`-et ad).
3. **OAuth2 → URL Generator** → scope `bot`, permissions *View Channels* + *Read Message
   History* (`66560`) → a bot meghívása a szerverre.
4. A token a repó gyökerében lévő `.env` fájlba kerül (`DISCORD_BOT_TOKEN=...`,
   `DISCORD_GUILD_ID=...`), vagy a `tools/.discord-token` fájlba, vagy környezeti
   változóba. Mindhárom helyi és nem verziózott (`.gitignore`).

### Letöltés (`tools/fetch_discord.py`)

- Csak **olvas** (bot token + `View Channels` / `Read Message History`); kérések között
  alapból 0,25 s szünet, a `429`-et és a rate limit fejléceket (`X-RateLimit-Remaining`,
  `Reset-After`) is kezeli, `5xx`-nél újrapróbál.
- Sorban végigmegy a szerver szöveges csatornáin (text, announcement, forum, media) és a
  szálakon/fórum-témákon (aktív + archivált nyilvános); az üzeneteket **inkrementálisan**
  tölti (`after=<legutóbbi id>`), a `.discord-cache/<szerver-id>/` mappába.
- Kapcsolók: `--channel <név-töredék...>`, `--exclude <...>`, `--no-threads`, `--limit N`,
  `--since ÉÉÉÉ-HH-NN`, `--full` (elölről), `--delay`, `--guild <id>`.
- Tárolt rekord: `id`, `ts`, `author`, `author_id`, `bot`, `content`, `attachment`,
  `embeds`, `reactions`, `reply_to`, `pinned`; a mellettük lévő `index.json` a
  csatorna-jegyzék (darabszám, első/utolsó időpont). **A `.discord-cache/` bármikor
  törölhető** – a következő futás újratölti.

### Kivonat (`tools/discord_digest.py`)

- A nyers JSON-ból csatornánként olvasható Markdown a `.discord-cache/digest/` mappába
  (`<sorszám>-<slug>.md`), fejlécben a téma, az időszak és az üzenetszám; minden üzenet
  időponttal és szerzővel, a mellékletek URL-jével, a reakciók számával.
- A kivonat tetején emlékeztető: **munkaanyag, nem publikálható**, a lényeget a wiki
  stílusában kell átfogalmazni.
- Kapcsolók: `--channel`, `--exclude`, `--since`, `--max-chars`, `--min-chars`, `--list`,
  `--print`.

### A tudás felhasználása

- A kivonatból kikerülő **tények** (mechanika, időpont, jutalom, számok) a megfelelő
  gyűjteménybe kerülnek: események (`src/content/docs/eventek/`), hasznos információk
  (`hasznos-informaciok/`), gyakori kérdések, kaszt-útmutatók stb.
- A szöveg **saját megfogalmazás** (CC BY-SA 4.0) legyen; a játékadatok a kliensből
  származnak, a hivatkozások `[[targy:ID]]` wikilinkek.
- Az új lapok a `src/content.config.ts` frontmatter-ét követik (`title`, `description`,
  `tipus`, `frissitve`, `cimkek`); az `index.mdx` a mappában `sidebar.hidden: true`.
- A publikált oldal óta lezajlott változás az oldal saját naplójába (`wiki/frissitesek.mdx`)
  kerül.

## Licenc

Az oldal célja a közösségi tudás megőrzése és szabad megosztása, ezért a saját tartalom
olyan szabad licenc alatt áll, amely a továbbadást és a feldolgozást is engedi, de
megköveteli a szerző megnevezését és az azonos feltételekkel való terjesztést; a kód
pedig a legmegengedőbb gyakori licencet kapja:

| Mi? | Licenc | SPDX |
| --- | --- | --- |
| **Az oldal kódja** – sablonok, stílusok, scriptek (`src/`, `tools/`, `public/admin/`, `astro.config.mjs`) | MIT – lásd [LICENSE](LICENSE) | `MIT` |
| **Saját szöveges tartalom** – wiki szócikkek, útmutatók, leírások, hírek, frissítések, magyar fordítások (`src/content/docs/`) | Creative Commons Nevezd meg! – Így add tovább! 4.0 Nemzetközi (CC BY-SA 4.0) | `CC-BY-SA-4.0` |
| **Adatbázisok összeállítása** – a kliensadatok válogatása, rendezése, a hozzáadott leírások és alapértékek (`public/data/`) | CC BY-SA 4.0 | `CC-BY-SA-4.0` |
| **A játékból származó nevek, ikonok, képek és adatok** | © Bigpoint GmbH – a fenti licencek **nem** terjednek ki rájuk | – |

- **CC BY-SA 4.0:** <https://creativecommons.org/licenses/by-sa/4.0/>
  (magyar nyelvű összefoglaló: <https://creativecommons.org/licenses/by-sa/4.0/deed.hu>).
  Átvételkor meg kell nevezni a szerzőt (*Heredúr – Drakensang Online magyar rajongói oldal
  szerkesztői*, illetve ha a lapon szerepel, az adott szócikk szerzője), fel kell tüntetni a
  licencet és a módosításokat.
- **MIT:** a teljes licencszöveg a [LICENSE](LICENSE) fájlban.
- **Bigpoint:** a Drakensang Online és minden kapcsolódó név, kép és tartalom a
  Bigpoint GmbH tulajdona; ezekre a fenti licencek nem adnak jogosultságot, csak a
  rajongói, nem kereskedelmi célú használatot. A saját (nem a játékból származó) tartalom
  a fenti licencek szerint használható.
- **Melyik fájlra melyik licenc:** ha egy fájl fejlécében más nem szerepel, a
  `src/content/docs/` és a `public/data/` alatti tartalom CC BY-SA 4.0, a `src/`, `tools/`
  és `public/admin/` alatti kód MIT licencű.
