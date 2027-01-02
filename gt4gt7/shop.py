"""Deterministic 100-week (700-day) GT4-style Used Car Dealership generator
for GT7 shop_catalog_1710.json.

Prices follow GT4: a used car costs its price when new times a factor for its mileage, and its
mileage is random between the least for its model year and 349,999 km (see USED_PRICE_FACTORS and
USED_MIN_KM_BY_YEAR). The specs hold the price when new: GT4's own where GT4 had the car, otherwise
what it cost when new at GT4's rate (1 Cr = 100 yen), in line with its nearest GT4 relative.

A career starts with 10,000 Cr like GT4 (patch_exe.EXTRA_PATCHES). The bands only steer the lineups:
  - Band 1: econoboxes & Kei cars, Band 2: NA enthusiast cars, Band 3: sleepers,
    Band 4: step-ups & aspirational cars, Band 5: milestone specials

Calendar architecture (GT4 100-week / 700-day cycle):
  - week = ((max(1, game_day) - 1) // 7) % 100 + 1
  - Week 1 (Days 1-7): Exact hand-curated 51-car DAY1_LINEUP (same cars every career)
  - Weeks 2-100: Deterministic 51-car weekly lineup with an era mix like GT4's showrooms
    (9 '60s-'80s, 13 Early '90s, 16 Late '90s/'00s & Kei, 13 from 2011-2019), guaranteeing
    cars within the starting money for FF, FR, MR, RR and 4WD every single week. Week 1 also has
    them with and without a turbo (GT7 has no RR turbo this cheap).
  - 20 of the 51 cars change every week, so a car stays about 2-3 weeks with the same mileage and price.
  - 10 km Low-Mileage Gems: 1-2 of the new cars per week on Weeks 2-100 with car_parameter.accumulated_status.odo_meter
    set to 10,000 meters (10.0 km), so 85% of the price when new, and is_hot=True.
  - Milestone Special Drop Weeks (Weeks 10, 25, 50, 75, 99, 100): 2 verified homologation / collector
    icons with is_new=True and is_hot=True.
  - Rare finished cars (liveries.RARE_USED_CARS): in half of the weeks one of them takes a leaving car's place.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import json
from pathlib import Path
import random
import re

from .gt4_halls import prize_seed
from .liveries import (
    LEGEND_RACERS, LEGEND_RACERS_PRIZE_CARS, NOT_IN_171, RARE_USED_CARS, RARE_USED_CHANCE, STYLE_BASE,
)
from .paint import paint_counts, random_paint
from .paths import RygtPaths, default_rygt_root

DEFAULT_RYGT_ROOT = default_rygt_root()
_DEFAULT_PATHS = RygtPaths.from_root(DEFAULT_RYGT_ROOT)
DEFAULT_CATALOG_PATH = _DEFAULT_PATHS.shop_catalog
DEFAULT_VANILLA_PATH = _DEFAULT_PATHS.shop_bak

LOT_SIZE = 51  # used cars on sale each week; the dealer page has 3 columns, so a multiple of 3
ARRIVALS = 20  # new cars each week, close to GT4's 40%
MIN_AFFORDABLE = 14  # cars within the starting money, every week
CALENDAR_WEEKS = 100
DAYS_PER_WEEK = 7
CALENDAR_DAYS = CALENDAR_WEEKS * DAYS_PER_WEEK

# GT7 stores car_parameter.accumulated_status.odo_meter as integer meters (10.0 km = 10,000 m).
LOW_MILEAGE_GEM_ODO_METERS = 10_000
FINISHED_CAR_KM = (10, 50_000)  # mileage range of the finished cars with a racing livery, at both dealers

# GT4's used car formula, read from its code: price = price when new x a factor by mileage, 85% below
# 1,000 km down to 35% below 100,000 km and 10% above. GT4's dealers sold cars up to 100,000 km; ours
# go to 349,999 km, so every step is 3.5 times as long. (below this many km, % of the price when new)
# native/trade_in_mileage_173.S uses the same table when the player sells a car.
USED_PRICE_FACTORS: tuple[tuple[int, int], ...] = (
    (3_500, 85), (10_500, 80), (17_500, 78), (35_000, 77), (52_500, 76),
    (87_500, 75), (140_000, 65), (210_000, 50), (350_000, 35),
)
USED_PRICE_FLOOR = 10
MAX_USED_KM = 349_999
# The least a car has driven, by model year: the low end of GT4's own range, also 3.5 times as long.
# GT4's newest range was for its 2004 cars; ours is for 2010 and newer, so the years moved up by 6.
# The high end is MAX_USED_KM for every car, so more of them come within the starting money.
NEWEST_USED_YEAR = 2010
OLDEST_USED_YEAR = 1996
USED_MIN_KM_BY_YEAR: dict[int, int] = {
    1996: 210_000, 1997: 192_500, 1998: 175_000, 1999: 175_000, 2000: 157_500, 2001: 157_500,
    2002: 140_000, 2003: 122_500, 2004: 105_000, 2005: 87_500, 2006: 70_000, 2007: 52_500,
    2008: 52_500, 2009: 35_000, 2010: 10_500,
}

# Used-car wear (car_parameter.accumulated_status, read by the game's car parameter parser).
# All in meters except dirtness (0..0.8). Game wear stages: oil_life 250/750/1500 km,
# engine_life 5000/13333/20000 km, body_life 5000/15000/30000 km. Missing keys = no wear.
# band -> (oil km range, engine km range, body km range); never more than the car has driven
USED_WEAR_BY_BAND: dict[int, tuple[tuple[int, int], ...]] = {
    1: ((500, 1_500), (5_000, 18_000), (5_000, 25_000)),
    2: ((500, 1_500), (5_000, 18_000), (5_000, 25_000)),
    3: ((750, 1_500), (10_000, 20_000), (10_000, 30_000)),
    4: ((100, 1_000), (1_000, 12_000), (1_000, 15_000)),
    5: ((0, 500), (0, 5_000), (0, 5_000)),
}
WEEK1_ENGINE_WEAR_CAP_KM = 12_000  # keep Day-1 starters drivable on the starting money
STARTING_BUDGET_CAP = 10_000  # GT4's starting money
STARTER_MARGIN = 500  # a price this little above the starting money is lowered to it (the cheapest 4WDs)

ERA_HISTORIC = "historic"         # '60s-'80s Historic (year <= 1989, non-Kei)
ERA_EARLY_90S = "early_90s"       # Early '90s (1990-1997, non-Kei)
ERA_LATE_90S_KEI = "late_90s_kei" # Late '90s / '00s (1998-2010) & Kei
ERA_MODERN = "modern"             # 2011-2019, non-Kei

ERA_TARGETS: dict[str, int] = {
    ERA_HISTORIC: 9,
    ERA_EARLY_90S: 13,
    ERA_LATE_90S_KEI: 16,
    ERA_MODERN: 13,
}

DAY1_HOT_LABELS: frozenset[str] = frozenset({
    "roadster_89",
    "civic_sir2_93",
    "beat_91",
    "delta_hf_integrale_evo_91",
    "rx7_gtx_90",
})

REQUIRED_DRIVETRAINS: tuple[str, ...] = ("MR", "4WD", "RR", "FF", "FR")


@dataclass(frozen=True)
class ShopCarSpec:
    label: str
    name: str
    drivetrain: str  # FF, FR, MR, RR, 4WD
    base_pp: float   # CS/CM equivalent PP used by Act 1 economy simulator
    base_price: int  # price when new, see used_price()
    band: int        # 1=Econobox/Kei, 2=Balanced NA, 3=Bank-Breaker, 4=Step-Up/Aspirational, 5=Milestone Special
    is_kei: bool = False
    day1: bool = False  # Guaranteed in the 51-car Day-1 opening lot


@dataclass(frozen=True)
class MilestoneWeekSpec:
    week: int
    event_name: str
    rare_drops: tuple[ShopCarSpec, ShopCarSpec]


def infer_year(spec: ShopCarSpec) -> int:
    """Extract 4-digit model year from ShopCarSpec.name (e.g. \"'91\" -> 1991, \"'02\" -> 2002)."""
    m = re.search(r"'(\d{2})\b", spec.name)
    if m:
        yy = int(m.group(1))
        return 2000 + yy if yy < 25 else 1900 + yy
    m_lbl = re.search(r"_(\d{2})$", spec.label)
    if m_lbl:
        yy = int(m_lbl.group(1))
        return 2000 + yy if yy < 25 else 1900 + yy
    return 1998


def car_era(spec: ShopCarSpec) -> str:
    """Classify a car into one of GT4's three Used Car Showroom eras, or the newer cars GT7 adds."""
    if spec.is_kei:
        return ERA_LATE_90S_KEI
    yr = infer_year(spec)
    if yr <= 1989:
        return ERA_HISTORIC
    if yr <= 1997:
        return ERA_EARLY_90S
    if yr >= 2011:
        return ERA_MODERN
    return ERA_LATE_90S_KEI


# Prize-Only Game-Breaking Trophy Unicorns — not buyable in Legend Car Dealer.
# With random prize cars nothing is prize-only (their prize may not come up), so the Legend Cars sell them.
PRIZE_ONLY_UNICORNS: frozenset[str] = frozenset({
    "chaparral_2j_race_70",
    "escudo_pikespeak_98",
    "mp4_4_88",
})

# Rebalanced Legend Car Dealer prices (breaks RyGT's artificial 1M Cr flat cap so
# Group C, GT1, and 1960s Le Mans legends are exciting mid/late-career shopping goals
# while staying fun & reachable without 50-hour grinding).
LEGEND_PRICE_OVERRIDES: dict[str, int] = {
    # Motorsport & rally icons: GT4's prices (WRC 750k, Group B and touring cars 1.25M, GT500 1.35M)
    "_155_v6ti_dtm_93": 1_250_000,
    "_205_t16_wrc_ev2_86": 1_250_000,
    "impreza_wrc_98": 750_000,
    "celica_wrc_95": 750_000,
    "delta_hf_integrale_wrc_92": 750_000,
    "quattro_s1_pikespeak_87": 1_250_000,
    "skyline_super_sillette_84": 1_250_000,
    "penzoil_gtr_99": 1_350_000,
    "castrol_toms_supra_97": 1_350_000,
    "castrol_nsx_00": 1_350_000,
    "espace_f1_95": 850_000,
    # GT1: GT4's prices (McLaren F1 GTR 3.5M, GT-One 4.5M)
    "mclaren_f1_gtr_lemans_95": 3_250_000,
    "mclaren_f1_gtr_long_97": 3_500_000,
    "clk_lm_98": 3_500_000,
    "gt_one_race_99": 4_500_000,
    "_911_gt1_strassenver_97": 1_400_000,
    # Group C: GT4's price
    "_787b_91": 3_500_000,
    "r92cp_92": 3_500_000,
    "sauber_mercedes_c9_89": 3_500_000,
    "_962c_88": 3_500_000,
    "xjr9_race_88": 3_500_000,
    # Act 6 Pre-1980 Historic Racing & Blue-Chip Icons (1.5M - 2.8M Cr)
    "alpine_a220_68": 580_000,
    "ra_272_65": 1_250_000,
    "gt40_mk1_66": 1_350_000,
    "gt40_mk4_race_67": 2_100_000,
    "_330_p4_67": 2_250_000,
    "xj13_66": 2_150_000,
    "_917k_70": 2_400_000,
    "_250_gto_62": 2_600_000,
    "mclaren_f1_94": 2_500_000,
    "f40_92": 1_350_000,
    "f50_95": 1_550_000,
    "w196r_monopost_55": 2_200_000,
    "d_type_54": 1_600_000,
    "db3s_53": 1_500_000,
    "tz2_1965": 1_450_000,
    "cobra_coupe_64": 1_800_000,
    # Keep UCD-overlapping icons consistent so LCD never undercuts UCD!
    "nismo400r_95": 120_000,
    "_190e_evo2_91": 67_900,
    "r8_gordini_rally_66": 28_500,
    # GT4's own prices for cars both games have, where GT7 asks more (the used cars below follow the same rule)
    "_300sl_coupe_54": 237_700,
    "_2000_gt_67": 160_000,
    "xj220_gt_road_92": 749_100,
    "camaro_z28_302_69": 65_000,
    "charger_rt_426_hemi_68": 75_500,
    "chevelle_ss_454_ls6_70": 70_000,
    "cobra_67": 530_600,
    "corvette_coupe_63": 84_900,
    "e_type_coupe_62": 50_900,
    "kpgc10_skyline_gtr_70": 80_000,
    "kpgc110_skyline_gtr_73": 85_000,
    "roadrunner_superbird_70": 42_400,
}

# The same for cars sold new at Brand Central
BRAND_PRICE_OVERRIDES: dict[str, int] = {
    "dmc12_stage2_04": 42_400,
    "ford_gt_06": 149_900,
    "ford_gt_lm_sp2_04": 1_000_000,
    "mines_r34_n1_base_06": 200_000,
    # Just above the 10,000 starting money: no race takes karts, so buying it first would leave no way on
    "pdi_mission_kart_125_xx": 11_000,
    "viper_srt10_coupe_06": 84_900,
}

# Cars GT4 didn't have, brought into line with it. GT4 priced cars at what they cost new (1 Cr = 100 yen) and
# never at today's collector value; GT7 does the same for most cars, so only those far off are listed here.
# Each takes the price of its nearest relative in GT4 or in the lists above.
LEVELLED_LEGEND_PRICES: dict[str, int] = {
    # From GT7's used dealer (LEGEND_FROM_USED)
    "corvette_l46_350_69": 71_500,               # GT4's own price
    "corvette_convertible_69": 80_000,           # C1 80,000, C2 84,900
    "coronet_superbee_383_70": 80_000,           # GT4's Super Bee 426 Hemi
    "bmw_30_csl_73": 120_000,                    # 911 Carrera RS '73 124,000
    "civic_r_97_rm": 140_000,
    "_911_carrera_rs_cs_95": 165_000,            # 964 Turbo S 180,000
    "_512bb_76": 200_000,                        # 365 GTB4 195,000
    "fairlady_z432_69": 80_000,                  # Hakosuka GT-R 80,000
    "mangsta_69": 80_000,                        # Pantera 96,000
    "mustang_boss_429_69": 85_000,               # GT4's muscle cars: 42,000 - 80,000
    "db5_64": 150_000,
    "_356_a_1500_gs_carrera_56": 90_000,
    "_356_a_1500_gs_carrera_gt_ss_56": 130_000,
    "abarth_1500_biposto_bertone_52": 150_000,
    "_500_modial_pf_coupe_54": 200_000,          # 300SL Coupe 237,700
    "xnr_ghia_roadster_60": 250_000,
    "_250_gt_berlinetta_swb_61": 300_000,
    "_911_turbo_s_93": 180_000,
    "countach_lp400_74": 280_000,
    "_959_87": 300_000,                          # RUF CTR 236,600
    "_288_gto_84": 350_000,
    # Legends GT4 had no price for: half of what the lists above asked
    "_904_carrera_gts_64": 400_000,
    "espace_f1_95": 425_000,
    "_8c_2900b_touring_berlinetta_38": 500_000,
    "miura_p400_proto_67": 500_000,
    "a6gcs_spyder_54": 500_000,
    "s_baker_tourer_29": 500_000,
    "corvette_racer_concept_59": 500_000,
    "_300sl_w194_52": 500_000,
    "spyder_550_1500rs_55": 500_000,
    "ra_272_65": 625_000,
    "f40_92": 675_000,
    "gt40_mk1_66": 675_000,
    "_911_gt1_strassenver_97": 700_000,
    "tz2_1965": 725_000,
    "db3s_53": 750_000,
    "f50_95": 775_000,
    "d_type_54": 800_000,
    "cobra_coupe_64": 900_000,
    "gt40_mk4_race_67": 1_050_000,
    "xj13_66": 1_075_000,
    "w196r_monopost_55": 1_100_000,
    "_330_p4_67": 1_125_000,
    "_917k_70": 1_200_000,
    "mclaren_f1_94": 1_250_000,
    "_250_gto_62": 1_300_000,
}
LEVELLED_BRAND_PRICES: dict[str, int] = {
    # Road cars, collector value -> price when new
    "dino_246gt_69": 140_000,
    "z8_01": 165_000,
    "_8c_competizione_08": 220_000,
    "sls_amg_10": 250_000,
    "countach_25th_88": 250_000,
    "diablo_gt_00": 350_000,
    "_296_gtb_22": 370_000,
    "lfa_10": 375_000,
    "_812_superfast_19": 400_000,
    "ctr3_07": 450_000,                          # RUF CTR2 297,100
    "carrera_gt_04": 500_000,                    # Zonda C12S 450,000, SLR 610,000
    "enzo_ferrari_02": 750_000,
    # Tuned and one-off cars (GT4: tuner specials 50,000 - 250,000)
    "levin_gt_tuned_xx": 90_000,
    "volkswagen_1200_d_race_xx": 40_000,         # Beetle Cup prize: GT4's Beetle 1100 40,000
    "datsun_240z_fugu_z_xx": 150_000,
    "bruce_levens_ford_gt51_coupe_xx": 150_000,
    "nismo_r34_gtr_z_05": 200_000,               # Mine's R34 200,000
    "_911_sc_rally_xx": 200_000,                 # 240RS rally car 150,000
    "falken_turn14_brz_17": 200_000,             # D1 drift cars 200,000
    "gr_86_drift_24": 200_000,
    "kpgc10_skyline_gtr_race_xx": 250_000,       # S800 RSC 250,000
    "supra_rz_lm_road_xx": 300_000,              # GT7's other race cars for the road
    "camaro_z28_race_xx": 450_000,
    "mustang_gt_race_xx": 450_000,
    # Race cars: one price per class
    **dict.fromkeys((  # Gr.4 (GT4's touring cars 450,000)
        "_4c_gt4m_xx", "v8_vantage_gt4m_xx", "tt_cup_16", "m4_gt4m_xx", "veyron_16_4_gt4m_xx",
        "corvette_c7_gt4m_xx", "gt_by_citroen_gt4m_xx", "viper_gts_gt4m_xx", "_458_italia_gt4m_xx",
        "mustang_gt_premium_gt4m_xx", "g70_gt4m_xx", "nsx_gt4m_xx", "genesis_coupe_gt4m_xx",
        "f_type_gt4m_xx", "huracan_lp610_4_gt4m_xx", "rc_f_gt4m_xx", "atenza_sedan_gt4m_xx",
        "_650s_coupe_gt4m_xx", "sls_amg_gt4m_xx", "lancer_evo_final_gt4m_xx", "gtr_gt4m_xx",
        "s15_silvia_specr_tc_xx", "rcz_gt4m_xx", "cayman_gt4_clubsport_16", "megane_renaultsport_gt4m_xx",
        "megane_trophy_09", "wrx_gt4m_xx", "swift_sports_gt4m_xx", "gr_supra_nur_gt4m_xx",
        "toyota_86_gt4m_xx", "scirocco_gt4m_xx", "mazda3_gt4m_xx", "nsx_gt4m_xx_hrc", "wrx_sti_man_tt_16",
    ), 450_000),
    **dict.fromkeys((  # Gr.B (GT4's WRC cars 750,000)
        "focus_st_gtbm_xx", "mustang_gt_premium_gtbm_xx", "nsx_gtbm_xx", "genesis_coupe_gtbm_xx",
        "lancer_evo_final_gtbm_xx", "gtr_nismo_gtbm_xx", "rcz_gtbm_xx", "wrx_gtbm_xx",
    ), 750_000),
    "toyota_86_gtbm_xx": 1_250_000,              # Capri Rally prize: sells for as much as GT4's RSC Rally Raid Car
    "rs_01_16": 750_000,
    **dict.fromkeys((  # Gr.3 (GT4's GT racers: Viper GTS-R, C5-R, M3 GTR 1,000,000)
        "_4c_gt3m_xx", "v12_vantage_gt3_12", "r8_lms_evo_19", "m6_gt3_m_power_16", "m6_gt3_walkenhorst_16",
        "z4_gt3_11", "corvette_c7_gt3m_xx", "gt_by_citroen_gt3m_xx", "viper_gt3_r_15", "_458_italia_gt3_13",
        "mustang_gt_premium_gt3m_xx", "g70_gt3m_xx", "nsx_gt3m_xx", "genesis_coupe_gt3m_xx",
        "f_type_gt3m_xx", "huracan_gt3_15", "rc_f_gt3_emil_17", "rc_f_gt3_proto_16", "atenza_sedan_gt3m_xx",
        "rx_vision_gt3_concept_20", "rx_vision_gt3_concept_20_stl", "_650s_gt3_15",
        "mercedes_amg_gt_gt3_16", "sls_amg_gt3_11", "lancer_evo_final_gt3m_xx", "gtr_nismo_gt3_13",
        "peugeot_vgt_gt3m_xx", "rcz_gt3m_xx", "_911_rsr_17", "rs_01_gt3_15", "brz_rd_sport_21",
        "wrx_gt3m_xx", "suzuki_vgt_gr3_22", "gr_supra_racing_concept_18", "toyota_ft1_vgt_gt3m_xx",
        "beetle_gt3_17", "vw3_vgt_gt3m_xx", "mercedes_amg_gt3_evo_19", "m3_gt2_11", "gtr_nismo_gt3_18",
        "rx_vision_gt3_evo_26", "r8_lms_15", "_911_gt3_r_22", "prelude_gt3m_xx", "_296_gt3_23",
        "dbr9_gt1_10",
    ), 1_000_000),
    "ford_gt_06_t": 1_000_000,
    "id_r_19": 1_250_000,                        # Escudo Pikes Peak 1,250,000
    **dict.fromkeys((  # Super GT 2008 (GT4's GT500 cars 1,350,000)
        "epson_nsx_08", "petronas_toms_sc430_08", "xanavi_nismo_gtr_08",
    ), 1_350_000),
    **dict.fromkeys((  # Super GT 2016 and DTM (GT4's DTM cars 1,750,000)
        "raybrig_nsx_concept_gt_16", "au_toms_rc_f_16", "motul_autech_gtr_16", "rs_5_dtm_19",
    ), 1_750_000),
    **dict.fromkeys((  # Gr.1 Vision GTs, level with Group C
        "alpine_vgt_lmp_xx", "audi_vision_gt_17", "bugatti_vision_gt_15_lmp", "srt_tomahawk_vgt_lmp_xx",
        "hyundai_vision_gt_25_lmp", "mazda_lm55_vision_gt_14_lmp", "mclaren_vision_gt_17_lmp",
        "peugeot_l500r_hv_vision_gt_race_17",
    ), 3_500_000),
    **dict.fromkeys((  # Vision GTs outside Gr.1 that are as fast (840 PP and up); the slower ones cost GT7's 1,000,000
        "jaguar_vision_gt_ultra_20", "corvette_cx_r_vision_gt_25", "hyundai_vision_gt_25",
        "mazda_lm55_vision_gt_14", "mclaren_vision_gt_17", "bugatti_vision_gt_15", "ferrari_vision_gt_22",
        "opel_corsa_gse_vision_gt_25", "genesis_gr1_r_vision_gt_24", "skoda_vision_gt_23",
        "audi_etron_vision_gt_18", "lf_lc_gt_vision_gt_15", "chaparral_vision_gt_14",
        # only sold with random prize cars
        "srt_st_vision_gt_35", "srt_lr_vision_gt_35", "srt_tr_vision_gt_35",
    ), 3_500_000),
    **dict.fromkeys((  # Le Mans prototypes (GT4's R8 and Pescarolo 4,500,000)
        "_908_hdi_fap_peugeot_sport_10", "r18_tdi_11", "ts030_hybrid_12", "gtr_lm_nismo_15",
        "ts050_hybrid_16", "r18_16", "_919_hybrid_16", "gr010_hybrid_21", "gr010_hybrid_21_ovs22",
        "_499p_23", "_963_24", "_9x8_25", "m_hybrid_v8_25",
    ), 4_500_000),
    **dict.fromkeys((  # Super Formula
        "dallara_sf19_honda_19", "dallara_sf19_toyota_19", "dallara_sf23_honda_23",
        "dallara_sf23_toyota_23",
    ), 5_000_000),
    **dict.fromkeys((  # Formula cars (GT4's Formula Gran Turismo 7,500,000)
        "f1500t_a_xx", "f3500_a_xx", "f3500_b_xx",
    ), 7_500_000),
    **dict.fromkeys((  # Red Bull
        "x2014_std_14", "x2019_comp_19",
    ), 8_000_000),
    # Modern hypercars: half of GT7's price
    "one_77_11": 660_000,
    "huayra_13": 675_000,
    "laferrari_13": 800_000,
    "_918_spyder_13": 800_000,
    "zonda_r_09": 900_000,
    "veyron_16_4_13": 1_000_000,
    "chiron_16": 1_500_000,
    "vulcan_16": 1_650_000,
    "fxx_k_15": 1_800_000,
    "mclaren_p1_gtr_16": 1_800_000,
    "veneno_14": 1_800_000,
    "valkyrie_21": 2_000_000,
    "u9_xtreme_26": 2_250_000,
}
# Prize-only cars: no dealer sells them, but their value sets what selling one pays. A 0 only counts with
# the standard prize cars; with random ones the car keeps its normal price (build_mod step 7).
PRIZE_CAR_VALUES: dict[str, int] = {
    "chaparral_2j_race_70": 1_200_000,           # GT4's own price
    "escudo_pikespeak_98": 1_250_000,            # GT4's own price
    "mp4_4_88": 7_500_000,                       # GT4's Formula Gran Turismo
    "srt_st_vision_gt_35": 0,                    # Like the Wind's prize: GT4's concept cars had no value
    "rx_vision_gt3_concept_20": 0,               # RX-8 Cup's prize, only won there (the user's pick)
}
# Cars GT7 only gives away and prices at 0: random prize cars can include them, so they get a value then
GIFT_CAR_VALUES: dict[str, int] = {
    "x2019_comp_19_25anv": 8_000_000,            # as the X2019
    "ambulance_himedic_21": 60_000,
    "afeela_26": 90_000,
    "afeela_1_s_25": 90_000,
}
LEGEND_PRICE_OVERRIDES.update(LEVELLED_LEGEND_PRICES)
BRAND_PRICE_OVERRIDES.update(LEVELLED_BRAND_PRICES)

# Grounded in GT7 stockperf.csv + verified present in shop_catalog_1710.json.vanilla.bak
ACT1_POOL: tuple[ShopCarSpec, ...] = (
    # --- BAND 1: Quirky Econoboxes & Kei ---
    ShopCarSpec("panda_30_cl_85", "Fiat Panda 30 CL '85", "FF", 210.0, 11000, 1, day1=True),
    ShopCarSpec("abarth_595_ss_70", "Abarth 595 SS '70", "RR", 233.2, 24000, 1, day1=True),
    ShopCarSpec("twingo_93", "Renault Twingo '93", "FF", 265.0, 13000, 1, day1=True),
    ShopCarSpec("copen_activetop_02", "Daihatsu Copen Active Top '02", "FF", 308.1, 14980, 1, is_kei=True, day1=True),
    ShopCarSpec("cappuccino_91", "Suzuki Cappuccino (EA11R) '91", "FR", 320.5, 14580, 1, is_kei=True, day1=True),
    ShopCarSpec("beat_91", "Honda Beat '91", "MR", 336.9, 13800, 1, is_kei=True, day1=True),
    ShopCarSpec("_240_se_estate_93", "Volvo 240 SE Estate '93", "FR", 342.3, 15920, 1, day1=True),
    # Rotation-pool Band 1 extras (roll in on Week 2+)
    ShopCarSpec("_500_f_68", "Fiat 500 F '68", "RR", 142.6, 20770, 1),
    ShopCarSpec("_4_gtl_85", "Renault 4 GTL '85", "FF", 209.4, 12000, 1),
    ShopCarSpec("volkswagen_1200_66", "Volkswagen 1200 '66", "RR", 230.3, 18000, 1, day1=True),
    ShopCarSpec("_500_12_lounge_08", "Fiat 500 1.2 8V Lounge SS '08", "FF", 302.4, 17000, 1),
    ShopCarSpec("kangoo_01", "Renault Kangoo 1.4 '01", "FF", 285.0, 18000, 1),
    ShopCarSpec("sports_800_65", "Toyota Sports 800 '65", "FR", 294.2, 32000, 1),
    ShopCarSpec("a112_abarth_85", "Autobianchi A112 Abarth '85", "FF", 331.7, 39430, 1),
    ShopCarSpec("morris_mini_cooper_s_970_65", "Mini-Cooper 'S' '65", "FF", 311.1, 28000, 1),
    ShopCarSpec("s800_66", "Honda S800 '66", "FR", 328.0, 58000, 1),

    # --- BAND 2: Balanced NA Enthusiast Starters ---
    ShopCarSpec("r8_gordini_rally_66", "Renault R8 Gordini '66", "RR", 381.8, 28000, 2, day1=True),
    ShopCarSpec("golf_1_gti_83", "VW Golf I GTI '83", "FF", 381.2, 15000, 2, day1=True),
    ShopCarSpec("swift_sports_07", "Suzuki Swift Sport '07", "FF", 390.1, 16300, 2),
    ShopCarSpec("roadster_89", "Mazda Eunos Roadster (NA) '89", "FR", 396.4, 17000, 2, day1=True),
    ShopCarSpec("s13_silvia_qs_88", "Nissan Silvia Q's (S13) '88", "FR", 397.0, 15560, 2, day1=True),
    ShopCarSpec("civic_si_extra_87", "Honda Civic Si Extra (EF) '87", "FF", 390.0, 14500, 2, day1=True),
    ShopCarSpec("_205_gti_88", "Peugeot 205 GTI '88", "FF", 398.0, 23000, 2, day1=True),
    ShopCarSpec("trueno_gt_apex_83", "Toyota Sprinter Trueno AE86 '83", "FR", 399.4, 15360, 2, day1=True),
    ShopCarSpec("civic_sir2_93", "Honda Civic SiR-II (EG) '93", "FF", 415.1, 16380, 2, day1=True),
    # Rotation-pool Band 2 extras
    ShopCarSpec("bx_19_trs_87", "Citroen BX 19 TRS '87", "FF", 350.0, 27000, 2),
    ShopCarSpec("prius_g_09", "Toyota Prius G '09", "FF", 395.1, 24500, 2),
    ShopCarSpec("mito_14_t_sport_09", "Alfa Romeo MiTo '09", "FF", 411.7, 28500, 2),
    ShopCarSpec("levin_gt_apex_83", "Toyota Corolla Levin AE86 '83", "FR", 399.9, 15360, 2),
    ShopCarSpec("abarth_500_09", "Abarth 500 '09", "FF", 401.7, 29500, 2, day1=True),
    ShopCarSpec("mini_cooper_s_06", "MINI Cooper S '05", "FF", 427.2, 26790, 2, day1=True),

    # --- BAND 3: High-Mileage Bank-Breaker Sleepers ---
    ShopCarSpec("fto_gpr_97", "Mitsubishi FTO GP Version R '97", "FF", 435.0, 21600, 3, day1=True),
    ShopCarSpec("s13_silvia_ks_dia_90", "Nissan Silvia K's Dia Selection '90", "FR", 433.7, 19500, 3, day1=True),
    ShopCarSpec("delta_hf_integrale_evo_91", "Lancia Delta HF Integrale '91", "4WD", 431.2, 67700, 3, day1=True),
    ShopCarSpec("r31_skyline_gtsr_87", "Nissan Skyline GTS-R (R31) '87", "FR", 434.9, 34000, 3, day1=True),
    ShopCarSpec("_5_turbo_80", "Renault R5 Turbo '80", "MR", 439.7, 74500, 3, day1=True),
    ShopCarSpec("rx7_gtx_90", "Mazda RX-7 GT-X (FC) '90", "FR", 448.5, 24860, 3, day1=True),
    # Rotation-pool Band 3 extras
    ShopCarSpec("giulia_sprint_gt_67", "Alfa Romeo Giulia Sprint GT Veloce '67", "FR", 366.0, 42000, 3),
    ShopCarSpec("avantime_30_v6_bvm6_02", "Renault Avantime 3.0 V6 '02", "FF", 410.0, 52570, 3),

    # --- BAND 4: License-Calibrated Step-Ups & Aspirational Anchors ---
    ShopCarSpec("integra_r_98", "Honda Integra Type R (DC2) '98", "FF", 455.0, 23580, 4, day1=True),
    ShopCarSpec("supra_30gt_turbo_a_88", "Toyota Supra 3.0GT Turbo A '88", "FR", 470.0, 40510, 4, day1=True),
    ShopCarSpec("mr2_gts_97", "Toyota MR2 GT-S '97", "MR", 475.0, 27130, 4, day1=True),
    ShopCarSpec("lancer_evo3_gsr_95", "Mitsubishi Lancer Evo III GSR '95", "4WD", 476.0, 29680, 4, day1=True),
    ShopCarSpec("z32_300zx_2seat_tt_89", "Nissan Fairlady Z 300ZX TT '89", "FR", 480.0, 39900, 4, day1=True),
    ShopCarSpec("gto_tt_91", "Mitsubishi GTO Twin Turbo '91", "4WD", 482.0, 39800, 4, day1=True),
    ShopCarSpec("m3_89", "BMW M3 (E30) '89", "FR", 470.0, 70000, 4, day1=True),
    ShopCarSpec("r32_gtr_v2_94", "Nissan Skyline GT-R V-spec II (R32) '94", "4WD", 512.0, 52900, 4, day1=True),
    # Rotation-pool Band 4 extras — Historic ('60s-'80s)
    ShopCarSpec("mustang_mach1_71", "Ford Mustang Mach 1 '71", "FR", 471.9, 65000, 4),
    ShopCarSpec("fairlady_240zg_71", "Nissan Fairlady 240ZG (HS30) '71", "FR", 432.6, 55000, 4),
    ShopCarSpec("firebird_transam_78", "Pontiac Firebird Trans Am '78", "FR", 435.3, 55000, 4),
    ShopCarSpec("alpine_a110_1600s_68", "Alpine A110 1600S '68", "RR", 412.0, 60200, 4),
    ShopCarSpec("bmw_30_csl_71", "BMW 3.0 CSL '71", "FR", 439.5, 100000, 4),
    ShopCarSpec("pantera_71", "De Tomaso Pantera '71", "MR", 504.1, 105000, 4),
    ShopCarSpec("_308_gtb_78", "Ferrari 308 GTB '75", "MR", 502.2, 150000, 4),
    ShopCarSpec("_911_turbo_81", "Porsche 911 Turbo (930) '81", "RR", 515.0, 160000, 4),
    # Rotation-pool Band 4 extras — Early '90s (1990-1997)
    ShopCarSpec("civic_r_97", "Honda Civic Type R (EK) '97", "FF", 437.5, 19980, 4),
    ShopCarSpec("integra_r_95", "Honda Integra Type R (DC2) '95", "FF", 458.4, 22280, 4),
    ShopCarSpec("_180sx_x_96", "Nissan 180SX Type X '96", "FR", 456.0, 22900, 4),
    ShopCarSpec("s14_silvia_ks_s_94", "Nissan Silvia K's Type S (S14) '94", "FR", 458.0, 25340, 4),
    ShopCarSpec("s14_ks_aero_96", "Nissan Silvia K's Aero (S14) '96", "FR", 464.8, 25500, 4),
    ShopCarSpec("mark_2_v_97", "Toyota Mark II Tourer V '97", "FR", 466.0, 32500, 4),
    ShopCarSpec("chaser_v_97", "Toyota Chaser Tourer V '97", "FR", 465.0, 33000, 4),
    ShopCarSpec("celica_gt_four_94", "Toyota Celica GT-Four (ST205) '94", "4WD", 472.0, 31710, 4),
    ShopCarSpec("lancer_evo4_96", "Mitsubishi Lancer Evo IV GSR '96", "4WD", 486.6, 29980, 4),
    ShopCarSpec("rx7_r_91", "Mazda efini RX-7 Type R (FD) '91", "FR", 478.0, 38500, 4),
    ShopCarSpec("m3_97", "BMW M3 (E36) '97", "FR", 494.7, 72000, 4),
    ShopCarSpec("escort_rs_cosworth_92", "Ford Escort RS Cosworth '92", "4WD", 459.5, 70000, 4),
    ShopCarSpec("corvette_zr1_90", "Chevrolet Corvette ZR-1 (C4) '90", "FR", 524.1, 82000, 4),
    ShopCarSpec("supra_rz_97", "Toyota Supra RZ '97", "FR", 510.0, 43900, 4),
    ShopCarSpec("r33_gtr_v_97", "Nissan Skyline GT-R V-spec (R33) '97", "4WD", 497.3, 53900, 4),
    ShopCarSpec("_911_carrera_rs_96", "Porsche 911 Carrera RS (993) '95", "RR", 510.7, 150000, 4),
    ShopCarSpec("testarossa_91", "Ferrari Testarossa '91", "MR", 523.3, 230000, 4),
    # Rotation-pool Band 4 extras — Late '90s / Early '00s (1998+)
    ShopCarSpec("civic_r_98", "Honda Civic Type R (EK) '98", "FF", 438.8, 19980, 4),
    ShopCarSpec("tt_coupe_32_03", "Audi TT Coupé 3.2 quattro '03", "4WD", 458.0, 57740, 4),
    ShopCarSpec("z4_30i_03", "BMW Z4 3.0i '03", "FR", 462.0, 75610, 4),
    ShopCarSpec("scirocco_r_10", "VW Scirocco R '10", "FF", 485.0, 51500, 4),
    ShopCarSpec("fairlady_z_s_07", "Nissan Fairlady Z Version S (Z33) '07", "FR", 505.0, 36000, 4, day1=True),
    ShopCarSpec("clio_sport_v6_00", "Renault Clio V6 24V '00", "MR", 478.0, 50520, 4, day1=True),
    ShopCarSpec("sileighty_xx", "Nissan Sileighty '98", "FR", 467.9, 22880, 4, day1=True),
    ShopCarSpec("s15_silvia_specr_aero_02", "Nissan Silvia spec-R Aero (S15) '02", "FR", 482.0, 20700, 4),
    ShopCarSpec("tts_coupe_09", "Audi TTS Coupé '09", "4WD", 501.2, 68000, 4),
    ShopCarSpec("impreza_wrx_sti_04", "Subaru Impreza Sedan WRX STi '04", "4WD", 487.8, 28950, 4, day1=True),
    ShopCarSpec("lancer_evo5_gsr_98", "Mitsubishi Lancer Evo V GSR '98", "4WD", 504.3, 32480, 4),
    ShopCarSpec("trueno_gt_apex_shigeno_00", "Toyota Sprinter Trueno S.Shigeno '00", "FR", 489.5, 52500, 4),
    ShopCarSpec("lancer_evo8_mr_gsr_04", "Mitsubishi Lancer Evo VIII MR GSR '04", "4WD", 493.8, 33980, 4),
    ShopCarSpec("s2000_99", "Honda S2000 '99", "FR", 488.0, 33800, 4, day1=True),
    ShopCarSpec("lancer_evo9_mr_gsr_06", "Mitsubishi Lancer Evo IX MR GSR '06", "4WD", 490.1, 36000, 4),
    ShopCarSpec("impreza_coupe_wrx_sti6_99", "Subaru Impreza Coupe WRX STI VI '99", "4WD", 495.0, 30090, 4),
    ShopCarSpec("corvette_z06_c5_01", "Chevrolet Corvette Z06 (C5) '01", "FR", 518.0, 53570, 4),
    ShopCarSpec("m3_03", "BMW M3 (E46) '03", "FR", 503.2, 74560, 4),
    ShopCarSpec("tuscan_speed6_00", "TVR Tuscan Speed 6 '00", "FR", 553.1, 94050, 4),
    ShopCarSpec("viper_gts_02", "Dodge Viper GTS '02", "FR", 540.9, 78000, 4),
    ShopCarSpec("_911_gt3_01", "Porsche 911 GT3 (996) '01", "RR", 533.9, 140000, 4),
    ShopCarSpec("nsx_r_02", "Honda NSX Type R '02", "MR", 513.5, 119570, 4),
    # Cars from GT7's own used dealer that are also new at Brand Central: base price = the price there
    ShopCarSpec("_430_scuderia_07", "Ferrari 430 Scuderia '07", "MR", 590.0, 380000, 4),
    ShopCarSpec("_458_italia_09", "Ferrari 458 Italia '09", "MR", 597.06, 283000, 4),
    ShopCarSpec("f430_f1_06", "Ferrari F430 '06", "MR", 571.32, 243200, 4),
    ShopCarSpec("_8c_competizione_08", "Alfa Romeo 8C Competizione '08", "FR", 543.99, 220000, 4),
    ShopCarSpec("_911_gt3_08", "Porsche 911 GT3 (997) '08", "RR", 563.08, 160000, 4),
    ShopCarSpec("corvette_zr1_09", "Chevrolet Corvette ZR1 (C6) '09", "FR", 584.97, 120000, 4),
    ShopCarSpec("ctr3_07", "RUF CTR3 '07", "MR", 653.9, 450000, 4),
    ShopCarSpec("dmc12_stage2_04", "DMC DeLorean S2 '04", "RR", 454.66, 42400, 4),
    ShopCarSpec("fairlady_z_st_08", "Nissan Fairlady Z Version ST (Z34) '08", "FR", 512.68, 43750, 4),
    ShopCarSpec("ford_gt_06", "Ford GT '06", "MR", 583.49, 149900, 4),
    ShopCarSpec("gallardo_lp560_4_08", "Lamborghini Gallardo LP 560-4 '08", "4WD", 590.41, 260000, 4),
    ShopCarSpec("gran_turismo_s_08", "Maserati GranTurismo S '08", "FR", 516.07, 167000, 4),
    ShopCarSpec("m3_coupe_07", "BMW M3 Coupé '07", "FR", 523.18, 93000, 4),
    ShopCarSpec("mp4_12c_10", "McLaren MP4-12C '10", "MR", 614.14, 225000, 4),
    ShopCarSpec("murcielago_lp640_09", "Lamborghini Murciélago LP 640 '09", "4WD", 583.58, 385600, 4),
    ShopCarSpec("r8_07", "Audi R8 4.2 FSI '07", "4WD", 545.82, 166700, 4),
    ShopCarSpec("slr_mclaren_19wheel_09", "Mercedes-Benz SLR McLaren '09", "FR", 579.21, 600000, 4),
    ShopCarSpec("sls_amg_10", "Mercedes-Benz SLS AMG '10", "FR", 578.07, 250000, 4),
    ShopCarSpec("viper_srt10_coupe_06", "Dodge Viper SRT10 Coupe '06", "FR", 556.07, 84900, 4),
    ShopCarSpec("z8_01", "BMW Z8 '01", "FR", 522.24, 165000, 4),
    ShopCarSpec("typ2_t1_sambabus_62", "Volkswagen Sambabus Typ 2 (T1) '62", "RR", 115.88, 30000, 4),
)

# GT7's road cars up to 2019 (nearly all from 2011 on), which it only sells new: GT4 (2005) sold cars up to 2002 used, so
# a 2022 game goes up to 2019. Base price = the price at Brand Central. Race cars, concepts, one-off
# tuner cars, track-only cars and cars above 400,000 stay new only.
MODERN_POOL: tuple[ShopCarSpec, ...] = (
    ShopCarSpec("carry_kc_12", "Suzuki Carry KC '12", "FR", 233.52, 7600, 1, day1=True),
    ShopCarSpec("fit_hybrid_14", "Honda Fit Hybrid '14", "FF", 344.94, 16800, 1, day1=True),
    ShopCarSpec("aqua_s_11", "Toyota Aqua S '11", "FF", 359.9, 17900, 2),
    ShopCarSpec("jimny_xc_18", "Suzuki Jimny XC '18", "4WD", 263.92, 18000, 1),
    ShopCarSpec("swift_sports_17", "Suzuki Swift Sport '17", "FF", 438.71, 18360, 2, day1=True),
    ShopCarSpec("demio_xd_touring_15", "Mazda Demio XD Touring '15", "FF", 342.13, 19500, 2),
    ShopCarSpec("s660_15", "Honda S660 '15", "MR", 367.38, 19800, 1, day1=True),
    ShopCarSpec("jimny_sierra_jc_18", "Suzuki Jimny Sierra JC '18", "4WD", 327.15, 20000, 2, day1=True),
    ShopCarSpec("roadster_s_15", "Mazda Roadster S (ND) '15", "FR", 431.16, 24950, 3, day1=True),
    ShopCarSpec("hiace_van_dx_16", "Toyota Hiace Van DX '16", "FR", 243.96, 25000, 3),
    ShopCarSpec("c_hr_s_18", "Toyota C-HR S '18", "FF", 0.0, 26000, 3),
    ShopCarSpec("polo_gti_14", "Volkswagen Polo GTI '14", "FF", 439.29, 28000, 3),
    ShopCarSpec("toyota_86_gt_15", "Toyota 86 GT '15", "FR", 451.35, 29052, 3, day1=True),
    ShopCarSpec("focus_st_15", "Ford Focus ST '15", "FF", 482.5, 29250, 3),
    ShopCarSpec("_208_gti_ps_14", "Peugeot 208 GTi by Peugeot Sport '14", "FF", 451.29, 30000, 3),
    ShopCarSpec("brz_s_15", "Subaru BRZ S '15", "FR", 449.01, 30000, 3),
    ShopCarSpec("ds3_racing_11", "DS 3 Racing '11", "FF", 457.11, 31000, 4),
    ShopCarSpec("toyota_86_gt_16", "Toyota 86 GT\"Limited\" '16", "FR", 453.34, 31840, 4),
    ShopCarSpec("clio_rs_220_edc_trophy_15", "Renault Clio R.S. 220 Trophy '15", "FF", 465.58, 32000, 4),
    ShopCarSpec("clio_rs_220_edc_trophy_16", "Renault Clio R.S. 220 Trophy '16", "FF", 463.09, 32000, 4),
    ShopCarSpec("rx8_spirit_r_12", "Mazda RX-8 Spirit R '12", "FR", 480.97, 32500, 4),
    ShopCarSpec("genesis_coupe_38_track_13", "Hyundai Genesis Coupe 3.8 Track '13", "FR", 0.0, 33000, 4),
    ShopCarSpec("camaro_ss_16", "Chevrolet Camaro SS '16", "FR", 535.36, 35000, 4),
    ShopCarSpec("brz_sti_sport_18", "Subaru BRZ STI Sport '18", "FR", 466.55, 36000, 4),
    ShopCarSpec("mazda3_x_burgundy_19", "MAZDA3 X Burgundy Selection '19", "4WD", 413.29, 37000, 4),
    ShopCarSpec("golf_gti_14", "Volkswagen Golf VII GTI '14", "FF", 453.69, 38330, 4, day1=True),
    ShopCarSpec("megane_renaultsport_11", "Renault Mégane R.S. Trophy '11", "FF", 485.61, 38500, 4),
    ShopCarSpec("atenza_sedan_xd_l_15", "Mazda Atenza Sedan XD L Package '15", "4WD", 0.0, 39690, 4),
    ShopCarSpec("v40_t5_rdesign_13", "Volvo V40 T5 R-Design '13", "FF", 432.49, 40000, 4),
    ShopCarSpec("focus_rs_18", "Ford Focus RS '18", "4WD", 501.57, 41000, 4),
    ShopCarSpec("wrx_sti_s_14", "Subaru WRX STI Type S '14", "4WD", 488.98, 41148, 4, day1=True),
    ShopCarSpec("civic_r_15", "Honda Civic Type R (FK2) '15", "FF", 509.32, 42800, 4, day1=True),
    ShopCarSpec("mustang_gt_premium_fastback_15", "Ford Mustang GT Premium Fastback '15", "FR", 523.71, 44310, 4, day1=True),
    ShopCarSpec("rcz_gt_line_15", "Peugeot RCZ GT Line '15", "FF", 425.81, 46600, 4),
    ShopCarSpec("i3_15", "BMW i3 '15", "MR", 0.0, 49900, 4),
    ShopCarSpec("corvette_c7_14", "Chevrolet Corvette C7 Stingray '14", "FR", 550.03, 51000, 4, day1=True),
    ShopCarSpec("f150_svt_raptor_11", "Ford F-150 SVT Raptor '11", "4WD", 0.0, 55000, 4),
    ShopCarSpec("crown_athlete_g_13", "Toyota Crown Athlete G '13", "FR", 0.0, 57500, 4),
    ShopCarSpec("lancer_evo_final_15", "Mitsubishi Lancer Evolution Final Edition '15", "4WD", 495.58, 60000, 4),
    ShopCarSpec("tundra_trd_pro_19", "Toyota Tundra TRD Pro '19", "4WD", 383.67, 62000, 4),
    ShopCarSpec("a45_amg_4m_13", "Mercedes-Benz A 45 AMG 4MATIC '13", "4WD", 504.97, 64000, 4),
    ShopCarSpec("toyota_86_grmn_16", "Toyota 86 GRMN '16", "FR", 0.0, 64800, 4),
    ShopCarSpec("supra_rz_19", "Toyota GR Supra RZ '19", "FR", 0.0, 70000, 4),
    ShopCarSpec("shelby_gt350r_16", "Ford Shelby GT350R '16", "FR", 560.99, 75000, 4),
    ShopCarSpec("alphard_el_4wd_18", "Toyota Alphard Executive Lounge '18", "4WD", 362.79, 75000, 4),
    ShopCarSpec("caterham_seven_sl_r500_12", "Caterham Seven Superlight R500 '08", "FR", 569.16, 75000, 4),
    ShopCarSpec("tts_coupe_14", "Audi TTS Coupé '14", "4WD", 518.0, 76800, 4),
    ShopCarSpec("charger_srt_hellcat_15", "Dodge Charger SRT Hellcat '15", "FR", 559.28, 76800, 4),
    ShopCarSpec("camaro_zl1_1le_18", "Chevrolet Camaro ZL1 1LE Package '18", "FR", 623.3, 79500, 4),
    ShopCarSpec("alpine_a110_prm_17", "Alpine A110 Première Édition '17", "MR", 532.0, 80000, 4, day1=True),
    ShopCarSpec("_4c_launch_14", "Alfa Romeo 4C Launch Edition '14", "MR", 533.05, 89100, 4),
    ShopCarSpec("m2_comp_18", "BMW M2 Competition '18", "FR", 535.66, 91000, 4, day1=True),
    ShopCarSpec("tesla_model_s_sig_perf_12", "Tesla Model S Signature Performance '12", "RR", 483.63, 92000, 4),
    ShopCarSpec("gtr_17", "Nissan GT-R Premium edition '17", "4WD", 567.27, 94770, 4),
    ShopCarSpec("rc_f_14", "Lexus RC F '14", "FR", 531.05, 95300, 4),
    ShopCarSpec("m4_14", "BMW M4 Coupé '14", "FR", 552.19, 120000, 4),
    ShopCarSpec("mercedes_amg_gt_s_14", "Mercedes-AMG GT S '15", "FR", 573.47, 120000, 4),
    ShopCarSpec("f_type_r_coupe_14", "Jaguar F-type R Coupé '14", "FR", 558.22, 128600, 4),
    ShopCarSpec("cayman_gt4_16", "Porsche Cayman GT4 '16", "MR", 574.51, 130000, 4),
    ShopCarSpec("corvette_c7_zr1_19", "Chevrolet Corvette C7 ZR1 '19", "FR", 633.89, 134000, 4),
    ShopCarSpec("mercedes_amg_c63_s_15", "Mercedes-AMG C 63 S '15", "FR", 548.2, 135800, 4),
    ShopCarSpec("viper_gts_13", "Dodge Viper GTS '13", "FR", 579.66, 140000, 4),
    ShopCarSpec("lc500_17", "Lexus LC500 '17", "FR", 523.7, 150000, 4),
    ShopCarSpec("v8_vantage_s_15", "Aston Martin V8 Vantage S '15", "FR", 542.17, 180000, 4),
    ShopCarSpec("mercedes_amg_gt_r_17", "Mercedes-AMG GT R '17", "FR", 587.46, 184000, 4),
    ShopCarSpec("gtr_nismo_17", "Nissan GT-R NISMO '17", "4WD", 613.57, 187000, 4),
    ShopCarSpec("challenger_srt_demon_18", "Dodge SRT Challenger Demon '18", "FR", 597.86, 200000, 4),
    ShopCarSpec("vantage_18", "Aston Martin Vantage '18", "FR", 574.27, 210000, 4),
    ShopCarSpec("nsx_17", "Honda NSX '17", "4WD", 555.38, 230000, 4),
    ShopCarSpec("taycan_turbo_s_20", "Porsche Taycan Turbo S '19", "4WD", 0.0, 230000, 4),
    ShopCarSpec("db11_16", "Aston Martin DB11 '16", "FR", 565.72, 238000, 4),
    ShopCarSpec("_911_gt3_rs_16", "Porsche 911 GT3 RS (991) '16", "RR", 633.96, 253000, 4),
    ShopCarSpec("huracan_lp610_4_15", "Lamborghini Huracán LP 610-4 '15", "4WD", 613.3, 297000, 4),
    ShopCarSpec("r8_v10_plus_16", "Audi R8 V10 Plus '16", "4WD", 608.13, 300000, 4),
    ShopCarSpec("urus_18", "Lamborghini Urus '18", "4WD", 0.0, 300000, 4),
    ShopCarSpec("f8_tributo_19", "Ferrari F8 Tributo '19", "MR", 672.51, 330500, 4),
    ShopCarSpec("_650s_coupe_14", "McLaren 650S Coupe '14", "MR", 625.11, 340000, 4),
    ShopCarSpec("f12_berlinetta_12", "Ferrari F12berlinetta '12", "FR", 618.57, 373000, 4),
    ShopCarSpec("lfa_10", "Lexus LFA '10", "FR", 588.12, 375000, 4),
    ShopCarSpec("aventador_lp700_4_11", "Lamborghini Aventador LP 700-4 '11", "4WD", 602.82, 400000, 4),
    ShopCarSpec("_812_superfast_19", "Ferrari 812 Superfast '17", "FR", 672.51, 400000, 4),
)

# GT7 1.72/1.73 update cars that match the lot's road-car design (1.73 installs only).
# Left out on purpose: Mugen Motul Civic Si Gr.A and BMW 2002 Turbo (Legend dealer) and the
# Brand Central new/race/VGT cars. These labels are missing from RyGT's 1.71-era
# shop catalog, so their entries are cloned from a donor car (see _patch_car_entry).
PATCH_173_POOL: tuple[ShopCarSpec, ...] = (
    ShopCarSpec("_2cv_6_c_86", "Citroen 2CV6 Charleston '86", "FF", 175.0, 15000, 1),
    ShopCarSpec("m5_05", "BMW M5 '05", "FR", 548.0, 116650, 4),
    ShopCarSpec("f355_berlinetta_94", "Ferrari F355 Berlinetta '94", "MR", 528.0, 155000, 4),
)

# New update cars wear the HOT! badge whenever they are on the lot (NEW follows the
# usual "not here last week" rule).
PATCH_HOT_LABELS: frozenset[str] = frozenset(c.label for c in PATCH_173_POOL)

# label -> (donor label in the vanilla catalog, paint variations in VARIATION_CARLIST,
#           typical odometer in meters)
PATCH_173_ENTRY_INFO: dict[str, tuple[str, int, int]] = {
    "_2cv_6_c_86": ("panda_30_cl_85", 2, 86_000_000),
    "m5_05": ("m3_03", 6, 54_000_000),
    "f355_berlinetta_94": ("testarossa_91", 9, 38_000_000),
}

# What the native hook passes to gt7_rotate_cars: 12 Legend cars on sale, 3 replaced every week.
LEGEND_CARS_SHOWN = 12
LEGEND_CARS_PER_WEEK = 3

# GT7 1.72/1.73 cars added to the Legend Car Dealer (1.73 only; no NEW/HOT badges, like
# every Legend car). Like vanilla, a car is sold at only one dealer. Appended last, these two are on sale
# from week 1 and come back once every other car had its turn.
# label -> (donor label, paint variations, odometer m, price).
LEGEND_173_ADDITIONS: dict[str, tuple[str, int, int, int]] = {
    "mugen_motul_civic_87": ("_155_v6ti_dtm_93", 1, 87_000, 450_000),
    "_2002_turbo_74": ("_911_carrera_rs_73", 2, 1_974_000, 56_800),
}

POOL_171: tuple[ShopCarSpec, ...] = ACT1_POOL + MODERN_POOL
POOL_173: tuple[ShopCarSpec, ...] = POOL_171 + PATCH_173_POOL


def rotation_pool(is_173: bool) -> tuple[ShopCarSpec, ...]:
    """Used-car rotation pool for the installed game version."""
    return POOL_173 if is_173 else POOL_171


# Milestone Special Drop Weeks (inspired by GT4's Week 99-100 Black Beauties).
# Every label is verified present in vanilla shop_catalog_1710.json.vanilla.bak (UCD or LCD).
MILESTONE_WEEKS: dict[int, MilestoneWeekSpec] = {
    10: MilestoneWeekSpec(
        week=10,
        event_name="Group A Homologation Drop",
        rare_drops=(
            ShopCarSpec("sierra_cosworth_rs500_87", "Ford Sierra RS 500 Cosworth '87", "FR", 467.5, 80000, 5),
            ShopCarSpec("m3_sport_evo_89", "BMW M3 Sport Evolution '89", "FR", 468.0, 85000, 5),
        ),
    ),
    25: MilestoneWeekSpec(
        week=25,
        event_name="Rally & Group B Legends",
        rare_drops=(
            ShopCarSpec("stratos_73", "Lancia Stratos '73", "MR", 479.3, 133970, 5),
            ShopCarSpec("impreza_22b_98", "Subaru Impreza 22B-STi Version '98", "4WD", 498.4, 50000, 5),
        ),
    ),
    50: MilestoneWeekSpec(
        week=50,
        event_name="JDM Homologation Special",
        rare_drops=(
            ShopCarSpec("r32_gtr_nismo_90", "Nissan Skyline GT-R NISMO (R32) '90", "4WD", 498.3, 60000, 5),
            ShopCarSpec("lancer_evo6_tommi_gsr_scp_00", "Mitsubishi Lancer Evo VI GSR T.M. SCP '00", "4WD", 508.8, 32780, 5),
        ),
    ),
    75: MilestoneWeekSpec(
        week=75,
        event_name="Purist Track Icons",
        rare_drops=(
            ShopCarSpec("_911_carrera_rs_92", "Porsche 911 Carrera RS (964) '92", "RR", 497.2, 130000, 5),
            ShopCarSpec("nsx_r_92", "Honda NSX Type R '92", "MR", 522.0, 97070, 5),
        ),
    ),
    99: MilestoneWeekSpec(
        week=99,
        event_name="Black Beauties Eve — Finale Part I",
        rare_drops=(
            ShopCarSpec("rx7_spiritr_a_02", "Mazda RX-7 Spirit R Type A (FD) '02", "FR", 506.8, 39980, 5),
            ShopCarSpec("r34_gtr_v2_nur_02", "Nissan Skyline GT-R V-spec II Nur (R34) '02", "4WD", 504.6, 61000, 5),
        ),
    ),
    100: MilestoneWeekSpec(
        week=100,
        event_name="GT4 Century Finale — Collector Unicorns",
        rare_drops=(
            ShopCarSpec("nismo400r_95", "NISMO 400R '95", "4WD", 525.3, 120000, 5),
            ShopCarSpec("_190e_evo2_91", "Mercedes-Benz 190 E 2.5-16 Evolution II '91", "FR", 463.0, 67910, 5),
        ),
    ),
}

MILESTONE_RARE_SPECS: tuple[ShopCarSpec, ...] = tuple(
    drop
    for ms in MILESTONE_WEEKS.values()
    for drop in ms.rare_drops
)

SPECS_BY_LABEL: dict[str, ShopCarSpec] = {
    **{c.label: c for c in MILESTONE_RARE_SPECS},
    **{c.label: c for c in ACT1_POOL},
    **{c.label: c for c in MODERN_POOL},
    # Only matched on 1.73 (CarCodeList price sync); the labels don't exist on 1.71.
    **{c.label: c for c in PATCH_173_POOL},
}
DAY1_LINEUP: tuple[ShopCarSpec, ...] = tuple(c for c in ACT1_POOL + MODERN_POOL if c.day1)
assert len(DAY1_LINEUP) == LOT_SIZE, f"Expected {LOT_SIZE} Day-1 cars, got {len(DAY1_LINEUP)}"


@dataclass(frozen=True)
class _PlannedCar:
    spec: ShopCarSpec
    era: str
    price: int
    is_new: bool
    is_hot: bool
    is_rare_drop: bool
    is_low_mileage_gem: bool
    variant_seed: int
    odo: int  # meters
    arrived: int  # week


def used_price(new_price: int, km: float) -> int:
    """GT4's used price for a car with this mileage, rounded to 100."""
    pct = next((p for limit, p in USED_PRICE_FACTORS if km < limit), USED_PRICE_FLOOR)
    price = max(100, (new_price * pct + 5_000) // 10_000 * 100)
    if STARTING_BUDGET_CAP < price <= STARTING_BUDGET_CAP + STARTER_MARGIN:
        return STARTING_BUDGET_CAP
    return price


def _min_km(spec: ShopCarSpec) -> int:
    return USED_MIN_KM_BY_YEAR[min(NEWEST_USED_YEAR, max(OLDEST_USED_YEAR, infer_year(spec)))]


def is_starter(spec: ShopCarSpec) -> bool:
    """True if a new career can buy this car once it has driven far enough."""
    return used_price(spec.base_price, MAX_USED_KM) <= STARTING_BUDGET_CAP


# Starters with a turbo or supercharger; the others are naturally aspirated.
STARTER_TURBOS: frozenset[str] = frozenset({
    "cappuccino_91", "copen_activetop_02", "s13_silvia_ks_dia_90", "rx7_gtx_90", "mr2_gts_97", "_180sx_x_96",
    "s14_silvia_ks_s_94", "s14_ks_aero_96", "sileighty_xx", "s15_silvia_specr_aero_02", "lancer_evo3_gsr_95",
    "lancer_evo4_96", "impreza_coupe_wrx_sti6_99", "impreza_wrx_sti_04", "abarth_500_09", "mito_14_t_sport_09",
    "mini_cooper_s_06", "s660_15", "jimny_xc_18", "swift_sports_17", "demio_xd_touring_15", "polo_gti_14",
    "focus_st_15", "_208_gti_ps_14",
})


def _condition_rng(spec: ShopCarSpec, week: int, seed: str | None) -> random.Random:
    return random.Random(
        f"used-wear:{week}:{spec.label}" if seed is None else f"used-wear:{seed}:{week}:{spec.label}"
    )


def used_mileage(spec: ShopCarSpec, week: int, seed: str | None = None, on_budget: bool = False) -> int:
    """This car's odometer in meters in this week: random between the least for its model year and
    MAX_USED_KM. on_budget: at least the mileage that brings a starter within the starting money."""
    lo = _min_km(spec)
    if on_budget:
        lo = min(km for km in (lo, *(k for k, _ in USED_PRICE_FACTORS if lo < k <= MAX_USED_KM))
                 if used_price(spec.base_price, km) <= STARTING_BUDGET_CAP)
    km = lo + (MAX_USED_KM - lo) * _condition_rng(spec, week, seed).random()
    return int(km * 1000)


def _apply_used_condition(
    entry: dict, spec: ShopCarSpec, week: int, is_gem: bool, odo: int, seed: str | None = None
) -> None:
    """Give a used car GT4-style mileage and wear: worn oil, engine and body, some dirt.

    Wear rises with mileage; about 1 in 8 cars is a well-kept exception. Uses its own
    seed so lineups are unaffected. 10 km gems stay factory fresh.
    """
    acc = entry["car_parameter"].setdefault("accumulated_status", {})
    if is_gem:
        acc["odo_meter"] = LOW_MILEAGE_GEM_ODO_METERS
        acc["oil_life"] = 0
        acc["engine_life"] = 0
        acc["body_life"] = 0
        return
    rng = _condition_rng(spec, week, seed)
    oil_r, eng_r, body_r = USED_WEAR_BY_BAND[spec.band]
    lo = _min_km(spec) * 1000
    t = (odo - lo) / (MAX_USED_KM * 1000 - lo)
    wear = min(1.0, max(0.0, t + rng.uniform(-0.2, 0.2)))
    if rng.random() < 0.125:
        wear *= 0.3  # well-kept exception

    def pick(r: tuple[int, int]) -> int:
        return int(r[0] + (r[1] - r[0]) * wear)

    if week == 1:
        # Scale into the cap (not clip) so Day-1 starters still differ from each other.
        eng_km = pick((min(eng_r[0], WEEK1_ENGINE_WEAR_CAP_KM), min(eng_r[1], WEEK1_ENGINE_WEAR_CAP_KM)))
    else:
        eng_km = pick(eng_r)
    acc["odo_meter"] = odo
    acc["oil_life"] = min(odo, pick(oil_r) * 1000)
    acc["engine_life"] = min(odo, eng_km * 1000)
    acc["body_life"] = min(odo, pick(body_r) * 1000)
    if wear >= 0.3:
        acc["dirtness"] = round(min(0.8, 0.1 + 0.4 * wear), 2)
    if wear >= 0.5:
        for k in ("rainx", "body_coating", "tire_wax"):
            acc.pop(k, None)


def day_to_week(game_day: int) -> int:
    """Map an in-game calendar day (1-indexed) to its GT4 100-week cycle number (1..100)."""
    d = max(1, int(game_day))
    return ((d - 1) // DAYS_PER_WEEK) % CALENDAR_WEEKS + 1


_CALENDARS: dict[tuple, dict[int, list[_PlannedCar]]] = {}


def _randomize_day1(pool: tuple[ShopCarSpec, ...], seed: str) -> list[ShopCarSpec]:
    """The Day-1 cars, each swapped for another with the same drivetrain.

    A starter (see is_starter) becomes any starter with the same drivetrain and aspiration, so a new
    career always has the same number of cars to choose from; every candidate, the original
    included, is as likely. The other cars prefer one within 30% of the price.
    """
    rng = random.Random(f"used-day1:{seed}")
    lot = list(DAY1_LINEUP)
    for i, x in enumerate(lot):
        on_lot = {c.label for c in lot}
        options = [
            y for y in pool
            if y.drivetrain == x.drivetrain and y.label not in on_lot
            and is_starter(y) == is_starter(x) and (y.label in STARTER_TURBOS) == (x.label in STARTER_TURBOS)
        ]
        if not is_starter(x):  # a car to save up for: prefer a similar price (within 30%)
            options = [y for y in options if abs(y.base_price - x.base_price) <= 0.3 * x.base_price] or options
        lot[i] = rng.choice(sorted([*options, x], key=lambda c: c.label))
    return lot


def _within_budget(c: _PlannedCar) -> bool:
    return c.price <= STARTING_BUDGET_CAP


def _covered(lot: list[_PlannedCar]) -> bool:
    """Enough cars within the starting money, one per drivetrain among them."""
    ok = [p for p in lot if _within_budget(p)]
    return len(ok) >= MIN_AFFORDABLE and {p.spec.drivetrain for p in ok} >= set(REQUIRED_DRIVETRAINS)


def _build_calendar(pool: tuple[ShopCarSpec, ...], seed: str | None, day1: bool) -> dict[int, list[_PlannedCar]]:
    """Simulate the dealer for weeks 1-100: each week the ARRIVALS cars that have been there longest
    leave and as many others arrive. A car keeps its mileage, price and paint until it leaves.

    Arrivals keep the era mix (ERA_TARGETS) and prefer cars that have been away longest. Every week has
    a car within the starting money for each drivetrain and MIN_AFFORDABLE in total.
    """
    rng = random.Random(f"used-calendar:{seed}")

    def arrive(c: ShopCarSpec, week: int, on_budget: bool = False, rare: bool = False) -> _PlannedCar:
        odo = used_mileage(c, week, seed, on_budget)
        return _PlannedCar(
            spec=c, era=car_era(c), price=used_price(c.base_price, odo / 1000), is_new=week > 1,
            is_hot=rare or c.label in DAY1_HOT_LABELS or (week > 1 and c.label in PATCH_HOT_LABELS),
            is_rare_drop=rare, is_low_mileage_gem=False, variant_seed=rng.randrange(1_000_000), odo=odo,
            arrived=week,
        )

    first = _randomize_day1(pool, seed) if seed is not None and day1 else DAY1_LINEUP
    lot = [arrive(c, 1, on_budget=is_starter(c)) for c in first]
    last_seen = {c.label: 1 for c in first}
    calendar = {1: lot}
    for week in range(2, CALENDAR_WEEKS + 1):
        # Out: last week's special drops, then the cars that have been here longest
        order = {p.spec.label: (not p.is_rare_drop, p.arrived + rng.random()) for p in lot}
        leaving = sorted(lot, key=lambda p: order[p.spec.label])
        for dt in REQUIRED_DRIVETRAINS:  # the last one a new career can afford waits for a successor
            on_lot = {p.spec.label for p in lot}
            if not any(c.drivetrain == dt and is_starter(c) and c.label not in on_lot for c in pool):
                last = [p for p in leaving if p.spec.drivetrain == dt and _within_budget(p)][-1]
                leaving.remove(last)
                leaving.append(last)
        gone = {p.spec.label for p in leaving[:ARRIVALS]}
        stay = [replace(p, is_new=False) for p in lot if p.spec.label not in gone]

        ms = MILESTONE_WEEKS.get(week)
        new = [arrive(c, week, rare=True) for c in ms.rare_drops] if ms else []
        taken = gone | {p.spec.label for p in stay} | {p.spec.label for p in new}
        away = {c.label: (week - last_seen.get(c.label, -5)) * rng.uniform(0.6, 1.4) for c in pool}

        def pick(options: list[ShopCarSpec], on_budget: bool = False) -> None:
            c = max(options, key=lambda c: away[c.label])
            taken.add(c.label)
            scarce = sum(is_starter(x) and x.drivetrain == c.drivetrain for x in pool) <= 3  # MR
            new.append(arrive(c, week, is_starter(c) and (on_budget or scarce)))

        for dt in REQUIRED_DRIVETRAINS:
            if not any(p.spec.drivetrain == dt and _within_budget(p) for p in stay + new):
                pick([c for c in pool if c.drivetrain == dt and is_starter(c) and c.label not in taken], True)
        while len(stay) + len(new) < LOT_SIZE:
            eras = [p.era for p in stay + new]
            short = {e: n - eras.count(e) for e, n in ERA_TARGETS.items()}
            free = [c for c in pool if c.label not in taken]
            if sum(_within_budget(p) for p in stay + new) < MIN_AFFORDABLE:
                cheap = [c for c in free if is_starter(c) and short[car_era(c)] > 0]
                if cheap:
                    pick(cheap, True)
                    continue
            era = max(ERA_TARGETS, key=lambda e: short[e])
            pick([c for c in free if car_era(c) == era] or free)

        # 1-2 of the new cars drove only 10 km, if the week keeps enough cars within the starting money
        gems = 2 if week % 2 == 0 or ms else 1
        for i in rng.sample(range(len(new)), len(new)):
            p = new[i]
            if not gems or p.is_rare_drop or p.spec.band < 2:
                continue
            gem = replace(p, odo=LOW_MILEAGE_GEM_ODO_METERS, is_low_mileage_gem=True, is_hot=True,
                          price=used_price(p.spec.base_price, LOW_MILEAGE_GEM_ODO_METERS / 1000))
            if _within_budget(p) and not _within_budget(gem) and not _covered(stay + new[:i] + [gem] + new[i + 1:]):
                continue
            new[i] = gem
            gems -= 1

        lot = stay + new
        last_seen.update((p.spec.label, week) for p in lot)
        calendar[week] = lot

    # Order: milestone drops first, then 10 km cars, then the rest by price
    return {w: sorted(cars, key=lambda p: (not p.is_rare_drop, not p.is_low_mileage_gem, p.price, p.spec.label))
            for w, cars in calendar.items()}


def _build_week_entries(
    week: int,
    pool: tuple[ShopCarSpec, ...] = POOL_171,
    seed: str | None = None,
    day1: bool = False,
) -> list[_PlannedCar]:
    """The used cars on sale in `week` (1..100). Without a seed the calendar is always the same; with
    one it is shuffled, and day1=True also swaps the Day-1 cars (see _randomize_day1)."""
    if not (1 <= week <= CALENDAR_WEEKS):
        raise ValueError(f"week must be in 1..{CALENDAR_WEEKS}, got {week}")
    key = (id(pool), seed, day1)
    if key not in _CALENDARS:
        _CALENDARS[key] = _build_calendar(pool, seed, day1)
    return _CALENDARS[key][week]


def describe_week(
    week: int,
    is_173: bool = False,
    seed: str | None = None,
    day1: bool = False,
) -> dict:
    """Return a structured summary of a GT4 calendar week (1..100):
    week number, day range, special_event label if any, rare drops, 10km gems,
    era breakdown, affordable starter coverage, and full car list summary.
    """
    if not (1 <= week <= CALENDAR_WEEKS):
        raise ValueError(f"week must be in 1..{CALENDAR_WEEKS}, got {week}")

    planned = _build_week_entries(week, pool=rotation_pool(is_173), seed=seed, day1=day1)
    ms = MILESTONE_WEEKS.get(week)
    start_day = (week - 1) * DAYS_PER_WEEK + 1
    end_day = start_day + DAYS_PER_WEEK - 1

    era_counts = {era: 0 for era in ERA_TARGETS}
    rare_drops: list[dict] = []
    low_mileage_gems: list[dict] = []
    cars_summary: list[dict] = []
    affordable_drivetrains: set[str] = set()
    affordable_count = 0

    for p in planned:
        era_counts[p.era] = era_counts.get(p.era, 0) + 1
        if p.price <= STARTING_BUDGET_CAP:
            affordable_count += 1
            affordable_drivetrains.add(p.spec.drivetrain)

        row = {
            "label": p.spec.label,
            "name": p.spec.name,
            "drivetrain": p.spec.drivetrain,
            "era": p.era,
            "band": p.spec.band,
            "price": p.price,
            "is_new": p.is_new,
            "is_hot": p.is_hot,
            "is_rare_drop": p.is_rare_drop,
            "is_low_mileage_gem": p.is_low_mileage_gem,
        }
        cars_summary.append(row)

        if p.is_rare_drop:
            rare_drops.append(
                {
                    "label": p.spec.label,
                    "name": p.spec.name,
                    "drivetrain": p.spec.drivetrain,
                    "era": p.era,
                    "price": p.price,
                    "is_new": p.is_new,
                    "is_hot": p.is_hot,
                }
            )
        if p.is_low_mileage_gem:
            low_mileage_gems.append(
                {
                    "label": p.spec.label,
                    "name": p.spec.name,
                    "drivetrain": p.spec.drivetrain,
                    "era": p.era,
                    "base_price": p.spec.base_price,
                    "price": p.price,
                    "odo_meter": LOW_MILEAGE_GEM_ODO_METERS,
                    "odo_km": LOW_MILEAGE_GEM_ODO_METERS / 1000.0,
                    "is_hot": p.is_hot,
                }
            )

    return {
        "week": week,
        "day_range": (start_day, end_day),
        "special_event": ms.event_name if ms is not None else None,
        "rare_drops": rare_drops,
        "low_mileage_gems": low_mileage_gems,
        "era_counts": era_counts,
        "affordable_count": affordable_count,
        "affordable_drivetrains": sorted(affordable_drivetrains),
        "cars": cars_summary,
    }


# Cars GT7 sells used that belong with the Legend Cars.
LEGEND_FROM_USED: tuple[str, ...] = (
    "bmw_30_csl_73", "civic_r_97_rm", "coronet_superbee_383_70", "corvette_l46_350_69",
    "corvette_convertible_69", "_512bb_76", "_911_carrera_rs_cs_95",
)
# From GT7's used dealer too, but prizes only (the user's icons) unless the prize cars are random
ICONIC_PRIZES: tuple[str, ...] = ("dino_246gt_69", "countach_25th_88", "diablo_gt_00")
# Cars GT7 never sells (the Power Pack's six and three giveaways). The Legend Cars have the ones that are no prize here, and
# all of them with random prize cars, so none can be missed.
NO_PRIZES: tuple[str, ...] = ("mustang_gt_race_xx", "supra_rz_lm_road_xx")
NEVER_SOLD: tuple[str, ...] = NO_PRIZES + (
    "kpgc10_skyline_gtr_race_xx", "levin_gt_tuned_xx",
    "_911_sc_rally_xx", "volkswagen_1200_d_race_xx",
    "gr010_hybrid_21_ovs22", "rx_vision_gt3_concept_20_stl", "x2019_comp_19_25anv",
)


def legend_prices(vanilla: dict) -> dict[str, int]:
    """car -> price of everything the Legend Cars ever sell on 1.73."""
    return {e["car_parameter"]["car_label"]: int(e["price"]) for e in _legend_pool(vanilla, True, None)}


def _patch_car_entry(label: str, donor: dict) -> dict:
    """Catalog entry for a car GT7 doesn't sell used, cloned from a similar car's vanilla entry."""
    _donor_label, n_variations, odo = PATCH_173_ENTRY_INFO.get(label) or ("", paint_counts().get(label, 1), 0)
    entry = json.loads(json.dumps(donor))
    variants = []
    for v in range(n_variations):
        # Spread mileage a little between paint variants (70%..130% of typical).
        v_odo = int(odo * (0.7 + 0.15 * (v % 5)))
        variants.append(
            {
                "car_label": label,
                "accumulated_status": {"odo_meter": v_odo},
                "basic_info": {"variation": v},
            }
        )
    entry["car_parameter"] = json.loads(json.dumps(variants[0]))
    entry["_variants"] = variants
    return entry


def _source_entries(vanilla: dict, is_173: bool) -> dict[str, dict]:
    """car_label -> vanilla catalog entry, plus cloned entries for the modern cars and 1.73's update cars."""
    source_by_label: dict[str, dict] = {}
    for dealer_key in ("legend_car_dealer", "used_car_dealer"):
        for entry in vanilla[dealer_key]["online_car_shop"]["cars"]:
            source_by_label[entry["car_parameter"]["car_label"]] = entry
    if is_173:
        for label, (donor_label, _n, _odo) in PATCH_173_ENTRY_INFO.items():
            if label not in source_by_label:
                source_by_label[label] = _patch_car_entry(label, source_by_label[donor_label])
    for c in MODERN_POOL:
        source_by_label[c.label] = _patch_car_entry(c.label, source_by_label["m3_03"])
    return source_by_label


def _legend_173_entries(lcd_cars: list[dict]) -> list[dict]:
    """Legend Car Dealer entries for the 1.72/1.73 cars, cloned from a vanilla Legend car."""
    by_label = {e["car_parameter"]["car_label"]: e for e in lcd_cars}
    next_id = max((int(e.get("id", 0)) for e in lcd_cars), default=50000) + 1
    out: list[dict] = []
    for label, (donor_label, n_variations, odo, price) in LEGEND_173_ADDITIONS.items():
        if label in by_label or donor_label not in by_label:
            continue
        entry = json.loads(json.dumps(by_label[donor_label]))
        variants = [
            {
                "car_label": label,
                "accumulated_status": {"odo_meter": odo},
                "basic_info": {"variation": v},
            }
            for v in range(n_variations)
        ]
        entry["id"] = next_id
        next_id += 1
        entry["price"] = price
        entry["discount_price"] = 0
        entry["is_new"] = False
        entry["is_hot"] = False
        entry["car_parameter"] = json.loads(json.dumps(variants[0]))
        entry["_variants"] = variants
        out.append(entry)
    return out


def _legend_from_used_entries(vanilla: dict, next_id: int) -> list[dict]:
    """Legend Car Dealer entries for LEGEND_FROM_USED: a Legend entry holding the used car's paints."""
    donor = vanilla["legend_car_dealer"]["online_car_shop"]["cars"][0]
    used = {e["car_parameter"]["car_label"]: e for e in vanilla["used_car_dealer"]["online_car_shop"]["cars"]}
    out: list[dict] = []
    for label in LEGEND_FROM_USED + (ICONIC_PRIZES if prize_seed() is not None else ()):
        if label not in used:
            continue
        entry = json.loads(json.dumps(donor))
        variants = used[label].get("_variants") or [used[label]["car_parameter"]]
        entry.update(id=next_id + len(out), price=LEGEND_PRICE_OVERRIDES.get(label) or BRAND_PRICE_OVERRIDES[label],
                     discount_price=0, is_new=False, is_hot=False,
                     car_parameter=json.loads(json.dumps(variants[0])),
                     _variants=json.loads(json.dumps(variants)))
        out.append(entry)
    return out


def _legend_never_sold_entries(vanilla: dict, next_id: int) -> list[dict]:
    """Legend Car Dealer entries for NO_PRIZES or all of NEVER_SOLD, in every factory paint and with 100 km on them."""
    donor = vanilla["legend_car_dealer"]["online_car_shop"]["cars"][0]
    out: list[dict] = []
    for label in NEVER_SOLD if prize_seed() is not None else NO_PRIZES:
        entry = json.loads(json.dumps(donor))
        variants = [{"car_label": label, "accumulated_status": {"odo_meter": 100_000}, "basic_info": {"variation": v}}
                    for v in range(paint_counts().get(label, 1))]
        entry.update(id=next_id + len(out), price=BRAND_PRICE_OVERRIDES.get(label) or GIFT_CAR_VALUES[label],
                     discount_price=0, is_new=False, is_hot=False,
                     car_parameter=json.loads(json.dumps(variants[0])), _variants=variants)
        out.append(entry)
    return out


def _legend_pool(vanilla: dict, is_173: bool, seed: str | None) -> list[dict]:
    """Every Legend Car Dealer car with GT4 career pricing, without the Prize-Only Unicorns
    (random prize cars put those on sale).

    The list order is the order the cars go on sale. A seed shuffles it."""
    cars = vanilla["legend_car_dealer"]["online_car_shop"]["cars"]
    pool: list[dict] = []
    for entry in cars:
        lbl = entry["car_parameter"]["car_label"]
        if lbl in PRIZE_ONLY_UNICORNS and prize_seed() is None:
            continue
        e = json.loads(json.dumps(entry))
        if lbl in LEGEND_PRICE_OVERRIDES:
            e["price"] = LEGEND_PRICE_OVERRIDES[lbl]
            e["discount_price"] = 0
        elif lbl in PRIZE_ONLY_UNICORNS:
            e["price"] = PRIZE_CAR_VALUES[lbl]
            e["discount_price"] = 0
        pool.append(e)
    if is_173:
        pool.extend(_legend_173_entries(cars))
    pool.extend(_legend_from_used_entries(vanilla, max(int(e.get("id", 0)) for e in cars + pool) + 1))
    pool.extend(_legend_never_sold_entries(vanilla, max(int(e.get("id", 0)) for e in pool) + 1))
    if seed is not None:
        pool.sort(key=lambda e: e["car_parameter"]["car_label"])
        random.Random(f"legend-order:{seed}").shuffle(pool)
    return pool


def _finished_car(entry: dict, label: str, style: int, price: int, visit: str = "") -> dict:
    """A dealer entry turned into one of GT7's finished cars: the style brings livery, tuning and body parts.
    Every visit to a dealer has its own mileage."""
    km = random.Random(f"finished-km:{visit}:{style}").randint(*FINISHED_CAR_KM)
    car = {"car_label": label, "accumulated_status": {"odo_meter": km * 1000}, "basic_info": {"variation": 0}}
    entry = json.loads(json.dumps(entry))
    entry.update(price=price, discount_price=0, is_new=False, is_hot=False, soldout_info={"status": 0},
                 style_id=STYLE_BASE + style, car_parameter=car, _variants=[json.loads(json.dumps(car))])
    return entry


@lru_cache(maxsize=8)
def _rare_used_weeks(is_173: bool, seed: str | None) -> dict[int, tuple[str, int, int]]:
    """week -> the rare finished car on sale: a RARE_USED_CHANCE roll each week, and none comes back before all of
    them had their turn."""
    rng = random.Random(f"used-rare:{seed}")
    cars = [c for c in RARE_USED_CARS if is_173 or c[1] not in NOT_IN_171]
    deck: list[tuple[str, int, int]] = []
    out = {}
    for week in range(1, CALENDAR_WEEKS + 1):
        if rng.random() < RARE_USED_CHANCE:
            deck = deck or rng.sample(cars, len(cars))
            out[week] = deck.pop()
    return out


def _used_entries(week: int, source_by_label: dict[str, dict], is_173: bool, seed: str | None, day1: bool) -> list[dict]:
    """The used dealer's cars of a week. A rare finished car takes the place of one that leaves next week."""
    pool = rotation_pool(is_173)
    planned = _build_week_entries(week, pool=pool, seed=seed, day1=day1)
    rare = _rare_used_weeks(is_173, seed).get(week)
    if rare is not None:
        staying = {p.spec.label for p in _build_week_entries(week % CALENDAR_WEEKS + 1, pool=pool, seed=seed, day1=day1)}
        gone = min((p for p in planned if not p.is_hot and _covered([q for q in planned if q is not p])),
                   key=lambda p: (p.spec.label in staying, p.spec.label != rare[0], p.arrived, -p.price))
        planned = [p for p in planned if p is not gone]

    out: list[dict] = []
    for item in planned:
        entry = json.loads(json.dumps(source_by_label[item.spec.label]))
        variants = entry.get("_variants") or []
        if variants:
            chosen = variants[item.variant_seed % len(variants)] if item.arrived > 1 else variants[0]
            entry["car_parameter"] = json.loads(json.dumps(chosen))
        if seed is not None:  # random dealer: any factory paint, Day 1 included
            entry["car_parameter"].setdefault("basic_info", {})["variation"] = random_paint(
                seed, f"used week {item.arrived}", item.spec.label)
        _apply_used_condition(entry, item.spec, item.arrived, item.is_low_mileage_gem, item.odo, seed)
        entry["price"] = item.price
        entry["discount_price"] = 0
        entry["is_new"] = item.is_new
        entry["is_hot"] = item.is_hot
        entry["soldout_info"] = {"status": 0}
        out.append(entry)
    if rare is not None:
        out.insert(0, _finished_car(out[0], *rare, visit=f"used {seed} {week}") | {"is_new": True, "is_hot": True})
    for idx, entry in enumerate(out):
        entry["id"] = 2000 + idx
    return out


def _legend_racers(pool: list[dict], is_173: bool, seed: str | None) -> list[dict]:
    """The racing cars with a livery the Legend Cars sell, in the order they go on sale. A seed shuffles it."""
    prices = {e["car_parameter"]["car_label"]: int(e["price"]) for e in pool}
    racers = list(LEGEND_RACERS + (LEGEND_RACERS_PRIZE_CARS if prize_seed() is not None else ()))
    racers = [r for r in racers if is_173 or r[1] not in NOT_IN_171]
    if seed is not None:
        random.Random(f"legend-racers:{seed}").shuffle(racers)

    def price(label: str) -> int:
        return prices.get(label) or BRAND_PRICE_OVERRIDES.get(label) or SPECS_BY_LABEL[label].base_price

    next_id = max(int(e.get("id", 0)) for e in pool) + 1
    return [_finished_car(pool[0], label, style, price(label)) | {"id": next_id + i}
            for i, (label, style) in enumerate(racers)]


def _legend_rotation(vanilla: dict, is_173: bool, seed: str | None) -> list[dict]:
    """Everything the Legend Cars sell, in the order it goes on sale, with the liveried racing cars spread evenly
    over the rotation. No car is on sale plain and liveried in the same week, or in two liveries."""
    pool = _legend_pool(vanilla, is_173, seed)
    racers = _legend_racers(pool, is_173, seed)
    n, k = len(pool) + len(racers), len(racers)
    slots = [round(i * n / k) for i in range(k)]
    label = lambda e: e["car_parameter"]["car_label"]
    rng = random.Random(f"legend-spread:{seed}")
    for _ in range(1000):
        rest, liveried = iter(pool), dict(zip(slots, racers))
        out = [liveried[i] if i in liveried else next(rest) for i in range(n)]
        near = lambda i: {label(out[(i + d) % n]) for d in range(1 - LEGEND_CARS_SHOWN, LEGEND_CARS_SHOWN) if d}
        if not any(label(out[i]) in near(i) for i in slots):
            break
        rng.shuffle(racers)
    return out


def _legend_week(pool: list[dict], week: int, seed: str | None) -> list[dict]:
    """The pool with seeded paints, and the liveried cars' mileage, on the 12 cars the game shows this week.

    gt7_rotate_cars shows pool indexes (3 * (week - 1) - i) % n for i = 0..11, and gives each
    one of the entry's `_variants` by a fixed hash, so the picked paint is left as the only one. A
    car keeps its paint for its whole 4-week stay and gets a new one the next time it comes back."""
    cars = list(pool)
    n = len(pool)
    for i in range(min(LEGEND_CARS_SHOWN, n)):
        turn, idx = divmod(LEGEND_CARS_PER_WEEK * (week - 1) - i, n)
        entry = dict(pool[idx])
        label = entry["car_parameter"]["car_label"]
        if "style_id" in entry:  # a livery has its own paint
            cars[idx] = _finished_car(entry, label, entry["style_id"] - STYLE_BASE, entry["price"], f"legend {seed} {turn}")
            continue
        if seed is None:
            continue
        paint = random_paint(seed, f"legend visit {turn}", label)
        variants = entry.get("_variants") or [entry["car_parameter"]]
        car = next((v for v in variants if v.get("basic_info", {}).get("variation") == paint), variants[0])
        car = json.loads(json.dumps(car))
        car.setdefault("basic_info", {})["variation"] = paint
        entry["car_parameter"] = car
        entry["_variants"] = [car]
        cars[idx] = entry
    return cars


def generate_day_lot(
    game_day: int,
    vanilla_catalog_path: Path = DEFAULT_VANILLA_PATH,
    is_173: bool = False,
    seed: str | None = None,
    day1: bool = False,
) -> dict:
    """Generate a deterministic 51-car Used Car Lot for a given in-game calendar day
    using the 100-week (700-day) GT4 calendar.
    """
    vanilla = json.loads(Path(vanilla_catalog_path).read_text(encoding="utf-8"))
    week = day_to_week(game_day)
    out = json.loads(json.dumps(vanilla))
    out["used_car_dealer"]["online_car_shop"]["cars"] = _used_entries(
        week, _source_entries(vanilla, is_173), is_173, seed, day1)
    out["legend_car_dealer"]["online_car_shop"]["cars"] = _legend_week(
        _legend_rotation(vanilla, is_173, seed), week, seed)
    return out


def write_day_lot(
    game_day: int,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    vanilla_catalog_path: Path = DEFAULT_VANILLA_PATH,
    is_173: bool = False,
    seed: str | None = None,
    day1: bool = False,
) -> dict:
    lot = generate_day_lot(game_day, vanilla_catalog_path, is_173=is_173, seed=seed, day1=day1)
    Path(catalog_path).write_text(json.dumps(lot, separators=(",", ":")), encoding="utf-8")
    return lot


def write_all_100_week_lots(
    weeks_dir: Path,
    vanilla_catalog_path: Path = DEFAULT_VANILLA_PATH,
    is_173: bool = False,
    seed: str | None = None,
    day1: bool = False,
) -> dict[str, int]:
    """Generate all 100 GT4 weekly shop JSONs (w001.json..w100.json) for native in-process loading."""
    vanilla = json.loads(Path(vanilla_catalog_path).read_text(encoding="utf-8"))

    source_by_label = _source_entries(vanilla, is_173)

    lcd_pool = _legend_rotation(vanilla, is_173, seed)
    base_out = json.loads(json.dumps(vanilla))

    weeks_dir = Path(weeks_dir)
    weeks_dir.mkdir(parents=True, exist_ok=True)

    total_bytes = 0
    for week in range(1, CALENDAR_WEEKS + 1):
        base_out["used_car_dealer"]["online_car_shop"]["cars"] = _used_entries(week, source_by_label, is_173, seed, day1)
        base_out["legend_car_dealer"]["online_car_shop"]["cars"] = _legend_week(lcd_pool, week, seed)
        payload = json.dumps(base_out, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        (weeks_dir / f"w{week:03d}.json").write_bytes(payload)
        total_bytes += len(payload)

    return {"weeks": CALENDAR_WEEKS, "lcd_pool": len(lcd_pool), "total_bytes": total_bytes}
