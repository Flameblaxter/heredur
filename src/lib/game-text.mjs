/**
 * A kliens szövegek formázásának közös segédfüggvénye (tárgy- és kasztoldalakhoz).
 *
 * A játék szövegei `<cRRGGBB[AA]>…</>`, `<ValamiStart>…</>` (pl. ritkaság- és
 * kiemelés-színek), `</n>`, `<i>`, `<br>` és `\n` jelöléseket használnak.
 * A bemenetet HTML-escape-eljük, majd a színkódokat színes `<span>`-ra cseréljük;
 * minden más ismeretlen taget levágunk (a szöveg megmarad).
 */

const escapeHtml = (value) =>
  String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

/** A kliens szövegekben használt nevesített színkódok (a DSO palettához igazítva). */
const GAME_COLORS = {
  StandardHighlightStart: '#ffdb11',
  SkillHighlightStart: '#f5c542',
  WhiteStart: '#f0e4c8',
  LightBlueStart: '#8fd0ff',
  GemBlueStart: '#658fd1',
  EventHighlightStart: '#e4640e',
  SubmarineYellowStart: '#ffe066',
  TurquoisStart: '#40e0d0',
  VioletStart: '#b07ce8',
  DarkGreyStart: '#8a7452',
  KhorneRedStart: '#c0392b',
  RarityCommonStart: '#d3d2cb',
  RarityUncommonStart: '#c3cd96',
  RarityMagicStart: '#658fd1',
  RarityRareStart: '#d13d6a',
  RarityEpicStart: '#df902f',
  RarityUniqueStart: '#dfbb33',
  RarityExtraordinaryStart: '#d84e62',
  EmperorGoldStart: '#ecd673',
};

/**
 * Kliens szöveg HTML-re fordítása: színkódok (<cRRGGBB[AA]>, <ValamiStart>, </>, </n>),
 * <i>, <br> és sortörések.
 * @param {string} raw
 * @returns {string}
 */
export function renderGameText(raw) {
  let html = escapeHtml(raw);
  html = html.replace(/&lt;c([0-9a-fA-F]{6,8})&gt;/g, (_m, hex) => `<span style="color:#${hex.slice(0, 6)}">`);
  html = html.replace(/&lt;([A-Za-z][A-Za-z0-9]*Start)&gt;/g, (_m, name) => {
    const color = GAME_COLORS[name];
    return color ? `<span style="color:${color}">` : '';
  });
  html = html.replace(/&lt;\/&gt;|&lt;\/n&gt;/g, '</span>');
  html = html.replace(/&lt;i&gt;/gi, '<em>').replace(/&lt;\/i&gt;/gi, '</em>');
  html = html.replace(/&lt;br\s*\/?&gt;/gi, '<br>');
  // Egyéb ismeretlen játék-színkódok levágása, a szöveg marad.
  html = html.replace(/&lt;\/?[A-Za-z][A-Za-z0-9 _-]*&gt;/g, '');
  return html.replace(/\n/g, '<br>');
}
