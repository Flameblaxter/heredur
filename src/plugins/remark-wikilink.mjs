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

/**
 * További adatbázisok, amelyekre wiki-hivatkozással lehet mutatni:
 *   [[szorny:<ID>]]   – szörnyek (public/data/szornyek)
 *   [[terulet:<ID>]]  – térképek, fejezetek (public/data/teruletek)
 *   [[kuldetes:<ID>]] – küldetések (public/data/kuldetesek)
 *   [[hatas:<ID>]]    – állapothatás (public/data/hatasok)
 */
const ENTITY_DATASETS = [
  { key: 'szornyek', page: 'szornyek', prefixes: ['szorny', 'szörny', 'monster'] },
  { key: 'teruletek', page: 'terkep-kazamata', prefixes: ['terulet', 'terület', 'area'] },
  { key: 'kuldetesek', page: 'kuldetesek', prefixes: ['kuldetes', 'küldetés', 'quest'] },
  { key: 'teljesitmenyek', page: 'teljesitmenyek', prefixes: ['teljesitmeny', 'teljesítmény', 'achievement'] },
  { key: 'szettek', page: 'szettek', prefixes: ['szett', 'set'] },
  { key: 'receptek', page: 'receptek', prefixes: ['recept', 'recipe'] },
  { key: 'npck', page: 'npck', prefixes: ['npc'] },
  { key: 'hatasok', page: 'hatasok', prefixes: ['hatas', 'hatás', 'effekt', 'statuseffect'] },
  { key: 'bossok', page: 'bossok', prefixes: ['boss'] },
];
const ENTITY_PREFIX_RE = new RegExp(
  `^(${ENTITY_DATASETS.flatMap((dataset) => dataset.prefixes).join('|')})\\s*:\\s*(.+)$`,
  'iu',
);

/** A `[[prefix` szövegrész, amelyet a remark-directive szétszed (a `:név` részt direktívává alakítja). */
const WIKILINK_PREFIX_RE = new RegExp(
  `\\[\\[\\s*(?:video|targy|tárgy|${ENTITY_DATASETS.flatMap((dataset) => dataset.prefixes).join('|')})\\s*$`,
  'iu',
);

function entityDatasetFor(prefix) {
  const low = String(prefix ?? '').toLowerCase();
  return ENTITY_DATASETS.find((dataset) => dataset.prefixes.includes(low)) ?? null;
}

/** @type {Map<string, { url: string, file: string }> | null} */
let linkIndex = null;
let indexSignature = '';

/** @type {{ byId: Map<string, { id: string, name: string, url: string }>, byName: Map<string, Set<string>> } | null} */
let itemIndex = null;
let itemSignature = '';

/** @type {Map<string, { byId: Map<string, any>, byName: Map<string, Set<string>> }> | null} */
let entityIndexes = null;
let entitySignature = '';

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
    if (frontmatter.eventId) register(frontmatter.eventId, url, file);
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

/** Szám formázása magyarul: 1234 -> „1 234”, 0.484 -> „0,48”, 0.0016 -> „0,0016”. */
function formatStatNumber(value) {
  if (Math.abs(value) >= 100) return Math.round(value).toLocaleString('hu-HU');
  const magnitude = Math.abs(value);
  const decimals = magnitude < 0.01 ? 4 : magnitude < 0.1 ? 3 : 2;
  return Number(value.toFixed(decimals)).toLocaleString('hu-HU');
}

function formatStatPercent(fraction) {
  const value = fraction * 100;
  const magnitude = Math.abs(value);
  const decimals = magnitude === 0 || magnitude >= 0.1 ? 2 : magnitude >= 0.01 ? 3 : 4;
  return `${Number(value.toFixed(decimals)).toLocaleString('hu-HU')}%`;
}

