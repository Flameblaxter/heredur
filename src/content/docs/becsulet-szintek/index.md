---
title: Becsület-szintek és PvP rangok
description: Becsület-szintek, PvP rangok, ranglista-jutalmak és csatatér-módok a játék klienséből.
sidebar:
  hidden: true
generated: true
---

A **becsület-szintek** (PvP-szintek) és rangok a kliens `honorlevels.xml` táblájából, a rangok
neve a `db.honorlevels.xml` szövegeiből (`pvptitleXX`). A ranglista-jutalmak a
`highscorerankrewards`, `overallrankingrewards` és `overallpvprankingrewards` táblákból,
a PvP módok és csataterek a `battlegroundsettings` táblából.

## Becsület-szintek és rangok

| Szint | Becsületpont | Rang |
| --- | --- | --- |
| 0 | 0 | nincs rang |
| 1 | 400 | harcosjelölt |
| 2 | 3 200 | újonc |
| 3 | 11 000 | kezdő harcos |
| 4 | 25 000 | légiós |
| 5 | 50 000 | lovag |
| 6 | 90 000 | gárdista |
| 7 | 140 000 | harcművész |
| 8 | 210 000 | nemes lovaghölgy |
| 9 | 300 000 | veterán harcos |
| 10 | 410 000 | sárkányölő |
| 11 | 550 000 | mágusjelölt |
| 12 | 750 000 | kezdő mágus |
| 13 | 1 000 000 | mágustanonc |
| 14 | 1 450 000 | segédmágus |
| 15 | 2 250 000 | mágus |
| 16 | 3 600 000 | bölcs mágus |
| 17 | 6 750 000 | legendás mágus |
| 18 | 15 000 000 | mágusmester |
| 19 | 32 500 000 | Mágusnagymester |
| 20 | 75 000 000 | főmágus |

## Ranglista-jutalmak

A `ROPF` a helyezés kezdete, a `RKPO` a vége (`999` = a lista végéig).

| Ranglista | Helyezés | Jutalom |
| --- | --- | --- |
| Pontverseny | 1. | [[targy:fp_box_01]] |
| Pontverseny | 2. | [[targy:fp_box_02]] |
| Pontverseny | 3. | [[targy:fp_box_03]] |
| Pontverseny | 4. | [[targy:fp_box_04]] |
| Pontverseny | 5. | [[targy:fp_box_04]] |
| Pontverseny | 6. | [[targy:fp_box_05]] |
| Pontverseny | 7. | [[targy:fp_box_05]] |
| Pontverseny | 8. | [[targy:fp_box_05]] |
| Pontverseny | 9. | [[targy:fp_box_05]] |
| Pontverseny | 10. | [[targy:fp_box_05]] |
| Pontverseny | 11. | [[targy:fp_box_06]] |
| Pontverseny | 12. | [[targy:fp_box_06]] |
| Pontverseny | 13. | [[targy:fp_box_06]] |
| Pontverseny | 14. | [[targy:fp_box_06]] |
| Pontverseny | 15. | [[targy:fp_box_06]] |
| Pontverseny | 16. | [[targy:fp_box_07]] |
| Pontverseny | 17. | [[targy:fp_box_07]] |
| Pontverseny | 18. | [[targy:fp_box_07]] |
| Pontverseny | 19. | [[targy:fp_box_07]] |
| Pontverseny | 20+ | [[targy:fp_box_07]] |
| Összesített ranglista | 1. | [[targy:box_leaderboard_overall_1st_2026]] |
| Összesített ranglista | 2. | [[targy:box_leaderboard_overall_2nd_2026]] |
| Összesített ranglista | 3. | [[targy:box_leaderboard_overall_3rd_2026]] |
| Összesített ranglista | 4–10. | [[targy:box_leaderboard_overall_4to10_2026]] |
| Összesített ranglista | 11–100. | [[targy:box_leaderboard_overall_11to100_2026]] |
| Összesített ranglista | 101–200. | [[targy:box_leaderboard_overall_101to200_2026]] |
| Összesített ranglista | 1. | [[targy:box_leaderboard_overall_group_1st_2026]] |
| Összesített ranglista | 2. | [[targy:box_leaderboard_overall_group_2nd_2026]] |
| Összesített ranglista | 3. | [[targy:box_leaderboard_overall_group_3rd_2026]] |
| Összesített ranglista | 4–10. | [[targy:box_leaderboard_overall_group_4to10_2026]] |
| Összesített ranglista | 11–100. | [[targy:box_leaderboard_overall_group_11to100_2026]] |
| Összesített ranglista | 101–200. | [[targy:box_leaderboard_overall_group_101to200_2026]] |
| PvP ranglista | 1. | [[targy:box_pvp_leaderboard_overall_1st]] |
| PvP ranglista | 2. | [[targy:box_pvp_leaderboard_overall_2nd]] |
| PvP ranglista | 3. | [[targy:box_pvp_leaderboard_overall_3rd]] |
| PvP ranglista | 4–10. | [[targy:box_pvp_leaderboard_overall_4to10]] |
| PvP ranglista | 11–100. | [[targy:box_pvp_leaderboard_overall_11to100]] |
| PvP ranglista | 101–200. | [[targy:box_pvp_leaderboard_overall_101to200]] |

## PvP módok és csataterek

| Mód | Térkép | Szabályok |
| --- | --- | --- |
| Párbaj (Verem) | Verem | A szabályok:<br />- az ellenfél legyőzésével pontot szerzel.<br />- Az nyer, aki előbb gyűjt össze 2 pontot.<br />- Időtartam: {2:i:number} perc. |
| Csoport csoport elleni harc (Királyi aréna) | Királyi aréna | A szabályok:<br />- 5 játékos küzd 5 játékossal több menetben.<br /> - Győzzétek le az ellenfél csapatának minden tagját minden egyes menetben; így szerezhettek pontokat.<br /> - Az a csapat nyer, amelyik először ér el 3 pontot.<br /> - Időtartam: {2:i:number} perc. |
| Zászló megszerzése (Tüzes nap stadion) | Tüzes nap stadion | A szabályok:<br />- 5 játékos küzd 5 játékossal.<br />- A cél: a csoportodnak {2:i} alkalommal meg kell szereznie az ellenfél zászlóját és el kell vinnie a hazai bázisig, mielőtt még az ellenfélnek sikerülne ugyanez.<br /> - Időkorlát: {3:i} perc |
| Erőd támadása (Örök vihar kavernái) | Az örök vihar kavernái | A szabályok:<br />- 5 játékos küzd 5 játékossal.<br />- A cél: a támadóknak be kell jutniuk az erődbe és ott meg kell semmisíteniük a dörgőágyút. A védőknek meg kell mindezt akadályozniuk.<br />- Időkorlát: 7 + 4 perc, miután az erőd bejárata elesett. |
| Utolsó vérig (Királyi aréna) | Királyi aréna | A szabályok:<br />- Az utolsó vérig esetén 8 játékos harcol egymással, mindenki mindenki ellen.<br />- Cél: az összes többi játékos legyőzése.<br />- Időkorlát: {2:i:number} perc |
