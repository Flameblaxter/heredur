# Héredur – Drakensang Online magyar rajongói wiki

Statikus wiki és útmutató-oldal a **Drakensang Online** magyar közösségének.
Az oldal hangulata és színpalettája az eredeti játék klienséből származik.

- **Host**: GitHub Pages (ingyenes, publikus repó)
- **Generátor**: [Astro](https://astro.build/) 7 + [Starlight](https://starlight.astro.build/) 0.43
- **Szerkesztő**: [Sveltia CMS](https://sveltiacms.app/) a `/admin` alatt (böngészőből, vizuálisan)
- **Kereső**: Pagefind (magyar nyelvű stemminggel és felülettel)

> **Nem hivatalos rajongói oldal.** A Drakensang Online és minden kapcsolódó név, kép és
> tartalom a **Bigpoint GmbH** (és jogutódai) tulajdona. A részletes jogi nyilatkozat minden
> oldal legalján olvasható (a `src/components/Footer.astro`-ban szerkeszthető).

## Gyors indítás

```powershell
npm install
npm run dev      # http://localhost:4321/heredur/
npm run build    # statikus oldal a dist/ mappába
npm run preview  # a build eredményének előnézete
```

## GitHub Pages beállítás

1. Hozz létre egy **publikus** repót (pl. `heredur`), és tolja fel a kódot a `main` ágra.
2. A repóban: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. A `.github/workflows/deploy.yml` minden `main`-re történő push után buildel és publikál.
4. Az `astro.config.mjs`-ben állítsd be a saját adataidat:

```js
export const SITE = 'https://<felhasznalo>.github.io';
export const BASE = '/heredur'; // projekt-oldal; user-oldalnál vagy saját domainnél: '/'
```

A `BASE` értékét a Markdown-linkeket átíró remark plugin is megkapja, így a tartalomban
bátran írhatsz `/wiki/...` vagy `/media/...` útvonalat – a build automatikusan a helyes
előtaggal látja el őket. Saját domain később: `public/CNAME` + `BASE = '/'`.

## Tartalom szerkesztése (Sveltia CMS)

- Az admin felület: `https://<felhasznalo>.github.io/heredur/admin/`
- A beállítások: `public/admin/config.yml` – itt kell a `repo:` és a `site_url:` értékét a
  saját GitHub-fiókodra állítani.
- Bejelentkezés: GitHub fiókkal (a repóba írási joggal rendelkező felhasználók). A Sveltia
  támogatja az access tokenes gyors belépést és a PKCE/OAuth folyamatot is.
- A mentés egyenesen a `main` ágra commitol, a GitHub Actions 1–2 perc alatt újrapublikálja
  az oldalt.

## Oldalszerkezet

| Mappa | Mit tartalmaz |
| --- | --- |
| `src/content/docs/wiki/` | kézzel írt wiki-szócikkek (MDX) |
| `src/content/docs/utmutatok/` | útmutatók (Markdown) |
| `src/content/docs/targyak/` | tárgyoldalak (MDX, később generálva) |
| `src/content/docs/gyik.md` | GYIK |
| `src/content/docs/index.mdx` | kezdőlap (hero + kártyák) |
| `src/components/` | SiteTitle, Hero, Footer, Infobox, YouTube, LinkCard |
| `src/plugins/` | `remark-wikilink.mjs` ([[wiki-linkek]]), `remark-dso-links.mjs` (base előtag) |
| `src/styles/custom.css` | a DSO-s téma (színek a kliens textúráiból) |
| `public/admin/` | Sveltia CMS |
| `public/media/` | képek (a logó és a festett hátterek a kliensből) |
| `tools/` | Python scriptek a kliens assetjeinek kinyeréséhez |

## Wiki-hivatkozások

A Markdown/MDX tartalomban a következő szintaxis működik:

| Írás | Eredmény |
| --- | --- |
| `[[Héredur]]` | link a cím vagy az `aliasok` alapján |
| `[[Héredur\|a sárkány]]` | saját felirat |
| `[[Kezdő útmutató#Első lépések]]` | szakaszra mutató link |
| `[[targy:...]]` / `jatekId` | a frontmatter `jatekId` mezőjére is lehet hivatkozni |

Az ismeretlen cél „törött linkként” (szaggatott, pirosas) jelenik meg, és a build naplójában
figyelmeztetés jelzi. A frontmatterben használható mezők: `title`, `description`, `cimkek`,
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

## Licenc

- Kód: MIT (`LICENSE`)
- Saját szöveges tartalom: CC BY-SA 4.0 (a szerzők megnevezésével)
- A játékból származó nevek, képek és adatok © Bigpoint GmbH – rajongói felhasználás

