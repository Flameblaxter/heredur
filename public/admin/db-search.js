/**
 * Heredúr – adatbázis-kereső a Sveltia CMS szerkesztőjéhez.
 *
 * A generált adatbázisokat (`public/data/<adatbázis>/*.json`) tölti be és teszi
 * kereshetővé a szerkesztő „Adatbázis-hivatkozás” gombjához. Ugyanazokat az
 * adatokat használja, mint a wiki-hivatkozások (`src/plugins/remark-wikilink.mjs`).
 * A modult a public/admin/index.html tölti be az editor-components.js előtt; a
 * függvényeket a `window.DsoDbSearch` alá teszi.
 */

(() => {
  /**
   * A linkelhető adatbázisok. A `prefix` a wiki-hivatkozás elsődleges előtagja
   * (pl. [[szorny:…]]), a `prefixes` az elfogadott változatok (magyar/angol).
   */
  const DATASETS = [
    {
      key: 'targyadatbazis',
      label: 'Tárgyak',
      prefix: 'targy',
      prefixes: ['targy', 'tárgy'],
      hint: 'pl. ametiszt, pajzs, gem_amethyst_a',
    },
    {
      key: 'szornyek',
      label: 'Szörnyek',
      prefix: 'szorny',
      prefixes: ['szorny', 'szörny', 'monster'],
      hint: 'pl. sárkány, Herold, g0012_normal_Herold',
    },
    {
      key: 'npck',
      label: 'NPC-k',
      prefix: 'npc',
      prefixes: ['npc'],
      hint: 'pl. Alan, kovács, a0101_smith',
    },
    {
      key: 'szettek',
      label: 'Szettek',
      prefix: 'szett',
      prefixes: ['szett', 'set'],
      hint: 'pl. északi, set_dwarf_undefeatables',
    },
    {
      key: 'receptek',
      label: 'Kézműves receptek',
      prefix: 'recept',
      prefixes: ['recept', 'recipe'],
      hint: 'pl. ametiszt, bájital, gem_amethyst_a_to_b',
    },
    {
      key: 'teljesitmenyek',
      label: 'Teljesítmények',
      prefix: 'teljesitmeny',
      prefixes: ['teljesitmeny', 'teljesítmény', 'achievement'],
      hint: 'pl. Heredur, ölés, general_kill_heredur_01',
    },
    {
      key: 'teruletek',
      label: 'Térképek és kazamaták',
      prefix: 'terulet',
      prefixes: ['terulet', 'terület', 'area'],
      hint: 'pl. Kingshill, a0200_kingscity',
    },
    {
      key: 'kuldetesek',
      label: 'Küldetések',
      prefix: 'kuldetes',
      prefixes: ['kuldetes', 'küldetés', 'quest'],
      hint: 'pl. banditák, k0001-power-from-within',
    },
  ];

  const DATASET_BY_KEY = new Map(DATASETS.map((dataset) => [dataset.key, dataset]));
  const DATASET_BY_PREFIX = new Map(
    DATASETS.flatMap((dataset) => dataset.prefixes.map((prefix) => [prefix, dataset])),
  );

  /** Ékezet- és kis-nagybetű-független keresőkulcs. */
  const normalizeText = (value) =>
    String(value ?? '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();

  /** A tárgy ikonjának URL-je a szerkesztő oldalához képest (../media/icons/...). */
  const iconUrl = (icon) => new URL(`../media/icons/${icon}.webp`, window.location.href).href;

  /** A kliens-szöveg formázótagjainak eltávolítása (keresőhöz és előnézethez). */
  const stripMarkup = (value) =>
    String(value ?? '')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();

  /** „szorny:g0012_normal_Herold” -> { dataset, id }; ismeretlen előtag esetén null. */
  function parseTarget(value) {
    const raw = String(value ?? '').trim();
    const separator = raw.indexOf(':');
    if (separator < 1) return null;
    const prefix = raw.slice(0, separator).trim().toLowerCase();
    const id = raw.slice(separator + 1).trim();
    const dataset = DATASET_BY_PREFIX.get(prefix);
    if (!dataset || !id) return null;
    return { dataset, id };
  }

  /** A szerkesztő mezőjében tárolt érték: „<előtag>:<játék-ID>”. */
  const targetValue = (dataset, id) => `${dataset.prefix}:${String(id ?? '').trim()}`;

  /** Egységes keresőrekord a megjelenítéshez és a kereséshez. */
  function makeItem(record) {
    return {
      ...record,
      _h: normalizeText(`${record.name ?? ''} ${record.nameEn ?? ''} ${record.id}`),
      _name: normalizeText(record.name ?? ''),
      _nameEn: normalizeText(record.nameEn ?? ''),
      _id: normalizeText(record.id),
    };
  }

  /** Tárgyadatbázis-index a metaadatokból és a tárgylistákból. */
  function buildItemIndex(meta, records) {
    const rarityLabels = Object.fromEntries(
      (meta.rarities ?? []).map((entry) => [entry.id, entry.name]),
    );
    const typeLabels = meta.types ?? {};
    const slotLabels = meta.slots ?? {};
    const items = [];
    const byId = new Map();
    for (const record of records) {
      if (!record || !record.id) continue;
      const level = Array.isArray(record.lvl) ? record.lvl : [0, 0];
      const item = makeItem({
        id: record.id,
        name: record.name || record.id,
        nameEn: record.nameEn || '',
        icon: record.icon || '',
        color: record.rarity || '',
        kind: typeLabels[record.type] || record.type || '',
        group: record.slot ? slotLabels[record.slot] || '' : '',
        meta: [
          rarityLabels[record.rarity] || '',
          level[0] || level[1] ? `${level[0]}–${level[1]}` : '',
        ]
          .filter(Boolean)
          .join(' · '),
        summary: stripMarkup(record.desc),
      });
      items.push(item);
      byId.set(item._id, item);
    }
    return { meta, items, byId };
  }

  /** Adatbázis-index a `public/data/<adatbázis>/index.json` rekordjaiból. */
  function buildEntityIndex(meta) {
    const kindNames = new Map((meta.kinds ?? []).map((kind) => [kind.id, kind.name]));
    const groupNames = new Map((meta.groups ?? []).map((group) => [group.id, group.name]));
    const items = [];
    const byId = new Map();
    for (const record of meta.records ?? []) {
      if (!record || !record.id) continue;
      const [low, high] = Array.isArray(record.level) ? record.level : [0, 0];
      const levelText =
        low || high ? `${high && high !== low ? `${low}–${high}` : low || high}. szint` : '';
      const item = makeItem({
        id: record.id,
        name: record.name || record.id,
        nameEn: record.nameEn || '',
        icon: '',
        color: record.color || '',
        kind: kindNames.get(record.kind) || record.kind || '',
        group: groupNames.get(record.group) || record.group || '',
        meta: levelText,
        summary: stripMarkup(record.summary),
      });
      items.push(item);
      byId.set(item._id, item);
    }
    return { meta, items, byId };
  }

  /**
   * Keresés név, angol név és játék-ID alapján. A találatokat relevancia szerint
   * rendezi (pontos egyezés, névkezdet, ID-kezdet, tartalmaz).
   */
  function search(index, query, limit = 30) {
    const q = normalizeText(query).trim();
    if (!index || q.length < 2) return [];
    const scored = [];
    for (const item of index.items) {
      if (!item._h.includes(q)) continue;
      let score = 3;
      if (item._name === q || item._nameEn === q || item._id === q) score = 0;
      else if (item._name.startsWith(q) || item._nameEn.startsWith(q)) score = 1;
      else if (item._id.startsWith(q)) score = 2;
      scored.push({ item, score });
    }
    scored.sort((a, b) => a.score - b.score || a.item.name.localeCompare(b.item.name, 'hu'));
    return scored.slice(0, limit).map((entry) => entry.item);
  }


  const cache = new Map();

  /** Egy adatbázis betöltése (adatbázisonként egyszer, utána gyorsítótárból). */
  function load(datasetKey, dataBaseUrl) {
    if (!DATASET_BY_KEY.has(datasetKey)) {
      return Promise.reject(new Error(`ismeretlen adatbázis: ${datasetKey}`));
    }
    if (!cache.has(datasetKey)) {
      const base = dataBaseUrl.endsWith('/') ? dataBaseUrl : `${dataBaseUrl}/`;
      const promise = (async () => {
        const metaResponse = await fetch(`${base}index.json`);
        if (!metaResponse.ok) throw new Error(`index.json (${metaResponse.status})`);
        const meta = await metaResponse.json();
        if (datasetKey === 'targyadatbazis') {
          const groups = await Promise.all(
            (meta.groups ?? []).map(async (group) => {
              const response = await fetch(`${base}${group.id}.json`);
              if (!response.ok) throw new Error(`${group.id}.json (${response.status})`);
              return response.json();
            }),
          );
          return buildItemIndex(meta, groups.flat());
        }
        return buildEntityIndex(meta);
      })().catch((error) => {
        cache.delete(datasetKey);
        throw error;
      });
      cache.set(datasetKey, promise);
    }
    return cache.get(datasetKey);
  }

  window.DsoDbSearch = {
    DATASETS,
    normalizeText,
    iconUrl,
    parseTarget,
    targetValue,
    buildItemIndex,
    buildEntityIndex,
    search,
    load,
  };
})();

