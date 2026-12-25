---
title: Akciók és esemény-boltok
description: A játék kliensének akciói és kereskedő-ajánlatai – kedvezmények és a megvásárolható tárgyak.
sidebar:
  hidden: true
generated: true
---

A játék kliensében tárolt **akciók és kereskedő-ajánlatok**: a kedvezmények, valamint a
Gnób és a különleges kereskedő ajánlatai a megvásárolható tárgyakkal (a tárgyak a
[[Tárgyadatbázis]]ba mutatnak). Az, hogy éppen mi fut, az [[Eventek]] oldal
eseménynaptárában és a játékban látszik – itt a kliensben tárolt kínálat szerepel.

## Kedvezmények

A kliens kedvezmény-eseményei (`events_sales` tábla, `SALE` kategória): a cél és a
kedvezmény mértéke az azonosítóból olvasható.

| Mire szól | Kedvezmény | Azonosítók |
| --- | --- | --- |
| Buffok | 10%, 25%, 50% | `sale_event_buff_all_10`, `sale_event_buff_all_25`, `sale_event_buff_all_50` |
| Bájitalok | 10%, 25%, 50% | `sale_event_potion_all_10`, `sale_event_potion_all_25`, `sale_event_potion_all_50` |
| Drágakövek | 10%, 20%, 25%, 30% | `sale_event_gem_all_10`, `sale_event_gem_all_20`, `sale_event_gem_all_25`, `sale_event_gem_all_30` |
| Esszenciák | 10%, 20%, 25%, 30% | `sale_event_essences_all_10`, `sale_event_essences_all_20`, `sale_event_essences_all_25`, `sale_event_essences_all_30` |
| Színezékek | 25%, 50% | `sale_event_dyes_all_25`, `sale_event_dyes_all_50` |
| Tapasztalat | 10%, 25%, 50% | `sale_event_xp_all_10`, `sale_event_xp_all_25`, `sale_event_xp_all_50` |

## Kereskedő-ajánlatok

A kliens esemény-adatából (`events_sales`, `events_legacy`): ajánlatonként a
megszerezhető tárgyak listája.

### Gnób legújabb ajánlatai

