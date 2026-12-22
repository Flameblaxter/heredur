/**
 * A tartalomjegyzék („Ezen az oldalon”) kiegészítése a sablonok által renderelt
 * h2 szakaszokkal.
 *
 * A Starlight a tartalomjegyzéket a Markdown-fájl fejlécéből (headings) építi, így az
 * `EventTemplate.astro` és a `ClassTemplate.astro` által beszúrt szakciók (Időpontok,
 * Haladási sáv, Képességek…) nem kerülnek bele. Ez a modul ugyanazokból az adatokból
 * (public/data/…) állítja elő a szakaszok listáját, amiből a sablonok dolgoznak – a
 * `Head.astro` override fűzi be őket a tartalomjegyzékbe.
 */
import fs from 'node:fs';
import path from 'node:path';
import { getTiming } from './event-calendar.mjs';

const DATA_DIR = path.join(process.cwd(), 'public', 'data');

function readJson(relative, fallback) {
  try {
    return JSON.parse(fs.readFileSync(path.join(DATA_DIR, relative), 'utf8'));
  } catch {
    return fallback;
  }
}

/** Az eseményoldal (EventTemplate + EventTiming) szakaszai, a sablon sorrendjében. */
function eventEntries(entryData) {
  const eventId = String(entryData?.eventId ?? '');
  const data = readJson(`esemenyek/${eventId}.json`, null);
  if (!data) return [];
  const families = readJson('esemenyek/families.json', { families: [] }).families ?? [];
  const family =
    families.find((entry) =>
      (entry.ids ?? []).some((id) => String(id).toLowerCase() === eventId.toLowerCase()),
    ) ?? null;

  const entries = [];
  const timing = family ? getTiming(family.key) : null;
  if (timing && timing.occurrences.length > 0) entries.push({ slug: 'idopontok', text: 'Időpontok' });
  if (family && families.some((entry) => entry.parent === family.key)) {
    entries.push({ slug: 'mini-esemenyek', text: 'Mini események' });
  }
  if ((data.progress ?? []).some((bar) => (bar.steps ?? []).length > 0)) {
    entries.push({ slug: 'haladasi-sav', text: 'Haladási sáv' });
  }
  if ((data.rewards ?? []).length > 0) entries.push({ slug: 'jutalmak', text: 'Lehetséges jutalmak' });
  if ((family?.variants ?? []).length > 1) entries.push({ slug: 'valtozatok', text: 'Változatok' });
  if ((data.maps ?? []).length > 0) entries.push({ slug: 'terkepek', text: 'Érintett térképek' });
  if ((data.quests ?? []).length > 0) {
    entries.push({ slug: 'kuldetesek', text: 'Kapcsolódó küldetések' });
  }
  if ((data.achievements ?? []).length > 0) {
    entries.push({ slug: 'teljesitmenyek', text: 'Kapcsolódó teljesítmények' });
  }
  if ((data.monsters ?? []).length > 0) entries.push({ slug: 'szornyek', text: 'Kapcsolódó szörnyek' });
  return entries;
}

/** A kasztoldal (ClassTemplate) szakaszai, a sablon sorrendjében. */
function classEntries(entryData) {
  const classId = String(entryData?.kasztId ?? '');
  const data = readJson(`kasztok/${classId}.json`, null);
  if (!data) return [];
  const entries = [{ slug: 'fobb-tulajdonsagok', text: 'Főbb tulajdonságok' }];
  if ((data.skills ?? []).length > 0) entries.push({ slug: 'kepessegek', text: 'Képességek' });
  const extra = [
    { id: 'kaszt-talentek', title: 'Kaszt-talentek', items: data.classTalents ?? [] },
    { id: 'hirnev-tulajdonsagok', title: 'Hírnév-tulajdonságok', items: data.fameTraits ?? [] },
    { id: 'tudas-talentek', title: 'Tudás- és csoport-talentek', items: data.wisdomTalents ?? [] },
  ];
  for (const section of extra) {
    if ((section.items ?? []).length > 0) entries.push({ slug: section.id, text: section.title });
  }
  return entries;
}

/** A sablonok által renderelt h2 szakaszok (slug + felirat) az adott oldalhoz. */
export function templateTocEntries(entryData) {
  const tipus = entryData?.tipus;
  if (tipus === 'event' && entryData?.eventId) return eventEntries(entryData);
  if (tipus === 'kaszt' && entryData?.kasztId) return classEntries(entryData);
  return [];
}
