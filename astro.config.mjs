// @ts-check
import fs from 'node:fs';
import path from 'node:path';
import { defineConfig } from 'astro/config';
import { unified } from '@astrojs/markdown-remark';
import starlight from '@astrojs/starlight';
import starlightLinksValidator from 'starlight-links-validator';
import remarkDsoLinks from './src/plugins/remark-dso-links.mjs';
import remarkWikilink from './src/plugins/remark-wikilink.mjs';
import { formatRange, getLiveFamilies } from './src/lib/event-calendar.mjs';

/**
 * GitHub Pages beállítások.
 *
 * - Saját domain (dsowiki.hu), gyökérútvonal: SITE = 'https://dsowiki.hu', BASE = '/'
 * - Projekt-oldal (`https://<felhasznalo>.github.io/<repo>`): SITE = 'https://<felhasznalo>.github.io',
 *   BASE = '/<repo>'
 * - User-oldal (`https://<felhasznalo>.github.io`) vagy saját domain alkönyvtárban: BASE = '/'
 *
 * A BASE-t a remark pluginnok is megkapják, így a `/wiki/...` és `/media/...` linkek
 * automatikusan a helyes előtaggal jelennek meg.
 */
export const SITE = 'https://dsowiki.hu';
export const BASE = '/';

/**
 * Az éppen futó események oldalsáv-elemei (a fórum havi bejelentésein alapuló
 * `public/data/esemenyek/calendar.json` szerint). Ezek az „Eventek” fül alatt,
 * az Áttekintés alatt, kiemelve jelennek meg.
 */
function liveEventSidebarItems() {
  const pagesPath = path.join(process.cwd(), 'public', 'data', 'esemenyek', 'pages.json');
  /** @type {Record<string, { family?: string, title?: string }>} */
  let pages = {};
  try {
    pages = JSON.parse(fs.readFileSync(pagesPath, 'utf8')).pages ?? {};
  } catch {
    pages = {};
  }
  const pageByFamily = new Map();
  for (const [slug, meta] of Object.entries(pages)) {
    if (meta?.family) pageByFamily.set(meta.family, { slug, title: meta.title || slug });
  }
  return getLiveFamilies(new Date())
    .filter((timing) => pageByFamily.has(timing.key))
    .sort((a, b) => a.current.start.localeCompare(b.current.start))
    .map((timing) => {
      const page = pageByFamily.get(timing.key);
      return {
        label: page.title,
        slug: `eventek/${page.slug}`,
        badge: { text: 'most fut', variant: 'success', class: 'dso-sidebar-live-badge' },
        attrs: {
          'data-live': 'true',
          title: `Most fut: ${formatRange(timing.current)} (CET)`,
        },
      };
    });
}

