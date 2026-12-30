"""GT7's own ten championships (World Circuits > Championships) rebuilt to fit the GT4 career.

They stay championships: rounds driven in one go, points, a final ranking. Names, themes and most tracks are GT7's;
field, length, licence and money follow the GT4 events of the same level. GT7 paid their cars through Cafe
championship books that the career replaced, so each championship gets a race book of its own that is done
by winning the title. Data only; gt4_halls.py turns it into tables and race files.
"""

from __future__ import annotations

from .gt4_events import (
    _T10K, _T12K, _T1500, _T15K, _T3000, _T5000, _T7500, BARCELONA, BRANDS_HATCH, EURO, INTERLAGOS,
    MONZA, PANORAMA, RED_BULL, SPA, YAS_MARINA,
)

# Vanilla championship files whose drivers, points table and race flow fit (15 or 19 different drivers)
C_ROAD, C_GR4, C_GR3 = "1001328", "1001290", "1001278"


def ch(key, name, folder, lic, tmpl, kph, pay, bonus, prize, tyre, rounds, reg, ai, learn_more, start):
    return dict(key=key, name=name, folder=folder, lic=lic, tmpl=tmpl, kph=kph, pay=pay, bonus=bonus, prize=prize,
                ai_tyre=tyre, rounds=rounds, reg=reg, ai=ai, luca=(learn_more, start))


ROAD = ["ROAD_CAR"]

