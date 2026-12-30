"""GT4 Career race parameters: builds download0/APP_DATA/gt4_gp.gpb from the
1,352 extracted GT7 .zgp race JSONs.

Base rules (gt4_halls.py replaces the hall races and championships afterwards):
  1. Standing Grid Starts (StartGrid) on road/street circuits across GTWorldRace,
     GTWorldChampionship, AND EnduranceRace (keeps rolling starts on high-banked ovals).
  2. Honest Non-Rubber-Band AI (preserves Easy/Normal pace handicap!):
     - Keeps BoostParameter.enable_global_ = True so vanilla negative pace offsets
       (-4% to -15% on Beginner/Normal races) remain intact.
     - Flattens every BoostTable.ratio_ to a constant non-positive value
       [min(0.0, base), ...] and zeroes distance_ slopes + disables per-entry boost
       so AI never rubber-bands to chase or slow down artificially!
  3. Sunday Cup & Sunday Cup Classic AI balance: trims outlier high-PP AI power
     (CustomBoPPower 85-88%) so Band-1 microcars (Panda '85, Abarth 595 '70, Twingo '93)
     have thrilling wheel-to-wheel Day-1 battles instead of getting dusted.
  4. Closes ALL 6 Class / Drivetrain Gaps in vanilla GT7:
     - Unlocks 4WD Challenge countries (Countries = [] so Lancia Delta / Audi / Ford enter!)
     - Repurposes 4 redundant European Sunday 500 events -> MR-Only Challenge (500-550 PP)
     - Repurposes 3 redundant European Sunday / Porsche events -> RR-Only Challenge (450-650 PP)
     - Class-locks 5 WTC 700 events -> CAR_CLASS_GR4 (expanding Gr.4-only from 2 -> 7; +1 Autumn Ring East on 1.73)
     - Class-locks 6 WTC 900 events -> CAR_CLASS_GR2 (0 -> 6 Gr.2-only!)
     - Class-locks all 10 Gr.1 Prototype events -> CAR_CLASS_GR1 (0 -> 10 Gr.1-only!; 11 with 1.73 Autumn Ring GP)
     - Converts 3 World Classic Car Week events -> Pre-1980 Historic Racing Car Cup (<= 1979)
  5. Hard PP Caps on ALL 340 previously uncapped active World Circuits & Championship events,
     plus anti-cheese locks (LimitEngineSwap = "Prohibitted" & LimitUltimateParts = True
     on <= 550 PP events; LimitNOS = "Prohibitted" on Championships & Endurances).
  6. Smooth GT4 Cr/min Economy Curve:
     - Fixes payout-matcher ordering bug ("european_sunday" before "sunday").
     - Caps grind-meta & late-update Beginner/K-Cup outliers (Spa 650k, Le Mans 350k,
       Tokyo 600 320k, Sardegna 280k, Catalunya Rallycross 32k, K-Cup <= 20k, Sunday <= 10k).
     - Zeroes out all 73 dev test_* / usertest_* / mission_test* payouts!
  7. Softens S-License Bronze instant-fail (CourseOutCount 1 -> 2, HitWallLevel 2 -> 3)
     so a single wet-Spa paint rub doesn't ruin a 2m25s lap for Casual Bronze drivers.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

from ._zstd import compress as zstd_compress
from .gpb4 import pack_gpb4
from .paths import INSTALLER_ROOT, RygtPaths, default_rygt_root

PROJECT_ROOT = INSTALLER_ROOT
GP_VANILLA_DIR = PROJECT_ROOT / "data/extracted/gp"
RYGT_DIR = default_rygt_root()
OUT_GP_GPB = RygtPaths.from_root(RYGT_DIR).gp_gpb

OVAL_KEYWORDS = ("oval", "daytona_tri", "northern_isle", "route_x", "routex", "bluemoon_bay_speedway", "broadbean")
LONG_TRACK_KEYWORDS = ("nord", "24h", "sarthe", "lemans", "le_mans", "route_x", "routex")

# Numeric circuit lengths in meters (course_id -> meters) used to compute distance-scaled
# PlayerGrid caps without requiring any external CSV file.
COURSE_LENGTHS_M: dict[int, float] = {
    4: 4023.0, 10: 5807.0, 11: 4345.0, 16: 4563.0, 41: 3602.0, 51: 4253.0,
    95: 20832.0, 116: 6213.0, 119: 3946.0, 122: 3951.0, 123: 2675.0, 125: 1624.0,
    152: 4309.0, 154: 3809.0, 346: 1944.0, 347: 20832.0, 348: 25378.0, 349: 5148.0,
    351: 4405.0, 353: 6893.0, 354: 900.0, 356: 3200.0, 357: 1665.0, 358: 5423.0,
    361: 7301.0, 362: 5201.0, 363: 5209.0, 365: 5809.0, 372: 2990.0, 376: 4912.0,
    439: 5423.0, 440: 1953.0, 442: 2243.0, 443: 6893.0, 444: 1665.0, 449: 3200.0,
    450: 4369.0, 451: 7192.0, 452: 1624.0, 453: 3310.0, 454: 13629.0, 462: 7004.0,
    469: 5793.0, 470: 4318.0, 471: 2045.0, 598: 2675.0, 599: 3310.0, 600: 2990.0,
    601: 5209.0, 602: 5809.0, 613: 4912.0, 742: 5755.0, 747: 4253.0, 776: 6846.0,
    777: 6846.0, 790: 2010.0, 791: 1706.0, 792: 2444.0, 793: 1706.0, 794: 2444.0,
    795: 2010.0, 819: 2860.0, 820: 3350.0, 822: 3350.0, 823: 2860.0, 825: 9477.0,
    826: 9477.0, 827: 7062.0, 828: 7062.0, 829: 10825.0, 830: 10825.0, 837: 4526.0,
    838: 2661.0, 839: 3893.0, 841: 3893.0, 843: 2661.0, 846: 2336.0, 847: 4352.0,
    853: 4352.0, 854: 13567.0, 874: 4655.0, 896: 4674.0, 898: 3022.0, 915: 6560.0,
    921: 5113.0, 922: 5113.0, 1007: 4088.0, 1024: 5434.0, 1034: 5434.0, 1069: 4345.0,
    1163: 5729.0, 1224: 2118.0, 1225: 2118.0, 1226: 3643.0, 1231: 3643.0, 1232: 4168.0,
    1233: 4168.0, 1240: 5423.0, 1247: 23864.0, 1248: 3629.0, 1249: 4730.0, 1250: 2977.0,
    1260: 30283.0, 1261: 30283.0, 1262: 30283.0, 1264: 3942.0, 1265: 1133.0, 1269: 7004.0,
    1273: 3068.0, 1292: 5099.0, 1293: 5099.0, 1299: 3076.0, 1300: 3076.0, 1308: 2577.0,
    1309: 3694.0, 1316: 3068.0, 1317: 2577.0, 1318: 3694.0,
    1322: 4361.0, 1327: 2436.0, 1328: 2436.0, 1333: 5281.0,
    2001: 2436.0, 2002: 2436.0, 2003: 5281.0, 2004: 4361.0,
    # 1.73 Autumn Ring (forward, reverse): Mini, Autumn Ring, East, West, Grand Prix
    1343: 1265.0, 1344: 1265.0, 1341: 2950.0, 1342: 2950.0,
    1360: 5323.0, 1361: 5323.0, 1362: 6350.0, 1363: 6350.0, 1356: 8723.0, 1357: 8723.0,
    1340: 3586.0,  # SUGO (1.72+)
}

# Validated Bucket B #4 — Championship lap bumps & safe tactical zero-mandatory-stop wear
CHAMP_LAP_OVERRIDES: dict[str, int] = {
    # Champ 5 (Asia-Oceania) & Champ 6 (Europe): 3L -> 4L (Champ 7 is already 6/5/5L!)
    "1001346": 4, "1001347": 4, "1001348": 4,
    "1001328": 4, "1001329": 4, "1001331": 4,
    # Champ 10 Rd 5 (Nürburgring 24h finale): 1L -> 2L
    "1001283": 2,
    # 1.73 Schwarzwald League at Autumn Ring: 4L (11.8 km) -> 6L (17.7 km), a twin of the Gilles Villeneuve round
    "1015093": 6,
    # 1.73 WTC 700 at Autumn Ring East: 7L (37.3 km) -> 9L (47.9 km), so 140k pays like the other 10-lap rounds
    "1015094": 9,
    # 1.72/1.73 SUGO rounds (3.59 km), set to the middle of their series:
    # European Sunday Cup 400: 3L (10.8 km) -> 4L (14.3 km); the other 16k rounds are 9-21 km
    "1014735": 4,
    # WTC 600: 6L (21.5 km) -> 7L (25.1 km); most rounds are 5L / 20-33 km for 80-95k
    "1014582": 7,
    # WTC 800: 20L (71.7 km) -> 16L (57.4 km); the typical 10-lap round is 46-62 km for 140-200k
    "1014583": 16,
    # WTC 900: 25L (89.7 km) -> 15L (53.8 km); the other rounds are 47-58 km (Spa 70, Sarthe 136)
    "1015096": 15,
}
CHAMP_WEAR_OVERRIDES: dict[str, tuple[float, float]] = {
    # Champ 9 (WTC 700, 100% dry): gentle tactical wear (F=2x, T=5x)
    "1001290": (2.0, 5.0), "1001291": (2.0, 5.0), "1001292": (2.0, 5.0),
    # Champ 10 (World GT 800, 5-race finale): tactical wear (F=3x, T=6x) + fixes vanilla RefuelingSpeed=0.0!
    "1001278": (3.0, 6.0), "1001279": (3.0, 6.0), "1001281": (3.0, 6.0),
    "1001282": (3.0, 6.0), "1001283": (3.0, 6.0),
    # 1.72 WTC 800 at SUGO, shortened 20L -> 16L: F=4x, T=6x keeps a pit stop like the other rounds
    "1014583": (4.0, 6.0),
}

# Validated Bucket B #6 — Classic No-Chicane Layout Swaps (4-field TrackParameter sync!)
# Keyed by stem -> (CourseCode, CourseLabel, CourseLayout, WeatherID)
CLASSIC_LAYOUT_SWAPS: dict[str, tuple[int, str, int, int]] = {
    "1014011": (854, "sarthe_old", 2, 0),         # wc43_gr1_sarthe (all 5 Group C legends -> Mulsanne Straight!)
    "1005685": (742, "monza_no_chicane", 2, 8437), # wc18_sunday_classic_monza (WeatherID 8206 -> 8437!)
    "1001085": (742, "monza_no_chicane", 2, 0),    # wc_la_festa_cavallino_monza (Classic Ferraris!)
    # 1.73 Sunday Cup at Autumn Ring Mini on the reverse layout, as in GT4 (vanilla 4 laps = 5.1 km
    # kept, like the early 3.3-5.1 km Sunday Cups it unlocks with; weather 0 as in the vanilla
    # r_autumn_mini drift trial 1015029)
    "1015020": (1344, "r_autumn_mini", 4, 0),
}


@lru_cache(maxsize=1)
def _load_course_lengths() -> dict[int, float]:
    return dict(COURSE_LENGTHS_M)

# Standard GT4 payout taper ratios (1st..20th)
PAYOUT_TAPER = [
    1.00, 0.60, 0.40, 0.35, 0.30, 0.25, 0.20, 0.18, 0.16, 0.14,
    0.12, 0.10, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02,
    0.0, 0.0, 0.0, 0.0,
]

# Targeted class/drivetrain gap closures keyed by GP event stem
MR_CHALLENGE_STEMS: dict[str, tuple[int, int]] = {
    "1001310": (500, 15000),  # Deep Forest
    "1001311": (500, 15000),  # Sardegna B
    "1003551": (550, 22000),  # Catalunya National
    "1009959": (550, 26000),  # Eiger Nordwand
}
RR_CHALLENGE_STEMS: dict[str, tuple[int, int]] = {
    "1001273": (450, 12000),  # Alsace Village Short Rev (Act 1 RR Classic)
    "1012983": (500, 16000),  # Goodwood
    "1001307": (650, 40000),  # Maggiore Porsche RR Cup
}
GR4_LOCK_STEMS: frozenset[str] = frozenset({
    "1001721", "1001722", "1001723", "1001728", "1013296",
    "1015094",  # 1.73 Autumn Ring East (vanilla suggests a Gr.4 car)
})
GR2_LOCK_STEMS: frozenset[str] = frozenset({
    "1001103", "1001104", "1001105", "1012470", "1013759",
    "1015096",  # 1.73 WTC 900 at SUGO
})
GR1_LOCK_STEMS: frozenset[str] = frozenset({
    "1002916", "1002928", "1002929", "1004001", "1004053",
    "1004678", "1012979", "1014010", "1014011", "1014012",
    "1015097",  # 1.73 Autumn Ring Grand Prix
})
# GT4 one-make races brought back on GT7 1.73's Autumn Ring, reversed as in GT4. Each reuses a
# hidden vanilla one-make event (its race file, title keys and result slot); build_mod moves it
# into the Japanese Clubman Cup folder and turns the spare row into its Autumn Ring track card.
# Applied only when the game has Autumn Ring (1.73), so 1.71 keeps these events hidden and as-is.
AUTUMN_RING_HOST_FOLDER = "13_-_Japanese_ClubmanCup"
AUTUMN_RING_REVERSE = (1342, "r_autumn", 2, 0)  # CourseCode, CourseLabel, CourseLayout, WeatherID
AUTUMN_RING_GP = (1356, "autumn_full", 5, 0)
SUGO_TRACK = (1340, "sugo", 1, 10880)
AUTUMN_RING_ONE_MAKE: dict[str, dict] = {
    "1000958": {  # hidden Honda Type-R Meeting (Tsukuba)
        "spare": "1000959",
        "track": AUTUMN_RING_REVERSE,
        "laps": 5,
        "pp": 575,
        "p1": 28000,
        "banner": "integra_r_98",
        "cars": (
            "nsx_r_92", "nsx_r_02", "integra_r_95", "integra_r_98", "civic_r_97", "civic_r_98",
            "civic_r_15", "civic_r_lim_20", "civic_r_22",
        ),
        "grid": (
            "civic_r_98", "integra_r_98", "civic_r_97", "integra_r_95", "nsx_r_92", "civic_r_15",
            "civic_r_lim_20", "nsx_r_02", "civic_r_22",
        ),
    },
    "1000930": {  # hidden Mazda Roadster Cup (Willow Springs streets)
        "spare": "1000931",
        "track": AUTUMN_RING_REVERSE,
        "laps": 5,
        "pp": 575,
        "p1": 28000,
        "banner": "rx7_spiritr_a_02",
        "cars": ("rx7_gtx_90", "rx7_r_91", "rx7_spiritr_a_02", "amemiya_fd3s_rx7_xx", "rx8_spirit_r_12"),
        "grid": ("rx7_r_91", "rx7_gtx_90", "rx7_spiritr_a_02", "rx8_spirit_r_12"),
    },
    # Lightweight K-Cup Nordschleife (1012240: 1 lap, 20.8 km) replayed on the Grand Prix layout:
    # its rules, AI field, AI pace and time of day are copied; 2 laps = 17.4 km is the closest.
    "1000960": {  # hidden Honda Type-R Meeting (Suzuka)
        "spare": "1000932",
        "host": "Lightweight_K_Cup",
        "track": AUTUMN_RING_GP,
        "template": "1012240",
        "laps": 2,
        "start": 9,
        "pp": 450,
        "p1": 20000,
        "banner": "s660_15",
    },
}
HISTORIC_RACE_STEMS: frozenset[str] = frozenset({
    "1001117", "1001118", "1001119",
})

# Exact grind-meta payout ceilings keyed by EventCode substring or exact code
EXACT_PAYOUT_CAPS: dict[str, int] = {
    "wc6_world_gt3_spa_24h": 650_000,
    "wc5_world_gt2_sarthe": 350_000,
    "wc5_world_gt_tokyo_expwy_02": 320_000,
    "wc46_wtc900_sugo": 160_000,  # 15 laps / 53.8 km, like the other ~55 km WTC 900 rounds
    "wc5_world_gt3_sardegna_road_A": 280_000,
    "wc10_grb_catalunya_rallycross": 32_000,
    "wc46_sunday_autumn_mini": 5_500,  # like the early Sunday Cups it unlocks with (5.5k, 3.3-5.1 km)
}

# Sunday Cup AI cars to slightly trim (CustomBoPPower %) so Band-1 microcars compete cleanly
SUNDAY_NERF_CARS: frozenset[str] = frozenset({
    "atenza_sedan_xd_l_15",
    "prius_g_09",
    "swift_sports_07",
    "aqua_s_11",
    "fit_hybrid_14",
    "civic_si_extra_87",
    "levin_gt_apex_83",
    "roadster_89",
    "_205_gti_88",
})
SUNDAY_CLASSIC_NERF_CARS: frozenset[str] = frozenset({
    "golf_1_gti_83",
    "a112_abarth_85",
    "morris_mini_cooper_s_970_65",
    "giulia_sprint_gt_67",
    "_356_a_1500_gs_carrera_gt_ss_56",
    "_356_a_1500_gs_carrera_56",
})

# Tight, neck-and-neck GT4 AI grids for the repurposed MR / RR / Historic Racing events
MR_AI_GRID: tuple[str, ...] = (
    "_5_turbo_80", "clio_sport_v6_00", "mr2_gts_97", "stratos_73",
    "_308_gtb_78", "alpine_a110_prm_17", "pantera_71", "nsx_r_92",
)
RR_AI_GRID_450: tuple[str, ...] = (
    "r8_gordini_rally_66", "alpine_a110_1600s_68",
    "_356_a_1500_gs_carrera_56", "_356_a_1500_gs_carrera_gt_ss_56",
)
RR_AI_GRID_500: tuple[str, ...] = (
    "r8_gordini_rally_66", "alpine_a110_1600s_68", "_911_carrera_rs_73",
    "_911_carrera_rs_92", "_911_turbo_81", "_911_carrera_rs_96",
)
HISTORIC_REPLACEMENTS: dict[str, str] = {
    "_300sl_w194_52": "alpine_a220_68",
    "d_type_54": "gt40_mk1_66",
}


# Exact event_id / stem overrides for Hard License Gating (0=Open, 1=NB, 2=NA, 3=IB, 4=IA, 5=S)
EXACT_LICENSE_BY_STEM: dict[str, int] = {
    "1002415": 4,  # Le Mans 30-Min (WTC 700 Endurance -> International A)
    "1002616": 5,  # Spa-Francorchamps 1-Hour (24h Cycle -> Super License)
    "1005093": 5,  # Nürburgring 24h Endurance -> Super License
    # Repurposed MR/RR challenges -> National B (Act 1)
    "1001310": 1, "1001311": 1, "1003551": 1, "1009959": 1,
    "1001273": 1, "1012983": 1,
    "1001307": 2,  # Maggiore Porsche RR Cup -> National A
    # 1.73 Autumn Ring one-make races (Japanese Clubman Cup folder) -> National B; K-Cup GP -> Open
    "1000958": 1, "1000930": 1, "1000960": 0,
    # Repurposed Pre-1980 Historic Racing Car Cup -> Super License (Act 6)
    "1001117": 5, "1001118": 5, "1001119": 5,
}


# Credits for gold in GT7's missions. GT4 (its own race data) pays 1,000 for The Pass (a stretch of a lap), 10,000 for
# a 3 Lap Battle, 7,500 for the first two Slipstream Battles and 10,000 for the other two, 7,500 for the first five
# 1 Lap Magic missions (Honda and Mazda Showdown among them) and 10,000 for the next four. Missions GT4 didn't have
# follow the same idea: a stretch of a lap 1,000, a whole lap 7,500 or 10,000, long races by GT4's pay per hour.
GT4_MISSION_PAY: dict[str, int] = {
    "mission_slipstream_01": 7_500, "mission_slipstream_02": 7_500,
    "mission_slipstream_03": 10_000, "mission_slipstream_04": 10_000,
    "mission_1lap_01": 7_500, "mission_1lap_02": 7_500, "mission_1lap_03": 7_500,  # Nissan, Mazda, Honda Showdown
    "mission_1lap_04": 10_000, "mission_1lap_05": 10_000,                          # Ferrari, Porsche Showdown
    # drag races and drifting: seconds long
    **dict.fromkeys(("mission_drag1_0-400_CustomCar", "mission_drag2_0-400_CustomCar", "mission_drag3_0-400_CustomCar",
                     "mission_drag4_0-1000_CustomCar", "mission_drift_01", "mission_drift_02", "mission_drift_03",
                     "mission_drift_04", "mission_drift_05"), 1_000),
    "MSM_POEM_PylonChallenge_pylon0001-2": 1_000, "pylon0024": 1_000,  # Cone Knockdown 1 and 2
    "MSM_POEM_PylonChallenge_pylon0001-1": 7_500,                      # Cone Knockdown 3, a whole lap
    "mission_eco_01": 7_500, "ecochallenge3": 10_000,                  # Least Fuel, Fastest Lap 1 and 2
    "mission_mileage_01": 7_500, "ecommailage02": 10_000,              # Least Fuel, Longest Lap 1 and 2
    # races of 20 to 30 minutes, by the same pay per hour as the endurance races below
    "mission_race_07": 30_000,                # Bathurst Gr.3 Battle, 20 minutes
    "mission_race_tsukuba_30laps": 25_000,    # road cars, about 30 minutes
    "mission_race_lemans_24min": 40_000, "mission_race_highspeedring_30min": 50_000,  # racing cars
    # The Human Comedy, one hour each. GT4 per hour: Roadster 4h 25,000, Nurburgring 4h 50,000, Tokyo R246 300 km
    # (about two hours in racing cars) 100,000.
    "mission_endurance_1_01": 25_000, "mission_endurance_1_03": 25_000, "mission_endurance_1_06": 25_000,
    "mission_endurance_1_02": 50_000, "mission_endurance_1_04": 50_000, "mission_endurance_1_05": 50_000,
    "mission_endurance_1_07": 100_000, "mission_endurance_1_08": 100_000,
}


def gt4_mission_prize(code: str, gt7_gold: int) -> int:
    """Credits for gold in a GT7 mission: GT4_MISSION_PAY, else by type, else by GT7's own size."""
    if code in GT4_MISSION_PAY:
        return GT4_MISSION_PAY[code]
    if code.startswith("mission_pass_"):
        return 1_000          # The Pass
    if code.startswith("mission_race_"):
        return 10_000         # 3 Lap Battle
    if gt7_gold <= 5_000:
        return 1_000
    if gt7_gold <= 20_000:
        return 7_500
    return 10_000


