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
          .enum(['wiki', 'utmutato', 'targy', 'kuldetes', 'szorny', 'terkep', 'npc', 'hir', 'gyik'])
          .optional(),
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
        nehezseg: z.enum(['common', 'uncommon', 'magic', 'rare', 'epic', 'unique']).optional(),
      }),
    }),
  }),
};
