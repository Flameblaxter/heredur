/**
 * SEO-segédek: strukturált adat (JSON-LD) és szakaszcímek az oldalfejlécekhez.
 *
 * A `buildJsonLd` egy `@graph`-ot ad vissza: Szervezet + Webhely + az adott oldal
 * (WebPage, illetve dátumozott oldalaknál Article) + morzsamenü (BreadcrumbList).
 * A szakasznevekhez a `src/content/docs/<szakasz>/index.mdx` frontmatter `title`-jét
 * olvassa (gyorsítótárazva).
 */
import fs from 'node:fs';
import path from 'node:path';

const DOCS_DIR = path.join(process.cwd(), 'src', 'content', 'docs');
const SITE_NAME = 'Heredúr';
const SITE_DESCRIPTION =
  'Magyar Drakensang Online wiki, útmutatók és adatbázis a közösségnek. Nem hivatalos rajongói oldal.';

/** @type {Map<string, string>} */
const sectionTitles = new Map();

/**
 * Egy szakasz (mappa) nyitólapjának címe a frontmatterből.
 * @param {string} section
 * @returns {string}
 */
export function sectionTitle(section) {
  if (!section) return '';
  if (sectionTitles.has(section)) return sectionTitles.get(section);
  let title = '';
  for (const name of ['index.mdx', 'index.md']) {
    const file = path.join(DOCS_DIR, section, name);
    if (!fs.existsSync(file)) continue;
    const match = fs.readFileSync(file, 'utf8').match(/^title:\s*(.+)$/m);
    if (match) {
      title = match[1].trim().replace(/^["']|["']$/g, '');
      break;
    }
  }
  sectionTitles.set(section, title);
  return title;
}

/**
 * ISO-dátum (ÉÉÉÉ-HH-NN) egy frontmatter-értékből; ha nem az, üres string.
 * @param {unknown} value
 * @returns {string}
 */
export function isoDate(value) {
  const text = String(value ?? '')
    .trim()
    .replace(/^["']|["']$/g, '');
  return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.slice(0, 10) : '';
}

/**
 * Morzsamenü (BreadcrumbList) egy oldal útvonalából.
 * @param {string} site
 * @param {string} pathName
 * @param {string} title
 * @returns {Record<string, unknown> | null}
 */
function breadcrumb(site, pathName, title) {
  const segments = pathName.split('/').filter(Boolean);
  if (segments.length === 0) return null;
  /** @type {Array<Record<string, unknown>>} */
  const items = [{ '@type': 'ListItem', position: 1, name: SITE_NAME, item: `${site}/` }];
  if (segments.length > 1) {
    const section = segments[0];
    items.push({
      '@type': 'ListItem',
      position: 2,
      name: sectionTitle(section) || section,
      item: `${site}/${section}/`,
    });
  }
  items.push({
    '@type': 'ListItem',
    position: items.length + 1,
    name: title,
    item: `${site}${pathName}`,
  });
  return {
    '@type': 'BreadcrumbList',
    '@id': `${site}${pathName}#breadcrumb`,
    itemListElement: items,
  };
}

/**
 * Az oldal JSON-LD gráfja.
 * @param {object} input
 * @param {string} input.siteUrl
 * @param {string} input.pathName
 * @param {string} input.title
 * @param {string} input.description
 * @param {string} [input.modified]
 * @param {string} [input.published]
 * @returns {Record<string, unknown>}
 */
export function buildJsonLd({ siteUrl, pathName, title, description, modified, published }) {
  const site = siteUrl.replace(/\/$/, '');
  const url = `${site}${pathName}`;
  const pageId = `${url}#webpage`;

  /** @type {Array<Record<string, unknown>>} */
  const graph = [
    {
      '@type': 'Organization',
      '@id': `${site}/#organization`,
      name: SITE_NAME,
      url: `${site}/`,
      logo: {
        '@type': 'ImageObject',
        url: `${site}/media/dso-dragon.webp`,
        width: 256,
        height: 256,
      },
      description: SITE_DESCRIPTION,
    },
    {
      '@type': 'WebSite',
      '@id': `${site}/#website`,
      name: SITE_NAME,
      url: `${site}/`,
      inLanguage: 'hu-HU',
      description: SITE_DESCRIPTION,
      publisher: { '@id': `${site}/#organization` },
    },
  ];

  /** @type {Record<string, unknown>} */
  const page = {
    '@type': published ? 'Article' : 'WebPage',
    '@id': pageId,
    url,
    name: title || SITE_NAME,
    description: description || SITE_DESCRIPTION,
    inLanguage: 'hu-HU',
    isPartOf: { '@id': `${site}/#website` },
    // Nyílt hozzáférés, forrásmegjelöléssel (CC BY-SA 4.0 – lásd az AI/licenc lapot).
    isAccessibleForFree: true,
    license: `${site}/hasznos-informaciok/ai-felhasznalas/`,
  };
  if (modified) page.dateModified = modified;
  if (published) {
    page.datePublished = published;
    if (!modified) page.dateModified = published;
    page.publisher = { '@id': `${site}/#organization` };
  }

  const crumbs = breadcrumb(site, pathName, title || SITE_NAME);
  if (crumbs) {
    page.breadcrumb = { '@id': `${site}${pathName}#breadcrumb` };
    graph.push(page, crumbs);
  } else {
    graph.push(page);
  }

  return { '@context': 'https://schema.org', '@graph': graph };
}
