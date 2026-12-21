/**
 * Heredúr – tárgykereső a Sveltia CMS szerkesztőjéhez.
 *
 * A generált tárgyadatbázist (`public/data/targyadatbazis/*.json`) tölti be és
 * kereshetővé teszi a szerkesztő "Tárgy-hivatkozás" gombjához. A modult a
 * public/admin/index.html tölti be az editor-components.js előtt; a függvényeket
 * a `window.DsoItemSearch` alá teszi.
 */

(() => {
  /** Ékezet- és kis-nagybetű-független keresőkulcs. */
  const normalizeText = (value) =>
    String(value ?? '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();

  /** A tárgy ikonjának URL-je a szerkesztő oldalához képest (../media/icons/...). */
  const iconUrl = (icon) => new URL(`../media/icons/${icon}.webp`, window.location.href).href;

  /** Keresőindex építése a metaadatokból és a tárgylistákból. */
  function buildIndex(meta, records) {
    const items = [];
    const byId = new Map();
    for (const record of records) {
      if (!record || !record.id) continue;
      const item = {
        ...record,
        _h: normalizeText(`${record.name ?? ''} ${record.nameEn ?? ''} ${record.id}`),
        _name: normalizeText(record.name ?? ''),
        _nameEn: normalizeText(record.nameEn ?? ''),
        _id: normalizeText(record.id),
      };
      items.push(item);
      byId.set(item._id, item);
    }
    return { meta: meta ?? {}, items, byId };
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

  let cached = null;

  /** Az összes tárgy betöltése (egyszer, utána gyorsítótárból). */
  function load(dataBaseUrl) {
    if (!cached) {
      cached = (async () => {
        const base = dataBaseUrl.endsWith('/') ? dataBaseUrl : `${dataBaseUrl}/`;
        const metaResponse = await fetch(`${base}index.json`);
        if (!metaResponse.ok) throw new Error(`index.json (${metaResponse.status})`);
        const meta = await metaResponse.json();
        const groups = await Promise.all(
          (meta.groups ?? []).map(async (group) => {
            const response = await fetch(`${base}${group.id}.json`);
            if (!response.ok) throw new Error(`${group.id}.json (${response.status})`);
            return response.json();
          }),
        );
        return buildIndex(
          meta,
          groups.flat(),
        );
      })().catch((error) => {
        cached = null;
        throw error;
      });
    }
    return cached;
  }

  window.DsoItemSearch = { normalizeText, iconUrl, buildIndex, search, load };
})();