# Circuit Experience. GT4 had nothing like it, so a whole track with every gold pays about what GT4 pays for one mission
# over a whole lap (10,000), and the Nordschleife the 50,000 of GT4's last mission, which is a lap there. GT7 gives the
# two bonuses sizes of their own, up to 5,000,000: they tell the short tracks from the long ones.
def circuit_experience_prizes(gt7_gold: int) -> list[int]:
    """Credits for gold, silver and bronze in one sector (GT7: 3,000) or in the whole lap (15,000; Nordschleife 30,000)."""
    if gt7_gold >= 30_000:
        return [2_500, 1_500, 1_000]
    return [1_000, 600, 400] if gt7_gold > 3_000 else [300, 200, 100]


def circuit_experience_bonus(gt7_credits: int, all_gold: bool) -> int:
    """Credits for finishing every sector and the lap of a track, or for gold in all of them."""
    gold = gt7_credits if all_gold else gt7_credits * 5  # GT7's size of the track, by its gold bonus
    if gold >= 5_000_000:
        return 35_000 if all_gold else 10_000      # Nordschleife, 24h layout
    if gold >= 2_000_000:
        return 7_500 if all_gold else 3_000        # Fishermans Ranch
    if gold >= 500_000:
        return 5_000 if all_gold else 2_500
    return 2_500 if all_gold else 1_000            # ovals and short tracks


