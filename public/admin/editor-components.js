/**
 * Heredúr – Sveltia CMS egyéni szerkesztő-komponensei (gyorsgombok).
 *
 * A fájlt a public/admin/index.html tölti be a Sveltia CMS után. A komponenseket
 * a public/admin/config.yml `editor_components` listái teszik elérhetővé.
 *
 *  - aside    – Starlight kiemelt doboz: :::tip[Cím] … ::: (blokk, toolbar gomb)
 *  - wikilink – wiki-hivatkozás: [[Cél]], [[Cél#Szakasz|felirat]] (inline)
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
    pattern: /\[\[(?<cel>[^\]|#]+)(?:#(?<szakasz>[^\]|]+))?(?:\|(?<felirat>[^\]]+))?\]\]/,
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
        'Wiki-hivatkozás célja (pl. Heredúr, Kezdő útmutató#Első lépések, targy:gem_amethyst_a, vagy Cél|felirat):',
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
})();
