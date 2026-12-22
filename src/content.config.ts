import { defineCollection } from 'astro:content';
import { docsLoader } from '@astrojs/starlight/loaders';
import { docsSchema } from '@astrojs/starlight/schema';
import { z } from 'astro/zod';

/**
 * Szöveg mező a CMS-ből: a Sveltia a dátumhoz hasonló értékeket idézőjel nélkül írja
 * (YAML 1.2), az Astro YAML-parsere viszont Date objektummá alakítja őket. Mindkettőt
 * elfogadjuk, és szövegként (dátumnál ÉÉÉÉ-HH-NN formában) adjuk tovább.
 */
const textString = z
  .union([z.string(), z.date()])
  .transform((value) => (value instanceof Date ? value.toISOString().slice(0, 10) : value))
  .optional();

/** Dátum érték (Date-ként): üres vagy értelmezhetetlen érték esetén undefined. */
const dateValue = z
  .union([z.string(), z.date()])
  .optional()
  .transform((value) => {
    if (value === undefined || value === null || value === '') return undefined;
    const date = value instanceof Date ? value : new Date(value);
    return Number.isNaN(date.getTime()) ? undefined : date;
  });

/** Opcionális select: a CMS által üresen hagyott mező („”) hiányzó értékként kezelendő. */
const optionalSelect = <T extends [string, ...string[]]>(values: T) =>
  z.preprocess((value) => (value === '' || value === null ? undefined : value), z.enum(values).optional());

export const collections = {
  docs: defineCollection({
    loader: docsLoader(),
    schema: docsSchema({
      extend: z.object({
        /** Kategóriacímkék, pl. [pajzs, egyedi, Heredur] */
        cimkek: z.array(z.string()).optional(),
        /** Oldaltípus (a későbbi adatvezérelt generálás jelölése) */
        tipus: optionalSelect([
          'wiki',
          'utmutato',
          'hasznos-info',
          'hir',
          'frissites',
          'bonuszkod',
          'event',
          'kuldetes',
          'kaszt',
          'terkep',
          'kazamata',
          'targy',
          'gyik',
        ]),
        /** Dátum (YYYY-MM-DD): hírek, frissítések */
        datum: textString,
        /** Szerző / szerkesztő */
        szerzo: textString,
        /** Bónuszkód (pl. HEREDUR-2026) */
        kod: textString,
        /** Jutalom leírása (bónuszkód, event, küldetés) */
        jutalom: textString,
        /** Bónuszkód érvényessége (YYYY-MM-DD) */
        ervenyes: textString,
        /** Frissítés verziója (pl. 2026.12) */
        verzio: textString,
        /** Event kezdete / vége (YYYY-MM-DD) */
        kezdet: textString,
        vege: textString,
        /** Helyszín (event, térkép, kazamata) */
        helyszin: textString,
        /** Szint vagy szinttartomány (pl. "1–10") */
        szint: textString,
        /** Küldetés fejezete */
        fejezet: textString,
        /** Kaszt szerepe (pl. "Közelharc / tank") */
        szerep: textString,
        /** Kaszt bonyolultsága */
        bonyolultsag: optionalSelect(['konnyu', 'kozepes', 'nehez']),
        /** Kaszt azonosítója a kliens adataihoz (warrior, ranger, mage, dwarf, necro) */
        kasztId: z.enum(['warrior', 'ranger', 'mage', 'dwarf', 'necro']).optional(),
        /** Esemény azonosítója a kliens adataihoz (pl. desert_of_essences_02) */
        eventId: textString,
        /** Esemény sorrendje (a generált eseményoldalak visszamenőleges időrendjéhez) */
        sorrend: z.number().optional(),
        /** Stabil játék-ID a linkeléshez ([[targy:1234]] stb.) */
        jatekId: textString,
        /** Ikon útvonala a public mappából, pl. /media/ikonok/... */
        ikon: textString,
        /** Külső forrás URL (pl. fórum-bejegyzés a Frissítéseknél) */
        forras: textString,
        /** Alternatív nevek, amikre a [[wikilink]] hivatkozhat */
        aliasok: z.array(z.string()).optional(),
        /** Szerkesztési állapot */
        allapot: z.enum(['vazlat', 'kesz']).default('kesz'),
        /** Utolsó tartalmi frissítés */
        frissitve: dateValue,
        /** true = az adat-pipeline generálta, kézzel nem szerkesztendő */
        generated: z.boolean().default(false),
        /** Tárgyak ritkasága (a játék színeivel) */
        nehezseg: optionalSelect([
          'common',
          'uncommon',
          'magic',
          'rare',
          'epic',
          'unique',
          'set',
          'mythic',
        ]),
      }),
    }),
  }),
};