def required_license_for_event(stem: str, code: str, mode: str = "") -> int:
    """Single source of truth for the licence gates (0=None, 1=NB, 2=NA, 3=IB, 4=IA, 5=S).

    Shared by BOTH gp_mod.py (DriverRegulationParameter.MinimumLicense) and
    build_mod.py (EventTable.dmsb @ 0x64 required_license_level_).
    """
    if stem in EXACT_LICENSE_BY_STEM:
        return EXACT_LICENSE_BY_STEM[stem]

    lc = code.lower()

    # Open (0) — Day-1 Beginner Openers (NO license required!)
    if any(k in lc for k in ("sunday_classic", "k-cup", "jimny", "c_enjoyrace")):
        return 0
    if "sunday" in lc and "european_sunday" not in lc and "american_sunday" not in lc:
        return 0

    # Super License (5) — Act 5 1h Endurances & Act 6 Pinnacle Hall
    if any(k in lc for k in ("gr1", "super_formula", "sf23", "sf19", "vgt", "vision", "x2019", "c_legend_car", "world_classic_car_week")):
        return 5

    # International A (4) — Act 4 Extreme Hall (Gr.3, Gr.2, Hypercar, Neoclassic, World GT 800)
    if any(k in lc for k in ("wtc900", "gr2", "world_gt3", "gtcup_gt3", "wc_gr3", "neoclassic", "hypercar", "c_world_gt3")):
        return 4

    # International B (3) — Act 3 Professional Hall (Gr.4, WTC 600/700, Rally Gr.B, Ferrari/Supercar)
    if any(k in lc for k in ("world_gt2", "world_gt_", "c_world_gt_", "c_world_gt2", "gtcup_gt4", "wc_gr4", "grb", "rally", "dirt", "ferrari", "la_festa_cavallino")):
        return 3

    # National A (2) — Act 2 Regional, Historic & Manufacturer Hall
    if any(k in lc for k in (
        "american_sunday", "american_clubman", "european_clubman", "clubman_plus",
        "historic_sportcar", "porsche", "turbo", "schwarzwald", "gtr", "gt_r",
        "pickup", "old_muscle", "american_custum", "corvette", "viper", "stars_and_stripes",
        "jsports", "renaultsport", "jp_tuningcar", "evolution_meeting",
        "c_trialmountain", "c_asia_oceania", "c_europe", "c_americas",
    )):
        return 2

    # National B (1) — Act 1 Drivetrain & Clubman Hall
    if any(k in lc for k in (
        "japanese_ff", "japanese_fr", "japanese_4wd", "japanese_clubman",
        "european_sunday", "european_fr", "american_fr",
        "roadster", "toyota86", "typer", "silvia",
        "c_tokyohighway", "c_petit",
    )):
        return 1

    if mode == "GTWorldChampionship":
        return 2
    return 1


