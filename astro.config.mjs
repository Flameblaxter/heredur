// @ts-check
import { defineConfig } from 'astro/config';
import { unified } from '@astrojs/markdown-remark';
import starlight from '@astrojs/starlight';
import starlightLinksValidator from 'starlight-links-validator';
import remarkDsoLinks from './src/plugins/remark-dso-links.mjs';
import remarkWikilink from './src/plugins/remark-wikilink.mjs';

/**
 * GitHub Pages beállítások.
 *
 * - Projekt-oldal (`https://<felhasznalo>.github.io/<repo>`):
 *     SITE = 'https://<felhasznalo>.github.io', BASE = '/<repo>'
 * - User-oldal (`https://<felhasznalo>.github.io`) vagy saját domain:
 *     SITE = 'https://<felhasznalo>.github.io' (vagy a domain), BASE = '/'
 *
 * A BASE-t a remark pluginnok is megkapják, így a `/wiki/...` és `/media/...` linkek
 * automatikusan a helyes előtaggal jelennek meg.
 */
export const SITE = 'https://flameblaxter.github.io';
export const BASE = '/heredur';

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
      // Saját komponensek (Starlight "overrides"): fejléc-logó, hero háttér, jogi lábléc.
      components: {
        SiteTitle: './src/components/SiteTitle.astro',
        Hero: './src/components/Hero.astro',
        Footer: './src/components/Footer.astro',
        // A kasztoldalakra a MarkdownContent override teszi be a kaszt-sablont.
        MarkdownContent: './src/components/MarkdownContent.astro',
      },
      plugins: [
        starlightLinksValidator({
          // A hiányzó wiki-linkek `#` horgonyt kapnak, ezért a horgony-ellenőrzést kikapcsoljuk.
          errorOnInvalidHashes: false,
          // A frontmatterből (hero actions) származó, base nélküli útvonalakat a Hero
          // komponensünk látja el base előtaggal, ezért ezeket itt kihagyjuk az ellenőrzésből.
          exclude: ({ link }) =>
            link.startsWith('/') && !link.startsWith('//') && !link.startsWith(`${BASE}/`),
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
          items: [{ label: 'Áttekintés', slug: 'eventek' }, { autogenerate: { directory: 'eventek' } }],
        },
        {
          label: 'Küldetések',
          items: [
            { label: 'Áttekintés', slug: 'kuldetesek' },
            { autogenerate: { directory: 'kuldetesek' } },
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
          label: 'Szörnyek',
          items: [{ label: 'Áttekintés', slug: 'szornyek' }],
        },
        {
          label: 'NPC-k',
          items: [{ label: 'Áttekintés', slug: 'npck' }],
        },
        {
          label: 'Szettek',
          items: [{ label: 'Áttekintés', slug: 'szettek' }],
        },
        {
          label: 'Kézműves receptek',
          items: [{ label: 'Áttekintés', slug: 'receptek' }],
        },
        {
          label: 'Teljesítmények',
          items: [{ label: 'Áttekintés', slug: 'teljesitmenyek' }],
        },
        {
          label: 'Térképek és Kazamaták',
          items: [
            { label: 'Áttekintés', slug: 'terkep-kazamata' },
            { autogenerate: { directory: 'terkep-kazamata' } },
          ],
        },
        {
          label: 'Tárgyadatbázis',
          items: [
            { label: 'Áttekintés', slug: 'targyadatbazis' },
            { autogenerate: { directory: 'targyadatbazis' } },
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