/** Egy alapérték-felirat a hatókörök alapján (ellenállás, sebesség pontosítva). */
function itemStatLabel(entry, statLabels) {
  const key = entry?.k || '';
  const scopes = entry?.sc || [];
  if (key === 'item_resistance' || key === 'resistance') {
    if (scopes.length === 1 && scopes[0] === 'fizikai') return 'Védelmi érték';
    return scopes.length ? `Ellenállás (${scopes.join(', ')})` : 'Ellenállás';
  }
  if (key === 'item_speed' || key === 'speed') {
    if (scopes.includes('mozgás')) return 'Mozgási sebesség';
    if (scopes.includes('képességek')) return 'Támadási sebesség';
    return 'Sebesség';
  }
  const label = statLabels[key] || key;
  return scopes.length ? `${label} (${scopes.join(', ')})` : label;
}

/** Egy alapérték szövege a megadott szinten (a szintszorzóval). */
function itemStatValue(entry, level, progression) {
  const raw = Array.isArray(entry?.v) ? entry.v : [entry?.v ?? 0, entry?.v ?? 0];
  const column = entry?.f ? progression[entry.f] : null;
  let factor = 1;
  if (column && column.length) {
    const index = Math.min(column.length, Math.max(1, Math.round(level))) - 1;
    factor = Number(column[index]) || 1;
  }
  const low = raw[0] * factor;
  const high = raw[1] * factor;
  const format = entry?.op === 'rel' ? formatStatPercent : formatStatNumber;
  const sign = low >= 0 && high >= 0 ? '+' : '';
  const lowText = format(low);
  const highText = format(high);
  return lowText === highText ? `${sign}${lowText}` : `${sign}${lowText}–${highText}`;
}

/** A hover-kártya alapérték-sora (a tárgy legmagasabb szintjén). */
function summarizeBaseStats(record, meta) {
  const entries = Array.isArray(record?.base) ? record.base : [];
  if (!entries.length) return '';
  const statLabels = meta.statLabels ?? {};
  const progression = meta.progression ?? {};
  const lvl = Array.isArray(record.lvl) ? record.lvl : [0, 0];
  const level = Math.max(1, lvl[1] || lvl[0] || 1);
  const shown = entries.slice(0, 4);
  const parts = shown.map(
    (entry) => `${itemStatLabel(entry, statLabels)} ${itemStatValue(entry, level, progression)}`,
  );
  const scaled = shown.some((entry) => entry?.f);
  const levelNote = scaled && lvl[1] && lvl[1] !== lvl[0] ? ` (${level}. szinten)` : '';
  return `Alapértékek${levelNote}: ${parts.join(' · ')}`;
}

/** A hover-kártya szett-effekt sora (a szett-adatból, rövidítve). */
function summarizeSetEffects(record, sets) {
  const set = record?.set ? sets[record.set] : null;
  const effects = Array.isArray(set?.effects) ? set.effects : [];
  if (!effects.length) return '';
  const parts = effects.map(
    (tier) => `${tier.tier} db: ${(tier.lines || []).join('; ').replace(/\n/g, ' ')}`,
  );
  const text = parts.join(' · ');
  return text.length > 240 ? `${text.slice(0, 237).trimEnd()}…` : text;
}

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
        baseSummary: summarizeBaseStats(record, meta),
        setEffects: summarizeSetEffects(record, sets),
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
  if (entry.baseSummary) {
    cardChildren.push(
      elNode('span', { className: ['dso-itemlink__stats'] }, [textNode(entry.baseSummary)]),
    );
  }
  if (entry.setEffects) {
    cardChildren.push(
      elNode('span', { className: ['dso-itemlink__seteffects'] }, [textNode(entry.setEffects)]),
    );
  }
  cardChildren.push(
    elNode('span', { className: ['dso-itemlink__hint'] }, [textNode('Kattints a részletekhez →')]),
  );

  return elNode('span', { className: ['dso-itemlink__card'], role: 'tooltip' }, cardChildren);
}

