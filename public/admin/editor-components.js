/**
 * Heredúr – Sveltia CMS egyéni szerkesztő-komponensei (gyorsgombok).
 *
 * A fájlt a public/admin/index.html tölti be a Sveltia CMS után. A komponenseket
 * a public/admin/config.yml `editor_components` listái teszik elérhetővé.
 *
 *  - aside     – Starlight kiemelt doboz: :::tip[Cím] … ::: (blokk, toolbar gomb)
 *  - wikilink  – wiki-hivatkozás: [[Cél]], [[Cél#Szakasz|felirat]] (inline)
 *  - targylink – tárgy-hivatkozás: [[targy:<játék-ID>|felirat]] (inline, toolbar gomb
 *                kereshető tárgyválasztóval – a tárgykereső az item-search.js-ben van)
 */

(() => {
  if (typeof CMS === 'undefined') {
    console.warn(
      '[Heredúr] A Sveltia CMS nem töltődött be – az egyéni szerkesztő-komponensek kimaradnak.',
    );
    return;
  }

  /** A Starlight kiemelt dobozok (asides) magyar megnevezései. */
  const ASIDE_LABELS = {
    note: 'Megjegyzés',
    tip: 'Tipp',
    caution: 'Figyelem',
    danger: 'Veszély',
  };

  // --- Starlight kiemelt doboz (:::tip[Cím] … :::) ---------------------------
  CMS.registerEditorComponent({
    id: 'aside',
    label: 'Kiemelt doboz',
    icon: 'campaign',
    trigger: 'button',
    fields: [
      {
        name: 'tipus',
        label: 'Típus',
        widget: 'select',
        options: [
          { label: 'Megjegyzés (note)', value: 'note' },
          { label: 'Tipp (tip)', value: 'tip' },
          { label: 'Figyelem (caution)', value: 'caution' },
          { label: 'Veszély (danger)', value: 'danger' },
        ],
        default: 'note',
      },
      { name: 'cim', label: 'Cím (opcionális)', widget: 'string', required: false },
      { name: 'tartalom', label: 'Tartalom (Markdown)', widget: 'text' },
    ],
    // :::tip[Cím]\nTartalom\n::: – a cím és a tartalom is elhagyható
    pattern: /^:::(\w+)(?:\[([^\]\n]*)\])?[ \t]*\r?\n(?:([\s\S]*?)\r?\n)?:::[ \t]*$/m,
    fromBlock: (match) => ({
      tipus: match[1] || 'note',
      cim: (match[2] || '').trim(),
      tartalom: (match[3] || '').trim(),
    }),
    toBlock: (data = {}) => {
      const type = data.tipus || 'note';
      const title = data.cim ? `[${data.cim}]` : '';
      const body = (data.tartalom || '').trim();
      return `:::${type}${title}\n${body}\n:::`;
    },
    toPreview: (data = {}) => {
      const type = data.tipus || 'note';
      const label = ASIDE_LABELS[type] || type;
      const title = data.cim ? `${label} – ${data.cim}` : label;
      const body = (data.tartalom || '').trim();
      const quote = body
        ? '\n\n' +
          body
            .split('\n')
            .map((line) => `> ${line}`)
            .join('\n')
        : '';
      return `**${title}**${quote}`;
    },
  });

  // --- Wiki-hivatkozás ([[Cél]], [[Cél#Szakasz|felirat]]) --------------------
  const parseWikilink = (raw) => {
    const value = String(raw ?? '')
      .trim()
      .replace(/^\[\[|\]\]$/g, '');
    if (!value) return null;
    const [targetPart, ...labelParts] = value.split('|');
    const [pagePart, ...sectionParts] = targetPart.split('#');
    const cel = pagePart.trim();
    if (!cel) return null;
    return {
      cel,
      szakasz: sectionParts.join('#').trim(),
      felirat: labelParts.join('|').trim(),
    };
  };

  const toWikilink = ({ cel = '', szakasz = '', felirat = '' } = {}) => {
    const target = `${cel}${szakasz ? `#${szakasz}` : ''}`;
    return `[[${target}${felirat ? `|${felirat}` : ''}]]`;
  };

  CMS.registerEditorComponent({
    id: 'wikilink',
    label: 'Wiki-hivatkozás',
    icon: 'link',
    type: 'inline',
    // A tárgy-hivatkozásokat ([[targy:…]]) külön komponens kezeli (targylink).
    pattern:
      /\[\[(?!\s*(?:targy|tárgy)\s*:)(?<cel>[^\]|#]+)(?:#(?<szakasz>[^\]|]+))?(?:\|(?<felirat>[^\]]+))?\]\]/i,
    trigger: '[[',
    toInline: toWikilink,
    toPreview: (data = {}) => {
      const span = document.createElement('span');
      span.className = 'dso-cms-wikilink';
      span.textContent =
        data.felirat || (data.szakasz ? `${data.cel} > ${data.szakasz}` : data.cel) || '[[…]]';
      span.title = toWikilink(data);
      return span;
    },
    onInsert: async ({ selectedText }) => {
      const raw = window.prompt(
        'Wiki-hivatkozás célja (pl. Heredúr, Kezdő útmutató#Első lépések, vagy Cél|felirat):',
        selectedText || '',
      );
      return parseWikilink(raw);
    },
    onEdit: async ({ data }) => {
      const raw = window.prompt(
        'Wiki-hivatkozás szerkesztése (Cél#Szakasz|felirat):',
        toWikilink(data).slice(2, -2),
      );
      return parseWikilink(raw);
    },
  });

  // --- Tárgy-hivatkozás ([[targy:<játék-ID>|felirat]]) -----------------------
  const itemSearch = window.DsoItemSearch;

  const ItemPickerControl = ({ forID, classNameWrapper, value, onChange }) => {
    const { useEffect, useMemo, useState } = CMS.React;
    const [index, setIndex] = useState(null);
    const [query, setQuery] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
      let cancelled = false;
      if (!itemSearch) {
        setError('A tárgykereső modul (item-search.js) nem töltődött be.');
        setLoading(false);
        return () => {};
      }
      setLoading(true);
      itemSearch
        .load(new URL('../data/targyadatbazis/', window.location.href).href)
        .then((loaded) => {
          if (cancelled) return;
          setIndex(loaded);
          setLoading(false);
        })
        .catch((err) => {
          if (cancelled) return;
          setError(`A tárgyak betöltése nem sikerült: ${err.message}`);
          setLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }, []);

    const selected = index && value ? index.byId.get(String(value).toLowerCase()) : null;
    const results = useMemo(
      () => (index && query.trim().length >= 2 ? itemSearch.search(index, query, 30) : []),
      [index, query],
    );

    const pick = (item) => {
      onChange(item.id);
      setQuery('');
    };

    return html`
      <div class="dso-itempicker">
        ${selected
          ? html`
              <div class="dso-itempicker__selected">
                ${selected.icon
                  ? html`<img
                      class="dso-itempicker__icon"
                      src=${itemSearch.iconUrl(selected.icon)}
                      alt=""
                      width="24"
                      height="24"
                    />`
                  : null}
                <span class="dso-itempicker__name">${selected.name}</span>
                <code class="dso-itempicker__id">${selected.id}</code>
                <button type="button" class="dso-itempicker__clear" onClick=${() => onChange('')}>
                  Törlés
                </button>
              </div>
            `
          : null}
        <input
          id=${forID}
          class=${`${classNameWrapper ?? ''} dso-itempicker__input`}
          type="search"
          placeholder="Tárgy keresése név vagy játék-ID alapján…"
          value=${query}
          onChange=${(event) => setQuery(event.target.value)}
          onKeyDown=${(event) => {
            if (event.key === 'Enter' && results.length > 0) {
              event.preventDefault();
              pick(results[0]);
            }
          }}
          autocomplete="off"
          spellcheck="false"
        />
        ${loading ? html`<p class="dso-itempicker__hint">Tárgyak betöltése…</p>` : null}
        ${error ? html`<p class="dso-itempicker__hint dso-itempicker__hint--error">${error}</p>` : null}
        ${!loading && !error && index && query.trim().length < 2
          ? html`<p class="dso-itempicker__hint">
              Írj be legalább 2 karaktert a kereséshez (pl. ametiszt, pajzs, gem_amethyst_a).
            </p>`
          : null}
        ${results.length > 0
          ? html`
              <ul class="dso-itempicker__results">
                ${results.map(
                  (item) => html`
                    <li key=${item.id}>
                      <button
                        type="button"
                        class="dso-itempicker__result"
                        onClick=${() => pick(item)}
                      >
                        ${item.icon
                          ? html`<img
                              class="dso-itempicker__icon"
                              src=${itemSearch.iconUrl(item.icon)}
                              alt=""
                              width="24"
                              height="24"
                              loading="lazy"
                            />`
                          : null}
                        <span class="dso-itempicker__name">${item.name}</span>
                        <code class="dso-itempicker__id">${item.id}</code>
                      </button>
                    </li>
                  `,
                )}
              </ul>
            `
          : null}
        ${!loading && index && query.trim().length >= 2 && results.length === 0
          ? html`<p class="dso-itempicker__hint">Nincs találat.</p>`
          : null}
      </div>
    `;
  };

  CMS.registerFieldType('targyvalaszto', ItemPickerControl);

  const toTargylink = ({ cel = '', felirat = '' } = {}) => {
    const id = String(cel).trim();
    const label = String(felirat).trim();
    return `[[targy:${id}${label ? `|${label}` : ''}]]`;
  };

  CMS.registerEditorComponent({
    id: 'targylink',
    label: 'Tárgy-hivatkozás',
    icon: 'diamond',
    trigger: 'button',
    mode: 'dialog',
    summary: '{{cel}}',
    fields: [
      { name: 'cel', label: 'Tárgy', widget: 'targyvalaszto' },
      {
        name: 'felirat',
        label: 'Felirat (opcionális – üresen a tárgy neve látszik)',
        widget: 'string',
        required: false,
      },
    ],
    // Egysoros minta -> inline komponens; a játék-ID és az opcionális felirat is elhagyható
    pattern: /\[\[\s*(?:targy|tárgy)\s*:\s*([^\]|#\n]+?)\s*(?:\|([^\]\n]+?))?\s*\]\]/i,
    fromBlock: (match) => ({
      cel: (match[1] || '').trim(),
      felirat: (match[2] || '').trim(),
    }),
    toBlock: toTargylink,
    toPreview: (data = {}) => {
      const span = document.createElement('span');
      span.className = 'dso-cms-wikilink';
      span.textContent = String(data.felirat || data.cel || '').trim() || '[[targy:…]]';
      span.title = toTargylink(data);
      return span;
    },
    onInsert: ({ selectedText } = {}) => {
      const label = String(selectedText ?? '')
        .replace(/\s+/g, ' ')
        .trim();
      return label ? { felirat: label } : {};
    },
  });
})();