| Ajánlat | Tárgyak |
| --- | --- |
| `gnob_offer_christmas_items` | [[targy:e_chr_2012_costume_snowman]] · `e_chr_2013_emote_snowman_01` · [[targy:e_chr_2012_unique_mount]] · [[targy:pet_christmas_gnome_01_uncommon]] |
| `gnob_offer_dragan_items` | [[targy:pet_skinny_demon_01]] · [[targy:epicmount_spiderwitch_01]] · `e_dra_02_emote_frankenstein_helmet_01` · [[targy:e_dra_03_costume_cm_01]] |
| `gnob_offer_easter` | [[targy:pet_egg_damage_uncommon]] · [[targy:pet_egg_hp_uncommon]] · [[targy:pet_egg_block_uncommon]] · [[targy:pet_egg_movement_uncommon]] · [[targy:pet_egg_res_fire_uncommon]] · [[targy:pet_egg_res_ice_uncommon]] · [[targy:pet_egg_res_poison_uncommon]] · [[targy:pet_egg_res_lightning_uncommon]] · [[targy:pet_egg_res_andermagic_uncommon]] · [[targy:epicmount_easteregg_09]] · [[targy:epicmount_easteregg_10]] · [[targy:epicmount_easteregg_06]] |
| `gnob_offer_fullmoon_items` | [[targy:epicmount_wolf_black]] · `e_ful_02_emote_moonwalk` · [[targy:e_ful_02_costume_bloodwhirl]] · [[targy:e_ful_01_costume_rubina_01]] |
| `gnob_offer_halloween_items` | [[targy:costume_scarecrow_01]] · `emote_grave` · [[targy:epicmount_halloween_horse_2014]] · [[targy:event_hal_2012_unique_mount]] |
| `gnob_offer_kingshillsewers_items` | [[targy:epicmount_plague_rat_01]] |
| `gnob_offer_newmoon_items` | [[targy:e_new_01_costume_blackmage_02]] · [[targy:e_new_02_epic_mount_broom_black_02]] · [[targy:e_new_02_epic_mount_broom_white_01]] · [[targy:e_new_02_shadow_costume_01]] |
| `gnob_offer_pet_arachna` | [[targy:pet_little_arachna]] |
| `gnob_offer_pet_bearach` | [[targy:pet_little_bearach_uncommon]] |
| `gnob_offer_pet_heredur` | [[targy:e_bos_01_pet_heredur]] |
| `gnob_offer_pet_medusa` | [[targy:pet_little_medusa_uncommon]] |
| `gnob_offer_pet_nefertari` | [[targy:pet_little_nefertari]] |
| `gnob_offer_sargon_items` | [[targy:dwarf_unique_helmet_sargon_set_01]] · [[targy:dwarf_unique_shoulders_sargon_set_01]] · [[targy:dwarf_unique_torso_sargon_set_01]] · [[targy:dwarf_unique_rh_pistol_sargon_set_02]] · [[targy:dwarf_unique_lh_wrench_sargon_set_02]] · [[targy:dwarf_unique_weaponmodifier_sargon_set_02]] · [[targy:dwarf_unique_backitem_sargon]] · [[targy:mage_unique_helmet_sargon_set_01]] · [[targy:mage_unique_shoulders_sargon_set_01]] · [[targy:mage_unique_torso_sargon_set_01]] · [[targy:mage_unique_rh_staff_sargon_set_02]] · [[targy:mage_unique_lh_book_sargon_set_02]] · [[targy:mage_unique_weaponmodifier_sargon_set_02]] · [[targy:mage_unique_backitem_sargon]] · [[targy:ranger_unique_helmet_sargon_set_01]] · [[targy:ranger_unique_shoulders_sargon_set_01]] · [[targy:ranger_unique_torso_sargon_set_01]] · [[targy:ranger_unique_rh_longbow_sargon_set_02]] · [[targy:ranger_unique_lh_offensequiver_sargon_set_02]] · [[targy:ranger_unique_weaponmodifier_sargon_set_02]] · [[targy:ranger_unique_backitem_sargon]] · [[targy:warrior_unique_helmet_sargon_set_01]] · [[targy:warrior_unique_shoulders_sargon_set_01]] · [[targy:warrior_unique_torso_sargon_set_01]] · [[targy:warrior_unique_rh_mace_sargon_set_02]] · [[targy:warrior_unique_lh_shield_sargon_set_02]] · [[targy:warrior_unique_weaponmodifier_sargon_set_02]] · [[targy:warrior_unique_backitem_sargon]] · [[targy:necro_unique_helmet_sargon_set_01]] · [[targy:necro_unique_shoulders_sargon_set_01]] · [[targy:necro_unique_torso_sargon_set_01]] · [[targy:necro_unique_rh_staff_sargon_set_02]] · [[targy:necro_unique_lh_book_sargon_set_02]] · [[targy:necro_unique_weaponmodifier_sargon_set_02]] |
| `gnob_offer_soccer_items` | [[targy:costume_wm2018_trikot_ger]] · [[targy:costume_wm2018_trikot_jpn]] · `emote_soccer_flag_russia_large` · `emote_soccer_flag_france_small` |

### Gnób limitált ajánlatai