export default defineConfig({
  site: SITE,
  base: BASE,
  // Astro 7: a remark pluginokhoz az `unified()` processzort kell beállítani.
  // Az `.md` és `.mdx` fájlok is ezt a processzort öröklik.
  markdown: {
    processor: unified({
      remarkPlugins: [
        [remarkDsoLinks, { base: BASE }],
        [remarkWikilink, { base: BASE }],
      ],
    }),
  },
  integrations: [
    starlight({
      title: 'Heredúr',
      description:
        'Magyar Drakensang Online wiki, útmutatók és adatbázis a közösségnek. Nem hivatalos rajongói oldal.',
      locales: { root: { label: 'Magyar', lang: 'hu' } },
      favicon: '/favicon.png',
      customCss: ['./src/styles/custom.css'],
      // SEO: minden oldalra bekerülő <head> elemek (a Starlight az og:title/description/
      // url/locale/site_name és a twitter:card címkét maga adja; itt a kép és a téma-szín).
      head: [
        { tag: 'meta', attrs: { property: 'og:image', content: `${SITE}/media/dso-og.png` } },
        { tag: 'meta', attrs: { property: 'og:image:type', content: 'image/png' } },
        { tag: 'meta', attrs: { property: 'og:image:width', content: '1200' } },
        { tag: 'meta', attrs: { property: 'og:image:height', content: '630' } },
        {
          tag: 'meta',
          attrs: {
            property: 'og:image:alt',
            content: 'Heredúr – Drakensang Online magyar wiki és adatbázis',
          },
        },
        { tag: 'meta', attrs: { name: 'twitter:image', content: `${SITE}/media/dso-og.png` } },
        { tag: 'meta', attrs: { name: 'theme-color', content: '#120e09' } },
        { tag: 'meta', attrs: { name: 'color-scheme', content: 'dark' } },
        { tag: 'link', attrs: { rel: 'apple-touch-icon', href: '/favicon.png' } },
        // Licenc és AI-asszisztenseknek szóló gépi leírás (forrásmegjelölés: lásd a lapot).
        {
          tag: 'link',
          attrs: {
            rel: 'license',
            href: `${SITE}/hasznos-informaciok/ai-felhasznalas/`,
          },
        },
        { tag: 'link', attrs: { rel: 'describedby', type: 'text/markdown', href: '/llms.txt' } },
        // Atom hírfolyam (Hírek + Játék frissítései).
        {
          tag: 'link',
          attrs: {
            rel: 'alternate',
            type: 'application/atom+xml',
            title: 'Heredúr – hírek és frissítések',
            href: '/feed.xml',
          },
        },
        // iCalendar export (események).
        {
          tag: 'link',
          attrs: {
            rel: 'alternate',
            type: 'text/calendar',
            title: 'Heredúr – Drakensang Online események (naptár)',
            href: '/esemenyek.ics',
          },
        },
      ],
      // Saját komponensek (Starlight "overrides"): fejléc-logó, hero háttér, jogi lábléc.
      components: {
        SiteTitle: './src/components/SiteTitle.astro',
        Hero: './src/components/Hero.astro',
        Footer: './src/components/Footer.astro',
        // A tartalomjegyzék kiegészítése a sablonok h2 szakaszaival (Head override).
        Head: './src/components/Head.astro',
        // A kasztoldalakra a MarkdownContent override teszi be a kaszt-sablont.
        MarkdownContent: './src/components/MarkdownContent.astro',
        // Az „Ezen az oldalon” (jobb oldalsáv) tartalomjegyzék becsukható,
        // alapértelmezetten csukott, könyv ikonos gombbal (TableOfContents).
        TableOfContents: './src/components/TableOfContents.astro',
      },
      plugins: [
        starlightLinksValidator({
          // A hiányzó wiki-linkek `#` horgonyt kapnak, ezért a horgony-ellenőrzést kikapcsoljuk.
          errorOnInvalidHashes: false,
          // A frontmatterből (hero actions) származó, base nélküli útvonalakat a Hero
          // komponensünk látja el base előtaggal, ezért ezeket itt kihagyjuk az ellenőrzésből.
          // Gyökérútvonalas (BASE = '/') telepítésnél ilyen eltérés nincs.
          exclude: ({ link }) =>
            BASE !== '/' && link.startsWith('/') && !link.startsWith('//') && !link.startsWith(`${BASE}/`),
        }),
      ],
      social: [
        { icon: 'github', label: 'GitHub', href: 'https://github.com/Flameblaxter/heredur' },
      ],
      sidebar: [
        {
          label: 'Hírek',
          items: [{ label: 'Áttekintés', slug: 'hirek' }, { autogenerate: { directory: 'hirek' } }],
        },
        {
          label: 'Frissítések',
          items: [
            { label: 'Áttekintés', slug: 'frissitesek' },
            { autogenerate: { directory: 'frissitesek' } },
          ],
        },
        {
          label: 'Bónuszkódok',
          items: [
            { label: 'Áttekintés', slug: 'bonuszkodok' },
            { autogenerate: { directory: 'bonuszkodok' } },
          ],
        },
        {
          label: 'Eventek',
          // Az események listája az Áttekintés oldalon érhető el (EventList.astro);
          // az egyes eseményoldalak nem kerülnek az oldalsávba, csak az éppen futók.
          items: [
            { label: 'Áttekintés', slug: 'eventek' },
            { label: 'Akciók és boltok', slug: 'akciok' },
            { label: 'Bolt és árak', slug: 'bolt' },
            ...liveEventSidebarItems(),
          ],
        },
        {
          // Játékrendszerek: napi kihívások, gyűjtőalbum, szezonbérlet, torony, PvP, VIP.
          label: 'Játékrendszerek',
          items: [
            { label: 'Napi kihívások', slug: 'napi-kihivasok' },
            { label: 'Gyűjtőalbum', slug: 'gyujtoalbum' },
            { label: 'Szezonbérlet', slug: 'szezonberlet' },
            { label: 'A végtelen torony szintjei', slug: 'veg-telen-torony' },
            { label: 'Becsület-szintek és PvP rangok', slug: 'becsulet-szintek' },
            { label: 'VIP- és veteránszintek', slug: 'vip-szintek' },
            { label: 'Foglalatbővítés költségei', slug: 'foglalat-bovites' },
          ],
        },
        {
          label: 'Hasznos információk',
          items: [
            { label: 'Áttekintés', slug: 'hasznos-informaciok' },
            { autogenerate: { directory: 'hasznos-informaciok' } },
          ],
        },
        {
          label: 'Kasztok',
          items: [{ label: 'Áttekintés', slug: 'kasztok' }, { autogenerate: { directory: 'kasztok' } }],
        },
        {
          // Fejlesztés-kalkulátorok (drágakő, rúna, hasadékerő) – a kliens adataiból számolnak.
          label: 'Kalkulátorok',
          items: [
            { label: 'Drágakő-kalkulátor', slug: 'dragako-kalkulator' },
            { label: 'Rúna-fejlesztés', slug: 'runa-kalkulator' },
            { label: 'Hasadékerő-kalkulátor', slug: 'hasadekero-kalkulator' },
          ],
        },
        {
          // Az összes kliensből generált adatbázis egyetlen „fül” alatt,
          // közvetlen linkekként (mint a Szörnyek, Szettek stb.).
          label: 'Adatbázisok',
          items: [
            { label: 'Tárgyadatbázis', slug: 'targyadatbazis' },
            { label: 'Szörnyek', slug: 'szornyek' },
            { label: 'Bossok', slug: 'bossok' },
            { label: 'NPC-k', slug: 'npck' },
            { label: 'Szettek', slug: 'szettek' },
            { label: 'Állapothatások', slug: 'hatasok' },
            { label: 'Kézműves receptek', slug: 'receptek' },
            { label: 'Teljesítmények', slug: 'teljesitmenyek' },
            { label: 'Térképek és Kazamaták', slug: 'terkep-kazamata' },
            { label: 'Küldetések', slug: 'kuldetesek' },
          ],
        },
        {
          label: 'Wiki',
          items: [{ label: 'Áttekintés', slug: 'wiki' }, { autogenerate: { directory: 'wiki' } }],
        },
      ],
    }),
  ],
});