function buildEntityIndex(dataset, dataRoot, base) {
  const byId = new Map();
  const byName = new Map();
  const indexPath = path.join(dataRoot, dataset.key, 'index.json');
  if (!fs.existsSync(indexPath)) return { byId, byName };
  let meta;
  try {
    meta = JSON.parse(fs.readFileSync(indexPath, 'utf8'));
  } catch {
    return { byId, byName };
  }
  const groupNames = new Map((meta.groups ?? []).map((group) => [group.id, group.name]));
  const kindNames = new Map((meta.kinds ?? []).map((kind) => [kind.id, kind.name]));
  for (const record of meta.records ?? []) {
    if (!record || !record.id) continue;
    const entry = {
      id: record.id,
      name: record.name || record.id,
      nameEn: record.nameEn || '',
      url: `${base}/${dataset.page}/#${encodeURIComponent(record.id)}`,
      color: record.color || 'common',
      kindName: kindNames.get(record.kind) || record.kind || '',
      groupName: groupNames.get(record.group) || record.group || '',
      level: record.level || [0, 0],
      summary: record.summary || '',
      datasetTitle: meta.title || dataset.key,
      datasetKey: dataset.key,
    };
    byId.set(String(record.id).toLowerCase(), entry);
    for (const name of [record.name, record.nameEn]) {
      const key = normalizeKey(name);
      if (!key) continue;
      if (!byName.has(key)) byName.set(key, new Set());
      byName.get(key).add(record.id);
    }
  }
  return { byId, byName };
}

function getEntityIndexes(dataRoot, base) {
  const signature = ENTITY_DATASETS.map((dataset) => {
    const file = path.join(dataRoot, dataset.key, 'index.json');
    if (!fs.existsSync(file)) return `${dataset.key}:missing`;
    const stat = fs.statSync(file);
    return `${dataset.key}:${stat.mtimeMs}:${stat.size}`;
  }).join('|');
  if (!entityIndexes || signature !== entitySignature) {
    entityIndexes = new Map();
    for (const dataset of ENTITY_DATASETS) {
      entityIndexes.set(dataset.key, buildEntityIndex(dataset, dataRoot, base));
    }
    entitySignature = signature;
  }
  return entityIndexes;
}