| Ajánlat | Tárgyak |
| --- | --- |
| `event_merchant_offer_armor_of_darkness` | `event_merchant_currency` · [[targy:dwarf_unique_helmet_dark_armor_set]] · [[targy:dwarf_unique_shoulders_dark_armor_set]] · [[targy:dwarf_unique_torso_dark_armor_set]] · [[targy:dwarf_unique_gloves_dark_armor_set]] · [[targy:dwarf_unique_boots_dark_armor_set]] · [[targy:mage_unique_helmet_dark_armor_set]] · [[targy:mage_unique_shoulders_dark_armor_set]] · [[targy:mage_unique_torso_dark_armor_set]] · [[targy:mage_unique_gloves_dark_armor_set]] · [[targy:mage_unique_boots_dark_armor_set]] · [[targy:ranger_unique_helmet_dark_armor_set]] · [[targy:ranger_unique_shoulders_dark_armor_set]] · [[targy:ranger_unique_torso_dark_armor_set]] · [[targy:ranger_unique_gloves_dark_armor_set]] · [[targy:ranger_unique_boots_dark_armor_set]] · [[targy:warrior_unique_helmet_dark_armor_set]] · [[targy:warrior_unique_shoulders_dark_armor_set]] · [[targy:warrior_unique_torso_dark_armor_set]] · [[targy:warrior_unique_gloves_dark_armor_set]] · [[targy:warrior_unique_boots_dark_armor_set]] |
| `event_merchant_offer_black_dragonspawn` | `event_merchant_currency` · [[targy:epicmount_dragonbrood_black_01]] · `e_dra_01_quest_dragon_egg` · `e_dra_01_quest_steam_incubator` · `e_dra_01_quest_accretion_catalyser` · `e_dra_01_quest_collar_of_subjection` |
| `event_merchant_offer_dragan_set` | `event_merchant_currency` · `e_dra_unique_warrior_helmet_01_black_general` · `e_dra_unique_warrior_shoulders_01_black_general` · `e_dra_unique_warrior_cloak_01_black_general` · `e_dra_unique_ranger_helmet_01_black_general` · `e_dra_unique_ranger_shoulders_01_black_general` · `e_dra_unique_ranger_cloak_01_black_general` · `e_dra_unique_mage_helmet_01_black_general` · `e_dra_unique_mage_shoulders_01_black_general` · `e_dra_unique_mage_cloak_01_black_general` · `e_dra_unique_dwarf_helmet_01_black_general` · `e_dra_unique_dwarf_shoulders_01_black_general` · `e_dra_unique_dwarf_banner_01_black_general` |
| `event_merchant_offer_dragonsilver` | `event_merchant_currency` · [[targy:all_unique_amulet_dragonsilver_set]] · [[targy:all_unique_ring_01_dragonsilver_set]] · [[targy:all_unique_ring_02_dragonsilver_set]] |
| `event_merchant_offer_heredur_pet` | `event_merchant_currency` · [[targy:e_bos_01_pet_heredur]] · `e_bos_01_ingredientnt_pet_heredur_01` · `e_bos_01_ingredientnt_pet_heredur_02` · `e_bos_01_ingredientnt_pet_heredur_03` |
| `event_merchant_offer_horses` | `event_merchant_currency` · [[targy:e_sar_04_mount_terror_horse_red]] · [[targy:e_ide_01_mount_viscanium_horse_01]] · [[targy:event_hal_2012_unique_mount]] |
| `event_merchant_offer_medusa_pet` | `event_merchant_currency` · `e_bos_02_pet_medusa` · `e_bos_02_pet_medusa_part_01` · `e_bos_02_pet_medusa_part_02` · `e_bos_02_pet_medusa_part_03` |

### A különleges kereskedő

| Ajánlat | Tárgyak |
| --- | --- |
| `event_merchant_01` | `event_merchant_currency` · `e_merc_unique_warrior_amulet_01_set_scale` · `e_merc_unique_ranger_amulet_01_set_scale` · `e_merc_unique_mage_amulet_01_set_scale` · `e_merc_unique_dwarf_amulet_01_set_scale` · `e_merc_unique_warrior_ring_01_set_scale` · `e_merc_unique_ranger_ring_01_set_scale` · `e_merc_unique_mage_ring_01_set_scale` · `e_merc_unique_dwarf_ring_01_set_scale` · [[targy:e_bos_01_pet_heredur]] |
| `event_merchant_01_lost` | `event_merchant_currency` · `e_new_01_unique_warrior_helmet_set_lvl_40` · `e_new_01_unique_ranger_helmet_set_lvl_40` · `e_new_01_unique_mage_helmet_set_lvl_40` · `e_new_01_unique_dwarf_helmet_set_lvl_40` · `e_new_01_unique_mage_helmet_set_lvl_45` · `e_new_01_unique_ranger_helmet_set_lvl_45` · `e_new_01_unique_dwarf_helmet_set_lvl_45` · [[targy:misc_colorize_Yellow_001]] · [[targy:e_ide_01_costume_viscanium_armor]] |

