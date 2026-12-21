/**
 * Heredúr – Sveltia CMS egyéni szerkesztő-komponensei (gyorsgombok).
 *
 * A fájlt a public/admin/index.html tölti be a Sveltia CMS után. A komponenseket
 * a public/admin/config.yml `editor_components` listái teszik elérhetővé.
 *
 *  - aside        – Starlight kiemelt doboz: :::tip[Cím] … ::: (blokk, toolbar gomb)
 *  - wikilink     – wiki-hivatkozás: [[Cél]], [[Cél#Szakasz|felirat]] (inline)
 *  - adatbazislink – adatbázis-hivatkozás bármelyik generált adatbázisra:
 *                   [[targy:<ID>]], [[szorny:<ID>]], [[terulet:<ID>]], [[kuldetes:<ID>]],
 *                   [[teljesitmeny:<ID>]], [[szett:<ID>]], [[recept:<ID>]], [[npc:<ID>]]
 *                   (toolbar gomb kereshető választóval – a kereső a db-search.js-ben van)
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
  /** Az adatbázis-hivatkozások előtagjai (ezeket az adatbazislink komponens kezeli). */
  const DB_PREFIXES =
    'targy|tárgy|szorny|szörny|monster|terulet|terület|area|kuldetes|küldetés|quest|' +
    'teljesitmeny|teljesítmény|achievement|szett|set|recept|recipe|npc';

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
    // Az adatbázis-hivatkozásokat ([[targy:…]], [[szorny:…]] stb.) külön komponens kezeli.
    pattern: new RegExp(
      `\\[\\[\\s*(?!(?:${DB_PREFIXES})\\s*:)(?<cel>[^\\]|#]+)(?:#(?<szakasz>[^\\]|]+))?(?:\\|(?<felirat>[^\\]]+))?\\]\\]`,
      'iu',
    ),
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

  // --- Adatbázis-hivatkozás ([[szorny:<ID>]], [[targy:<ID>]], …) -------------
  const dbSearch = window.DsoDbSearch;

  const DatabasePickerControl = ({ forID, classNameWrapper, value, onChange }) => {
    const { useEffect, useMemo, useState } = CMS.React;
    const picked = dbSearch ? dbSearch.parseTarget(value) : null;
    const [datasetKey, setDatasetKey] = useState(
      picked?.dataset.key || dbSearch?.DATASETS[0].key || 'targyadatbazis',
    );
    const [index, setIndex] = useState(null);
    const [query, setQuery] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    // Ha a mező értéke kívülről változik (pl. meglévő hivatkozás szerkesztése),
    // a választó ugorjon az adott adatbázisra.
    useEffect(() => {
      const target = dbSearch ? dbSearch.parseTarget(value) : null;
      if (target) setDatasetKey(target.dataset.key);
    }, [value]);

    useEffect(() => {
      let cancelled = false;
      if (!dbSearch) {
        setError('Az adatbázis-kereső modul (db-search.js) nem töltődött be.');
        setLoading(false);
        return () => {};
      }
      setLoading(true);
      setError('');
      dbSearch
        .load(datasetKey, new URL(`../data/${datasetKey}/`, window.location.href).href)
        .then((loaded) => {
          if (cancelled) return;
          setIndex(loaded);
          setLoading(false);
        })
        .catch((err) => {
          if (cancelled) return;
          setError(`Az adatbázis betöltése nem sikerült: ${err.message}`);
          setLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }, [datasetKey]);

    const dataset = dbSearch ? dbSearch.DATASETS.find((entry) => entry.key === datasetKey) : null;
    const selected =
      picked && index && picked.dataset.key === datasetKey
        ? index.byId.get(picked.id.toLowerCase()) || { id: picked.id, name: picked.id }
        : null;
    const results = useMemo(
      () => (index && query.trim().length >= 2 ? dbSearch.search(index, query, 30) : []),
      [index, query],
    );

    const pick = (item) => {
      onChange(dbSearch.targetValue(dataset, item.id));
      setQuery('');
    };


    return html`
      <div class="dso-itempicker">
        <label class="dso-itempicker__label" for=${`${forID}-db`}>Adatbázis</label>
        <select
          id=${`${forID}-db`}
          class="dso-itempicker__select"
          value=${datasetKey}
          onChange=${(event) => {
            setDatasetKey(event.target.value);
            setQuery('');
          }}
        >
          ${(dbSearch?.DATASETS ?? []).map(
            (entry) => html`<option key=${entry.key} value=${entry.key}>${entry.label}</option>`,
          )}
        </select>
        ${picked
          ? html`
              <div class="dso-itempicker__selected">
                ${selected?.icon
                  ? html`<img
                      class="dso-itempicker__icon"
                      src=${dbSearch.iconUrl(selected.icon)}
                      alt=""
                      width="24"
                      height="24"
                    />`
                  : null}
                <span class="dso-itempicker__name">${selected ? selected.name : picked.id}</span>
                <code class="dso-itempicker__id">${picked.dataset.prefix}:${picked.id}</code>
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
          placeholder=${`${dataset?.label ?? 'Keresés'} – ${dataset?.hint ?? 'név vagy játék-ID'}`}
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
        ${loading ? html`<p class="dso-itempicker__hint">Adatbázis betöltése…</p>` : null}
        ${error
          ? html`<p class="dso-itempicker__hint dso-itempicker__hint--error">${error}</p>`
          : null}
        ${!loading && !error && index && query.trim().length < 2
          ? html`<p class="dso-itempicker__hint">
              Írj be legalább 2 karaktert a kereséshez (${dataset?.hint ?? 'név vagy játék-ID'}).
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
                        title=${item.summary || item.name}
                        onClick=${() => pick(item)}
                      >
                        ${item.icon
                          ? html`<img
                              class="dso-itempicker__icon"
                              src=${dbSearch.iconUrl(item.icon)}
                              alt=""
                              width="24"
                              height="24"
                              loading="lazy"
                            />`
                          : null}
                        <span class="dso-itempicker__name">${item.name}</span>
                        <span class="dso-itempicker__meta">
                          ${[item.kind, item.group, item.meta].filter(Boolean).join(' · ')}
                        </span>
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

  CMS.registerFieldType('adatbazisvalaszto', DatabasePickerControl);


  const toAdatbazisLink = ({ cel = '', felirat = '' } = {}) => {
    const target = String(cel).trim();
    const label = String(felirat).trim();
    return `[[${target}${label ? `|${label}` : ''}]]`;
  };

  CMS.registerEditorComponent({
    id: 'adatbazislink',
    label: 'Adatbázis-hivatkozás',
    icon: 'storage',
    trigger: 'button',
    mode: 'dialog',
    summary: '{{cel}}',
    fields: [
      { name: 'cel', label: 'Adatbázis-elem', widget: 'adatbazisvalaszto' },
      {
        name: 'felirat',
        label: 'Felirat (opcionális – üresen az elem neve látszik)',
        widget: 'string',
        required: false,
      },
    ],
    // Egysoros minta -> inline komponens; a felirat elhagyható.
    pattern: new RegExp(
      `\\[\\[\\s*(${DB_PREFIXES})\\s*:\\s*([^\\]|#\\n]+?)\\s*(?:\\|\\s*([^\\]\\n]+?))?\\s*\\]\\]`,
      'iu',
    ),
    fromBlock: (match) => ({
      cel: `${(match[1] || '').trim()}:${(match[2] || '').trim()}`,
      felirat: (match[3] || '').trim(),
    }),
    toBlock: toAdatbazisLink,
    toPreview: (data = {}) => {
      const span = document.createElement('span');
      span.className = 'dso-cms-wikilink';
      span.textContent = String(data.felirat || data.cel || '').trim() || '[[…]]';
      span.title = toAdatbazisLink(data);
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