# In GT7's order: entry n is GTWChampionship row n and event folder Championship_n. "folder" is the hall folder the
# Cafe book points at (the game needs one of the directory's). Rounds: (vanilla event id, course code, laps, picture).
# Ids that weren't championship rounds in GT7 come from its cut Legend Car Championship and unused Gr.1 series.
# Money is always a pair that GT4 used for a championship of that licence.
CHAMPIONSHIPS: list[dict] = [
    ch("high_speed_ring_cup", "High Speed Ring Cup", "sunday_cup", 0, C_ROAD, 110, _T1500, 5000, "integra_r_98",
       "SPORTS_MEDIUM",
       [(1001338, 11, 3, 960), (1001339, 1069, 3, 954)], dict(CarTypes=ROAD),
       ["a112_abarth_85", "golf_1_gti_83", "_205_gti_88", "civic_si_extra_87", "civic_sir2_93", "swift_sports_07",
        "swift_sports_17", "demio_xd_touring_15", "fit_hybrid_14", "abarth_500_09", "mini_cooper_s_06", "polo_gti_14",
        "roadster_89", "s_fr_15", "mito_14_t_sport_09"],
       "One track, both ways round. The banked corner forgives a lot, the wind on the straight forgives nothing. And a "
       "championship is not a race: the driver who is second everywhere often goes home with the cup.",
       "Two rounds, points in each. Stay close to the front in both and the table will look after you."),
    ch("tokyo_highway_parade", "Tokyo Highway Parade", "japan_championship", 1, C_ROAD, 125, _T3000, 15000,
       "trueno_gt_apex_shigeno_00", "SPORTS_MEDIUM",
       [(1001340, 351, 3, 953), (1001112, 362, 3, 1799), (1001341, 450, 3, 992)],
       dict(Countries=["jp"], CarTypes=ROAD),
       ["s13_silvia_ks_dia_90", "_180sx_x_96", "sileighty_xx", "s14_silvia_ks_s_94", "s15_silvia_specr_aero_02",
        "z32_300zx_2seat_tt_89", "fairlady_z_s_07", "rx7_gtx_90", "rx7_r_91", "rx7_spiritr_a_02", "supra_30gt_turbo_a_88",
        "supra_rz_97", "r32_gtr_v2_94", "s2000_99", "mr2_gts_97"],
       "Tokyo's elevated motorway goes round the city like a racing circuit with toll booths. People had ideas about it "
       "long before anybody closed it for a race. Tonight it's closed, so nobody has to run from anyone.",
       "Walls on both sides and no run-off. Leave a little room and keep your mirrors on the car."),
    ch("petit_alsace_cup", "Petit Alsace Cup", "tous_france", 1, C_ROAD, 115, _T3000, 15000, "ds_21_pallas_70",
       "SPORTS_MEDIUM",
       [(1001342, 358, 3, 999), (1001113, 827, 2, 998), (1001343, 439, 3, 997)],
       dict(Countries=["fr"], CarTypes=ROAD),
       ["megane_renaultsport_11", "clio_rs_220_edc_trophy_15", "clio_rs_220_edc_trophy_16", "clio_sport_v6_00",
        "ds3_racing_11", "_208_gti_ps_14", "rcz_gt_line_15", "alpine_a110_1600s_68", "_5_turbo_80", "_205_gti_88",
        "avantime_30_v6_bvm6_02", "bx_19_trs_87"],
       "Vineyards, small villages and roads that were never meant to be driven quickly. French engineers grew up on roads "
       "like these, and you can feel it in how their cars float over the bumps and still turn in.",
       "French cars on French roads. Let the suspension work and don't upset it with big movements."),
    ch("trial_mountain_cup", "Trial Mountain Cup", "muscle_car", 2, C_ROAD, 120, _T5000, 20000, "mustang_boss_429_69",
       "SPORTS_MEDIUM",
       [(1001344, 1024, 3, 1030), (1001345, 1034, 3, 2600)], dict(Countries=["us"], CarTypes=ROAD),
       ["camaro_ss_16", "camaro_z28_302_69", "challenger_rt_70", "corvette_convertible_69", "corvette_l46_350_69",
        "gt350_65", "mustang_boss_429_69", "mustang_gt_premium_fastback_15", "mustang_mach1_71", "viper_gts_02",
        "charger_rt_426_hemi_68", "chevelle_ss_454_ls6_70", "pontiac_gto_judge_69", "coronet_superbee_383_70",
        "firebird_transam_78"],
       "American cars grew up on wide, straight roads. Then somebody pointed them at a mountain with tunnels and blind "
       "crests. It's a little like watching a bear on a bicycle. A very fast bear.",
       "Heavy cars and downhill braking zones. Slow down early and use the torque on the way up."),
    ch("asia_oceania", "Asia-Oceania Championship", "japan_championship", 2, C_ROAD, 130, _T7500, 35000,
       "supra_rz_lm_road_xx", "SPORTS_MEDIUM",
       [(1001347, 16, 5, 991), (1001346, 471, 11, 1716), (1001348, PANORAMA, 4, 1035)],
       dict(Countries=["jp", "kr", "cn"], CarTypes=ROAD),
       ["civic_r_lim_20", "fairlady_z_st_08", "gr_86_rz_21", "impreza_22b_98", "mr2_gts_97", "nsx_r_02", "r33_gtr_v_97",
        "r34_gtr_v2_nur_02", "rc_f_14", "rx7_spiritr_a_02", "supra_rz_20", "supra_rz_97", "lancer_evo9_mr_gsr_06",
        "lc500_17", "z_sport_22"],
       "Two circuits in Japan, then a long flight to a mountain in Australia where kangaroos have right of way. A "
       "regional title is won with luggage: whoever still has energy at the last round is usually quick there.",
       "Three very different tracks and one car for all of them. Choose something that is good everywhere."),
    ch("european", "European Championship", "pan_euro", 2, C_ROAD, 135, _T10K, 35000, "_300_sel_68_amg_71",
       "SPORTS_MEDIUM",
       [(1001329, MONZA, 4, 2364), (1001328, BRANDS_HATCH, 6, 1000), (1001331, SPA, 3, 1410)],
       dict(Countries=EURO, CarTypes=ROAD),
       ["_4c_launch_14", "_911_carrera_rs_92", "_911_turbo_81", "alpine_a110_prm_17", "m3_sport_evo_89", "m4_14",
        "mercedes_amg_c63_s_15", "scirocco_r_10", "tts_coupe_14", "v8_vantage_s_15", "z8_01", "tuscan_speed6_00",
        "_8c_competizione_08", "gran_turismo_s_08", "f_type_r_coupe_14"],
       "Italy, England, Belgium. Three countries that can't agree on lunch, but all agree that a racing "
       "driver should have a proper circuit. I follow this one mostly for the food.",
       "Monza wants power and Brands Hatch wants courage. Collect points at the tracks that don't suit you."),
    ch("pan_american", "Pan-American Championship", "all_american", 3, C_ROAD, 140, _T10K, 35000, "mustang_gt_race_xx",
       "SPORTS_MEDIUM",
       [(1001349, 356, 8, 979), (1001350, 1240, 5, 1553), (1001351, INTERLAGOS, 6, 1032)],
       dict(Countries=["us"], CarTypes=ROAD),
       ["camaro_ss_16", "corvette_c7_14", "corvette_zr1_90", "corvette_z06_c5_01", "corvette_c8_stingray_20",
        "corvette_zr1_09", "mustang_gt_premium_fastback_15", "shelby_gt350r_16", "viper_gts_02", "viper_gts_13",
        "viper_srt10_coupe_06", "ford_gt_06", "charger_srt_hellcat_15", "challenger_srt_demon_18", "focus_rs_18"],
       "It begins on an oval and ends in Sao Paulo, where the crowd sings louder than the engines. In between, big "
       "American cars try to remember that corners also go to the right.",
       "Slipstream on the oval, patience at Interlagos. Different weapons for every round."),
    ch("world_touring_car_600", "World Touring Car 600", "supercar_festival", 3, C_ROAD, 150, _T12K, 45000,
       "carrera_gt_04", "SPORTS_SOFT",
       [(1001299, RED_BULL, 7, 2097), (1000228, 1292, 5, 1936), (1001300, 10, 5, 3760), (1000229, YAS_MARINA, 5, 3580),
        (1001301, 363, 5, 1037)], dict(CarTypes=ROAD),
       ["_911_gt3_08", "db11_16", "f_type_r_coupe_14", "gtr_17", "gtr_nismo_17", "huracan_lp610_4_15", "gallardo_lp560_4_08",
        "mercedes_amg_gt_r_17", "nsx_17", "r8_07", "viper_gts_13", "f430_f1_06", "mp4_12c_10", "lfa_10",
        "amemiya_fd3s_rx7_xx"],
       "Every country sends the best thing it sells with a number plate. No excuses about racing parts, only what the "
       "engineers were allowed to put in a showroom. The arguments afterwards are the best part.",
       "This is the point where the road cars run out of talent. Be gentle with the tyres and they'll last."),
    ch("world_touring_car_700", "World Touring Car 700", "dtm", 4, C_GR4, 155, _T15K, 75000, "skyline_super_sillette_84",
       "RACING_MEDIUM",
       [(1001290, 1024, 6, 1080), (1001291, BARCELONA, 7, 1082), (1000230, BRANDS_HATCH, 8, 1446),
        (1000232, 471, 16, 1453), (1001292, 95, 2, 3487)], {},
       ["_458_italia_gt4m_xx", "_4c_gt4m_xx", "atenza_sedan_gt4m_xx", "cayman_gt4_clubsport_16", "corvette_c7_gt4m_xx",
        "gr_supra_nur_gt4m_xx", "gtr_gt4m_xx", "m4_gt4m_xx", "megane_renaultsport_gt4m_xx", "mustang_gt_premium_gt4m_xx",
        "nsx_gt4m_xx_hrc", "rc_f_gt4m_xx", "tt_cup_16", "v8_vantage_gt4m_xx", "viper_gts_gt4m_xx"],
       "Touring cars look like the ones outside, so everybody in the crowd has a favourite. They also touch a lot more "
       "than other racing cars. The drivers call it communication.",
       "Expect a door handle or two against yours. Hold your line and save something for the Nordschleife."),
    ch("world_gt_series_800", "World GT Series 800", "gt_world_championship", 4, C_GR3, 165, _T15K, 100000,
       "_911_rsr_17", "RACING_MEDIUM",
       [(1001278, 51, 9, 2368), (1001279, SPA, 5, 1450), (1001282, PANORAMA, 6, 2367), (1001281, 454, 3, 1472),
        (1001283, 95, 2, 1086)], {},
       ["_458_italia_gt3_13", "_911_rsr_17", "beetle_gt3_17", "corvette_c7_gt3m_xx", "ford_gt_race_chip_ganassi_18",
        "gr_supra_racing_concept_18", "gtr_nismo_gt3_18", "m6_gt3_m_power_16", "mercedes_amg_gt_gt3_16", "prelude_gt3m_xx",
        "r8_lms_15", "rc_f_gt3_emil_17", "rx_vision_gt3_concept_20", "v12_vantage_gt3_12", "viper_gt3_r_15"],
       "GT racing is where the car makers settle things in public. Deep Forest, Spa, Bathurst, Le Mans, and the "
       "Nordschleife to finish. If you made that calendar up, people would say you were exaggerating.",
       "Long rounds at serious places. Bring your best car, and don't throw away in one lap what took you four rounds."),
]
ROUND_IDS = [r[0] for c in CHAMPIONSHIPS for r in c["rounds"]]
assert len(set(ROUND_IDS)) == len(ROUND_IDS)
