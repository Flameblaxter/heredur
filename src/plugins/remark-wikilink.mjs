/**
 * Remark plugin: Obsidian-stílusú wiki-hivatkozások támogatása a Markdown/MDX tartalomban.
 *
 * Szintaxis:
 *   [[Heredúr]]                – hivatkozás cím vagy alias alapján
 *   [[Heredúr|a sárkány]]      – saját felirat
 *   [[Heredúr#Támadások]]      – szakaszra mutató hivatkozás
 *   [[Heredúr#Támadások|támadásai]]
 *   [[targy:gem_amethyst_a]]   – tárgy a Tárgyadatbázisban (játék-ID alapján)
 *   [[targy:gem_amethyst_a|Ametiszt]] – tárgy saját felirattal
 *   [[targy:Aranyozott lóhere]] – tárgy név alapján, ha a név egyértelmű
 *
 * A feloldáshoz a `src/content/docs` mappában lévő oldalak frontmatterét olvassa
 * (title, slug, aliasok, jatekId), a `targy:` előtagú hivatkozásokhoz pedig a
 * generált tárgyadatokat (`public/data/targyadatbazis/*.json`). Az ismeretlen célt
 * jelölt „törött linkként” jeleníti meg, és figyelmeztetést ír a build logba.
 */
import fs from 'node:fs';
import path from 'node:path';
import { normalizeBase } from './remark-dso-links.mjs';

const DEFAULT_CONTENT_DIR = 'src/content/docs';
const DEFAULT_ITEMS_DIR = 'public/data/targyadatbazis';
const LINK_RE = /(!?)\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]/g;
const ITEM_PREFIX_RE = /^(?:targy|tárgy)\s*:\s*(.+)$/i;

/** @type {Map<string, { url: string, file: string }> | null} */
let linkIndex = null;
let indexSignature = '';

/** @type {{ byId: Map<string, { id: string, name: string, url: string }>, byName: Map<string, Set<string>> } | null} */
let itemIndex = null;
let itemSignature = '';

/** Ékezet-tűrő, kisbetűs kulcs (Heredúr → heredur, "A sárkány" → a-sarkany). */
function normalizeKey(value) {
  return String(value)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function stripQuotes(value) {
  return String(value).replace(/^['"]|['"]$/g, '');
}

/** Egyszerű frontmatter-olvasó: `kulcs: érték`, `kulcs: [a, b]`, és blokklisták. */
function parseFrontmatter(source) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(source);
  const data = {};
  if (!match) return data;

  let currentList = null;
  for (const rawLine of match[1].split(/\r?\n/)) {
    const line = rawLine.replace(/\s+$/, '');
    if (!line.trim() || line.trim().startsWith('#')) continue;

    const listItem = /^\s+-\s+(.*)$/.exec(line);
    if (listItem && currentList) {
      currentList.push(stripQuotes(listItem[1]));
      continue;
    }

    const kv = /^([A-Za-z0-9_-]+):\s*(.*)$/.exec(line);
    if (!kv) continue;
    currentList = null;
    const [, key, rawValue] = kv;
    const value = rawValue.trim();

    if (value === '') {
      data[key] = [];
      currentList = data[key];
    } else if (value.startsWith('[') && value.endsWith(']')) {
      data[key] = value
        .slice(1, -1)
        .split(',')
        .map((part) => stripQuotes(part.trim()))
        .filter(Boolean);
    } else {
      data[key] = stripQuotes(value);
    }
  }
  return data;
}

function listContentFiles(dir) {
  /** @type {string[]} */
  const files = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) files.push(...listContentFiles(full));
    else if (/\.(md|mdx)$/i.test(entry.name)) files.push(full);
  }
  return files;
}

function buildIndex(contentDir, base) {
  const files = listContentFiles(contentDir);
  const map = new Map();
  const register = (key, url, file) => {
    if (!key) return;
    const normalized = normalizeKey(key);
    if (normalized && !map.has(normalized)) map.set(normalized, { url, file });
  };

  for (const file of files) {
    const rel = path
      .relative(contentDir, file)
      .replace(/\\/g, '/')
      .replace(/\.(md|mdx)$/i, '');
    const frontmatter = parseFrontmatter(fs.readFileSync(file, 'utf8'));
    const slug = String(frontmatter.slug ?? rel).replace(/\/index$/, '');
    const url = (base ? base : '') + '/' + (slug === 'index' ? '' : slug + '/');

    register(frontmatter.title, url, file);
    register(path.posix.basename(rel), url, file);
    register(rel, url, file);
    if (Array.isArray(frontmatter.aliasok)) {
      for (const alias of frontmatter.aliasok) register(alias, url, file);
    }
    if (frontmatter.jatekId) register(frontmatter.jatekId, url, file);
  }
  return map;
}

