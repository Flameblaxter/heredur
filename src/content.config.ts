import { defineCollection } from 'astro:content';
import { docsLoader } from '@astrojs/starlight/loaders';
import { docsSchema } from '@astrojs/starlight/schema';
import { z } from 'astro/zod';

export const collections = {
  docs: defineCollection({
    loader: docsLoader(),
    schema: docsSchema({
      extend: z.object({
        /** Kategóriacímkék, pl. [pajzs, egyedi, Heredur] */
        cimkek: z.array(z.string()).optional(),
        /** Oldaltípus (a későbbi adatvezérelt generálás jelölése) */
        tipus: z
          .enum([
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
          ])
          .optional(),
        /** Dátum (YYYY-MM-DD): hírek, frissítések */
        datum: z.string().optional(),
        /** Szerző / szerkesztő */
        szerzo: z.string().optional(),
        /** Bónuszkód (pl. HEREDUR-2026) */
        kod: z.string().optional(),
        /** Jutalom leírása (bónuszkód, event, küldetés) */
        jutalom: z.string().optional(),
        /** Bónuszkód érvényessége (YYYY-MM-DD) */
        ervenyes: z.string().optional(),
        /** Frissítés verziója (pl. 2026.12) */
        verzio: z.string().optional(),
        /** Event kezdete / vége (YYYY-MM-DD) */
        kezdet: z.string().optional(),
        vege: z.string().optional(),
        /** Helyszín (event, térkép, kazamata) */
        helyszin: z.string().optional(),
        /** Szint vagy szinttartomány (pl. "1–10") */
        szint: z.string().optional(),
        /** Küldetés fejezete */
        fejezet: z.string().optional(),
        /** Kaszt szerepe (pl. "Közelharc / tank") */
        szerep: z.string().optional(),
        /** Kaszt bonyolultsága */
        bonyolultsag: z.enum(['konnyu', 'kozepes', 'nehez']).optional(),
        /** Stabil játék-ID a linkeléshez ([[targy:1234]] stb.) */
        jatekId: z.string().optional(),
        /** Ikon útvonala a public mappából, pl. /media/ikonok/... */
        ikon: z.string().optional(),
        /** Alternatív nevek, amikre a [[wikilink]] hivatkozhat */
        aliasok: z.array(z.string()).optional(),
        /** Szerkesztési állapot */
        allapot: z.enum(['vazlat', 'kesz']).default('kesz'),
        /** Utolsó tartalmi frissítés */
        frissitve: z.coerce.date().optional(),
        /** true = az adat-pipeline generálta, kézzel nem szerkesztendő */
        generated: z.boolean().default(false),
        /** Tárgyak ritkasága (a játék színeivel) */
        nehezseg: z
          .enum(['common', 'uncommon', 'magic', 'rare', 'epic', 'unique', 'set', 'mythic'])
          .optional(),
      }),
    }),
  }),
};
