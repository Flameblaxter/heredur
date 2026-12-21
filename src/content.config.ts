import { defineCollection } from 'astro:content';
import { docsLoader } from '@astrojs/starlight/loaders';
import { docsSchema } from '@astrojs/starlight/schema';
import { z } from 'astro/zod';

/**
 * Dátum mező a CMS-ből: a Sveltia a dátumokat idézőjel nélkül írja (YAML 1.2),
 * az Astro YAML-parsere viszont Date objektummá alakítja őket. Mindkettőt elfogadjuk,
 * és ÉÉÉÉ-HH-NN szövegként adjuk tovább.
 */
const dateString = z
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
        datum: dateString,
        /** Szerző / szerkesztő */
        szerzo: z.string().optional(),
        /** Bónuszkód (pl. HEREDUR-2026) */
        kod: z.string().optional(),
        /** Jutalom leírása (bónuszkód, event, küldetés) */
        jutalom: z.string().optional(),
        /** Bónuszkód érvényessége (YYYY-MM-DD) */
        ervenyes: dateString,
        /** Frissítés verziója (pl. 2026.12) */
        verzio: z.string().optional(),
        /** Event kezdete / vége (YYYY-MM-DD) */
        kezdet: dateString,
        vege: dateString,
        /** Helyszín (event, térkép, kazamata) */
        helyszin: z.string().optional(),
        /** Szint vagy szinttartomány (pl. "1–10") */
        szint: z.string().optional(),
        /** Küldetés fejezete */
        fejezet: z.string().optional(),
        /** Kaszt szerepe (pl. "Közelharc / tank") */
        szerep: z.string().optional(),
        /** Kaszt bonyolultsága */
        bonyolultsag: optionalSelect(['konnyu', 'kozepes', 'nehez']),
        /** Stabil játék-ID a linkeléshez ([[targy:1234]] stb.) */
        jatekId: z.string().optional(),
        /** Ikon útvonala a public mappából, pl. /media/ikonok/... */
        ikon: z.string().optional(),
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