function getIndex(contentDir, base) {
  const signature = listContentFiles(contentDir)
    .map((file) => `${file}:${fs.statSync(file).mtimeMs}`)
    .join('|');
  if (!linkIndex || signature !== indexSignature) {
    linkIndex = buildIndex(contentDir, base);
    indexSignature = signature;
  }
  return linkIndex;
}

/** Kliens-szöveg megtisztítása a hover-kártyához: a játék szín-/formázótagjai nélkül. */
function stripGameMarkup(value) {
  return String(value ?? '')
    .replace(/<[^>]+>/g, '')
    .replace(/\s*\n+\s*/g, ' ')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

/**
 * Tárgy-index a generált adatbázisból (`public/data/targyadatbazis/index.json` +
 * csoportonkénti JSON-ok): játék-ID és név szerinti feloldáshoz, valamint a
 * hover-kártya adataihoz.
 */
function buildItemIndex(itemsDir, base) {
  const byId = new Map();
  const byName = new Map();
  const indexPath = path.join(itemsDir, 'index.json');
  if (!fs.existsSync(indexPath)) return { byId, byName };

  let meta;
  try {
    meta = JSON.parse(fs.readFileSync(indexPath, 'utf8'));
  } catch {
    return { byId, byName };
  }

  const typeLabels = meta.types ?? {};
  const slotLabels = meta.slots ?? {};
  const rarityLabels = Object.fromEntries((meta.rarities ?? []).map((r) => [r.id, r.name]));
  const sets = meta.sets ?? {};

  const registerName = (name, id) => {
    const key = normalizeKey(name);
    if (!key) return;
    if (!byName.has(key)) byName.set(key, new Set());
    byName.get(key).add(id);
  };

  for (const group of meta.groups ?? []) {
    const file = path.join(itemsDir, `${group.id}.json`);
    if (!fs.existsSync(file)) continue;
    let records;
    try {
      records = JSON.parse(fs.readFileSync(file, 'utf8'));
    } catch {
      continue;
    }
    for (const record of records) {
      if (!record || !record.id) continue;
      const rarity = record.rarity || '';
      byId.set(String(record.id).toLowerCase(), {
        id: record.id,
        name: record.name || record.id,
        url: `${base}/targyadatbazis/#item=${encodeURIComponent(record.id)}`,
        rarity,
        rarityLabel: rarityLabels[rarity] || '',
        typeLabel: typeLabels[record.type] || '',
        slotLabel: record.slot ? slotLabels[record.slot] || '' : '',
        lvl: Array.isArray(record.lvl) ? record.lvl : [0, 0],
        desc: stripGameMarkup(record.desc),
        iconUrl: record.icon ? `${base}/media/icons/${record.icon}.webp` : '',
        setLabel: record.set && sets[record.set] ? sets[record.set].name || '' : '',
      });
      registerName(record.name, record.id);
      if (record.nameEn) registerName(record.nameEn, record.id);
    }
  }
  return { byId, byName };
}

function getItemIndex(itemsDir, base) {
  const files = fs.existsSync(itemsDir)
    ? fs
        .readdirSync(itemsDir)
        .filter((name) => name.endsWith('.json'))
        .sort()
        .map((name) => path.join(itemsDir, name))
    : [];
  const signature = files
    .map((file) => {
      const stat = fs.statSync(file);
      return `${file}:${stat.mtimeMs}:${stat.size}`;
    })
    .join('|');
  if (!itemIndex || signature !== itemSignature) {
    itemIndex = buildItemIndex(itemsDir, base);
    itemSignature = signature;
  }
  return itemIndex;
}

/** mdast csomópont tetszőleges HTML-elemhez (a remark-rehype a hName/hProperties-t követi). */
function elNode(tag, properties, children = []) {
  return { type: 'dsoElement', data: { hName: tag, hProperties: properties }, children };
}

function textNode(value) {
  return { type: 'text', value };
}

/** Tárgy hover-kártya a hivatkozott tárgyhoz (a játékbeli tárgykártya mintájára). */
function buildItemCard(entry) {
  const headChildren = [];
  if (entry.iconUrl) {
    headChildren.push(
      elNode('img', {
        className: ['dso-itemlink__icon'],
        src: entry.iconUrl,
        alt: '',
        width: '40',
        height: '40',
        loading: 'lazy',
      }),
    );
  }
  const tags = [];
  if (entry.rarityLabel) {
    tags.push(
      elNode('span', { className: ['dso-rarity', `dso-rarity--${entry.rarity}`] }, [
        textNode(entry.rarityLabel),
      ]),
    );
  }
  if (entry.typeLabel) {
    tags.push(elNode('span', { className: ['dso-itemlink__type'] }, [textNode(entry.typeLabel)]));
  }
  headChildren.push(
    elNode('span', { className: ['dso-itemlink__titles'] }, [
      elNode('span', { className: ['dso-itemlink__title', `dso-rarity-text--${entry.rarity}`] }, [
        textNode(entry.name),
      ]),
      ...(tags.length ? [elNode('span', { className: ['dso-itemlink__tags'] }, tags)] : []),
    ]),
  );

  const cardChildren = [elNode('span', { className: ['dso-itemlink__head'] }, headChildren)];

  const meta = [];
  if (entry.lvl && entry.lvl[0]) meta.push(`Szint: ${entry.lvl[0]}–${entry.lvl[1]}`);
  if (entry.slotLabel) meta.push(`Hely: ${entry.slotLabel}`);
  if (entry.setLabel) meta.push(`Szett: ${entry.setLabel}`);
  if (meta.length) {
    cardChildren.push(
      elNode('span', { className: ['dso-itemlink__meta'] }, [textNode(meta.join(' · '))]),
    );
  }
  if (entry.desc) {
    const desc = entry.desc.length > 220 ? `${entry.desc.slice(0, 217).trimEnd()}…` : entry.desc;
    cardChildren.push(elNode('span', { className: ['dso-itemlink__desc'] }, [textNode(desc)]));
  }
  cardChildren.push(
    elNode('span', { className: ['dso-itemlink__hint'] }, [textNode('Kattints a részletekhez →')]),
  );

  return elNode('span', { className: ['dso-itemlink__card'], role: 'tooltip' }, cardChildren);
}

/**
 * A Starlight remark-directive pluginja a `[[targy:...]]` hivatkozások `:név` részét
 * `textDirective` csomóponttá alakítja (pl. `[[targy` + `:gem_amethyst_a` + `]]`).
 * Itt visszafűzzük őket egyetlen szövegcsonóppá, hogy a wiki-hivatkozás feloldható legyen.
 */
function mergeWikilinkDirectives(node) {
  if (!node || typeof node !== 'object' || !Array.isArray(node.children)) return;
  const children = node.children;
  for (let i = 0; i < children.length; i += 1) {
    const child = children[i];
    if (child?.type !== 'textDirective') {
      mergeWikilinkDirectives(child);
      continue;
    }
    const prev = children[i - 1];
    const next = children[i + 1];
    if (
      !prev ||
      prev.type !== 'text' ||
      !next ||
      next.type !== 'text' ||
      !/\[\[\s*(?:targy|tárgy)\s*$/i.test(prev.value)
    ) {
      continue;
    }
    const inner = child.children?.length
      ? '[' + child.children.map((c) => c.value ?? '').join('') + ']'
      : '';
    children.splice(i - 1, 3, {
      type: 'text',
      value: `${prev.value}:${child.name ?? ''}${inner}${next.value}`,
    });
    i -= 2; // az összefűzött szövegcsonóptól folytatjuk
  }
}

/** Címsorból horgony (a Starlight/GitHub-sluggerhez hasonló, egyszerűsített változat). */
function toAnchor(heading) {
  return heading.trim().toLowerCase().replace(/\s+/g, '-');
}

function splitWikilinks(value, resolve) {
  /** @type {any[]} */
  const nodes = [];
  let lastIndex = 0;
  let match;

  LINK_RE.lastIndex = 0;
  while ((match = LINK_RE.exec(value)) !== null) {
    const [full, _bang, rawTarget, rawHeading, rawLabel] = match;
    if (match.index > lastIndex) {
      nodes.push({ type: 'text', value: value.slice(lastIndex, match.index) });
    }
    lastIndex = match.index + full.length;

    const target = rawTarget.trim();
    const entry = resolve(target);

    if (!entry || entry.error) {
      const label = (rawLabel ?? (rawHeading ? `${target} > ${rawHeading}` : target)).trim();
      const ambiguous = entry?.error === 'ambiguous';
      if (ambiguous) {
        console.warn(
          `[wikilink] nem egyedi tárgynév: "${target}" (${entry.count} találat) – használd a játék-ID-t, pl. [[targy:${entry.example}]]`,
        );
      } else {
        console.warn(`[wikilink] ismeretlen cél: "${target}"`);
      }
      nodes.push({
        type: 'link',
        url: '#',
        title: ambiguous ? `Nem egyedi tárgynév: ${target}` : `Hiányzó szócikk: ${target}`,
        data: { hProperties: { className: ['dso-wikilink', 'dso-wikilink--missing'] } },
        children: [{ type: 'text', value: label }],
      });
      continue;
    }

    const isItem = entry.kind === 'item';
    const label = (
      rawLabel ??
      (isItem ? entry.name : rawHeading ? `${target} > ${rawHeading}` : target)
    ).trim();

    if (isItem) {
      // A tárgy neve a játék ritkasági színével, hover-kártyával (a link köré csomagolva).
      const link = {
        type: 'link',
        url: entry.url,
        data: {
          hProperties: {
            className: ['dso-wikilink', 'dso-wikilink--item', `dso-rarity-text--${entry.rarity}`],
          },
        },
        children: [textNode(label)],
      };
      nodes.push(elNode('span', { className: ['dso-itemlink'] }, [link, buildItemCard(entry)]));
      continue;
    }

    const anchor = !rawHeading ? '' : '#' + toAnchor(rawHeading);
    nodes.push({
      type: 'link',
      url: entry.url + anchor,
      data: { hProperties: { className: ['dso-wikilink'] } },
      children: [{ type: 'text', value: label }],
    });
  }

  if (nodes.length === 0) return null;
  if (lastIndex < value.length) nodes.push({ type: 'text', value: value.slice(lastIndex) });
  return nodes;
}

/**
 * @param {{ base?: string, contentDir?: string, itemsDir?: string }} [options]
 */
export default function remarkWikilink(options = {}) {
  const base = normalizeBase(options.base);
  const contentDir = path.resolve(process.cwd(), options.contentDir ?? DEFAULT_CONTENT_DIR);
  const itemsDir = path.resolve(process.cwd(), options.itemsDir ?? DEFAULT_ITEMS_DIR);

  const transformer = (tree) => {
    mergeWikilinkDirectives(tree);
    const index = getIndex(contentDir, base);
    const items = getItemIndex(itemsDir, base);

    const resolve = (target) => {
      const itemMatch = ITEM_PREFIX_RE.exec(target);
      if (itemMatch) {
        const query = itemMatch[1].trim();
        if (!query) return null;
        const direct = items.byId.get(query.toLowerCase());
        if (direct) return { kind: 'item', ...direct };
        const ids = items.byName.get(normalizeKey(query));
        if (ids && ids.size === 1) {
          const [id] = [...ids];
          const entry = items.byId.get(String(id).toLowerCase());
          if (entry) return { kind: 'item', ...entry };
        }
        if (ids && ids.size > 1) {
          return { error: 'ambiguous', count: ids.size, example: [...ids][0] };
        }
        return null;
      }
      const page = index.get(normalizeKey(target));
      return page ? { kind: 'page', ...page } : null;
    };

    const visit = (node) => {
      if (!node || typeof node !== 'object' || !Array.isArray(node.children)) return;
      // Meglévő linkeken belül ne alakítsunk ki beágyazott linket.
      if (node.type === 'link' || node.type === 'linkReference') return;

      for (let i = 0; i < node.children.length; i++) {
        const child = node.children[i];
        if (child.type === 'text' && child.value.includes('[[')) {
          const replacement = splitWikilinks(child.value, resolve);
          if (replacement) {
            node.children.splice(i, 1, ...replacement);
            i += replacement.length - 1;
            continue;
          }
        }
        visit(child);
      }
    };

    visit(tree);
  };

  return transformer;
}