def _make_prize_table(p1: int) -> list[int]:
    if p1 <= 0:
        return [0] * len(PAYOUT_TAPER)
    return [int(round(p1 * r / 100.0) * 100) if r > 0 else 0 for r in PAYOUT_TAPER]


def _is_oval(code: str) -> bool:
    c = code.lower()
    return any(k in c for k in OVAL_KEYWORDS)


def _is_long_track(code: str) -> bool:
    c = code.lower()
    return any(k in c for k in LONG_TRACK_KEYWORDS)


def _is_test_event(code: str) -> bool:
    lc = code.lower()
    return lc.startswith("test_") or lc.startswith("usertest_") or "_test_" in lc or lc.endswith("_test")


def _flatten_boost(bp: dict) -> bool:
    """Kill rubber-banding while preserving Easy/Normal negative pace offsets."""
    changed = False
    if bp.get("by_entry_"):
        bp["by_entry_"] = False
        changed = True
    glob = bp.get("global_")
    if isinstance(glob, list):
        for item in glob:
            bt = item.get("GTParameter::BoostTable") if isinstance(item, dict) else None
            if not isinstance(bt, dict):
                continue
            ratios = bt.get("ratio_")
            dists = bt.get("distance_")
            if isinstance(ratios, list) and ratios:
                # Use mid-pack ratio_[1] (or min if shorter), clamped <= 0.0 (never positive boost!)
                ref = float(ratios[1]) if len(ratios) >= 2 else float(min(ratios))
                base = min(0.0, ref)
                flat = [base] * len(ratios)
                if ratios != flat:
                    bt["ratio_"] = flat
                    changed = True
            if isinstance(dists, list) and any(float(x) != 0.0 for x in dists):
                bt["distance_"] = [0.0] * len(dists)
                changed = True
    return changed


def _infer_pp_cap(code: str, ep: dict, reg: dict) -> int:
    """Infer an authentic GT4 hard PP cap for an uncapped active World Circuits event."""
    lc = code.lower()
    rec_pp = int(ep.get("RecommendedPP") or -1)
    car_cls = reg.get("CarClass", "CAR_CLASS_INVALID")

    # Explicit Sunday Classic vs Sunday Cup caps so Band-1 microcars shine in Classic,
    # American Sunday Cup 600 keeps its true 625 PP ceiling, and Band-2/3 race cleanly!
    if "american_sunday" in lc:
        return 625
    if "sunday_classic" in lc:
        return 335
    if "european_sunday2" in lc:
        return 525
    if "european_sunday" in lc:
        return 475
    if "sunday" in lc:
        return 455
    if "k-cup" in lc:
        return 450

    # Tight legacy wc_* series caps (eliminates +120 PP steamrolls!)
    if "wc_japanese_compact" in lc:
        return 430
    if "wc_japanese_fr" in lc:
        return 445
    if "wc_jsports" in lc:
        return 540
    if "c_legend_car" in lc:
        return 760
    if "hypercar" in lc:
        return 850

    if rec_pp > 0:
        cap = int(round((rec_pp + 25) / 5.0) * 5)
        return max(375, min(950, cap))

    class_caps = {
        "CAR_CLASS_GR4": 660,
        "CAR_CLASS_GR3": 760,
        "CAR_CLASS_GR2": 860,
        "CAR_CLASS_GR1": 950,
        "CAR_CLASS_GRB": 700,
    }
    if car_cls in class_caps:
        return class_caps[car_cls]

    if any(k in lc for k in ("super_formula", "sf23", "sf19")):
        return 975
    if "x2019" in lc:
        return 990
    if "vgt" in lc or "vision" in lc:
        return 920
    if "gr1" in lc:
        return 950
    if "wtc900" in lc or "gr2" in lc:
        return 900
    if "world_gt3" in lc or "gt3" in lc or "wtc800" in lc or "neoclassic" in lc:
        return 800
    if "world_gt2" in lc or "wtc700" in lc:
        return 750
    if any(k in lc for k in ("supercar", "ferrari", "porsche", "lamborghini", "gt_r", "nismo", "american_clubman")):
        return 700
    if any(k in lc for k in ("world_gt", "wtc600", "european_clubman", "historic", "classic")):
        return 600
    if any(k in lc for k in ("clubman", "turbo", "4wd", "muscle", "pickup", "truck", "jeep", "rally")):
        return 575
    if any(k in lc for k in ("japanese_ff", "japanese_fr", "american_fr", "european_fr", "roadster", "mini", "compact", "civic", "silvia", "skyline")):
        return 525
    return 650


