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
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/' }],
      sidebar: [
        { label: 'Wiki', items: [{ autogenerate: { directory: 'wiki' } }] },
        { label: 'Útmutatók', items: [{ autogenerate: { directory: 'utmutatok' } }] },
        { label: 'Tárgyak', items: [{ autogenerate: { directory: 'targyak' } }] },
        { label: 'GYIK', slug: 'gyik' },
      ],
    }),
  ],
});
