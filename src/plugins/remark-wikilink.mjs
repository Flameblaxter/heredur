/**
 * Remark plugin: Obsidian-stílusú wiki-hivatkozások támogatása a Markdown/MDX tartalomban.
 *
 * Szintaxis:
 *   [[Héredur]]                – hivatkozás cím vagy alias alapján
 *   [[Héredur|a sárkány]]      – saját felirat
 *   [[Héredur#Támadások]]      – szakaszra mutató hivatkozás
 *   [[Héredur#Támadások|támadásai]]
 *
 * A feloldáshoz a `src/content/docs` mappában lévő oldalak frontmatterét olvassa
 * (title, slug, aliasok, jatekId). Az ismeretlen célt jelölt „törött linkként”
 * jeleníti meg, és figyelmeztetést ír a build logba.
 */
import fs from 'node:fs';
import path from 'node:path';
import { normalizeBase } from './remark-dso-links.mjs';

const DEFAULT_CONTENT_DIR = 'src/content/docs';
const LINK_RE = /(!?)\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]/g;

/** @type {Map<string, { url: string, file: string }> | null} */
let linkIndex = null;
let indexSignature = '';

/** Ékezet-tűrő, kisbetűs kulcs (Héredur → heredur, "A sárkány" → a-sarkany). */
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
    const label = (rawLabel ?? (rawHeading ? `${target} > ${rawHeading}` : target)).trim();
    const entry = resolve(target);

    if (!entry) {
      console.warn(`[wikilink] ismeretlen cél: "${target}"`);
      nodes.push({
        type: 'link',
        url: '#',
        title: `Hiányzó szócikk: ${target}`,
        data: { hProperties: { className: ['dso-wikilink', 'dso-wikilink--missing'] } },
        children: [{ type: 'text', value: label }],
      });
      continue;
    }

    const anchor = rawHeading ? '#' + toAnchor(rawHeading) : '';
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
 * @param {{ base?: string, contentDir?: string }} [options]
 */
export default function remarkWikilink(options = {}) {
  const base = normalizeBase(options.base);
  const contentDir = path.resolve(process.cwd(), options.contentDir ?? DEFAULT_CONTENT_DIR);

  const transformer = (tree) => {
    const index = getIndex(contentDir, base);
    const resolve = (target) => index.get(normalizeKey(target)) ?? null;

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