/** Szörny-/terület-/küldetés-hivatkozás hover-kártyája (a tárgykártya stílusával). */
function buildEntityCard(entry) {
  const tags = [];
  if (entry.kindName) {
    tags.push(
      elNode('span', { className: ['dso-rarity', `dso-rarity--${entry.color}`] }, [
        textNode(entry.kindName),
      ]),
    );
  }
  if (entry.groupName && entry.groupName !== 'Egyéb') {
    tags.push(elNode('span', { className: ['dso-itemlink__type'] }, [textNode(entry.groupName)]));
  }
  const cardChildren = [
    elNode('span', { className: ['dso-itemlink__head'] }, [
      elNode('span', { className: ['dso-itemlink__titles'] }, [
        elNode('span', { className: ['dso-itemlink__title', `dso-rarity-text--${entry.color}`] }, [
          textNode(entry.name),
        ]),
        ...(tags.length ? [elNode('span', { className: ['dso-itemlink__tags'] }, tags)] : []),
      ]),
    ]),
  ];

  const [low, high] = entry.level ?? [0, 0];
  const metaBits = [];
  if (low || high) metaBits.push(`${high && high !== low ? `${low}–${high}` : low || high}. szint`);
  metaBits.push(entry.datasetTitle);
  cardChildren.push(elNode('span', { className: ['dso-itemlink__meta'] }, [textNode(metaBits.join(' · '))]));

  if (entry.summary) {
    const summary =
      entry.summary.length > 200 ? `${entry.summary.slice(0, 197).trimEnd()}…` : entry.summary;
    cardChildren.push(elNode('span', { className: ['dso-itemlink__desc'] }, [textNode(summary)]));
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
      !WIKILINK_PREFIX_RE.test(prev.value)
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

    if (entry?.kind === 'video') {
      // [[video:ID]] – YouTube-videó beágyazása (a YouTube.astro-val azonos HTML).
      const escaped = String(entry.title || 'YouTube videó')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/"/g, '&quot;');
      nodes.push({
        type: 'html',
        value:
          `<div class="dso-video">` +
          `<iframe src="https://www.youtube-nocookie.com/embed/${entry.id}" ` +
          `title="${escaped}" loading="lazy" allow="accelerometer; clipboard-write; ` +
          `encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>` +
          `</div>`,
      });
      continue;
    }

    if (!entry || entry.error) {
      const label = (rawLabel ?? (rawHeading ? `${target} > ${rawHeading}` : target)).trim();
      const ambiguous = entry?.error === 'ambiguous';
      if (ambiguous) {
        console.warn(
          `[wikilink] nem egyedi név: "${target}" (${entry.count} találat) – használd az azonosítót, pl. [[${entry.prefix ?? 'targy'}:${entry.example}]]`,
        );
      } else {
        console.warn(`[wikilink] ismeretlen cél: "${target}"`);
      }
      nodes.push({
        type: 'link',
        url: '#',
        title: ambiguous ? `Nem egyedi név: ${target}` : `Hiányzó szócikk: ${target}`,
        data: { hProperties: { className: ['dso-wikilink', 'dso-wikilink--missing'] } },
        children: [{ type: 'text', value: label }],
      });
      continue;
    }

    const isItem = entry.kind === 'item';
    const isEntity = entry.kind === 'entity';
    const label = (
      rawLabel ??
      (isItem || isEntity ? entry.name : rawHeading ? `${target} > ${rawHeading}` : target)
    ).trim();

    if (isItem || isEntity) {
      // A hivatkozott név a játék színével (ritkaság/rang/típus), hover-kártyával.
      const color = isItem ? entry.rarity : entry.color;
      const link = {
        type: 'link',
        url: entry.url,
        data: {
          hProperties: {
            className: ['dso-wikilink', 'dso-wikilink--item', `dso-rarity-text--${color}`],
          },
        },
        children: [textNode(label)],
      };
      const card = isItem ? buildItemCard(entry) : buildEntityCard(entry);
      nodes.push(elNode('span', { className: ['dso-itemlink'] }, [link, card]));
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
 * @param {{ base?: string, contentDir?: string, itemsDir?: string, dataDir?: string }} [options]
 */
export default function remarkWikilink(options = {}) {
  const base = normalizeBase(options.base);
  const contentDir = path.resolve(process.cwd(), options.contentDir ?? DEFAULT_CONTENT_DIR);
  const itemsDir = path.resolve(process.cwd(), options.itemsDir ?? DEFAULT_ITEMS_DIR);
  const dataDir = path.resolve(process.cwd(), options.dataDir ?? 'public/data');

  const transformer = (tree) => {
    mergeWikilinkDirectives(tree);
    const index = getIndex(contentDir, base);
    const items = getItemIndex(itemsDir, base);
    const entities = getEntityIndexes(dataDir, base);

    const resolve = (target) => {
      const videoMatch = /^video\s*:\s*(.+)$/i.exec(target);
      if (videoMatch) {
        const value = videoMatch[1].trim();
        const parts = /^([A-Za-z0-9_-]{6,})\s*(?:[–—-]\s*)?(.*)$/.exec(value);
        if (!parts) return null;
        return { kind: 'video', id: parts[1], title: (parts[2] ?? '').trim() };
      }
      const entityMatch = ENTITY_PREFIX_RE.exec(target);
      if (entityMatch) {
        const dataset = entityDatasetFor(entityMatch[1]);
        const query = entityMatch[2].trim();
        if (!dataset || !query) return null;
        const entityIndex = entities.get(dataset.key);
        const direct = entityIndex?.byId.get(query.toLowerCase());
        if (direct) return { kind: 'entity', ...direct };
        const ids = entityIndex?.byName.get(normalizeKey(query));
        if (ids && ids.size === 1) {
          const [id] = [...ids];
          const entry = entityIndex.byId.get(String(id).toLowerCase());
          if (entry) return { kind: 'entity', ...entry };
        }
        if (ids && ids.size > 1) {
          return {
            error: 'ambiguous',
            count: ids.size,
            example: [...ids][0],
            prefix: dataset.prefixes[0],
          };
        }
        return null;
      }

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
          return { error: 'ambiguous', count: ids.size, example: [...ids][0], prefix: 'targy' };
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