### Napi akciók – Zuhanó árak

| Ajánlat | Tárgyak |
| --- | --- |
| `sale_day_23` | [[targy:money_gc_no_auto_use]] |
| `sale_day_25` | `e_sale_day_25_gembox_01` · `e_sale_day_25_gembox_02` · `e_sale_day_25_gembox_05` · `e_sale_day_25_gembox_06` |
| `sale_day_30` | [[targy:money_uc]] |
| `sale_day_31` | [[targy:money_gc_no_auto_use]] |
| `sale_day_32` | `rc_ammunition_magic` · `rc_ammunition_rare` · `rc_ammunition_epic` |
| `sale_day_33` | `e_sale_day_25_gembox_01` · `e_sale_day_25_gembox_02` · `e_sale_day_25_gembox_03` · `e_sale_day_25_gembox_04` · `e_sale_day_25_gembox_05` · `e_sale_day_25_gembox_06` |
| `sale_day_01` | `rc_ammunition_magic` · `rc_ammunition_rare` · `rc_ammunition_epic` |
| `sale_day_02` | [[targy:gem_ruby_a]] · [[targy:gem_cyanit_a]] · [[targy:gem_diamond_a]] · [[targy:gem_amethyst_a]] |
| `sale_day_05` | [[targy:gem_ruby_a]] · [[targy:gem_cyanit_a]] · [[targy:gem_diamond_a]] · [[targy:gem_amethyst_a]] |
| `sale_day_06` | [[targy:misc_colorize_fk_Cyan_003]] · [[targy:misc_colorize_fk_Green_003]] · [[targy:misc_colorize_fk_Coral_003]] · [[targy:misc_colorize_fk_Lime_008]] |
| `sale_day_07` | `potion_health_restore_instant_relative` · `potion_mana_restore_instant_05` · `potion_rage_restore_instant_01` · `potion_concentration_restore_instant_01` · `potion_energy_restore_instant_01` |
| `sale_day_08` | `unique_warrior_helmet_01_old_chapel_a` · `unique_warrior_lh_shield_01_old_chapel_a` · `unique_warrior_rh_sword_01_old_chapel_a` · `unique_warrior_shoulders_01_old_chapel_a` · `unique_mage_helmet_02_prince_camp_a` · `unique_mage_lh_book_02_prince_camp_a` · `unique_mage_rh_staff_02_prince_camp_a` · `unique_mage_shoulders_02_prince_camp_a` · `unique_ranger_helmet_01_old_chapel_a` · `unique_ranger_lh_defensequiver_01_old_chapel_a` · `unique_ranger_rh_shortbow_01_old_chapel_a` · `unique_ranger_shoulders_01_old_chapel_a` · `unique_dwarf_helmet_01_old_chapel_a` · `unique_dwarf_lh_absorber_01_old_chapel_a` · `unique_dwarf_rh_pistol_01_old_chapel_a` · `unique_dwarf_shoulders_01_old_chapel_a` |
| `sale_day_09` | `rc_ammunition_magic` · `rc_ammunition_rare` · `rc_ammunition_epic` |
| `sale_day_10` | [[targy:misc_colorize_fk_Cyan_003]] · [[targy:misc_colorize_fk_Green_003]] · [[targy:misc_colorize_fk_Coral_003]] · [[targy:misc_colorize_fk_Lime_008]] |
| `sale_day_11` | `potion_health_restore_instant_relative` · `potion_mana_restore_instant_05` · `potion_rage_restore_instant_01` · `potion_concentration_restore_instant_01` · `potion_energy_restore_instant_01` |
| `sale_day_12` | `unique_warrior_helmet_01_old_chapel_a` · `unique_warrior_lh_shield_01_old_chapel_a` · `unique_warrior_rh_sword_01_old_chapel_a` · `unique_warrior_shoulders_01_old_chapel_a` · `unique_mage_helmet_02_prince_camp_a` · `unique_mage_lh_book_02_prince_camp_a` · `unique_mage_rh_staff_02_prince_camp_a` · `unique_mage_shoulders_02_prince_camp_a` · `unique_ranger_helmet_01_old_chapel_a` · `unique_ranger_lh_defensequiver_01_old_chapel_a` · `unique_ranger_rh_shortbow_01_old_chapel_a` · `unique_ranger_shoulders_01_old_chapel_a` · `unique_dwarf_helmet_01_old_chapel_a` · `unique_dwarf_lh_absorber_01_old_chapel_a` · `unique_dwarf_rh_pistol_01_old_chapel_a` · `unique_dwarf_shoulders_01_old_chapel_a` |
| `sale_day_13` | [[targy:event_mount_unicorn_rainbow]] · [[targy:event_mount_unicorn_white]] · [[targy:epicmount_dragonbrood_01]] · [[targy:epicmount_steambike_01]] |
| `sale_day_14` | [[targy:event_mount_unicorn_rainbow]] · [[targy:event_mount_unicorn_white]] · [[targy:epicmount_dragonbrood_01]] · [[targy:epicmount_steambike_01]] |
| `sale_day_15` | `unique_cloak_uncommon_shop_01_warrior` · `unique_cloak_magic_shop_01_warrior` · `unique_cloak_rare_shop_01_warrior` · `unique_banner_uncommon_shop_01_dwarf` · `unique_banner_magic_shop_01_dwarf` · `unique_banner_rare_shop_01_dwarf` · `unique_cloak_uncommon_shop_01_mage` · `unique_cloak_magic_shop_01_mage` · `unique_cloak_rare_shop_01_mage` · `unique_cloak_uncommon_shop_01_ranger` · `unique_cloak_magic_shop_01_ranger` · `unique_cloak_rare_shop_01_ranger` |
| `sale_day_16` | `unique_cloak_uncommon_shop_01_warrior` · `unique_cloak_magic_shop_01_warrior` · `unique_cloak_rare_shop_01_warrior` · `unique_banner_uncommon_shop_01_dwarf` · `unique_banner_magic_shop_01_dwarf` · `unique_banner_rare_shop_01_dwarf` · `unique_cloak_uncommon_shop_01_mage` · `unique_cloak_magic_shop_01_mage` · `unique_cloak_rare_shop_01_mage` · `unique_cloak_uncommon_shop_01_ranger` · `unique_cloak_magic_shop_01_ranger` · `unique_cloak_rare_shop_01_ranger` |
| `sale_day_17` | `food_max_health_boost_06b` · `food_max_health_boost_05b` · `food_max_health_boost_04b` · `food_max_health_boost_02b` |
| `sale_day_18` | `food_max_health_boost_06b` · `food_max_health_boost_05b` · `food_max_health_boost_04b` · `food_max_health_boost_02b` |
| `sale_day_19` | [[targy:lockpick]] |
| `sale_day_20` | [[targy:lockpick]] |
| `sale_day_21` | [[targy:money_uc]] |
| `sale_day_22` | [[targy:money_uc]] |
| `sale_day_24` | `xp_booster_100` · `xp_booster_1d` · `xp_booster_3d` · `xp_booster_1w` |
| `sale_day_26` | [[targy:pet_dragon]] · [[targy:pet_monkey]] · [[targy:pet_meanie_squire_02]] |
| `sale_day_27` | `emote_wave_01` · `emote_cutthroat_01` · `emote_meanie_throw_01` |
| `sale_day_28` | [[targy:costume_spaniard_01]] · [[targy:costume_recon_01]] · [[targy:costume_sargon_01]] |
| `sale_day_29` | `emote_meanie_throw_01` · [[targy:costume_sargon_01]] · `emote_cutthroat_01` |

### Egyéb csomagok és ajánlatok

| Ajánlat | Tárgyak |
| --- | --- |
| `christmas_coin_sale` | [[targy:e_chr_big_present_coin_key_01]] |
