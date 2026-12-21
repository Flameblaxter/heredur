/**
 * Esemény-naptár segédfüggvények (build időben).
 *
 * A `public/data/esemenyek/calendar.json` a hivatalos fórum havi esemény-bejelentéseiből
 * származó időpontokat tartalmazza (CET / UTC+1 falióra szerint). Ez a modul számolja ki,
 * hogy egy esemény éppen fut-e, mikor volt legutóbb, mi a következő hirdetett időpont, és
 * a korábbi időpontok alapján mi várható.
 */
import fs from 'node:fs';
import path from 'node:path';

const CALENDAR_PATH = path.join(process.cwd(), 'public', 'data', 'esemenyek', 'calendar.json');

const MONTH_NAMES = [
  'január', 'február', 'március', 'április', 'május', 'június',
  'július', 'augusztus', 'szeptember', 'október', 'november', 'december',
];

let cache = null;

/** A naptár-adatok (calendar.json) betöltése (egyszer, gyorsítótárazva). */
export function loadCalendar() {
  if (cache) return cache;
  try {
    cache = JSON.parse(fs.readFileSync(CALENDAR_PATH, 'utf8'));
  } catch {
    cache = { generated: '', source: '', note: '', months: [], families: {}, unmatched: [] };
  }
  return cache;
}

/** Az aktuális idő a fórum szerinti CET (UTC+1) falióra szerint: „YYYY-MM-DDTHH:MM”. */
export function nowCet(now = new Date()) {
  return new Date(now.getTime() + 60 * 60 * 1000).toISOString().slice(0, 16);
}

const PAGES_PATH = path.join(process.cwd(), 'public', 'data', 'esemenyek', 'pages.json');
let pagesCache = null;

/** Az eseményoldalak és a családok megfeleltetése (pages.json). */
export function loadPages() {
  if (pagesCache) return pagesCache;
  try {
    pagesCache = JSON.parse(fs.readFileSync(PAGES_PATH, 'utf8')).pages ?? {};
  } catch {
    pagesCache = {};
  }
  return pagesCache;
}

/** Egy eseményoldal (slug) család-kulcsa (pl. „teli-fesztival” -> „tel-unnepe”). */
export function getFamilyForSlug(slug) {
  return loadPages()[slug]?.family ?? '';
}

/** Egy esemény-család időpontjai és az aktuális állapot. */
export function getTiming(familyKey, now = new Date()) {
  const calendar = loadCalendar();
  const entry = calendar.families?.[familyKey];
  const occurrences = [...(entry?.occurrences ?? [])].sort((a, b) => a.start.localeCompare(b.start));
  const nowKey = nowCet(now);
  const current = occurrences.find((item) => item.start <= nowKey && nowKey <= item.end) ?? null;
  const upcoming = occurrences.filter((item) => item.start > nowKey);
  const past = occurrences.filter((item) => item.end < nowKey);
  const next = upcoming[0] ?? null;
  const last = past[past.length - 1] ?? null;
  const estimate = next ? null : estimateNext(past);
  return {
    key: familyKey,
    name: entry?.name ?? '',
    occurrences,
    current,
    upcoming,
    past,
    next,
    last,
    estimate,
    recurrence: recurrenceLabel(occurrences),
  };
}

/** Éppen futó események (a naptár alapján). */
export function getLiveFamilies(now = new Date()) {
  const calendar = loadCalendar();
  return Object.keys(calendar.families ?? {})
    .map((key) => getTiming(key, now))
    .filter((timing) => timing.current);
}

function median(values) {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

/** A korábbi időpontok alapján becsült következő időpont (medián ismétlődési idő). */
export function estimateNext(past) {
  if (!past || past.length < 3) return null;
  const starts = past.map((item) => Date.parse(`${item.start}:00Z`));
  const gaps = [];
  for (let index = 1; index < starts.length; index += 1) {
    const gap = (starts[index] - starts[index - 1]) / 86400000;
    if (gap > 0) gaps.push(gap);
  }
  const gap = median(gaps);
  if (!gap || gap < 1) return null;
  const lastStart = starts[starts.length - 1];
  const expected = new Date(lastStart + gap * 86400000);
  // A becslés csak napra pontos (a medián ismétlődési időből).
  const rounded = new Date(Math.round(expected.getTime() / 86400000) * 86400000);
  return { start: rounded.toISOString().slice(0, 10), days: Math.round(gap) };
}

/** Az ismétlődés jellemzése a korábbi időpontok alapján. */
export function recurrenceLabel(occurrences) {
  if (!occurrences || occurrences.length < 2) return '';
  const months = new Set(occurrences.map((item) => item.start.slice(0, 7)));
  const first = occurrences[0].start.slice(0, 7);
  const last = occurrences[occurrences.length - 1].start.slice(0, 7);
  const [fy, fm] = first.split('-').map(Number);
  const [ly, lm] = last.split('-').map(Number);
  const spanMonths = (ly - fy) * 12 + (lm - fm) + 1;
  if (months.size >= 6 && spanMonths > 0 && months.size / spanMonths >= 0.7) {
    return 'jellemzően havonta';
  }
  const years = new Set(occurrences.map((item) => item.start.slice(0, 4)));
  if (years.size >= 2) {
    const counts = new Map();
    for (const item of occurrences) {
      const month = Number(item.start.slice(5, 7));
      counts.set(month, (counts.get(month) ?? 0) + 1);
    }
    const top = [...counts.entries()].sort((a, b) => b[1] - a[1])[0];
    if (top && top[1] >= years.size) {
      return `jellemzően évente (${MONTH_NAMES[top[0] - 1]})`;
    }
    return 'időszakosan, évente';
  }
  return occurrences.length >= 3 ? 'időszakosan' : '';
}

/** „2026-12-19T12:00” -> „2026. 12. 19. 12:00” */
export function formatDateTime(iso) {
  if (!iso) return '';
  const [date, time = ''] = String(iso).split('T');
  const [year, month, day] = date.split('-');
  return `${year}. ${month}. ${day}.${time ? ` ${time}` : ''}`;
}

/** Egy időponttartomány: „2026. 12. 19. 12:00 – 12. 25. 23:59” (évhatáron át: teljes dátum). */
export function formatRange(occurrence) {
  if (!occurrence) return '';
  const start = formatDateTime(occurrence.start);
  const startYear = String(occurrence.start).slice(0, 4);
  const endYear = String(occurrence.end).slice(0, 4);
  const end =
    endYear === startYear
      ? formatDateTime(occurrence.end).slice(5).trimStart()
      : formatDateTime(occurrence.end);
  return `${start} – ${end}`;
}

/** Rövid állapot-szöveg a listához: most fut / következő / legutóbb / várható. */
export function timingSummary(timing) {
  if (!timing || !timing.occurrences.length) return { state: 'none', label: '' };
  if (timing.current) {
    return { state: 'live', label: `Most fut: ${formatRange(timing.current)}` };
  }
  if (timing.next) {
    return { state: 'upcoming', label: `Következő: ${formatRange(timing.next)}` };
  }
  if (timing.estimate) {
    return { state: 'estimated', label: `Várható: kb. ${formatDateTime(timing.estimate.start)}` };
  }
  if (timing.last) {
    return { state: 'past', label: `Legutóbb: ${formatRange(timing.last)}` };
  }
  return { state: 'none', label: '' };
}