def transform_race_json(
    data: dict,
    stem: str = "",
    historic_race_template: dict | None = None,
    autumn_ring: bool = False,
    one_make_templates: dict[str, dict] | None = None,
) -> tuple[dict, dict[str, int]]:
    """Transform a single GameParameter JSON dict in-place (returns data, change_flags)."""
    ep = data.get("GTParameter::EventParameter")
    rp = data.get("GTParameter::RaceParameter")
    bp = data.get("GTParameter::BoostParameter")
    reg = data.get("GTParameter::RegulationParameter")
    dr = data.get("GTParameter::DriverRegulationParameter")
    el = data.get("GTParameter::EntryListParameter")
    lp = data.get("GTParameter::LicenseParameter")
    tp = data.get("GTParameter::TrackParameter")
    pit = data.get("GTParameter::PitParameter")

    flags = {
        "standing": 0,
        "grid_tuned": 0,
        "boost_flat": 0,
        "laps": 0,
        "champ_wear": 0,
        "layout_swap": 0,
        "payout": 0,
        "pp_capped": 0,
        "class_gap": 0,
        "anti_cheese": 0,
        "test_zeroed": 0,
        "ai_trimmed": 0,
        "license_qol": 0,
        "license_gated": 0,
        "wear_on": 0,
    }
    if not isinstance(ep, dict):
        return data, flags

    mode = ep.get("GameMode", "")
    code = ep.get("EventCode", "")

    # 0. Zero out dev test_* / usertest_* / mission_test* payouts (blocks 1-min 500k dev exploits!)
    if _is_test_event(code):
        pt = ep.get("PrizeTable")
        if isinstance(pt, list) and any(x > 0 for x in pt):
            ep["PrizeTable"] = [0] * len(pt)
            flags["test_zeroed"] = 1
        return data, flags

    # 0b. License Tests:
    #   - Option 1B economy balance: scale medal payouts to 50% (rounded to 100 Cr) so National B
    #     All-Silver (+9,250 Cr) + Magic Mountain All-Silver (+9,100 Cr) = 38,350 Cr total —
    #     stretching just barely into entry Band-4 cars while keeping world-beaters locked!
    #   - Soften S-License Bronze instant-fail (CourseOutCount 1 -> 2, HitWallLevel 2 -> 3)
    #     so a single wet-Spa paint rub doesn't ruin a 2m25s lap for Casual Bronze drivers.
    if mode == "License":
        # GT4 career fork: GT4 licence tests paid no credits (only the licence's prize cars).
        pt = ep.get("PrizeTable")
        if isinstance(pt, list) and any(x > 0 for x in pt):
            new_pt = [0] * len(pt)
            if new_pt != pt:
                ep["PrizeTable"] = new_pt
                flags["payout"] = 1
        if code.lower().startswith("license_s_") and isinstance(lp, dict):
            fconds = lp.get("FailureCondition")
            if isinstance(fconds, list):
                changed_lic = False
                for item in fconds:
                    lc_obj = item.get("GTParameter::LicenseCondition") if isinstance(item, dict) else None
                    if not isinstance(lc_obj, dict):
                        continue
                    if lc_obj.get("CheckType") == "CourseOutCount" and float(lc_obj.get("CheckValue", 0)) < 2.0:
                        lc_obj["CheckValue"] = 2.0
                        changed_lic = True
                    elif lc_obj.get("CheckType") == "HitWallLevel" and float(lc_obj.get("CheckValue", 0)) < 3.0:
                        lc_obj["CheckValue"] = 3.0
                        changed_lic = True
                if changed_lic:
                    flags["license_qol"] = 1
        return data, flags

    # 0b2. Circuit Experience: from National A on, and its medals at GT4 pay (circuit_experience_prizes).
    if mode == "CircuitExperience":
        pt = ep.get("PrizeTable")
        if isinstance(pt, list) and any(x > 0 for x in pt):
            new_pt = circuit_experience_prizes(pt[0])
            new_pt += [0] * (len(pt) - len(new_pt))
            if new_pt != pt:
                ep["PrizeTable"] = new_pt
                flags["payout"] = 1
        if isinstance(dr, dict) and int(dr.get("MinimumLicense") or 0) < 2:
            dr["MinimumLicense"] = 2
            flags["license_gated"] = 1
        return data, flags

    # 0b3a. GT4 career fork: the missions pay GT4 money. Gold gets it; silver 60%, bronze 40%.
    if code.startswith("mission_") or code in GT4_MISSION_PAY:
        pt = ep.get("PrizeTable")
        if isinstance(pt, list) and any(x > 0 for x in pt):
            gold = gt4_mission_prize(code, max(pt))
            new_pt = [gold, gold * 6 // 10, gold * 4 // 10] + [0] * max(0, len(pt) - 3)
            if new_pt != pt:
                ep["PrizeTable"] = new_pt
                flags["payout"] = 1
        if not code.startswith("mission_endurance_"):  # those get their other changes further down
            return data, flags

    # 0b3. Missions (Option 1B): scale non-endurance Mission challenge payouts to 35% (rounded to 100 Cr)
    #      so early Mission sets (Magic Mountain, etc.) stay in balance with Act-1 cup rewards!
    if mode in (
        "DelayStart", "DragRace", "DriftTrial", "EcoChallenge", "MissionDrift",
        "MissionSophy", "OneLapChallenge", "PylonChallenge", "SectorKing",
        "SituationRace", "SpeedChallenge",
    ):
        pt = ep.get("PrizeTable")
        if isinstance(pt, list) and any(x > 0 for x in pt):
            new_pt = [int(round(x * 0.35 / 100.0) * 100) if x > 0 else 0 for x in pt]
            if new_pt != pt:
                ep["PrizeTable"] = new_pt
                flags["payout"] = 1
        return data, flags

    # 0c. Cap runaway WorldFinal / OES / GrandPrix anti-cheese & payout exploits
    if mode in ("WorldFinal", "OES") and isinstance(reg, dict):
        pt = ep.get("PrizeTable")
        if isinstance(pt, list) and pt and pt[0] > 200_000:
            ep["PrizeTable"] = _make_prize_table(200_000)
            flags["payout"] = 1
        pp_bounds = reg.get("PerformancePoint")
        if not (isinstance(pp_bounds, list) and len(pp_bounds) >= 2 and pp_bounds[1] > 0):
            reg["PerformancePoint"] = [-1, 800]
            flags["pp_capped"] = 1
        return data, flags

    if mode == "GrandPrix" and isinstance(reg, dict):
        pp_bounds = reg.get("PerformancePoint")
        cur_cap = pp_bounds[1] if (isinstance(pp_bounds, list) and len(pp_bounds) >= 2) else -1
        if cur_cap and 0 < cur_cap <= 550:
            if reg.get("LimitEngineSwap") != "Prohibitted" or reg.get("LimitUltimateParts") is not True:
                reg["LimitEngineSwap"] = "Prohibitted"
                reg["LimitUltimateParts"] = True
                flags["anti_cheese"] = 1
        return data, flags

    if not isinstance(rp, dict):
        return data, flags

    is_endurance_mission = mode == "EnduranceRace" and code.startswith("mission_endurance_")
    is_active_wc = mode in ("GTWorldRace", "GTWorldChampionship") and (code.startswith("wc") or code.startswith("gtw_"))
    if not (is_active_wc or is_endurance_mission):
        return data, flags

    # 1. Classic No-Chicane Layout Swaps (Bucket B #6: full 4-field TrackParameter sync!)
    if stem in CLASSIC_LAYOUT_SWAPS and isinstance(tp, dict):
        c_code, c_label, c_layout, c_weather = CLASSIC_LAYOUT_SWAPS[stem]
        tp["CourseCode"] = c_code
        tp["CourseLabel"] = c_label
        tp["CourseLayout"] = c_layout
        tp["WeatherID"] = c_weather
        if isinstance(pit, dict):
            pit["WarpEntryV"] = 0.0
            pit["WarpExitV"] = 0.0
        flags["layout_swap"] = 1

    # 1b. 1.73: GT4 one-make races on reverse Autumn Ring (track, laps, car list, PP, AI grid, prize)
    one_make = AUTUMN_RING_ONE_MAKE.get(stem) if autumn_ring else None
    if one_make and isinstance(tp, dict) and isinstance(reg, dict):
        tmpl = (one_make_templates or {}).get(one_make.get("template", ""))
        if tmpl:
            # The whole race except its identity (EventID, EventCode): rules, field size, AI cars
            # and pace, grid, pits, penalties and time of day. NOS stays banned as on the Nordschleife.
            for k, v in tmpl.items():
                if k != "GTParameter::EventParameter":
                    data[k] = json.loads(json.dumps(v))
            for k, v in tmpl["GTParameter::EventParameter"].items():
                if k not in ("EventID", "EventCode"):
                    ep[k] = json.loads(json.dumps(v))
            rp = data.get("GTParameter::RaceParameter")
            bp = data.get("GTParameter::BoostParameter")
            reg = data.get("GTParameter::RegulationParameter")
            dr = data.get("GTParameter::DriverRegulationParameter")
            el = data.get("GTParameter::EntryListParameter")
            lp = data.get("GTParameter::LicenseParameter")
            tp = data.get("GTParameter::TrackParameter")
            pit = data.get("GTParameter::PitParameter")
            reg["LimitNOS"] = "Prohibitted"
        tp["CourseCode"], tp["CourseLabel"], tp["CourseLayout"], tp["WeatherID"] = one_make["track"]
        if isinstance(pit, dict):
            pit["WarpEntryV"] = 0.0
            pit["WarpExitV"] = 0.0
        rp["RaceLimitLaps"] = one_make["laps"]
        if "cars" in one_make:
            reg["AllowedCars"] = list(one_make["cars"])
            reg["Tuners"] = []
            reg["Countries"] = []
        if "tuners" in one_make:
            reg["AllowedCars"] = []
            reg["Tuners"] = list(one_make["tuners"])
            reg["CarTypes"] = ["ROAD_CAR"]
        reg["PerformancePoint"] = [-1, one_make["pp"]]
        if "grid" in one_make and isinstance(el, dict) and isinstance(el.get("Entries"), list):
            grid = one_make["grid"]
            for idx, ew in enumerate(el["Entries"]):
                ent = ew.get("GTParameter::EntryParameter") if isinstance(ew, dict) else None
                if isinstance(ent, dict) and ent.get("CarLabel"):
                    ent["CarLabel"] = grid[idx % len(grid)]
                    ent["StyleID"] = 0
        ep["PrizeTable"] = _make_prize_table(one_make["p1"])
        flags["layout_swap"] = 1
        flags["class_gap"] = 1
        flags["payout"] = 1

    # 2. Lap Count & Championship Tactical Wear (Bucket B #4 — applied BEFORE distance-scaled PlayerGrid!)
    laps = rp.get("RaceLimitLaps", 0)
    if stem in CHAMP_LAP_OVERRIDES:
        if laps != CHAMP_LAP_OVERRIDES[stem]:
            rp["RaceLimitLaps"] = CHAMP_LAP_OVERRIDES[stem]
            laps = CHAMP_LAP_OVERRIDES[stem]
            flags["laps"] = 1
    elif is_active_wc and laps == 2 and not one_make and not _is_long_track(code) and not _is_oval(code):
        rp["RaceLimitLaps"] = 3
        laps = 3
        flags["laps"] = 1

    if stem in CHAMP_WEAR_OVERRIDES:
        fuel_mult, tire_mult = CHAMP_WEAR_OVERRIDES[stem]
        rp["ConsumeFuel"] = fuel_mult
        rp["ConsumeTire"] = tire_mult
        if isinstance(pit, dict):
            pit["EnablePit"] = True
            pit["AutoStartAtPitOut"] = True
            pit["EnableAutoPitwork"] = True
            pit["LaneControlMode"] = "Auto"
            pit["UseWarpPit"] = True
            pit["RefuelingSpeed"] = 10.0  # Fixes vanilla Champ 10 Rd 2-5 RefuelingSpeed=0.0 bug!
            pit["WarpEntryV"] = 0.0
            pit["WarpExitV"] = 0.0
        flags["champ_wear"] = 1

    # 2b. 1x tire wear and fuel use where World Circuits races have them off (pits opened to match).
    if is_active_wc and (rp.get("ConsumeFuel") == 0 or rp.get("ConsumeTire") == 0):
        for k in ("ConsumeFuel", "ConsumeTire"):
            if rp.get(k) == 0:
                rp[k] = 1.0
        if isinstance(pit, dict):
            pit["EnablePit"] = True
        flags["wear_on"] = 1

    # 3. Convert rolling starts -> Standing Grid Starts on road/street circuits
    #    with validated Distance-Scaled PlayerGrid (Candidate B*) + vanilla StartGrid spacing!
    if rp.get("StartType") == "StartRolling" and not _is_oval(code):
        rp["StartType"] = "StartGrid"
        rp["TimeToStart"] = 6000
        start = rp.get("Start")
        if isinstance(start, dict):
            start["Method"] = "Grid"
            start["EnableFlying"] = False
            start["StartV"] = 0.0
            start["GridColumn"] = 1   # 34/34 vanilla multi-car StartGrid races use 1!
            start["GapV"] = 15.0      # Exact vanilla Clubman Cup Plus standing grid spacing
        flags["standing"] = 1

        # Distance-scaled PlayerGrid cap (0-indexed; never pushes player backward!)
        limit_min = int(rp.get("RaceLimitMinute") or 0)
        cur_laps = int(rp.get("RaceLimitLaps") or 0)
        c_lengths = _load_course_lengths()
        c_code = int(tp.get("CourseCode") or 0) if isinstance(tp, dict) else 0
        len_m = c_lengths.get(c_code, 4500.0)
        total_km = (limit_min * 2.8) if limit_min > 0 else (max(1, cur_laps) * len_m / 1000.0)

        if limit_min > 0 or total_km >= 55.0:
            pg_cap = 13   # P14 max (30-60m Endurances & >=55 km epics)
        elif total_km >= 32.0:
            pg_cap = 11   # P12 max (10L GP & 3L Le Mans)
        elif total_km >= 18.0:
            pg_cap = 9    # P10 max (5L GP & medium road courses)
        elif total_km >= 10.0:
            pg_cap = 7    # P8 max  (3L Fuji/Suzuka/Dragon Trail)
        else:
            pg_cap = 5    # P6 max  (<10 km sprints: 3L Tsukuba, Brands Indy, Eiger)

        cl = (tp.get("CourseLabel") or "").lower() if isinstance(tp, dict) else ""
        if cur_laps == 1 and limit_min == 0 and ("nord" in cl or "24h" in cl):
            pg_cap = min(pg_cap, 8)  # P9 max on 1-lap Nordschleife / Nürb 24h

        if isinstance(el, dict) and isinstance(el.get("PlayerGrid"), int) and el["PlayerGrid"] > pg_cap:
            el["PlayerGrid"] = pg_cap
            flags["grid_tuned"] = 1

    if one_make and "start" in one_make and isinstance(el, dict):
        el["PlayerGrid"] = one_make["start"] - 1

    # 3b. Honest Non-Rubber-Band AI (preserve Easy/Normal negative offset, kill catch-up/slope!)
    if isinstance(bp, dict) and _flatten_boost(bp):
        flags["boost_flat"] = 1

    # 4. Trim Sunday Cup / Sunday Cup Classic outlier AI cars so Band-1 microcars compete cleanly
    lc = code.lower()
    if is_active_wc and isinstance(el, dict) and isinstance(el.get("Entries"), list):
        if "sunday_classic" in lc:
            trimmed = False
            for entry_wrap in el["Entries"]:
                ent = entry_wrap.get("GTParameter::EntryParameter") if isinstance(entry_wrap, dict) else None
                if isinstance(ent, dict) and ent.get("CarLabel") in SUNDAY_CLASSIC_NERF_CARS:
                    ent["CustomBoPPower"] = 85.0
                    trimmed = True
            if trimmed:
                flags["ai_trimmed"] = 1
        elif "sunday" in lc and "european_sunday" not in lc and "american_sunday" not in lc:
            trimmed = False
            for entry_wrap in el["Entries"]:
                ent = entry_wrap.get("GTParameter::EntryParameter") if isinstance(entry_wrap, dict) else None
                if isinstance(ent, dict) and ent.get("CarLabel") in SUNDAY_NERF_CARS:
                    ent["CustomBoPPower"] = 88.0
                    trimmed = True
            if trimmed:
                flags["ai_trimmed"] = 1
        elif "european_sunday_" in lc:
            # Trim sole 522 PP _911_carrera_rs_73 outlier in 400/475 PP European Sunday Cup
            trimmed = False
            for entry_wrap in el["Entries"]:
                ent = entry_wrap.get("GTParameter::EntryParameter") if isinstance(entry_wrap, dict) else None
                if isinstance(ent, dict) and ent.get("CarLabel") == "_911_carrera_rs_73":
                    ent["CustomBoPPower"] = 84.0
                    trimmed = True
            if trimmed:
                flags["ai_trimmed"] = 1

    # 5. Close ALL 6 Class / Drivetrain / Regional Gaps
    if isinstance(reg, dict):
        # 5a. Unlock 4WD Challenge country restriction (Lancia Delta Integrale / Euro / US 4WD!)
        if "japanese_4wd" in lc and reg.get("Countries"):
            reg["Countries"] = []
            flags["class_gap"] = 1

        # 5b. MR-Only Challenge (0 -> 4 events) with authentic MR AI grids!
        if stem in MR_CHALLENGE_STEMS:
            pp_cap, p1 = MR_CHALLENGE_STEMS[stem]
            reg["DrivetrainType"] = "MR"
            reg["Countries"] = []
            reg["PerformancePoint"] = [-1, pp_cap]
            if isinstance(el, dict) and isinstance(el.get("Entries"), list):
                for idx, ew in enumerate(el["Entries"]):
                    ent = ew.get("GTParameter::EntryParameter") if isinstance(ew, dict) else None
                    if isinstance(ent, dict) and ent.get("CarLabel"):
                        ent["CarLabel"] = MR_AI_GRID[idx % len(MR_AI_GRID)]
                        ent["StyleID"] = 0
            ep["PrizeTable"] = _make_prize_table(p1)
            flags["class_gap"] = 1
            flags["payout"] = 1

        # 5c. RR-Only Challenge (0 -> 3 events) with authentic RR AI grids!
        elif stem in RR_CHALLENGE_STEMS:
            pp_cap, p1 = RR_CHALLENGE_STEMS[stem]
            reg["DrivetrainType"] = "RR"
            reg["Countries"] = []
            reg["PerformancePoint"] = [-1, pp_cap]
            if stem in ("1001273", "1012983") and isinstance(el, dict) and isinstance(el.get("Entries"), list):
                grid = RR_AI_GRID_450 if pp_cap <= 450 else RR_AI_GRID_500
                for idx, ew in enumerate(el["Entries"]):
                    ent = ew.get("GTParameter::EntryParameter") if isinstance(ew, dict) else None
                    if isinstance(ent, dict) and ent.get("CarLabel"):
                        ent["CarLabel"] = grid[idx % len(grid)]
                        ent["StyleID"] = 0
            ep["PrizeTable"] = _make_prize_table(p1)
            flags["class_gap"] = 1
            flags["payout"] = 1

        # 5d. Gr.4-Only (2 -> 7), Gr.2-Only (0 -> 6), Gr.1-Only (0 -> 10)
        elif stem in GR4_LOCK_STEMS:
            reg["CarClass"] = "CAR_CLASS_GR4"
            flags["class_gap"] = 1
        elif stem in GR2_LOCK_STEMS:
            reg["CarClass"] = "CAR_CLASS_GR2"
            flags["class_gap"] = 1
        elif stem in GR1_LOCK_STEMS:
            reg["CarClass"] = "CAR_CLASS_GR1"
            flags["class_gap"] = 1

        # 5e. Pre-1980 Historic Racing Car Cup (0 -> 3 live 10-lap Le Mans '64-'70 battles!)
        elif stem in HISTORIC_RACE_STEMS:
            reg["CarTypes"] = ["RACING_CAR"]
            reg["Year"] = [-1, 1979]
            reg["Countries"] = []
            reg["AllowedCars"] = []
            reg["PerformancePoint"] = [-1, 760]
            rp["RaceLimitLaps"] = 10
            if historic_race_template and "GTParameter::EntryListParameter" in historic_race_template:
                el_copy = json.loads(json.dumps(historic_race_template["GTParameter::EntryListParameter"]))
                for ew in el_copy.get("Entries", []):
                    ent = ew.get("GTParameter::EntryParameter") if isinstance(ew, dict) else None
                    if not isinstance(ent, dict):
                        continue
                    lbl = ent.get("CarLabel", "")
                    if lbl in HISTORIC_REPLACEMENTS:
                        ent["CarLabel"] = HISTORIC_REPLACEMENTS[lbl]
                    elif lbl == "chaparral_2j_race_70":
                        ent["CustomBoPPower"] = 82.0  # Brings 815 PP 2J into neck-and-neck 330 P4 / 917K battle!
                data["GTParameter::EntryListParameter"] = el_copy
            ep["PrizeTable"] = _make_prize_table(120_000)
            flags["class_gap"] = 1
            flags["payout"] = 1
            flags["laps"] = 1

        # 6. Enforce Hard PP Caps on ALL uncapped active World Circuits & Championship events
        pp_bounds = reg.get("PerformancePoint")
        cur_cap = pp_bounds[1] if (isinstance(pp_bounds, list) and len(pp_bounds) >= 2) else -1
        if is_active_wc and (cur_cap is None or cur_cap <= 0):
            new_cap = _infer_pp_cap(code, ep, reg)
            reg["PerformancePoint"] = [-1, new_cap]
            cur_cap = new_cap
            flags["pp_capped"] = 1
        elif is_active_wc and cur_cap > 0:
            # Tighten bloated legacy vanilla caps (+120 PP above stock AI)
            for prefix, tight_cap in (("wc_japanese_compact", 430), ("wc_japanese_fr", 445), ("wc_jsports", 540)):
                if prefix in lc and cur_cap > tight_cap:
                    reg["PerformancePoint"] = [-1, tight_cap]
                    cur_cap = tight_cap
                    flags["pp_capped"] = 1
                    break
        # Keep UI RecommendedPP strictly <= hard PerformancePoint cap!
        if cur_cap and cur_cap > 0 and int(ep.get("RecommendedPP") or -1) > cur_cap:
            ep["RecommendedPP"] = cur_cap

        # 7. Anti-Cheese Tuning Locks (no Engine Swaps / Ultimate Parts in Acts 1-2; no NOS in Champs/Endurances)
        ac_changed = False
        if cur_cap and 0 < cur_cap <= 550:
            if reg.get("LimitEngineSwap") != "Prohibitted":
                reg["LimitEngineSwap"] = "Prohibitted"
                ac_changed = True
            if reg.get("LimitUltimateParts") is not True:
                reg["LimitUltimateParts"] = True
                ac_changed = True
        if mode in ("GTWorldChampionship", "EnduranceRace") or _is_long_track(code) or "24h" in lc:
            if reg.get("LimitNOS") != "Prohibitted":
                reg["LimitNOS"] = "Prohibitted"
                ac_changed = True
        if ac_changed:
            flags["anti_cheese"] = 1

    # 7b. Native Hard License Gating (DriverRegulationParameter.MinimumLicense 0..5)
    if is_active_wc and isinstance(dr, dict):
        req_lic = required_license_for_event(stem, code, mode)
        if int(dr.get("MinimumLicense") or 0) != req_lic:
            dr["MinimumLicense"] = req_lic
            if req_lic > 0:
                flags["license_gated"] = 1

    # 8. Smooth GT4 Cr/min Economy Curve (floors + grind-meta / late-update ceilings!)
    pt = ep.get("PrizeTable")
    if is_active_wc and isinstance(pt, list) and pt and not one_make and stem not in MR_CHALLENGE_STEMS and stem not in RR_CHALLENGE_STEMS and stem not in HISTORIC_RACE_STEMS:
        cur_p1 = int(pt[0])
        new_p1 = cur_p1

        # Exact grind-meta caps first
        if code in EXACT_PAYOUT_CAPS:
            new_p1 = min(cur_p1, EXACT_PAYOUT_CAPS[code])
        else:
            # Ordered from most specific -> least specific ("american_sunday" & "european_sunday" BEFORE "sunday"!)
            target_min = 0
            target_max = 0
            if "american_sunday" in lc:
                target_min, target_max = 15000, 35000
            elif "european_sunday" in lc:
                target_min, target_max = 8500, 16000
            elif "sunday_classic" in lc:
                target_min, target_max = 5000, 8000
            elif "sunday" in lc or "compact" in lc or "roadster" in lc:
                target_min, target_max = 5500, 12000
            elif "k-cup" in lc:
                target_min, target_max = 9000, 20000
            elif any(k in lc for k in ("japanese_ff", "japanese_fr")):
                target_min, target_max = 8500, 20000
            elif any(k in lc for k in ("japanese_4wd", "american_fr", "european_fr")):
                target_min, target_max = 12000, 24000
            elif "clubman" in lc and "european" not in lc and "american" not in lc:
                target_min, target_max = 12000, 28000

            if target_min and 0 < cur_p1 < target_min:
                new_p1 = target_min
            elif target_max and cur_p1 > target_max:
                new_p1 = target_max

        if new_p1 != cur_p1:
            ep["PrizeTable"] = _make_prize_table(new_p1)
            flags["payout"] = 1

    return data, flags


def build_gt4_gp_gpb(gp_dir: Path = GP_VANILLA_DIR, dms_dir: Path | None = None) -> tuple[bytes, dict[str, int]]:
    """Pack all 1,352 race events into the transformed GPB4 archive."""
    from .gt4_events import POWER_PACK_PAY
    from .gt4_halls import build_race_json, race_by_stem
    hall_races = race_by_stem(dms_dir or gp_dir.parent / "dmsdata")
    manifest = json.loads((gp_dir / "_manifest.json").read_text(encoding="utf-8"))
    zgp_dir = gp_dir / "_zgp"
    json_dir = gp_dir / "json"

    # Load cut Championship_11 (1001112.json) as Pre-1980 Historic Racing AI template
    hist_tmpl_path = json_dir / "1001112.json"
    historic_template = json.loads(hist_tmpl_path.read_text(encoding="utf-8")) if hist_tmpl_path.exists() else None
    # Autumn Ring arrived in 1.73 (its Sunday Cup round is gp 1015020)
    autumn_ring = (json_dir / "1015020.json").exists()
    one_make_templates = {}
    for spec in AUTUMN_RING_ONE_MAKE.values():
        tp_path = json_dir / f"{spec.get('template', '')}.json"
        if autumn_ring and "template" in spec and tp_path.exists():
            one_make_templates[spec["template"]] = json.loads(tp_path.read_text(encoding="utf-8"))

    entries: dict[str, bytes] = {}
    totals = {
        "total": 0,
        "modified": 0,
        "standing": 0,
        "grid_tuned": 0,
        "boost_flat": 0,
        "laps": 0,
        "champ_wear": 0,
        "layout_swap": 0,
        "payout": 0,
        "pp_capped": 0,
        "class_gap": 0,
        "anti_cheese": 0,
        "test_zeroed": 0,
        "ai_trimmed": 0,
        "license_qol": 0,
        "license_gated": 0,
        "wear_on": 0,
    }

    for item in manifest["entries"]:
        key = item["key"]
        stem = item["stem"]
        totals["total"] += 1
        jp = json_dir / f"{stem}.json"
        zp = zgp_dir / f"{stem}.zgp"

        if jp.exists() and stem in hall_races:
            data = build_race_json(stem, hall_races[stem], json_dir, json.loads(jp.read_text(encoding="utf-8")))
            totals["gt4_hall_races"] = totals.get("gt4_hall_races", 0) + 1
            raw_json = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            entries[key] = zstd_compress(raw_json, level=3)
            continue
        if jp.exists():
            data = json.loads(jp.read_text(encoding="utf-8"))
            _, flags = transform_race_json(
                data,
                stem=stem,
                historic_race_template=historic_template,
                autumn_ring=autumn_ring,
                one_make_templates=one_make_templates,
            )
            if stem in POWER_PACK_PAY:
                pay = POWER_PACK_PAY[stem]
                ep = data["GTParameter::EventParameter"]
                ep["PrizeTable"] = list(pay) + [0] * (len(ep["PrizeTable"]) - len(pay))
                flags["payout"] = 1
            if any(flags.values()):
                totals["modified"] += 1
                for k, v in flags.items():
                    totals[k] += v
                raw_json = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                entries[key] = zstd_compress(raw_json, level=3)
                continue

        entries[key] = zp.read_bytes()

    return pack_gpb4(entries), totals


if __name__ == "__main__":
    gpb, stats = build_gt4_gp_gpb()
    OUT_GP_GPB.parent.mkdir(parents=True, exist_ok=True)
    OUT_GP_GPB.write_bytes(gpb)
    print(f"Wrote {OUT_GP_GPB} ({len(gpb):,} bytes): {stats}")
