"""GT4 career halls and Special Conditions rebuilt as GT7 World Circuits events (for 1.73; gt4_171.py adapts them to 1.71).

Every GT4 event becomes one race book (Formula GT: two, it has 15 races) that pays its prize car
once every race in it is finished. Data only; gt4_halls.py turns it into tables and race files.

Track names below are GT7 course codes (see gt4_tracks.TRACKS). GT4 tracks that GT7 lacks use the
nearest match in character (SUB notes the GT4 original).
"""

from __future__ import annotations

# GT4 track -> GT7 course code (forward, reverse)
SUB: dict[str, tuple[int, int]] = {
    "Autumn Ring Mini":        (1343, 1344),
    "Autumn Ring":             (1341, 1342),
    "Beginner Course":         (440, 440),     # Kyoto Driving Park Miyabi
    "Motorland":               (793, 791),     # Lake Maggiore Short
    "Clubman Stage Route 5":   (123, 598),     # Streets of Willow Springs
    "Twin Ring Motegi East":   (898, 898),     # Autopolis Short
    "Twin Ring Motegi West":   (1340, 1340),   # SUGO
    "Twin Ring Motegi Road":   (896, 896),     # Autopolis International
    "Twin Ring Motegi SS":     (356, 356),     # Blue Moon Bay Speedway
    "Midfield Raceway":        (847, 853),     # Dragon Trail Gardens
    "Hong Kong":               (361, 451),     # Tokyo Expressway East
    "Tokyo R246":              (351, 450),     # Tokyo Expressway Central
    "Special Stage Route 5":   (362, 915),     # Tokyo Expressway South
    "Seoul Central":           (358, 439),     # Alsace Village
    "Opera Paris":             (827, 828),     # Sainte-Croix B
    "Cote d'Azur":             (363, 601),     # Dragon Trail Seaside
    "New York":                (1163, 822),    # Daytona Road Course / Blue Moon Bay Infield A reverse
    "Seattle":                 (1264, 1240),   # Watkins Glen short / long
    "Infineon (sports)":       (122, 122),     # Big Willow
    "Infineon (stock car)":    (1007, 1007),   # Road Atlanta
    "Apricot Hill":            (1232, 1233),   # Lake Maggiore West
    "El Capitan":              (1327, 1328),   # Eiger Nordwand
    "Grand Valley East":       (1299, 1300),   # Grand Valley South
    "Grand Valley":            (1292, 1293),
    "Fuji 80s/90s":            (16, 16),
    "Fuji 2005":               (837, 837),     # Fuji GT layout
    "Suzuka":                  (10, 10),
    "Suzuka East":             (442, 442),
    "Tsukuba":                 (471, 471),
    "Laguna Seca":             (41, 41),
    "Nordschleife":            (95, 95),
    "Sarthe I":                (454, 454),
    "Sarthe II":               (854, 854),     # Sarthe without chicanes
    "Test Course":             (1260, 1260),   # Special Stage Route X
    "Trial Mountain":          (1024, 1034),
    "Deep Forest":             (51, 747),
    "High Speed Ring":         (11, 1069),
}

# EventType logos in directory order. A GT4 event shows the GT7 logo closest to its theme.
# id 44/47/48 are the weekly challenge folders and stay as they are.
LOGO_IDS = [i for i in range(1, 49) if i not in (44, 47, 48)]

# Hall templates: a vanilla race whose AI setup, pits and penalties suit the car class.
T_ROAD_LOW = "1015020"   # Sunday Cup, Autumn Ring Mini
T_ROAD_MID = "1001783"   # Clubman Cup Plus, High Speed Ring
T_ROAD_HIGH = "1006711"  # Hypercar Parade, Dragon Trail Gardens
T_KCAR = "1011902"       # K-Cup, Eiger
T_TRUCK = "1001321"      # Pickup race, Big Willow
T_HISTORIC = "1004000"   # Historic Sportcar Masters, Spa
T_GT3 = "1001777"        # GT Cup Gr.3, Suzuka
T_GR4 = "1001779"        # GT Cup Gr.4, Brands Hatch
T_FORMULA = "1005425"    # Super Formula, Fuji
T_VGT = "1012639"        # VGT Trophy, Nurburgring GP
T_GRB_TARMAC = "1001719" # Gr.B, Big Willow
T_GRB_DIRT = "1012099"   # Gr.B, Colorado Springs
T_SNOW_ROAD = "1007506"  # 4WD Challenge, Lake Louise short
T_SNOW_GRB = "1007577"   # Gr.B, Lake Louise long
WET_DONOR = "1015178"    # dev race: Tsukuba, sunny but wet (puddles 0.65)

EURO = ["gb", "de", "fr", "it", "se", "at", "cz", "nl", "be", "es"]


def ev(key, name, hall, logo, lic, tmpl, kph, mins, p1, prize, races, ai, reg=None, folder=None,
       tyre="Any", note="", gt4_prize="", book_split=None, prize2=None, gt4_prize2=""):
    return dict(key=key, name=name, hall=hall, logo=logo, lic=lic, tmpl=tmpl, kph=kph, mins=mins,
                p1=p1, prize=prize, races=races, ai=ai, reg=reg or {}, folder=folder, tyre=tyre,
                note=note, gt4_prize=gt4_prize, book_split=book_split, prize2=prize2,
                gt4_prize2=gt4_prize2)


# GT4 prize money per race, 1st..6th (ludo.guide GT4 event pages). 7th and lower get nothing,
# as in GT4.
_T600 = (600, 500, 400, 300, 200, 100)
_T1500 = (1500, 500, 400, 300, 200, 100)
_T2000 = (2000, 1000, 500, 400, 300, 200)
_T2000K = (2000, 500, 400, 300, 200, 100)
_T3000 = (3000, 1000, 500, 400, 300, 200)
_T5000 = (5000, 2000, 1000, 500, 400, 300)
_T5000C = (5000, 2000, 1000, 900, 800, 500)
_T7500 = (7500, 5000, 2500, 1000, 500, 300)
_T10K = (10000, 6000, 4000, 3000, 1000, 500)
_T12K = (12000, 6500, 5000, 4000, 1500, 800)
_T15K = (15000, 7500, 5000, 4000, 1500, 800)
_T20K = (20000, 8000, 6000, 5000, 2000, 1000)
GT4_PAY: dict[str, tuple[int, ...]] = {
    "sunday_cup": _T600, "ff_challenge": _T1500, "fr_challenge": _T1500, "4wd_challenge": _T1500,
    "mr_challenge": _T2000, "kcar_cup": _T2000K, "spider_roadster": _T3000,
    "sports_truck": (1200, 600, 500, 400, 300, 200),
    "clubman_cup": _T3000, "tuning_gp": _T10K, "na_sport": _T7500, "turbo_sport": _T7500,
    "boxer_spirit": _T7500, "world_classics": _T10K, "world_compact": _T7500,
    "supercar_festival": _T15K, "gt_world_championship": (25000, 7500, 5000, 4000, 1500, 800),
    "gt_all_stars": _T15K, "dream_car": _T20K, "like_the_wind": _T20K, "pd_cup": _T20K,
    "formula_gt": (100000, 25000, 10000, 5000, 2000, 1000), "circuit_tour": _T15K,
    "premium_lounge": _T12K,
    "all_american": _T10K, "stars_stripes": _T10K, "hot_rod": _T3000, "muscle_car": _T3000,
    "pan_euro": _T12K, "british_gt": _T12K, "british_lightweight": _T3000,
    "dtm": _T15K, "dtm_classic": _T15K, "la_festa": _T5000, "euro_classic": _T10K, "euro_hot_hatch": _T12K,
    "tous_france": _T10K, "1000_miles": (150000, 75000, 20000, 10000, 5000, 2000),
    "schwarzwald_a": _T5000C, "schwarzwald_b": _T10K,
    "japan_championship": _T7500, "all_japan_gt": _T15K, "70s_classics": _T2000,
    "80s_festival": _T3000, "90s_challenge": _T3000, "japanese_compact": _T2000,
}
# GT4 championship bonus (Cr.) for winning the whole championship; paid by the event's Cafe book on
# top of its car. Only events that GT4 ran as championships (ludo.guide event pages; Stars of
# Pleiades from the GT wiki). Formula GT is split into two books, so each pays half.
GT4_CHAMP_BONUS: dict[str, int] = {
    "tuning_gp": 20000, "world_classics": 50000, "world_compact": 30000, "gt_world_championship": 250000,
    "gt_all_stars": 100000, "dream_car": 200000, "pd_cup": 200000, "formula_gt": 3000000,
    "all_american": 35000, "pan_euro": 45000, "british_gt": 45000, "dtm": 75000, "dtm_classic": 75000,
    "euro_classic": 30000,
    "euro_hot_hatch": 45000, "tous_france": 35000, "1000_miles": 300000,
    "japan_championship": 35000, "all_japan_gt": 100000, "japanese_compact": 15000,
    # one-makes
    "nra_roadster": 15000, "rx8_cup": 15000, "stars_of_pleiades": 75000, "clio_trophy": 50000,
    "megane_cup": 35000, "alpine_cup": 50000, "club_m": 35000, "tourist_trophy": 20000,
    "beetle_cup": 25000, "2cv_classics": 10000,
}
# Special Conditions, by level: GT4 paid 5,000 (Easy) and 10,000 (Normal) for 1st; the third
# level is estimated. 2nd..6th follow GT4's tables for the same 1st prize.
GT4_SPECIAL_PAY = (_T5000, _T10K, _T20K)


# Per-race substitutes (on=) that spread races so every GT7 track has at least 5.
# Only races on GT4 tracks that GT7 lacks are moved.
SUGO, ROAD_ATLANTA, MIYABI, DAYTONA = 1340, 1007, 440, 1163
EIGER, BIG_WILLOW, SARDEGNA_A, ALSACE, ROUTE_X = 1327, 122, 921, 358, 1260
# GT7 tracks that no GT4 track maps to
PANORAMA, BRANDS_HATCH, BRANDS_INDY, INTERLAGOS, GOODWOOD = 116, 119, 346, 152, 154
MONZA, MONZA_OLD, RED_BULL, RED_BULL_SHORT, SPA = 469, 742, 470, 846, 462
VILLENEUVE, YAS_MARINA, BARCELONA, NORTHERN_ISLE, BROAD_BEAN = 1322, 1333, 874, 354, 357
AUTUMN_FULL = 1356
DAYTONA_OVAL, NURBURGRING_24H, WATKINS_GLEN = 4, 348, 1240


# Length in metres of the GT4 tracks GT7 lacks (as GT4 shows them), for races of the same distance on their substitutes
GT4_TRACK_M = {
    "Tokyo R246": 5120, "Twin Ring Motegi SS": 2410, "Twin Ring Motegi Road": 4800, "Twin Ring Motegi East": 3420,
    "Twin Ring Motegi West": 1490, "New York": 4170, "Cote d'Azur": 3350, "Seoul Central": 2720,
    "Infineon (sports)": 4060, "Infineon (stock car)": 3220, "El Capitan": 4790, "Hong Kong": 2910, "Opera Paris": 2880,
    "Seattle": 3820, "Apricot Hill": 3860, "Midfield Raceway": 3560, "Special Stage Route 5": 3790,
    "Clubman Stage Route 5": 2470, "Beginner Course": 770, "Motorland": 1340, "Grand Valley East": 3000,
    "Test Course": 10340,
}
# GT4 tracks that GT7 has too (SUB points at the same layout)
GT4_TRACKS_IN_GT7 = {
    "Autumn Ring Mini", "Autumn Ring", "Grand Valley", "Fuji 80s/90s", "Fuji 2005", "Suzuka", "Suzuka East", "Tsukuba",
    "Laguna Seca", "Nordschleife", "Sarthe I", "Sarthe II", "Trial Mountain", "Deep Forest", "High Speed Ring",
}

# GT4 set the start type per track (first digit of its course code). These GT4 tracks had a rolling start in both
# directions, so every GT7 layout of them has one (labels start with the track's name); at Grand Valley only the East
# course in reverse. The other GT4 tracks, and every substitute but the ovals, start from the grid.
ROLLING_START = ("autumn", "deepforest", "laguna", "nurburgring", "sarthe", "tsukuba")
ROLLING_START_LAYOUTS = {"r_grandvalley_east"}


def R(gt4_track, rev=False, gt4_laps=None, laps=None, on=None):
    """One race on a GT4 track (mapped to GT7 through SUB, or to course code `on` for this race
    only); laps overrides the timed lap count."""
    return dict(gt4=gt4_track + (" (reverse)" if rev else ""), code=on or SUB[gt4_track][1 if rev else 0],
                gt4_laps=gt4_laps, laps=laps)


# AI tyres, from GT4's own race data (S1-S3 = sports hard to soft, R2-R4 = racing hard to soft); every
# event not listed ran sports medium.
AI_TYRES = {
    **dict.fromkeys(("tous_france", "hot_rod", "euro_classic", "1000_miles"), "SPORTS_HARD"),
    **dict.fromkeys(("supercar_festival", "la_festa", "british_lightweight"), "SPORTS_SOFT"),
    **dict.fromkeys(("tuning_gp", "gt_world_championship", "gt_all_stars", "dream_car", "like_the_wind", "all_american",
                     "dtm", "dtm_classic", "all_japan_gt", "clio_trophy"), "RACING_MEDIUM"),
    **dict.fromkeys(("formula_gt", "circuit_tour"), "RACING_SOFT"),
}
# GT7 has standing water and wet tyres, GT4 had neither: racing slicks would be undrivable
AI_TYRE_SURFACE = {"tarmac": "RACING_MEDIUM", "wet": "RAIN_INTERMEDIATE", "dirt": "DIRT", "snow": "SNOW"}


def ai_tyre(key):
    """AI tyre category of a hall event or one-make."""
    return AI_TYRES.get(key, "SPORTS_MEDIUM")


# (tyre wear, fuel use) of the events whose races outlast a set of tyres in GT4; all other events run 1x.
# GT4 wore tyres at one rate everywhere: a set lasted about 77 / 51 / 36 / 25 km on R1 / R2 / R3 / R4 and 60-100 km
# on S1, a tank 140-180 km, and Formula GT's AI stopped about every 50 km. GT7's tyres last about 8 times longer at
# 1x and its tanks 220-300 km. Formula cars are easier on their tyres, so they need less than 8x for the same stints.
WEAR = {"gt_world_championship": (8.0, 2.0), "circuit_tour": (8.0, 2.0), "formula_gt": (5.0, 2.0),
        "1000_miles": (4.0, 2.0)}
# GT7-only championships of 32-42 km a race: racing mediums last about 70% of the distance, so one stop.
ONE_STOP = ("world_touring_car_700", "world_gt_series_800")


def wear(event, km):
    """(tyre wear, fuel use) of a race of `event` over `km` kilometres."""
    if event in ONE_STOP:
        return float(round(300 / (0.7 * km))), 2.0  # racing mediums last about 300 km at 1x
    return WEAR.get(event, (1.0, 1.0))


# AI cars that race with GT7's own upgrades: the biggest turbo it sells for the car (fitted by native/ai_turbo_173.S)
# and these tyres instead of the event's. The GT3 cars of the DTM reach about 775 to 815 PP with them (estimated), a
# few percent slower than its 850 PP touring and GT500 cars.
AI_UPGRADES: dict[str, dict[str, str]] = {
    "dtm": dict.fromkeys(("r8_lms_evo_19", "mercedes_amg_gt3_evo_19", "mercedes_amg_gt_gt3_16",
                          "m6_gt3_walkenhorst_16", "_911_gt3_r_22", "huracan_gt3_15", "r8_lms_15",
                          "m6_gt3_m_power_16", "m3_gt2_11"), "RACING_SOFT"),
}

# GT4's Le Mans field: every one of its cars that GT7 has, plus the CLK-LM for GT4's CLK-GTR and the user's picks
# (962 C, Ford GT LM). The first five fill the grid's remaining places.
AI_LE_MANS = ["_787b_91", "r92cp_92", "sauber_mercedes_c9_89", "xjr9_race_88", "_962c_88", "gt_one_race_99",
              "mclaren_f1_gtr_long_97", "clk_lm_98", "chaparral_2j_race_70", "ford_gt_lm_sp2_04"]

EVENTS: list[dict] = [
    # ---------------------------------------------------------------- Beginner Hall (no licence; Spider & Roadster B)
    ev("sunday_cup", "Sunday Cup", "Beginner Hall", "sunday_cup", 0, T_ROAD_LOW, 95, 5, 8000,
       "a112_abarth_85", gt4_prize="A112 Abarth '79",
       races=[R("Autumn Ring Mini", True, 2),  # GT4: 2 laps; 5 is the user's pick
              R("Beginner Course", False, 4), R("High Speed Ring", False, 2),
              R("Clubman Stage Route 5", True, 2), R("Twin Ring Motegi West", False, 3)],
       ai=["fit_hybrid_14", "twingo_93", "_500_12_lounge_08", "aqua_s_11", "prius_g_09", "swift_sports_07",
           "demio_xd_touring_15", "golf_1_gti_83", "a112_abarth_85",
           "morris_mini_cooper_s_970_65", "abarth_500_09", "_205_gti_88", "civic_si_extra_87",
           "prius_g_09", "swift_sports_07"]),  # the user's pick: nothing faster than the Abarth 500 (413 PP)
    ev("ff_challenge", "FF Challenge", "Beginner Hall", "japanese_ff_450", 0, T_ROAD_LOW, 110, 5, 10000,
       "atenza_sedan_xd_l_15", gt4_prize="Mazda6 Concept",
       races=[R("Midfield Raceway", True, 2, on=RED_BULL_SHORT), R("Suzuka East", False, 3), R("Hong Kong", True, 2),
              R("Grand Valley East", False, 2), R("Twin Ring Motegi East", False, 2)],
       ai=["swift_sports_17", "polo_gti_14", "_208_gti_ps_14", "mito_14_t_sport_09", "ds3_racing_11",
           "clio_rs_220_edc_trophy_15", "golf_gti_14", "fto_gpr_97", "civic_sir2_93", "integra_r_95", "civic_r_98",
           "megane_renaultsport_11", "scirocco_r_10", "avantime_30_v6_bvm6_02", "mini_cooper_s_06"],
       reg=dict(DrivetrainType="FF")),
    ev("fr_challenge", "FR Challenge", "Beginner Hall", "japanese_fr_450", 0, T_ROAD_LOW, 110, 5, 10000,
       "fairlady_z432_69", gt4_prize="Skyline 2000GT-B (S54B) '67",
       races=[R("Seattle", False, 2), R("Tsukuba", False, 3), R("Special Stage Route 5", False, 2),
              R("Laguna Seca", False, 2), R("Motorland", True, 4, on=BRANDS_INDY)],
       ai=["s13_silvia_qs_88", "trueno_gt_apex_83", "roadster_s_15", "s14_silvia_ks_s_94", "_180sx_x_96",
           "rx8_spirit_r_12", "fairlady_z_s_07", "m3_89", "rx7_gtx_90", "supra_30gt_turbo_a_88",
           "s15_silvia_specr_aero_02", "rx7_r_91", "sileighty_xx", "z32_300zx_2seat_tt_89", "z4_30i_03"],
       reg=dict(DrivetrainType="FR")),
    ev("4wd_challenge", "4WD Challenge", "Beginner Hall", "japanese_4wd_600", 0, T_ROAD_LOW, 110, 5, 12000,
       "r32_gtr_nismo_90", gt4_prize="Motor Triathlon Race Car",
       races=[R("Grand Valley East", False, 2), R("Autumn Ring Mini", True, 4), R("Suzuka East", False, 3),
              R("El Capitan", True, 2), R("Fuji 80s/90s", False, 2)],
       ai=["mazda3_x_burgundy_19", "tt_coupe_32_03", "celica_gt_four_94", "impreza_wrx_sti_04", "lancer_evo4_96",
           "wrx_sti_s_14", "gr_yaris_rz_hp_20", "gto_tt_91", "delta_hf_integrale_evo_91", "lancer_evo9_mr_gsr_06",
           "escort_rs_cosworth_92", "impreza_coupe_wrx_sti6_99", "r32_gtr_v2_94", "focus_rs_18",
           "lancer_evo5_gsr_98"],
       reg=dict(DrivetrainType="AWD")),
    ev("mr_challenge", "MR Challenge", "Beginner Hall", "european_sunday_500", 0, T_ROAD_LOW, 115, 5, 12000,
       "_4c_launch_14", gt4_prize="Lotus Esprit Turbo HC '87",
       races=[R("Beginner Course", False, 5, on=BRANDS_INDY), R("Autumn Ring", True, 2), R("New York", True, 2, on=MONZA),
              R("Fuji 80s/90s", False, 2), R("El Capitan", False, 2)],
       ai=["beat_91", "s660_15", "merak_ss_80", "_308_gtb_78", "dino_246gt_69", "pantera_71", "clio_sport_v6_00",
           "alpine_a110_prm_17", "cayman_gt4_16", "nsx_r_92", "_5_turbo_80", "f355_berlinetta_94", "mr2_gts_97",
           "_512bb_76", "nsx_r_02"],
       reg=dict(DrivetrainType="MR")),
    ev("kcar_cup", "Light-Weight K Cup", "Beginner Hall", "k-car", 0, T_KCAR, 85, 5, 8000,
       "sports_800_65", gt4_prize="Ginetta G4 '64",
       note="GT4: cars up to 3,400 mm long. GT7 has few kei cars, so tiny cars under 3.4 m join them.",
       races=[R("Motorland", False, 4), R("Tsukuba", False, 3), R("Beginner Course", False, 7)],
       # slowest first, 276-367 PP stock. The Sunday Cup's prize (A112 Abarth) may enter and wins easily
       # once upgraded, just as in GT4: the user wants it that way.
       ai=["s800_66", "morris_mini_cooper_s_970_65", "n_one_rs_22", "copen_activetop_02", "cappuccino_91",
           "beat_91", "a112_abarth_85", "s660_15"],
       reg=dict(AllowedCars="MAX_3400_MM")),
    ev("spider_roadster", "Spider/Roadster Championship", "Beginner Hall", "european_sunday_450", 1,
       T_ROAD_LOW, 110, 5, 12000, "ford_roadster_1932_xx", gt4_prize="Plymouth Prowler '02",
       races=[R("Twin Ring Motegi East", False, 2, on=GOODWOOD), R("Trial Mountain", True, 2), R("Infineon (sports)", False, 2)],
       ai=["beat_91", "cappuccino_91", "copen_activetop_02", "s660_15", "roadster_89", "roadster_s_15",
           "roadster_nra_22", "z4_30i_03", "corvette_convertible_69", "s2000_99", "caterham_seven_sl_r500_12",
           "z8_01", "sports_800_65", "cobra_67", "mr2_gts_97"],
       reg=dict(AllowedCars="ROADSTERS")),
    ev("sports_truck", "Sports Truck Race", "Beginner Hall", "pickup", 0, T_TRUCK, 100, 5, 10000,
       "f150_svt_raptor_11", gt4_prize="Chevrolet Silverado SST",
       races=[R("Fuji 80s/90s", False, 2), R("Laguna Seca", False, 2), R("Seattle", True, 2, on=BROAD_BEAN)],
       ai=["carry_kc_12", "hiace_van_dx_16", "typ2_t1_sambabus_62", "jimny_sierra_jc_18", "willys_mb_45",
           "land_cruiser_fj40v_74", "unimog_411_62", "rav4_adventure_20", "crv_ehev_ex_b_21",
           "alphard_el_4wd_18", "tundra_trd_pro_19"],
       reg=dict(AllowedCars="TRUCKS")),

    # ---------------------------------------------------------------- Professional Hall
    ev("clubman_cup", "Clubman Cup", "Professional Hall", "japanese_clubman_550", 1, T_ROAD_MID, 120, 6, 15000,
       "mazda3_x_burgundy_19", gt4_prize="Mazdaspeed6 '05",
       races=[R("Apricot Hill", False, 3, on=BRANDS_HATCH), R("Twin Ring Motegi East", False, 3), R("Seoul Central", True, 4),
              R("Clubman Stage Route 5", False, 5), R("Deep Forest", False, 3)],
       ai=["civic_r_97", "integra_r_98", "roadster_nra_22", "rx8_spirit_r_12", "s15_silvia_specr_aero_02", "m3_97",
           "z4_30i_03", "fairlady_z_st_08", "lancer_evo5_gsr_98", "m3_03", "_190e_evo2_91", "mr2_gts_97",
           "celica_gt_four_94", "lancer_evo3_gsr_95", "rx7_gtx_90"]),
    ev("tuning_gp", "Tuning Car Grand Prix", "Professional Hall", "silvia", 2, T_ROAD_MID, 130, 6, 30000,
       "amuse_nismo_380_super_leggera_xx", gt4_prize="Option Stream Z '04",
       note="GT4: tuner cars, no tyre limit. GT7's tuner cars (Amuse, Mine's, NISMO, RE Amemiya, Tommi Makinen, Rocket Bunny) make the list.",
       races=[R("Apricot Hill", True, 3), R("Fuji 80s/90s", False, 3), R("Tokyo R246", False, 2),
              R("El Capitan", True, 3, on=PANORAMA), R("Tsukuba", False, 5)],
       ai=["levin_gt_tuned_xx", "trueno_gt_apex_shigeno_00", "roadster_89_rm", "civic_r_97_rm", "sileighty_xx",
           "rcr_civic_xx", "lancer_evo6_tommi_gsr_scp_00", "datsun_240z_fugu_z_xx", "amemiya_fd3s_rx7_xx",
           "amuse_s2000_gt1_turbo_xx", "mines_r34_n1_base_06", "nismo_r34_gtr_z_05", "nismo400r_95"],
       reg=dict(AllowedCars="TUNERS")),
    ev("na_sport", "Sport Car Race NA", "Professional Hall", "european_fr_550", 1, T_ROAD_MID, 125, 6, 20000,
       "nsx_r_02", gt4_prize="NSX Type-R Concept",
       races=[R("Infineon (sports)", False, 3, on=BARCELONA), R("Apricot Hill", True, 3, on=RED_BULL), R("Twin Ring Motegi Road", False, 3),
              R("Special Stage Route 5", True, 3), R("Trial Mountain", False, 3)],
       ai=["roadster_nra_22", "brz_sti_sport_18", "gr_86_rz_21", "integra_r_98", "civic_r_98", "s2000_99",
           "rx8_spirit_r_12", "m3_03", "nsx_r_92", "fairlady_z_st_08", "z4_30i_03", "cayman_gt4_16", "_911_gt3_01",
           "rc_f_14", "corvette_z06_c5_01"],
       reg=dict(AspirationType="NA")),
    ev("turbo_sport", "Sport Car Race Turbo", "Professional Hall", "turbo", 1, T_ROAD_MID, 125, 6, 20000,
       "falken_turn14_brz_17", gt4_prize="BP Falken RX-7 (D1GP) '03",
       races=[R("Fuji 80s/90s", False, 3), R("Tokyo R246", True, 2, on=YAS_MARINA), R("High Speed Ring", False, 3),
              R("New York", True, 3), R("Midfield Raceway", False, 3)],
       ai=["_180sx_x_96", "s14_ks_aero_96", "rx7_r_91", "supra_30gt_turbo_a_88", "z32_300zx_2seat_tt_89",
           "celica_gt_four_94", "lancer_evo5_gsr_98", "impreza_coupe_wrx_sti6_99", "r32_gtr_v2_94", "supra_rz_97",
           "rx7_spiritr_a_02", "r33_gtr_v_97", "s15_silvia_specr_aero_02", "r34_gtr_v2_nur_02",
           "delta_hf_integrale_evo_91"],
       reg=dict(AspirationType="TURBO")),
    ev("boxer_spirit", "Boxer Spirit", "Professional Hall", "porsche", 1, T_ROAD_MID, 125, 6, 20000,
       "rgt_42_16", gt4_prize="RUF CTR 'Yellow Bird' '87",
       races=[R("Hong Kong", False, 4, on=RED_BULL), R("Infineon (sports)", False, 3, on=VILLENEUVE), R("Deep Forest", True, 3)],
       ai=["brz_s_15", "brz_sti_sport_18", "gr_86_rz_21", "impreza_wrx_sti_04", "wrx_sti_s_14", "impreza_22b_98",
           "_911_carrera_rs_92", "_911_carrera_rs_96", "_911_turbo_81", "_911_gt3_01", "cayman_gt4_16",
           "cayman_gt4_16", "_911_gt3_rs_16", "_911_gt3_rs_16", "impreza_coupe_wrx_sti6_99"],
       reg=dict(AllowedCars="BOXERS")),
    ev("world_classics", "World Classic Car Series", "Professional Hall", "classic_gt", 3, T_HISTORIC, 110, 7, 30000,
       "s_baker_tourer_29", gt4_prize="Daimler Motor Carriage '86 (meme car)",
       note="GT4's 1886 Daimler has no GT7 match; the 1929 Mercedes S Barker Tourer (Daimler-Benz) is the oldest car in GT7.",
       races=[R("Fuji 80s/90s", False, 2), R("El Capitan", True, 2, on=GOODWOOD), R("Nordschleife", False, 1),
              R("Cote d'Azur", False, 2, on=MONZA_OLD), R("Laguna Seca", False, 2)],
       ai=["giulia_sprint_gt_67", "_2000_gt_67", "corvette_coupe_63", "e_type_coupe_62", "mangsta_69",
           "fairlady_z432_69", "camaro_z28_302_69", "mustang_boss_429_69", "_356_a_1500_gs_carrera_gt_ss_56",
           "db5_64", "gt350_65", "kpgc10_skyline_gtr_70", "_300sl_coupe_54", "corvette_c1_58", "s800_66"],
       reg=dict(Year=[-1, 1970])),
    ev("world_compact", "World Compact Car Race", "Professional Hall", "sunday_cup_classic", 3, T_ROAD_LOW, 105, 6,
       20000, "civic_r_97_rm", gt4_prize="Honda S800 RSC Race Car '68",
       races=[R("Seattle", False, 3, on=BRANDS_INDY), R("Tsukuba", False, 5), R("Grand Valley East", True, 4),
              R("Hong Kong", True, 4, on=BROAD_BEAN), R("Twin Ring Motegi East", False, 4)],
       ai=["_500_f_68", "twingo_93", "aqua_s_11", "swift_sports_17", "abarth_500_09", "mini_cooper_s_06",
           "polo_gti_14", "_208_gti_ps_14", "ds3_racing_11", "mito_14_t_sport_09", "civic_si_extra_87",
           "_205_gti_88", "golf_1_gti_83", "copen_activetop_02", "morris_mini_cooper_s_970_65"],
       reg=dict(AllowedCars="MAX_4000_MM")),
    ev("supercar_festival", "Supercar Festival", "Professional Hall", "hypercar", 4, T_ROAD_HIGH, 150, 8, 60000,
       "diablo_gt_00", gt4_prize="Cizeta V16T '94",
       races=[R("Seoul Central", False, 8), R("Fuji 80s/90s", False, 6), R("New York", False, 6, on=ROUTE_X),
              R("Midfield Raceway", True, 6, on=YAS_MARINA), R("Infineon (sports)", False, 6, on=SPA)],
       ai=["nsx_17", "r8_v10_plus_16", "huracan_lp610_4_15", "_458_italia_09", "mp4_12c_10", "_650s_coupe_14",
           "gtr_nismo_17", "viper_gts_13", "corvette_c7_zr1_19", "f12_berlinetta_12", "aventador_lp700_4_11",
           "_911_turbo_s_20", "mercedes_amg_gt_black_20", "murcielago_lp640_09", "ford_gt_06"],
       reg=dict(HorsePower=[500, -1], CarTypes=["ROAD_CAR"])),
    ev("gt_world_championship", "Gran Turismo World Championship", "Professional Hall", "wtc_800", 4, T_GT3, 165,
       12, 90000, "ford_gt_lm_sp2_04", gt4_prize="Ford GT LM Race Car Spec II",
       races=[R("Tokyo R246", False, 10), R("Twin Ring Motegi SS", False, 21), R("Hong Kong", False, 18, on=YAS_MARINA),
              R("Seoul Central", True, 19, on=VILLENEUVE), R("El Capitan", False, 11, on=PANORAMA), R("New York", False, 15),
              R("Opera Paris", True, 18, on=MONZA), R("Suzuka", False, 9), R("Grand Valley", True, 11), R("Sarthe I", False, 4)],
       ai=AI_LE_MANS),

    # ---------------------------------------------------------------- Extreme Hall
    ev("gt_all_stars", "GT All Stars", "Extreme Hall", "gtcup_gt3", 4, T_GT3, 160, 10, 80000,
       "mclaren_f1_gtr_long_97", gt4_prize="McLaren F1 GTR Race Car '97",
       races=[R("High Speed Ring", True, 7), R("Fuji 80s/90s", False, 6), R("Laguna Seca", False, 7),
              R("Autumn Ring", True, 9), R("Test Course", False, 3), R("Grand Valley", True, 6),
              R("Suzuka", False, 5), R("Infineon (stock car)", False, 8), R("Sarthe I", False, 2),
              R("Nordschleife", False, 2)],
       ai=AI_LE_MANS),
    ev("dream_car", "Dream Car Championship", "Extreme Hall", "vgt", 5, T_VGT, 170, 10, 100000,
       "gtr_nismo_gt3_18", gt4_prize="Nissan GT-R Concept LM Race Car",
       races=[R("Opera Paris", False, 7), R("Tokyo R246", True, 4), R("Deep Forest", False, 5),
              R("Seoul Central", True, 7), R("Hong Kong", False, 7, on=VILLENEUVE), R("Test Course", False, 2),
              R("Beginner Course", False, 27), R("Sarthe II", False, 2), R("El Capitan", True, 4, on=SPA),
              R("Cote d'Azur", False, 7)],
       # GT4 ran PD's own LM race cars; of those GT7 has the Ford GT. The rest are PD's race versions of the same or the
       # nearest road car (NSX-R, XJ220, RX-7, RX-8, GT-R, 350Z, Impreza, RSC, Camaro, Zonda).
       ai=["ford_gt_lm_sp2_04", "nsx_gt3m_xx", "f_type_gt3m_xx", "rx_vision_gt3_concept_20",
           "atenza_sedan_gt3m_xx", "gtr_nismo_gt3_18", "gtr_nismo_gt3_13", "wrx_gt3m_xx",
           "gr_supra_racing_concept_18", "corvette_c7_gt3m_xx", "mustang_gt_premium_gt3m_xx",
           "huracan_gt3_15"]),
    ev("like_the_wind", "Like the Wind", "Extreme Hall", "vgt", 5, T_ROAD_HIGH, 320, 12, 150000,
       "srt_st_vision_gt_35", gt4_prize="Volkswagen W12 Nardo Concept",
       folder="dream_car", note="One race; shares the Dream Car folder.",
       races=[R("Test Course", False, 5)],
       ai=AI_LE_MANS),
    ev("pd_cup", "Polyphony Digital Cup", "Extreme Hall", "x2019", 5, T_ROAD_HIGH, 140, 10, 90000,
       "amuse_s2000_gt1_turbo_xx", gt4_prize="Opera Performance S2000 '04",
       races=[R("Twin Ring Motegi Road", False, 6), R("Seattle", True, 7), R("Infineon (stock car)", False, 8),
              R("Tokyo R246", True, 5, on=ROUTE_X), R("Fuji 2005", False, 6), R("Motorland", True, 19, on=INTERLAGOS), R("Sarthe I", False, 2),
              R("El Capitan", True, 6, on=PANORAMA), R("Suzuka", False, 5), R("Nordschleife", False, 2)],
       ai=["s2000_99", "nsx_r_02", "r34_gtr_v2_nur_02", "impreza_22b_98", "supra_rz_97", "rx7_spiritr_a_02",
           "_911_gt3_rs_16", "mercedes_amg_gt_r_17", "lfa_10", "gtr_nismo_17", "nsx_17", "_458_italia_09",
           "viper_gts_13", "corvette_c7_zr1_19", "m3_03"]),
    ev("formula_gt", "Formula GT World Championship", "Extreme Hall", "superformula", 5, T_FORMULA, 185, 22,
       150000, "mp4_4_88", gt4_prize="(part 1 has no GT4 prize: McLaren MP4/4, a GT7 F1 car, keeps it a car book)",
       prize2="sauber_mercedes_c9_89", gt4_prize2="Sauber Mercedes C9 Race Car '89", book_split=8,
       races=[R("Tokyo R246", False, 60, on=YAS_MARINA), R("Twin Ring Motegi SS", False, 127), R("New York", False, 74, on=VILLENEUVE),
              R("High Speed Ring", False, 77), R("Grand Valley", False, 62), R("Sarthe I", False, 23),
              R("Cote d'Azur", False, 78, on=MONZA), R("Seoul Central", False, 113, on=INTERLAGOS), R("Infineon (sports)", False, 76, on=RED_BULL),
              R("Laguna Seca", False, 85), R("Twin Ring Motegi Road", False, 64), R("Nordschleife", False, 15),
              R("El Capitan", False, 64, on=SPA), R("Fuji 2005", False, 67), R("Suzuka", False, 53)],
       # only Formula 1 cars, as in GT4 (its whole grid was the Formula Gran Turismo); the entry list stays wider
       ai=["f1500t_a_xx", "f3500_a_xx", "f3500_b_xx"],
       reg=dict(AllowedCars="FORMULA")),
    ev("circuit_tour", "Real Circuit Tour", "Extreme Hall", "wtc_700", 4, T_GR4, 150, 12, 80000,
       "gtr_17_sc", gt4_prize="Nissan Skyline Coupe Pace Car",
       races=[R("Suzuka", False, 6), R("Twin Ring Motegi Road", False, 8), R("Tsukuba", False, 15),
              R("Laguna Seca", False, 10), R("Infineon (sports)", False, 9, on=INTERLAGOS), R("Fuji 2005", False, 8),
              R("Sarthe I", False, 3), R("Nordschleife", False, 2)],
       ai=AI_LE_MANS),
    ev("premium_lounge", "Premium Sports Lounge", "Extreme Hall", "clubman_plus", 3, T_ROAD_HIGH, 140, 7, 50000,
       "ford_gt_06", gt4_prize="Ford GT '05",
       races=[R("Cote d'Azur", False, 4), R("Opera Paris", False, 5, on=DAYTONA), R("Hong Kong", True, 5, on=YAS_MARINA),
              R("High Speed Ring", True, 4), R("New York", True, 3)],
       ai=["_911_gt3_08", "_458_italia_09", "f430_f1_06", "gallardo_lp560_4_08", "r8_07", "mp4_12c_10", "db11_16",
           "f_type_r_coupe_14", "sls_amg_10", "mercedes_amg_gt_s_14", "v8_vantage_s_15", "huracan_lp610_4_15",
           "gran_turismo_s_08", "_8c_competizione_08", "ford_gt_06"],
       reg=dict(CarTypes=["ROAD_CAR"])),

    # ---------------------------------------------------------------- American Hall
    ev("all_american", "All American Championship", "American Hall", "american_clubman_700", 2, T_ROAD_MID, 130, 7,
       30000, "corvette_c1_58", gt4_prize="Chevrolet Corvette C1 '54",
       races=[R("Seattle", False, 5), R("Infineon (sports)", False, 5, on=ROAD_ATLANTA), R("New York", False, 4),
              R("El Capitan", True, 4, on=BROAD_BEAN), R("Laguna Seca", False, 5)],
       ai=["ford_gt_lm_sp2_04", "corvette_c7_gt3m_xx", "viper_gt3_r_15", "ford_gt_race_chip_ganassi_18",
           "mustang_gt_premium_gt3m_xx", "chaparral_2j_race_70", "gt40_mk4_race_67", "camaro_z28_race_xx",
           "corvette_c7_gt4m_xx", "viper_gts_gt4m_xx"],
       reg=dict(Countries=["us"])),
    ev("stars_stripes", "Stars and Stripes", "American Hall", "american_sunday_600", 3, T_ROAD_MID, 135, 6, 35000,
       "corvette_c7_gt3m_xx", gt4_prize="Chevrolet Camaro LM Race Car",
       races=[R("Laguna Seca", False, 3), R("Seattle", False, 3), R("Infineon (stock car)", False, 4, on=BROAD_BEAN)],
       ai=["corvette_zr1_09", "viper_gts_13", "shelby_gt350r_16", "camaro_zl1_1le_18", "corvette_c7_zr1_19",
           "challenger_srt_demon_18", "charger_srt_hellcat_15", "ford_gt_06", "ford_gt_17",
           "corvette_c8_stingray_20", "viper_srt10_coupe_06", "mustang_gt_premium_fastback_15", "corvette_z06_c5_01",
           "corvette_zr1_90", "viper_gts_02"],
       reg=dict(Countries=["us"], CarTypes=["ROAD_CAR"])),
    ev("hot_rod", "Hot Rod Competition", "American Hall", "american_fr_550", 2, T_ROAD_MID, 120, 6, 25000,
       "chevelle_ss_454_ls6_70", gt4_prize="Chevrolet Chevelle SS 454 '70",
       note="GT7's American customs (Roadster Shop, CHC, Eckert's, Greening, Bruce Levens) join the muscle cars.",
       races=[R("New York", True, 3, on=NORTHERN_ISLE), R("Laguna Seca", False, 3), R("El Capitan", False, 3, on=BIG_WILLOW)],
       ai=["ford_roadster_1932_xx", "chc_67_chevy_nova_xx", "roadster_shop_rampage_xx", "gac_maverick_71_xx",
           "eckert_mustang_mach_40_xx", "bruce_levens_ford_gt51_coupe_xx", "camaro_z28_302_69",
           "mustang_boss_429_69", "charger_rt_426_hemi_68", "challenger_rt_70", "pontiac_gto_judge_69",
           "coronet_superbee_383_70", "mustang_mach1_71", "viper_gts_02", "viper_srt10_coupe_06"],
       reg=dict(Countries=["us"])),
    ev("muscle_car", "Muscle Car Competition", "American Hall", "kart", 1, T_ROAD_LOW, 115, 5, 15000,
       "roadrunner_superbird_70", gt4_prize="Plymouth Superbird '70",
       races=[R("New York", False, 2, on=NORTHERN_ISLE), R("Infineon (sports)", False, 2, on=ROAD_ATLANTA), R("Seattle", False, 2)],
       ai=["mustang_mach1_71", "coronet_superbee_383_70", "firebird_transam_78", "corvette_l46_350_69",
           "corvette_convertible_69", "camaro_z28_302_69", "pontiac_gto_judge_69", "charger_rt_426_hemi_68",
           "challenger_rt_70", "mustang_boss_429_69", "gt350_65", "corvette_coupe_63", "chevelle_ss_454_ls6_70",
           "cobra_67", "roadrunner_superbird_70"],
       reg=dict(Countries=["us"], Year=[-1, 1980])),

    # ---------------------------------------------------------------- European Hall
    ev("pan_euro", "Pan-European Championship", "European Hall", "european_clubman_600", 3, T_GT3, 150, 10, 60000,
       "xj220_gt_road_92", gt4_prize="Jaguar XJ220 LM Race Car",
       races=[R("Opera Paris", False, 6), R("Grand Valley", False, 5), R("Sarthe I", False, 2),
              R("Cote d'Azur", False, 6, on=SPA), R("Nordschleife", False, 2)],
       ai=["m5_05", "tuscan_speed6_00", "xj220_gt_road_92", "slr_mclaren_19wheel_09", "v8_vantage_s_15", "db11_16",
           "one_77_11", "m3_03", "sls_amg_10", "mercedes_amg_c63_s_15", "r8_07", "diablo_gt_00", "ctr3_07",
           "murcielago_lp640_09", "f_type_r_coupe_14"],
       reg=dict(Countries=EURO)),
    ev("british_gt", "British GT Car Cup", "European Hall", "wtc_600", 4, T_GT3, 150, 8, 60000,
       "e_type_coupe_62", gt4_prize="Jaguar E-Type Coupe '61",
       races=[R("Grand Valley", False, 3), R("Fuji 80s/90s", False, 3), R("El Capitan", False, 3, on=GOODWOOD),
              R("Infineon (sports)", False, 3, on=BRANDS_HATCH), R("Midfield Raceway", True, 3, on=SPA)],
       ai=["tuscan_speed6_00", "xj220_gt_road_92", "v8_vantage_s_15", "db11_16", "one_77_11", "vantage_18",
           "f_type_r_coupe_14", "mp4_12c_10", "_650s_coupe_14"],
       reg=dict(Countries=["gb"])),
    ev("british_lightweight", "British Lightweight Car Race", "European Hall", "radical", 1, T_ROAD_LOW, 115, 5,
       15000, "tuscan_speed6_00", gt4_prize="Lotus Europa Special '71",
       note="GT7 has no Lotus, so a TVR stands in for the prize; the Caterham Seven is the Lotus Seven's heir. Few British cars weigh under 1,000 kg in GT7, so the classic Mini joins them.",
       races=[R("Autumn Ring", False, 2), R("Apricot Hill", True, 2, on=BRANDS_HATCH), R("Special Stage Route 5", False, 2, on=GOODWOOD)],
       ai=["morris_mini_cooper_s_970_65", "caterham_seven_sl_r500_12", "mono_16", "sr3_sl_13"],
       reg=dict(AllowedCars="BRIT_LIGHT", Weight=[-1, 1000])),
    ev("dtm", "Deutsche Tourenwagen Masters", "European Hall", "gtcup_gt4", 4, T_GR4, 145, 10, 70000,
       "clk_lm_98", gt4_prize="Mercedes CLK-GTR Race Car '98",
       races=[R("Opera Paris", False, 6, on=RED_BULL), R("Midfield Raceway", False, 6, on=BRANDS_INDY), R("High Speed Ring", True, 5),
              R("Nordschleife", False, 1), R("Fuji 2005", False, 5)],
       # the DTM's own car and the Super GT cars that raced against it in 2019, with the GT3 cars it runs today, upgraded (AI_UPGRADES);
       # the old ones have dtm_classic (the user's split)
       ai=["rs_5_dtm_19", "motul_autech_gtr_16", "raybrig_nsx_concept_gt_16", "au_toms_rc_f_16", "r8_lms_evo_19",
           "mercedes_amg_gt3_evo_19", "mercedes_amg_gt_gt3_16", "m6_gt3_walkenhorst_16", "_911_gt3_r_22",
           "huracan_gt3_15", "r8_lms_15", "m6_gt3_m_power_16", "m3_gt2_11", "rs_5_dtm_19", "rs_5_dtm_19"],
       reg=dict(AllowedCars="DTM")),
    ev("la_festa", "La Festa Italiano", "European Hall", "la_festa_cavallino", 3, T_ROAD_MID, 135, 6, 35000,
       "_155_v6ti_dtm_93", gt4_prize="Alfa Romeo 155 2.5 V6 TI '93",
       races=[R("Autumn Ring", True, 2), R("Cote d'Azur", False, 2, on=MONZA), R("Infineon (sports)", False, 2, on=SARDEGNA_A)],
       ai=["abarth_595_ss_70", "giulia_sprint_gt_67", "_4c_launch_14", "giulia_gta_20", "mc20_22",
           "gran_turismo_s_08", "_8c_competizione_08", "delta_hf_integrale_evo_91", "_458_italia_09",
           "f430_f1_06", "huracan_lp610_4_15", "gallardo_lp560_4_08", "f8_tributo_19", "_296_gtb_22",
           "testarossa_91"],
       reg=dict(Countries=["it"], CarTypes=["ROAD_CAR"])),
    ev("euro_classic", "Europe Classic Car League", "European Hall", "historic", 3, T_HISTORIC, 110, 7, 30000,
       "unimog_411_62", gt4_prize="Benz Patent Motorwagen '86 (meme car)",
       note="The Benz Motorwagen isn't in GT7; the Mercedes-Benz Unimog is its fellow slow Benz meme.",
       races=[R("Nordschleife", False, 1), R("Fuji 80s/90s", False, 2), R("Opera Paris", True, 2, on=SPA),
              R("Suzuka", False, 1), R("Deep Forest", True, 2)],
       ai=["volkswagen_1200_66", "_500_f_68", "morris_mini_cooper_s_970_65", "ds_21_pallas_70",
           "giulia_sprint_gt_67", "r8_gordini_rally_66", "_356_a_1500_gs_carrera_56", "mangsta_69",
           "e_type_coupe_62", "db5_64", "_300sl_coupe_54", "_500_modial_pf_coupe_54", "_250_gt_berlinetta_swb_61",
           "miura_p400_proto_67", "_356_a_1500_gs_carrera_gt_ss_56"],
       reg=dict(Countries=EURO, Year=[-1, 1970])),
    ev("euro_hot_hatch", "Euro Hot Hatch League", "European Hall", "world_rally2", 3, T_ROAD_LOW, 115, 6, 25000,
       "_240_se_estate_93", gt4_prize="Volvo 240 GLT Estate '88",
       races=[R("Twin Ring Motegi East", False, 3, on=BRANDS_INDY), R("Opera Paris", False, 4), R("Trial Mountain", True, 3),
              R("Suzuka East", False, 5), R("Special Stage Route 5", True, 3, on=RED_BULL_SHORT)],
       ai=["golf_1_gti_83", "_205_gti_88", "mini_cooper_s_06", "abarth_500_09", "polo_gti_14", "_208_gti_ps_14",
           "ds3_racing_11", "mito_14_t_sport_09", "clio_rs_220_edc_trophy_16", "focus_st_15", "golf_gti_14",
           "megane_renaultsport_11", "scirocco_r_10", "_5_turbo_80", "clio_sport_v6_00"],
       reg=dict(AllowedCars="HOT_HATCH")),
    ev("tous_france", "Tous France Championship", "European Hall", "gr1_prototype", 2, T_ROAD_MID, 120, 6, 25000,
       "_2cv_6_c_86", gt4_prize="Citroen 2CV Type A '54",
       races=[R("Opera Paris", False, 4), R("Sarthe I", False, 1), R("Special Stage Route 5", False, 3, on=VILLENEUVE),
              R("Grand Valley", True, 3), R("Cote d'Azur", False, 3)],
       ai=["twingo_93", "_4_gtl_85", "bx_19_trs_87", "ds_21_pallas_70", "_205_gti_88", "_208_gti_ps_14",
           "ds3_racing_11", "clio_rs_220_edc_trophy_16", "megane_renaultsport_11", "rcz_gt_line_15",
           "clio_sport_v6_00", "alpine_a110_1600s_68", "alpine_a110_prm_17", "_5_turbo_80", "avantime_30_v6_bvm6_02"],
       reg=dict(Countries=["fr"], CarTypes=["ROAD_CAR"])),
    ev("1000_miles", "1000 Miles!", "European Hall", "ferrari_circuit_challenge", 0, T_HISTORIC, 115, 25, 120000,
       "dino_246gt_69", gt4_prize="Alfa Romeo Giulia Sprint Speciale '63 (Dino 246 GT instead: the races are GT4's full length)",
       races=[R("Nordschleife", False, 25), R("Opera Paris", False, 95, on=MONZA_OLD), R("Cote d'Azur", False, 99, on=SARDEGNA_A),
              R("Sarthe II", False, 35)],
       ai=["_500_modial_pf_coupe_54", "_356_a_1500_gs_carrera_gt_ss_56", "_300sl_coupe_54", "e_type_coupe_62",
           "db5_64", "_250_gt_berlinetta_swb_61", "fairlady_z432_69", "corvette_coupe_63", "_2000_gt_67",
           "kpgc10_skyline_gtr_70", "abarth_1500_biposto_bertone_52", "giulia_sprint_gt_67", "_500_f_68", "s800_66",
           "sports_800_65"],
       reg=dict(Year=[-1, 1970], CarTypes=["ROAD_CAR"])),
    ev("schwarzwald_a", "Schwarzwald Liga A", "European Hall", "schwarzwald", 2, T_ROAD_MID, 125, 6, 25000,
       "m3_gt2_11", gt4_prize="BMW M3 GTR Race Car '01",
       races=[R("Trial Mountain", False, 3), R("Opera Paris", True, 4, on=ALSACE), R("Autumn Ring", False, 4)],
       ai=["golf_gti_14", "z4_30i_03", "m3_89", "m3_sport_evo_89", "_190e_evo2_91", "tts_coupe_09", "tt_coupe_32_03",
           "m3_97", "scirocco_r_10", "a45_amg_4m_13", "_911_carrera_rs_73", "tts_coupe_14", "bmw_30_csl_73",
           "_911_carrera_rs_92", "m3_03"],
       reg=dict(Countries=["de"], HorsePower=[200, 300])),
    ev("schwarzwald_b", "Schwarzwald Liga B", "European Hall", "schwarzwald", 3, T_ROAD_MID, 135, 7, 40000,
       "rs_5_dtm_19", gt4_prize="Mercedes 190E 2.5-16 Evo II DTM '92", folder="schwarzwald_a",
       note="Shares the Schwarzwald folder with Liga A (one league, two divisions).",
       races=[R("Nordschleife", False, 1), R("Tokyo R246", False, 2, on=SPA), R("Fuji 80s/90s", False, 3),
              R("High Speed Ring", True, 3), R("Suzuka", False, 2)],
       ai=["m3_03", "m3_coupe_07", "m4_14", "m2_comp_18", "m5_05", "_911_gt3_01", "_911_gt3_08", "cayman_gt4_16",
           "mercedes_amg_c63_s_15", "mercedes_amg_gt_s_14", "r8_07", "sls_amg_10", "_911_turbo_s_20",
           "r8_v10_plus_16", "mercedes_amg_gt_r_17"],
       reg=dict(Countries=["de"], HorsePower=[300, -1])),

    # ---------------------------------------------------------------- Japanese Hall
    ev("japan_championship", "Japan Championship", "Japanese Hall", "nissan_gtr", 2, T_ROAD_MID, 130, 7, 30000,
       "xanavi_nismo_gtr_08", gt4_prize="Nissan Fairlady Z Concept LM Race Car",
       races=[R("Fuji 80s/90s", False, 5), R("Tsukuba", False, 10), R("Tokyo R246", True, 5),
              R("Twin Ring Motegi Road", False, 4, on=SUGO), R("Suzuka", False, 4)],
       ai=["fairlady_z_st_08", "rx7_spiritr_a_02", "s2000_99", "supra_rz_20", "lancer_evo_final_15", "wrx_sti_s_14",
           "rc_f_14", "z_sport_22", "gtr_17", "nsx_17", "nsx_r_02", "r33_gtr_v_97", "supra_rz_97",
           "impreza_wrx_sti_04", "z32_300zx_2seat_tt_89"],
       reg=dict(Countries=["jp"])),
    ev("all_japan_gt", "All Japan GT Championship", "Japanese Hall", "wtc_900", 4, T_GT3, 165, 12, 90000,
       "motul_autech_gtr_16", gt4_prize="Motul Pitwork Z (JGTC) '04",
       races=[R("Tokyo R246", False, 5), R("Suzuka East", False, 12), R("Seoul Central", False, 10, on=SUGO),
              R("Fuji 80s/90s", False, 6), R("Twin Ring Motegi SS", False, 12), R("Laguna Seca", False, 7),
              R("Hong Kong", False, 9), R("Twin Ring Motegi Road", False, 6), R("Fuji 2005", False, 6),
              R("Suzuka", False, 5)],
       ai=["castrol_toms_supra_97", "penzoil_gtr_99", "castrol_nsx_00", "xanavi_nismo_gtr_08",
           "petronas_toms_sc430_08", "epson_nsx_08", "motul_autech_gtr_16", "raybrig_nsx_concept_gt_16",
           "au_toms_rc_f_16"],  # GT500 only, as in GT4
       reg=dict(Countries=["jp"])),
    ev("70s_classics", "Japanese 70's Classics", "Japanese Hall", "neoclassic", 1, T_HISTORIC, 110, 5, 15000,
       "kpgc10_skyline_gtr_70", gt4_prize="Nissan Skyline 2000GT-R (KPGC10) '70",
       note="GT7 has few Japanese 1970s road cars, so the field repeats them.",
       races=[R("Fuji 80s/90s", False, 2), R("Autumn Ring Mini", True, 4), R("Tsukuba", False, 3),
              R("Motorland", True, 4, on=MIYABI), R("Trial Mountain", False, 2)],
       ai=["land_cruiser_fj40v_74", "fairlady_240zg_71", "kpgc110_skyline_gtr_73", "kpgc10_skyline_gtr_70",
           "rx500_70"],
       reg=dict(Countries=["jp"], Year=[1970, 1979], CarTypes=["ROAD_CAR"])),
    ev("80s_festival", "Japanese 80's Festival", "Japanese Hall", "evolution_meeting", 2, T_ROAD_LOW, 115, 6,
       20000, "levin_gt_tuned_xx", gt4_prize="Mitsubishi HSR-II Concept '89",
       races=[R("El Capitan", False, 3, on=SUGO), R("Clubman Stage Route 5", True, 5), R("Tsukuba", False, 5),
              R("Apricot Hill", True, 3), R("Suzuka", False, 2)],
       ai=["trueno_gt_apex_83", "levin_gt_apex_83", "civic_si_extra_87", "s13_silvia_qs_88", "roadster_89",
           "r31_skyline_gtsr_87", "supra_30gt_turbo_a_88", "z32_300zx_2seat_tt_89"],
       reg=dict(Countries=["jp"], Year=[1980, 1989], CarTypes=["ROAD_CAR"])),
    ev("90s_challenge", "Japanese 90's Challenge", "Japanese Hall", "hypercar1", 2, T_ROAD_MID, 125, 6, 25000,
       "nismo400r_95", gt4_prize="NISMO 400R '96",
       races=[R("Apricot Hill", False, 3), R("Grand Valley East", True, 4), R("Twin Ring Motegi East", False, 3, on=SUGO),
              R("Special Stage Route 5", True, 3), R("Fuji 80s/90s", False, 3)],
       ai=["rx7_gtx_90", "civic_sir2_93", "integra_r_95", "_180sx_x_96", "rx7_r_91", "nsx_r_92", "gto_tt_91",
           "celica_gt_four_94", "lancer_evo3_gsr_95", "r32_gtr_v2_94", "supra_rz_97", "r33_gtr_v_97",
           "impreza_22b_98", "fto_gpr_97", "mr2_gts_97"],
       reg=dict(Countries=["jp"], Year=[1990, 1999], CarTypes=["ROAD_CAR"])),
    ev("japanese_compact", "Japanese Compact Car Cup", "Japanese Hall", "jimny", 1, T_ROAD_LOW, 95, 5, 10000,
       "carry_kc_12", gt4_prize="Honda Life Step Van '72 (meme car)",
       note="The Life Step Van is a kei van; the Suzuki Carry kei truck is GT7's closest meme.",
       races=[R("Twin Ring Motegi East", False, 2), R("Autumn Ring Mini", True, 4), R("Tsukuba", False, 3),
              R("Deep Forest", True, 2), R("Suzuka East", False, 3)],
       ai=["beat_91", "cappuccino_91", "copen_activetop_02", "s660_15", "n_one_rs_22", "jimny_xc_18", "aqua_s_11",
           "fit_hybrid_14", "swift_sports_07", "swift_sports_17", "demio_xd_touring_15", "jimny_sierra_jc_18",
           "sports_800_65", "civic_si_extra_87", "trueno_gt_apex_83"],
       reg=dict(Countries=["jp"], AllowedCars="JP_MAX_4000_MM")),
]

# Special Conditions: one book per GT4 event, its Easy / Normal / Hard tiers each run forward and in
# reverse (Tsukuba Wet: one race per tier). Easy pays the Easy prize, etc.; the book pays all three. The most
# valuable car goes to Hard, as in GT4. metres: length of GT4's track, for races of GT4's distance.
AI_RALLY_ROAD = ["impreza_wrx_sti_04", "lancer_evo9_mr_gsr_06", "delta_hf_integrale_evo_91", "celica_gt_four_94",
                 "escort_rs_cosworth_92", "gr_yaris_rz_hp_20", "lancer_evo5_gsr_98", "impreza_coupe_wrx_sti6_99",
                 "focus_rs_18", "wrx_sti_s_14", "gr_corolla_morizo_22", "lancer_evo4_96"]
AI_GRB = ["wrx_gtbm_xx", "lancer_evo_final_gtbm_xx", "toyota_86_gtbm_xx", "focus_st_gtbm_xx",
          "mustang_gt_premium_gtbm_xx", "genesis_coupe_gtbm_xx", "gtr_nismo_gtbm_xx", "nsx_gtbm_xx", "rcz_gtbm_xx",
          "atenza_sedan_gt4m_xx"]
AI_WRC = ["delta_hf_integrale_wrc_92", "celica_wrc_95", "impreza_wrc_98", "_205_t16_wrc_ev2_86",
          "quattro_s1_pikespeak_87", "wrx_sti_man_tt_16", "wrx_gtbm_xx", "lancer_evo_final_gtbm_xx",
          "gtr_nismo_gtbm_xx", "nsx_gtbm_xx", "toyota_86_gtbm_xx", "focus_st_gtbm_xx"]
AI_SNOW_ROAD = ["jimny_sierra_jc_18", "rav4_adventure_20", "tt_coupe_32_03", "celica_gt_four_94",
                "impreza_wrx_sti_04", "lancer_evo4_96", "wrx_sti_s_14", "gr_yaris_rz_hp_20",
                "delta_hf_integrale_evo_91", "lancer_evo9_mr_gsr_06", "focus_rs_18", "gr_corolla_morizo_22"]
AI_WET_EASY = ["roadster_nra_22", "gr_86_rz_21", "civic_r_22", "rx8_spirit_r_12", "brz_sti_sport_18", "s2000_99",
               "integra_r_98", "fairlady_z_st_08", "m3_03", "rx7_spiritr_a_02", "golf_gti_14", "megane_renaultsport_11"]
AI_GR4 = ["gr_supra_nur_gt4m_xx", "cayman_gt4_clubsport_16", "m4_gt4m_xx", "_458_italia_gt4m_xx", "gtr_gt4m_xx",
          "nsx_gt4m_xx", "rc_f_gt4m_xx", "corvette_c7_gt4m_xx", "mustang_gt_premium_gt4m_xx", "_4c_gt4m_xx",
          "megane_renaultsport_gt4m_xx", "scirocco_gt4m_xx"]
AI_GT3 = ["_911_rsr_17", "_458_italia_gt3_13", "r8_lms_15", "mercedes_amg_gt_gt3_16", "gtr_nismo_gt3_18",
          "nsx_gt3m_xx", "viper_gt3_r_15", "m6_gt3_m_power_16", "_650s_gt3_15", "huracan_gt3_15",
          "rc_f_gt3_proto_16", "gr_supra_racing_concept_18"]


def sp(key, name, logo, surface, fwd, rev, prizes, gt4_prizes, metres, p1s=(8000, 15000, 30000)):
    return dict(key=key, name=name, logo=logo, surface=surface, fwd=fwd, rev=rev, prizes=prizes,
                gt4_prizes=gt4_prizes, p1s=p1s, metres=metres)


SPECIALS: list[dict] = [
    sp("umbria", "Citta di Aria (Umbria Rally)", "world_rally", "tarmac", 843, 838,
       ["delta_hf_integrale_evo_91", "delta_hf_integrale_wrc_92", "nissan_vision_gt_14_tms2015"],
       ["Cadillac CIEN Concept", "Lancia Delta HF Integrale Rally Car '92", "Lancia Delta S4 Rally Car '85"], metres=3400),
    sp("capri", "Costa di Amalfi (Capri Rally)", "world_rally", "tarmac", 841, 839,
       ["toyota_86_gtbm_xx", "wrx_gtbm_xx", "focus_st_gtbm_xx"],
       ["Toyota RSC Rally Raid Car", "Subaru Impreza Rally Car Prototype '01", "Ford RS200 Rally Car '85"], metres=4020),
    sp("george_v", "George V Paris Rally", "world_rally", "tarmac", 827, 828,
       ["_5_turbo_80", "rcz_gtbm_xx", "_205_t16_wrc_ev2_86"],
       ["Alpine A310 1600VE '73", "Renault 5 Maxi Turbo Rally Car '85", "Peugeot 205 Turbo 16 Evo 2 Rally Car '86"], metres=2490),
    sp("tsukuba_wet", "Tsukuba Wet", "world_rally", "wet", 471, None,
       ["rx8_spirit_r_12", "atenza_sedan_gt4m_xx", "ford_gt_17"],
       ["Mazda RX-8 Concept (Type-I) '01", "Mazda6 Touring Car", "Ford GT LM Spec II Test Car"], metres=2040),
    sp("grand_canyon", "Grand Canyon Rally", "gtcup_dirt", "dirt", 353, 443,
       ["sierra_cosworth_rs500_87", "lancer_evo_final_gtbm_xx", "quattro_s1_pikespeak_87"],
       ["Ford RS200 '84", "Mitsubishi CZ-3 Tarmac Rally Car", "Mitsubishi Starion 4WD Rally Car '84"], metres=3540),
    sp("swiss_alps", "Swiss Alps Rally", "gtcup_dirt", "dirt", 453, 599,
       ["s13_silvia_qs_88", "celica_wrc_95", "_911_sc_rally_xx"],
       ["Mitsubishi CZ-3 Tarmac '02", "Toyota Celica GT-Four Rally Car (ST205) '95", "Nissan Silvia 240RS Rally Car '85"], metres=3310),
    sp("tahiti", "Tahiti Maze Rally", "gtcup_dirt", "dirt", 372, 600,
       ["clio_sport_v6_00", "mustang_gt_premium_gtbm_xx", "mitsubishi_vision_gt_14"],
       ["Renault 5 Turbo '80", "Ford Escort Rally Car '98", "Mitsubishi Pajero Rally Raid Car '85"], metres=3600),
    sp("yosemite_1", "Cathedral Rocks Trail I (Yosemite)", "gtcup_dirt", "dirt", 1265, 1265,
       ["jimny_sierra_jc_18", "impreza_wrc_98", "suzuki_vision_gt_21"],
       ["Land Rover Range Stormer Concept '04", "Subaru Impreza Rally Car '99", "Suzuki Escudo Dirt Trial Car '98"], metres=3520),
    sp("yosemite_2", "Cathedral Rocks Trail II (Yosemite)", "gtcup_dirt", "dirt", 600, 599,
       ["tundra_trd_pro_19", "genesis_coupe_gtbm_xx", "honda_2_4_xx"],
       ["Honda HCD6 Concept", "Toyota Celica GT-Four Rally Car (ST185) '93", "Mitsubishi Pajero Evolution Rally Raid Car '03"], metres=1930),
    sp("whistler", "Ice Arena (Whistler)", "gtcup_dirt", "snow", 1308, 1317,
       ["gr_yaris_rz_hp_20", "gtr_nismo_gtbm_xx", "datsun_240z_fugu_z_xx"],
       ["Toyota RSC '01", "Mitsubishi Lancer Evolution IV Rally Car '97", "Nissan Bluebird Rally Car (510) '69"], metres=1040),
    sp("chamonix", "Chamonix", "gtcup_dirt", "snow", 1309, 1318,
       ["stratos_73", "nsx_gtbm_xx", "infiniti_vision_gt_14"],
       ["Infiniti FX45 Concept '02", "Subaru Impreza Rally Car '01", "Lancia Stratos Rally Car '77"], metres=3220),
]

# Allowed-car lists for GT4 restrictions GT7 has no rule for.
ALLOWED: dict[str, list[str]] = {
    "ROADSTERS": ["mr2_gts_97", "roadster_89", "roadster_89_rm", "roadster_s_15", "roadster_nra_22", "msr_roadster_12r_25",
                  "s2000_99", "z4_30i_03", "z8_01", "copen_activetop_02", "cappuccino_91", "beat_91", "s660_15",
                  "caterham_seven_sl_r500_12", "corvette_convertible_69", "ford_roadster_1932_xx", "cobra_67",
                  "sports_800_65", "mono_16", "sr3_sl_13", "x_bow_r_12", "a6gcs_spyder_54",
                  "abarth_1500_biposto_bertone_52", "xnr_ghia_roadster_60", "_918_spyder_13",
                  "_356_a_1500_gs_carrera_56", "_356_a_1500_gs_carrera_gt_ss_56", "spyder_550_1500rs_55",
                  "db3s_53", "d_type_54", "xj13_66", "corvette_c1_58", "corvette_racer_concept_59",
                  "s_baker_tourer_29", "honda_2_4_xx", "amuse_s2000_gt1_turbo_xx", "daihatsu_vision_gt_17",
                  "vw3_vision_gt_14", "jaguar_vision_gt_speedster_21", "porsche_vision_gt_spyder_22"],
    "TRUCKS": ["carry_kc_12", "hiace_van_dx_16", "typ2_t1_sambabus_62", "jimny_sierra_jc_18", "jimny_xc_18",
               "willys_mb_45", "land_cruiser_fj40v_74", "unimog_411_62", "rav4_adventure_20", "crv_ehev_ex_b_21",
               "alphard_el_4wd_18", "tundra_trd_pro_19", "f150_svt_raptor_11", "urus_18", "step_wgn_spada_pl_23",
               "kangoo_01",
               "cx30_x_s_21", "c_hr_s_18", "qashqai_tekna_190_e_22", "_2008_allure_21", "captur_s_21",
               "espace_f1_95", "ambulance_himedic_21"],
    "TUNERS": ["levin_gt_tuned_xx", "trueno_gt_apex_shigeno_00", "roadster_89_rm", "civic_r_97_rm", "sileighty_xx",
               "rcr_civic_xx", "lancer_evo6_tommi_gsr_scp_00", "datsun_240z_fugu_z_xx", "amemiya_fd3s_rx7_xx",
               "amuse_s2000_gt1_turbo_xx", "amuse_nismo_380_super_leggera_xx", "mines_r34_n1_base_06",
               "nismo_r34_gtr_z_05", "nismo400r_95", "s_fr_racing_16",
               "toyota_86_grmn_16", "camaro_z28_race_xx", "chc_67_chevy_nova_xx", "eckert_mustang_mach_40_xx",
               "gac_maverick_71_xx", "roadster_shop_rampage_xx", "bruce_levens_ford_gt51_coupe_xx", "rgt_42_16",
               "ctr3_07", "dmc12_stage2_04", "falken_turn14_brz_17", "gr_86_drift_24"],
    "BOXERS": ["volkswagen_1200_66", "typ2_t1_sambabus_62", "brz_s_15", "brz_s_21", "brz_sti_sport_18",
               "toyota_86_gt_15", "toyota_86_gt_16", "toyota_86_grmn_16", "gr_86_rz_21", "impreza_wrx_sti_04",
               "impreza_coupe_wrx_sti6_99", "impreza_22b_98", "wrx_sti_s_14", "_911_carrera_rs_73",
               "_911_carrera_rs_92", "_911_carrera_rs_96", "_911_carrera_rs_cs_95", "_911_turbo_81",
               "_911_turbo_s_93", "_911_gt3_01", "_911_gt3_08", "_911_gt3_rs_16", "_911_gt3_rs_22",
               "_911_turbo_s_20", "cayman_gt4_16", "_356_a_1500_gs_carrera_56", "_356_a_1500_gs_carrera_gt_ss_56",
               "rgt_42_16", "ctr3_07", "_959_87", "carrera_gt_04",
               "_2cv_6_c_86", "sports_800_65", "_512bb_76", "testarossa_91", "volkswagen_1200_d_race_xx",
               "_904_carrera_gts_64", "spyder_550_1500rs_55", "_911_sc_rally_xx", "_911_turbo_s_20_sc",
               "_911_gt1_strassenver_97", "_911_gt3_r_22", "_911_rsr_17", "cayman_gt4_clubsport_16",
               "_917_ll_14", "_962c_88", "brz_rd_sport_21", "toyota_86_gt4m_xx", "toyota_86_gtbm_xx",
               "impreza_wrc_98", "wrx_sti_man_tt_16", "wrx_gt3m_xx", "wrx_gt4m_xx", "wrx_gtbm_xx",
               "wrx_gtbm_road_xx", "subaru_vision_gt_14"],
    "FORMULA": ["dallara_sf19_honda_19", "dallara_sf19_toyota_19", "dallara_sf23_honda_23", "dallara_sf23_toyota_23",
                "f1500t_a_xx", "f3500_a_xx", "f3500_b_xx", "x2014_std_14", "x2014_jr_14", "x2019_comp_19",
                "mp4_4_88", "ra_272_65", "w196r_monopost_55", "chaparral_2j_race_70",
                "x2019_comp_19_25anv"],
    "BRIT_LIGHT": ["caterham_seven_sl_r500_12", "mono_16", "sr3_sl_13", "morris_mini_cooper_s_970_65",
                   "db3s_53", "d_type_54", "xj13_66"],
    # cars that raced in or with the DTM since 2000, the BMWs and GT3s close to one that did, the TT Cup (it ran at DTM
    # weekends) and the prize car, GT4's own (the user's pick)
    "DTM": ["rs_5_dtm_19", "r8_lms_evo_19", "r8_lms_15", "mercedes_amg_gt3_evo_19", "mercedes_amg_gt_gt3_16",
            "m6_gt3_walkenhorst_16", "m6_gt3_m_power_16", "_911_gt3_r_22", "huracan_gt3_15", "_296_gt3_23",
            "m4_gt4m_xx", "m3_gt2_11", "tt_cup_16", "clk_lm_98", "motul_autech_gtr_16", "raybrig_nsx_concept_gt_16",
            "au_toms_rc_f_16"],
    "DTM_CLASSIC": ["_190e_evo2_91", "_155_v6ti_dtm_93", "sierra_cosworth_rs500_87", "m3_sport_evo_89"],
    "HOT_HATCH": ["golf_1_gti_83", "golf_gti_14", "polo_gti_14", "_205_gti_88", "_208_gti_ps_14",
                  "clio_rs_220_edc_trophy_15", "clio_rs_220_edc_trophy_16", "megane_renaultsport_11", "ds3_racing_11",
                  "mini_cooper_s_06", "morris_mini_cooper_s_970_65", "abarth_500_09", "mito_14_t_sport_09",
                  "a45_amg_4m_13", "focus_st_15", "focus_rs_18", "scirocco_r_10", "v40_t5_rdesign_13",
                  "_240_se_estate_93", "_5_turbo_80", "clio_sport_v6_00", "twingo_93", "_4_gtl_85",
                  "a112_abarth_85", "delta_hf_integrale_evo_91", "delta_hf_integrale_wrc_92",
                  "escort_rs_cosworth_92", "sierra_cosworth_rs500_87", "focus_st_gtbm_xx", "bx_19_trs_87",
                  "_205_t16_wrc_ev2_86", "megane_renaultsport_11_sc", "megane_renaultsport_gt4m_xx",
                  "scirocco_gt4m_xx", "mini_vision_gt_14", "vw1_vision_gt_15", "opel_corsa_gse_vision_gt_25"],
    # Cars up to a maximum length (stock length in GT7's CHASSIS table). GT7 enforces its Length rule but
    # shows it nowhere and refuses the car with an empty popup, so these events list the cars instead.
    "MAX_3400_MM": ["_500_f_68", "abarth_595_ss_70", "honda_2_4_xx", "morris_mini_cooper_s_970_65",
                    "caterham_seven_sl_r500_12", "a112_abarth_85", "beat_91", "cappuccino_91", "s800_66",
                    "willys_mb_45", "panda_30_cl_85", "carry_kc_12", "copen_activetop_02", "jimny_xc_18",
                    "n_one_rs_22", "s660_15"],
    "MAX_4000_MM": ["_500_f_68", "abarth_595_ss_70", "honda_2_4_xx", "morris_mini_cooper_s_970_65",
                    "caterham_seven_sl_r500_12", "a112_abarth_85", "beat_91", "cappuccino_91", "s800_66",
                    "willys_mb_45", "panda_30_cl_85", "carry_kc_12", "copen_activetop_02", "jimny_xc_18",
                    "n_one_rs_22", "s660_15", "twingo_93", "daihatsu_vision_gt_17", "_500_12_lounge_08",
                    "jimny_sierra_jc_18", "spyder_550_1500rs_55", "sports_800_65", "mini_cooper_s_06",
                    "abarth_500_09", "_5_turbo_80", "_4_gtl_85", "tz2_1965", "chaparral_2j_race_70",
                    "_205_gti_88", "stratos_73", "ford_roadster_1932_xx", "x_bow_r_12", "swift_sports_07",
                    "unimog_411_62", "clio_sport_v6_00", "mugen_motul_civic_87", "golf_1_gti_83",
                    "_205_t16_wrc_ev2_86", "_2cv_6_c_86", "a6gcs_spyder_54", "alpine_a110_1600s_68",
                    "land_cruiser_fj40v_74", "swift_sports_17", "delta_hf_integrale_evo_91",
                    "delta_hf_integrale_wrc_92", "db3s_53", "d_type_54", "msr_roadster_12r_25",
                    "roadster_nra_22", "roadster_s_15", "_500_modial_pf_coupe_54", "ds3_racing_11",
                    "_356_a_1500_gs_carrera_56", "_356_a_1500_gs_carrera_gt_ss_56", "ra_272_65", "mono_16",
                    "fit_hybrid_14", "cobra_67", "civic_si_extra_87", "roadster_89_rm", "roadster_89",
                    "_208_gti_ps_14", "r8_gordini_rally_66", "_4c_gt4m_xx", "_4c_launch_14", "s_fr_15",
                    "swift_sports_gt4m_xx", "aqua_s_11", "gr_yaris_rz_hp_20", "kangoo_01", "polo_gti_14",
                    "suzuki_vision_gt_21"],
    "JP_MAX_4000_MM": ["honda_2_4_xx", "beat_91", "cappuccino_91", "s800_66", "carry_kc_12",
                       "copen_activetop_02", "jimny_xc_18", "n_one_rs_22", "s660_15", "daihatsu_vision_gt_17",
                       "jimny_sierra_jc_18", "sports_800_65", "swift_sports_07", "mugen_motul_civic_87",
                       "land_cruiser_fj40v_74", "swift_sports_17", "msr_roadster_12r_25", "roadster_nra_22",
                       "roadster_s_15", "ra_272_65", "fit_hybrid_14", "civic_si_extra_87", "roadster_89_rm",
                       "roadster_89", "s_fr_15", "swift_sports_gt4m_xx", "aqua_s_11", "gr_yaris_rz_hp_20",
                       "suzuki_vision_gt_21"],
}
MAX_LENGTH = {"MAX_3400_MM": 3400, "MAX_4000_MM": 4000, "JP_MAX_4000_MM": 4000}


# ---------------------------------------------------------------- One-make races (GT4 dealerships)
# The user's pick of GT4 one-makes that GT7 has cars for (ludo.guide "One-make Races" pages and
# gran-turismo.fandom event pages: tracks, laps, licence, prize money). GT7 has no free event logo,
# so each one sits in the existing folder closest in theme (folder=); its own Cafe book pays the
# prize car. They come after every other book and race so earlier books and races keep their ids.
_T2000B = (2000, 1000, 500, 400, 300, 200)
_T2000C = (2000, 500, 400, 300, 200, 100)
_T2500 = (2500, 1000, 500, 400, 300, 200)


# Cars the player may enter in a one-make besides its AI field, its prize and om(extra=): every other car of the
# brand or model line, race cars and Vision GTs included. The AI grids never use this list.
ENTRY_EXTRA: dict[str, list[str]] = {
    "type_r_meeting": ["civic_r_97_rm"],
    "club_re": [
        "rx_vision_15", "rx_vision_gt3_concept_20", "rx_vision_gt3_concept_20_stl", "rx_vision_gt3_evo_26",
    ],
    "nra_roadster": ["msr_roadster_12r_25"],
    "red_r_emblem": [
        "gtr_17_sc", "gtr_nismo_gt3_13", "gtr_nismo_gt3_18", "gtr_nismo_gtbm_xx", "gtr_gt4m_xx", "gtr_lm_nismo_15",
        "motul_autech_gtr_16", "kpgc10_skyline_gtr_race_xx", "skyline_super_sillette_84",
    ],
    "silvia_sisters": ["s15_silvia_specr_tc_xx"],
    "club_z": ["datsun_240z_fugu_z_xx", "amuse_nismo_380_super_leggera_xx"],
    "evolution_meeting": [
        "lancer_evo_final_gt3m_xx", "lancer_evo_final_gtbm_xx", "lancer_evo_final_gtbm_road_xx",
    ],
    "stars_of_pleiades": [
        "impreza_wrc_98", "wrx_sti_man_tt_16", "wrx_gt3m_xx", "wrx_gtbm_xx", "wrx_gtbm_road_xx",
        "brz_rd_sport_21", "falken_turn14_brz_17", "subaru_vision_gt_14",
    ],
    "megane_cup": ["megane_renaultsport_11_sc", "megane_renaultsport_gt4m_xx"],
    "alpine_cup": ["alpine_a220_68", "alpine_vision_gt_14", "alpine_vision_gt_14_blue", "alpine_vgt_lmp_xx"],
    "club_m": ["m3_gt2_11", "m4_14_sc", "m6_gt3_m_power_16", "m6_gt3_walkenhorst_16", "m_hybrid_v8_25"],
    "silver_arrow": [
        "s_baker_tourer_29", "unimog_411_62", "mercedes_amg_gt_r_17", "mercedes_amg_gt_black_20",
        "mercedes_amg_gt_s_14_sc", "mercedes_amg_gt_gt3_16", "mercedes_amg_gt3_evo_19", "sls_amg_gt3_11",
        "sls_amg_gt4m_xx", "mercedes_amg_vision_gt_13", "mercedes_amg_vision_gt_race_13",
    ],
    "tourist_trophy": ["tt_cup_16"],
    "gti_cup": ["vw1_vision_gt_15", "vw3_vision_gt_14", "vw3_vgt_gt3m_xx"],
    "vette": [
        "corvette_c7_gt3m_road_xx", "corvette_c7_gt3m_xx", "corvette_c7_gt4m_xx", "corvette_cx_25",
        "corvette_cx_r_vision_gt_25",
    ],
    "aston_carnival": [
        "valkyrie_21", "vulcan_16", "v12_vantage_gt3_12", "v8_vantage_gt4m_xx", "astonmartin_vision_gt_14",
    ],
    "cobra_cup": ["shelby_gt350r_16"],
    "gta_cup": [
        "_155_v6ti_dtm_93", "_4c_gt3m_road_xx", "_4c_gt3m_xx", "_4c_gt4m_xx", "_4c_launch_14",
        "_8c_2900b_touring_berlinetta_38", "_8c_competizione_08", "giulia_gta_20", "tz2_1965",
    ],
    "mini_meeting": ["mini_vision_gt_14"],
    "beetle_cup": ["beetle_gt3_17"],
}


def om(key, name, maker, folder, lic, tmpl, kph, mins, pay, prize, gt4_prize, races, ai, extra=(), note="",
       prize_allowed=True):
    e = ev(key, name, f"{maker} One-Make", None, lic, tmpl, kph, mins, pay[0], prize, races, ai,
           reg=dict(AllowedCars=sorted(set(ai) | ({prize} if prize_allowed else set()) | set(extra)
                                         | set(ENTRY_EXTRA.get(key, ())))), folder=folder, note=note,
           gt4_prize=gt4_prize)
    e["pay"] = pay
    return e


# A one-make that was removed (the S800 Race, never a GT4 event): place in ONE_MAKES -> its number of races. Its
# event rows and Cafe quest stay unused, so the later one-makes keep theirs, and with them the save progress.
RETIRED_ONE_MAKES = {2: 3}

ONE_MAKES: list[dict] = [
    om("type_r_meeting", "Type R Meeting", "Honda", "ff_challenge", 3, T_ROAD_MID, 140, 8, _T10K,
       "nsx_17", "Acura HSC '04",
       [R("Twin Ring Motegi Road", False, 4), R("Autumn Ring", True, 5), R("Suzuka", False, 4),
        R("Motorland", True, 10), R("Tsukuba", False, 10)],
       ["nsx_r_92", "nsx_r_02", "integra_r_95", "integra_r_98", "civic_r_97", "civic_r_98", "civic_r_15",
        "civic_r_lim_20", "civic_r_22"],
       note="The Acura HSC concept is not in GT7; the NSX '17 is its production successor."),
    om("civic_race", "Civic Race", "Honda", "ff_challenge", 1, T_ROAD_LOW, 115, 4, _T5000C,
       "mugen_motul_civic_87", "Mugen Motul Civic Si Race Car '87",
       [R("Twin Ring Motegi East", False, 2), R("Suzuka East", False, 3), R("Deep Forest", False, 2),
        R("Autumn Ring Mini", False, 3), R("Midfield Raceway", True, 2)],
       ["civic_r_97", "civic_si_extra_87", "civic_r_15", "civic_sir2_93", "civic_r_lim_20", "civic_r_98", "civic_r_22"],
       extra=["civic_r_97_rm", "rcr_civic_xx"],
       note="GT7 has no EF Civic; the '87 Civic Si stands in for it."),
    om("club_re", "Club \"RE\"", "Mazda", "fr_challenge", 1, T_ROAD_MID, 130, 4, _T5000C,
       "rx500_70", "Mazda 110S (L10A) '67",
       [R("Laguna Seca", False, 2), R("Autumn Ring", True, 2), R("Special Stage Route 5", True, 2),
        R("Opera Paris", False, 2), R("Suzuka", False, 1)],
       ["rx7_gtx_90", "rx7_r_91", "rx7_spiritr_a_02", "amemiya_fd3s_rx7_xx"], extra=["rx8_spirit_r_12", "_787b_91"],
       note="The 110S Cosmo Sport is not in GT7; the rotary RX500 concept is its stand-in."),
    om("nra_roadster", "NR-A Roadster Cup", "Mazda", "spider_roadster", 1, T_ROAD_LOW, 115, 4, _T2000B,
       "roadster_89_rm", "Mazda MX-Crossport '05",
       [R("Twin Ring Motegi East", False, 2), R("Tokyo R246", False, 1, on=MIYABI), R("Clubman Stage Route 5", True, 2),
        R("Tsukuba", False, 3), R("Trial Mountain", False, 2)],
       ["roadster_nra_22", "roadster_s_15"], extra=["roadster_89"]),
    om("rx8_cup", "NR-A RX-8 Cup", "Mazda", "fr_challenge", 1, T_ROAD_MID, 125, 4, _T2000B,
       "rx_vision_gt3_concept_20", "Mazda RX-8 Concept LM Race Car '01",
       [R("Laguna Seca", False, 2), R("Special Stage Route 5", False, 2, on=SUGO), R("Fuji 80s/90s", False, 2),
        R("El Capitan", False, 2), R("Tsukuba", False, 3)],
       ["rx8_spirit_r_12"]),
    om("red_r_emblem", "Race of the Red \"R\" Emblem", "Nissan", "japan_championship", 4, T_ROAD_MID, 150, 12,
       _T12K, "kpgc10_skyline_gtr_race_xx", "NISMO GT-R LM Road Going Version '95",
       [R("Twin Ring Motegi Road", False, 10), R("Trial Mountain", True, 6), R("Fuji 80s/90s", False, 4),
        R("New York", True, 6, on=PANORAMA), R("Suzuka", False, 6)],
       ["kpgc10_skyline_gtr_70", "kpgc110_skyline_gtr_73", "r31_skyline_gtsr_87", "r32_gtr_v2_94",
        "r32_gtr_nismo_90", "r33_gtr_v_97", "r34_gtr_v2_nur_02", "mines_r34_n1_base_06", "gtr_17",
        "gtr_nismo_17", "gtr_t_24"],
       extra=["nismo_r34_gtr_z_05", "nismo400r_95", "penzoil_gtr_99", "xanavi_nismo_gtr_08"]),
    om("silvia_sisters", "Silvia Sisters", "Nissan", "fr_challenge", 1, T_ROAD_MID, 120, 4, _T2000B,
       "sileighty_xx", "Nissan Sileighty '98",
       [R("Tsukuba", False, 3), R("Special Stage Route 5", False, 2), R("Fuji 80s/90s", False, 2)],
       ["s13_silvia_qs_88", "s13_silvia_ks_dia_90", "s14_silvia_ks_s_94", "s14_ks_aero_96",
        "s15_silvia_specr_aero_02", "_180sx_x_96", "sileighty_xx"]),
    om("club_z", "Club \"Z\"", "Nissan", "fr_challenge", 2, T_ROAD_MID, 135, 5, _T7500,
       "fairlady_240zg_71", "Nissan Fairlady 240ZG (HS30) '71",
       [R("New York", False, 3), R("Tokyo R246", True, 2, on=ROAD_ATLANTA), R("El Capitan", False, 3, on=PANORAMA), R("Laguna Seca", False, 3),
        R("Grand Valley", True, 2)],
       ["fairlady_240zg_71", "fairlady_z432_69", "z32_300zx_2seat_tt_89", "fairlady_z_s_07", "fairlady_z_st_08",
        "z_sport_22"]),
    om("evolution_meeting", "Evolution Meeting", "Mitsubishi", "4wd_challenge", 1, T_ROAD_MID, 125, 4, _T2000B,
       "lancer_evo_final_15", "Mitsubishi Lancer 1600 GSR Rally Car '74",
       [R("Clubman Stage Route 5", False, 3), R("Fuji 80s/90s", False, 2), R("Tokyo R246", False, 1, on=SUGO)],
       ["lancer_evo3_gsr_95", "lancer_evo4_96", "lancer_evo5_gsr_98", "lancer_evo6_tommi_gsr_scp_00",
        "lancer_evo8_mr_gsr_04", "lancer_evo9_mr_gsr_06", "lancer_evo_final_15"],
       extra=["lancer_evo_final_gt4m_xx"]),
    om("stars_of_pleiades", "Stars of Pleiades", "Subaru", "4wd_challenge", 3, T_ROAD_MID, 130, 5, _T10K,
       "wrx_gt4m_xx", "Subaru Impreza Super Touring Car '01",
       [R("Tsukuba", False, 5), R("Trial Mountain", False, 3), R("Suzuka", False, 2), R("Deep Forest", True, 3),
        R("Laguna Seca", False, 3)],
       ["impreza_22b_98", "impreza_coupe_wrx_sti6_99", "impreza_wrx_sti_04", "wrx_sti_s_14", "brz_s_15",
        "brz_s_21", "brz_sti_sport_18"]),
    om("copen_race", "Copen Race", "Daihatsu", "spider_roadster", 2, T_ROAD_LOW, 90, 3, _T7500,
       "jimny_xc_18", "Daihatsu Storia X4 '00",
       [R("Tsukuba", False, 2), R("Motorland", False, 3, on=NORTHERN_ISLE), R("Autumn Ring Mini", False, 3)],
       ["copen_activetop_02"], extra=["daihatsu_vision_gt_17"], prize_allowed=False,
       note="GT7's only other Daihatsu is a 1,000,000 Cr Vision GT; the Jimny XC is a 4WD turbo kei like the Storia X4."),
    om("clio_trophy", "Clio Trophy", "Renault", "euro_hot_hatch", 3, T_ROAD_MID, 135, 8, _T10K,
       "megane_trophy_09", "Clio Renault Sport Trophy V6 24V Race Car '00",
       [R("Suzuka", False, 3), R("Twin Ring Motegi Road", False, 4, on=BARCELONA), R("Tsukuba", False, 7),
        R("Deep Forest", False, 4), R("El Capitan", True, 4)],
       ["clio_sport_v6_00", "clio_rs_220_edc_trophy_15", "clio_rs_220_edc_trophy_16"]),
    om("megane_cup", "Mégane Cup", "Renault", "euro_hot_hatch", 2, T_ROAD_MID, 115, 4, _T7500,
       "avantime_30_v6_bvm6_02", "Renault Avantime '02",
       [R("Suzuka East", False, 3), R("Opera Paris", False, 3), R("Laguna Seca", False, 2),
        R("Seoul Central", False, 3), R("Cote d'Azur", False, 2)],
       ["megane_renaultsport_11"], extra=["megane_trophy_09"]),
    om("alpine_cup", "Alpine Cup", "Alpine", "tous_france", 2, T_ROAD_MID, 120, 5, _T7500,
       "alpine_a110_1600s_68", "Alpine A110 1600S '73",
       [R("Tokyo R246", False, 2), R("Trial Mountain", False, 3), R("Opera Paris", True, 3),
        R("Special Stage Route 5", False, 2, on=EIGER), R("Grand Valley", False, 2)],
       ["alpine_a110_1600s_68", "alpine_a110_prm_17"]),
    om("club_m", "Club \"M\"", "BMW", "dtm", 2, T_ROAD_MID, 140, 6, _T10K,
       "m4_gt4m_xx", "BMW M3 GTR '03",
       [R("El Capitan", True, 2), R("Apricot Hill", False, 3), R("Opera Paris", True, 4), R("Suzuka", False, 2),
        R("Nordschleife", False, 1)],
       ["m3_89", "m3_sport_evo_89", "m3_97", "m3_03", "m3_coupe_07", "m4_14", "m2_comp_18", "m5_05"]),
    om("silver_arrow", "Legends of the Silver Arrow", "Mercedes-Benz", "schwarzwald_a", 2, T_ROAD_HIGH, 145, 5,
       _T7500, "w196r_monopost_55", "Mercedes-Benz CLK Touring Car '00",
       [R("Fuji 80s/90s", False, 3), R("Nordschleife", False, 1), R("Opera Paris", False, 3, on=MONZA_OLD)],
       ["_190e_evo2_91", "a45_amg_4m_13", "mercedes_amg_c63_s_15", "slr_mclaren_19wheel_09", "sls_amg_10",
        "mercedes_amg_gt_s_14", "_300_sel_68_amg_71"],
       extra=["_300sl_coupe_54", "_300sl_w194_52", "clk_lm_98", "sauber_mercedes_c9_89"],
       note="As in GT4, the AI drives AMG road cars and the 190 E, and the C9 may enter. GT4's other AMGs are not in GT7: newer ones "
            "stand in."),
    om("tourist_trophy", "Tourist Trophy", "Audi", "dtm", 1, T_ROAD_MID, 125, 4, _T5000C,
       "r8_07", "Audi Le Mans quattro '03",
       [R("El Capitan", False, 2), R("Tokyo R246", True, 1, on=GOODWOOD), R("Deep Forest", True, 2)],
       ["tt_coupe_32_03", "tts_coupe_09", "tts_coupe_14"], prize_allowed=False,
       note="GT4 allowed the TT 1.8T, TT 3.2 and Abt TT-R touring car. Road TTs only here: the TT Cup race car "
            "(about 640 PP) is far faster. The Le Mans quattro concept became the R8, GT7's R8 4.2 FSI '07."),
    om("gti_cup", "GTI Cup", "Volkswagen", "euro_hot_hatch", 1, T_ROAD_LOW, 115, 4, _T2000B,
       "golf_1_gti_83", "Volkswagen Golf I GTI '76",
       [R("Hong Kong", True, 2, on=NORTHERN_ISLE), R("Tsukuba", False, 3), R("Opera Paris", False, 2), R("Midfield Raceway", True, 2),
        R("Deep Forest", True, 2)],
       ["golf_1_gti_83", "golf_gti_14", "polo_gti_14"]),
    om("vette", "Vette! Vette! Vette!", "Chevrolet", "all_american", 3, T_ROAD_MID, 150, 7, _T10K,
       "corvette_racer_concept_59", "Chevrolet Corvette Z06 (C2) Race Car '63",
       [R("Seattle", False, 4), R("Laguna Seca", False, 4), R("New York", True, 4, on=BROAD_BEAN), R("Infineon (sports)", False, 4),
        R("El Capitan", False, 4, on=INTERLAGOS)],
       ["corvette_c1_58", "corvette_coupe_63", "corvette_l46_350_69", "corvette_zr1_90", "corvette_z06_c5_01",
        "corvette_zr1_09", "corvette_c7_14", "corvette_c7_zr1_19", "corvette_c8_stingray_20"],
       extra=["corvette_convertible_69"]),
    om("camaro_meeting", "Camaro Meeting", "Chevrolet", "muscle_car", 1, T_ROAD_MID, 140, 5, _T2000B,
       "camaro_zl1_1le_18", "Chevrolet Camaro IROC-Z Concept '88",
       [R("Seoul Central", False, 4, on=NORTHERN_ISLE), R("El Capitan", True, 3, on=PANORAMA), R("Midfield Raceway", False, 3)],
       ["camaro_z28_302_69", "camaro_ss_16", "camaro_z28_race_xx"]),
    om("aston_carnival", "Aston Martin Carnival", "Aston Martin", "british_gt", 1, T_ROAD_MID, 140, 4, _T2000B,
       "v8_vantage_s_15", "Aston Martin DB9 Coupe '03",
       [R("Fuji 80s/90s", False, 2), R("Hong Kong", False, 3, on=GOODWOOD), R("Autumn Ring", False, 2)],
       ["db3s_53", "db5_64", "db11_16", "vantage_18", "v8_vantage_s_15", "one_77_11"],
       extra=["dbr9_gt1_10"], note="GT7 has no DB9 road car; the V8 Vantage S costs about the same."),
    om("cobra_cup", "Shelby Cobra Cup", "Shelby", "stars_stripes", 3, T_ROAD_MID, 145, 4, _T10K,
       "gt350_65", "Shelby Mustang GT350R '65",
       [R("Seattle", True, 2), R("High Speed Ring", True, 2), R("New York", False, 2), R("Laguna Seca", False, 2),
        R("Trial Mountain", True, 2)],
       ["cobra_67", "cobra_coupe_64"]),
    # not a GT4 event (GT4 had no Ferraris): the user's pick, built to the same rules
    om("ferrari_vs_lamborghini", "Ferrari vs Lamborghini", "Ferrari & Lamborghini", "supercar_festival", 3,
       T_ROAD_HIGH, 160, 7, _T15K, "countach_lp400_74", "(not a GT4 event)",
       [R("High Speed Ring", False, 5, laps=5), R("Interlagos", laps=5, on=INTERLAGOS),
        R("Spa-Francorchamps", laps=3, on=SPA), R("Autumn Ring Full", laps=2, on=AUTUMN_FULL),
        R("Monza", laps=4, on=MONZA)],
       ["testarossa_91", "countach_25th_88", "f355_berlinetta_94", "diablo_gt_00", "_458_italia_09",
        "murcielago_lp640_09", "f8_tributo_19", "gallardo_lp560_4_08", "f12_berlinetta_12", "huracan_lp610_4_15",
        "_812_superfast_19", "aventador_lp700_4_11", "f40_92", "aventador_lp_750_4_sv_15"],
       # the player may enter any other Ferrari or Lamborghini too, race cars included
       extra=["_250_gt_berlinetta_swb_61", "_250_gto_62", "_288_gto_84", "_296_gt3_23", "_296_gtb_22", "_308_gtb_78",
              "_330_p4_67", "_365_gtb4_71", "_430_scuderia_07", "_458_italia_gt3_13", "_458_italia_gt4m_xx", "_499p_23",
              "_500_modial_pf_coupe_54", "_512bb_76", "dino_246gt_69", "enzo_ferrari_02", "f430_f1_06", "f50_95",
              "ferrari_vision_gt_22", "fxx_k_15", "laferrari_13", "huracan_gt3_15", "huracan_lp610_4_gt4m_xx",
              "lamborghini_vision_gt_20", "miura_p400_proto_67", "urus_18", "veneno_14"],
       note="Road cars only on the grid; the hypercars and 60s classics are left out of the field."),
]


# One-makes (and one hall event) added after the endurance races. They come last of all, so every other race and book keeps its event row,
# Cafe quest and random prize. GT4's SL Challenge is left out: GT7's only SL is the 300 SL.
LATE_ONE_MAKES: list[dict] = [
    om("gta_cup", "GTA Cup", "Alfa Romeo", "la_festa", 0, T_ROAD_LOW, 105, 3, _T2000C,
       "pantera_71", "Alfa Romeo Giulia Sprint GTA 1600 '65",
       [R("Grand Valley East", True, 2), R("Tsukuba", False, 3), R("Apricot Hill", False, 2)],
       ["giulia_sprint_gt_67", "mito_14_t_sport_09"], prize_allowed=False,
       note="GT4 ran the Giulia Sprint GTA and the 147 GTA; the Giulia Sprint GT Veloce and the MiTo stand in. The "
            "Pantera is worth what GT4's prize car was; GT7's own Giulia Sprint costs a third of that."),
    om("mini_meeting", "Mini Mini Sports Meeting", "MINI", "euro_hot_hatch", 0, T_ROAD_LOW, 110, 3, _T3000,
       "morris_mini_cooper_s_970_65", "Mini Marcos GT '70",
       [R("Opera Paris", False, 2), R("Tokyo R246", False, 1), R("Clubman Stage Route 5", True, 3),
        R("Seattle", False, 2), R("New York", True, 2)],
       ["mini_cooper_s_06"]),
    om("beetle_cup", "Beetle Cup", "Volkswagen", "euro_classic", 1, T_ROAD_LOW, 90, 4, _T2500,
       "volkswagen_1200_d_race_xx", "Volkswagen Beetle 1100 Standard (Type 11) '49",
       [R("Fuji 80s/90s", False, 2), R("Twin Ring Motegi Road", False, 2), R("Tsukuba", False, 3),
        R("Suzuka", False, 1), R("Fuji 2005", False, 2)],
       ["volkswagen_1200_66"],
       note="GT4's grid was the New Beetle Cup Car, 50,000 Cr. GT7's only Beetle race car is a Gr.3 at 1,000,000 Cr, too "
            "much for a National B event, so the original Beetle runs instead."),
    om("2cv_classics", "2HP - 2CV Classics", "Citroën", "tous_france", 0, T_ROAD_LOW, 75, 3, _T2000C,
       "bx_19_trs_87", "Citroën 2CV Type A '54",
       [R("Opera Paris", True, 1, on=BROAD_BEAN), R("Cote d'Azur", False, 1, on=GOODWOOD), R("Autumn Ring Mini", False, 2),
        R("Deep Forest", True, 1), R("Tsukuba", False, 2)],
       ["_2cv_6_c_86"], prize_allowed=False),
    # not a one-make: the older half of the DTM event, split off later (the user's ask), so it goes here as well
    ev("dtm_classic", "DTM Classic", "European Hall", "gtcup_gt4", 4, T_GR4, 145, 10, 70000,
       "_190e_evo2_91", gt4_prize="none; GT4 gave the Mercedes 190E 2.5-16 Evo II DTM '92 in Schwarzwald League B",
       folder="dtm",
       races=[R("Opera Paris", False, 6, on=RED_BULL), R("Midfield Raceway", False, 6, on=BRANDS_INDY),
              R("High Speed Ring", True, 5), R("Nordschleife", False, 1), R("Fuji 2005", False, 5)],
       ai=["_155_v6ti_dtm_93", "_190e_evo2_91", "sierra_cosworth_rs500_87", "m3_sport_evo_89"] * 3
          + ["_155_v6ti_dtm_93", "_190e_evo2_91", "m3_sport_evo_89"],  # each in its own colours (liveries.AI_LIVERIES)
       reg=dict(AllowedCars="DTM_CLASSIC")),
]


# ---------------------------------------------------------------- Endurance Hall
# All 16 GT4 endurance events: names, licences, pay, rules and AI tyres from GT4's own race data. Each is one race
# and one book. They share the 1000 Miles! folder (the World Circuits screen has no free one) and come after every
# other book and race, so those keep their event rows, Cafe quests and save progress.
# All run for GT4's own time or distance, up to 24 hours: they are saved every lap (native/endurance_resume.c). GT7 1.71
# has no such saving, so gt4_171.py keeps them at four hours there.
_EN_24H = (16, 0, 1.0)   # start hour, minute, clock speed: as GT7's own 24-hour races
_EN_DAY = (10, 0, 1.0)

# GT4's JGTC and touring car field (Grand Valley, R246, Suzuka): the JGTC cars GT7 has, GT3 cars for the rest
AI_EN_GT = ["penzoil_gtr_99", "castrol_toms_supra_97", "castrol_nsx_00", "_155_v6ti_dtm_93", "m3_gt2_11",
            "mercedes_amg_gt_gt3_16", "r8_lms_15", "nsx_gt3m_xx", "atenza_sedan_gt3m_xx", "gr_supra_racing_concept_18",
            "gtr_nismo_gt3_13", "gtr_nismo_gt3_18", "mustang_gt_premium_gt3m_xx", "brz_rd_sport_21", "rc_f_gt3_proto_16"]
# Le Mans prototypes and GT1 cars. Newer prototypes stand in for the Audi R8, Bentley Speed 8, Pescarolos and BMW V12
# LMR, the Gr.3 Corvette and Viper for the C5R and GTS-R
AI_EN_LM = ["_787b_91", "r92cp_92", "sauber_mercedes_c9_89", "xjr9_race_88", "_962c_88", "gt_one_race_99",
            "mclaren_f1_gtr_long_97", "clk_lm_98", "r18_tdi_11", "r18_16", "_908_hdi_fap_peugeot_sport_10",
            "ts030_hybrid_12", "corvette_c7_gt3m_xx", "viper_gt3_r_15", "ford_gt_lm_sp2_04"]
# Sarthe without chicanes: Group C and the big-banger era before it
AI_EN_LM_OLD = ["_787b_91", "r92cp_92", "sauber_mercedes_c9_89", "xjr9_race_88", "_962c_88", "gt_one_race_99",
                "_908_hdi_fap_peugeot_sport_10", "gt40_mk4_race_67", "_917k_70", "_330_p4_67",
                "_787b_91", "r92cp_92", "sauber_mercedes_c9_89", "xjr9_race_88", "_962c_88"]
AI_EN_SUPER = ["corvette_z06_c5_01", "corvette_zr1_90", "corvette_zr1_09", "viper_gts_02", "viper_srt10_coupe_06",
               "ford_gt_06", "shelby_gt350r_16", "tuscan_speed6_00", "v8_vantage_s_15", "vantage_18", "m5_05",
               "slr_mclaren_19wheel_09", "sls_amg_10", "f_type_r_coupe_14", "mercedes_amg_c63_s_15"]


def en(key, name, lic, tmpl, kph, pay, prize, gt4_prize, race, gt4_length, ai, tyre, wear_, minutes=0, clock=_EN_DAY,
       reg=None, note=""):
    """One endurance event; `minutes` for a timed race, else the race's own laps."""
    race = dict(race, gt4=f"{race['gt4']}, {gt4_length}")
    e = ev(key, f"Endurance: {name}", "Endurance Hall", "historic", lic, tmpl, kph, minutes, pay[0], prize, [race], ai,
           reg=reg, folder="1000_miles", note=note, gt4_prize=gt4_prize)
    e.update(pay=pay, minutes=minutes, clock=clock)
    AI_TYRES[key], WEAR[key] = tyre, wear_
    return e


_EN_200 = (200000, 80000, 65000, 50000, 25000, 9500)
_EN_250 = (250000, 100000, 85000, 65000, 40000, 11000)
# (AI tyre, (tyre wear, fuel use)) by GT4's AI tyre: with these a set lasts about as many km as it did in GT4
# (R1 77, R2 51, S1 60-100, S2 a bit less), so a race asks for GT4's number of stops per km
_R1 = ("RACING_HARD", (5.0, 2.0))
_R2 = ("RACING_HARD", (8.0, 2.0))
_S1 = ("SPORTS_HARD", (4.0, 2.0))
_S2 = ("SPORTS_MEDIUM", (4.0, 2.0))

# In GT4's order. The prize is GT4's car where GT7 has it, else the closest in value and kind.
ENDURANCE: list[dict] = [
    en("en_grandvalley300", "Grand Valley 300 km", 3, T_GT3, 150, (400000, 100000, 85000, 65000, 40000, 11000),
       "_8c_2900b_touring_berlinetta_38", "Auto Union V16 Type C Streamline '37",
       R("Grand Valley", laps=60), "60 laps", AI_EN_GT, *_R2,
       note="GT7 has no Auto Union; the Alfa 8C 2900B is its great pre-war car and costs the same."),
    en("en_laguna200", "Laguna Seca 200 miles", 2, T_ROAD_HIGH, 130, _EN_200,
       "gt40_mk4_race_67", "Ford GT40 Race Car '69",
       R("Laguna Seca", laps=90), "90 laps",
       ["corvette_z06_c5_01", "corvette_zr1_90", "corvette_zr1_09", "corvette_c7_14", "corvette_c8_stingray_20",
        "camaro_ss_16", "ford_gt_06", "mustang_gt_premium_fastback_15", "shelby_gt350r_16", "viper_gts_02",
        "viper_srt10_coupe_06", "viper_gts_13", "charger_srt_hellcat_15", "challenger_srt_demon_18", "cobra_67"], *_R2),
    en("en_roadster4h", "Roadster 4h", 0, T_ROAD_MID, 105, (100000, 60000, 45000, 35000, 15000, 8000),
       "mazda3_gt4m_xx", "Mazda RX-7 LM Race Car '01",
       R("Tsukuba"), "4 hours", ["roadster_nra_22", "roadster_s_15", "roadster_89"], *_S1, minutes=240,
       reg=dict(AllowedCars=["roadster_89", "roadster_89_rm", "roadster_s_15", "roadster_nra_22", "msr_roadster_12r_25"])),
    en("en_r246_300", "Tokyo R246 300 km", 3, T_GT3, 180, _EN_200,
       "lancer_evo_final_gt3m_xx", "Mitsubishi FTO Super Touring Car '97",
       R("Tokyo R246", laps=53, on=MONZA), "60 laps", AI_EN_GT, *_R1),
    en("en_ssw150", "Super Speedway 150 miles", 3, T_GT3, 280, _EN_200,
       "epson_nsx_08", "Honda NSX-R Prototype LM Race Car '02",
       R("Twin Ring Motegi SS", laps=60, on=DAYTONA_OVAL), "100 laps", AI_EN_LM, *_R1),
    en("en_nur24h", "Nürburgring 24h", 3, T_GT3, 160, (1200000, 500000, 300000, 150000, 120000, 100000),
       "x2014_std_14", "Formula Gran Turismo '04",
       R("Nordschleife", on=NURBURGRING_24H), "24 hours",
       ["_155_v6ti_dtm_93", "r8_lms_15", "mercedes_amg_gt_gt3_16", "m3_gt2_11", "m6_gt3_walkenhorst_16",
        "_911_gt3_r_22", "gtr_nismo_gt3_18", "brz_rd_sport_21", "wrx_gt3m_xx", "atenza_sedan_gt3m_xx",
        "gr_supra_racing_concept_18", "rc_f_gt3_proto_16", "nsx_gt3m_xx", "amuse_s2000_gt1_turbo_xx", "tt_cup_16"],
       *_R1, minutes=1440, clock=_EN_24H,
       note="GT4's only source of its fastest car, as here: the Red Bull X2014 is sold nowhere."),
    en("en_nur4h", "Nürburgring 4h", 3, T_ROAD_HIGH, 140, _EN_200,
       "chaparral_2j_race_70", "Chaparral 2D Race Car '67",
       R("Nordschleife"), "4 hours",
       ["clio_sport_v6_00", "camaro_ss_16", "mercedes_amg_c63_s_15", "corvette_zr1_90", "delta_hf_integrale_evo_91",
        "focus_rs_18", "impreza_wrx_sti_04", "lancer_evo8_mr_gsr_04", "m3_03", "m3_coupe_07", "nsx_r_02", "nsx_r_92",
        "r34_gtr_v2_nur_02", "rx8_spirit_r_12", "mustang_gt_premium_fastback_15"], *_S1, minutes=240),
    en("en_suzuka1000", "Suzuka 1000 km", 3, T_GT3, 170, (350000, 130000, 70000, 60000, 30000, 10000),
       "v12_vantage_gt3_12", "Lister Storm V12 Race Car '99",
       R("Suzuka", laps=172), "172 laps", AI_EN_GT, *_R2),
    en("en_motegi8h", "Motegi 8h", 2, T_ROAD_MID, 140, (120000, 60000, 50000, 40000, 15000, 7000),
       "nsx_gt4m_xx", "Honda NSX-R Prototype LM Road Car '02",
       R("Twin Ring Motegi Road", on=INTERLAGOS), "8 hours",
       ["nismo400r_95", "nismo_r34_gtr_z_05", "mines_r34_n1_base_06", "amemiya_fd3s_rx7_xx", "civic_r_97_rm",
        "rcr_civic_xx", "datsun_240z_fugu_z_xx", "roadster_89_rm", "levin_gt_tuned_xx", "trueno_gt_apex_shigeno_00",
        "lancer_evo6_tommi_gsr_scp_00", "sileighty_xx", "s2000_99", "integra_r_98", "fairlady_z_st_08"],
       *_S1, minutes=480, clock=(9, 0, 1.0)),
    en("en_tsukuba9h", "Tsukuba 9h", 1, T_ROAD_MID, 110, (150000, 70000, 55000, 45000, 20000, 9000),
       "penzoil_gtr_99", "Nissan CALSONIC SKYLINE GT-R '93",
       R("Tsukuba"), "9 hours",
       ["m3_97", "tts_coupe_09", "alpine_a110_prm_17", "clio_sport_v6_00", "impreza_wrx_sti_04", "wrx_sti_s_14",
        "lancer_evo8_mr_gsr_04", "nsx_r_02", "r34_gtr_v2_nur_02", "rx7_spiritr_a_02", "rx8_spirit_r_12", "supra_rz_97",
        "fairlady_z_s_07", "tt_coupe_32_03", "z4_30i_03"], *_S1, minutes=540, clock=(9, 0, 1.0)),
    en("en_sarthe24h_1", "Circuit de la Sarthe 24h I", 4, T_GT3, 215, (1200000, 500000, 300000, 150000, 120000, 100000),
       "r18_tdi_11", "Audi R8 Race Car '01",
       R("Sarthe I"), "24 hours", AI_EN_LM, *_R1, minutes=1440, clock=_EN_24H),
    en("en_sarthe24h_2", "Circuit de la Sarthe 24h II", 4, T_GT3, 225, (1000000, 400000, 250000, 120000, 100000, 80000),
       "_919_hybrid_16", "Bentley Speed 8 Race Car '03",
       R("Sarthe II"), "24 hours", AI_EN_LM_OLD, *_R1, minutes=1440, clock=_EN_24H),
    en("en_fuji1000", "Fuji 1000 km", 4, T_GT3, 190, (750000, 250000, 120000, 100000, 80000, 40000),
       "r92cp_92", "Nissan R92CP Race Car '92",
       R("Fuji 80s/90s", laps=228), "228 laps", [c if c != "ford_gt_lm_sp2_04" else "gt40_mk4_race_67" for c in AI_EN_LM],
       *_R2),
    en("en_infineon", "Infineon World Sports", 4, T_GT3, 175, (500000, 120000, 100000, 80000, 50000, 12000),
       "ford_gt_06_t", "Ford GT LM Race Car '02",
       R("Infineon (sports)", on=ROAD_ATLANTA), "165 minutes", AI_EN_LM, *_R2, minutes=165),
    en("en_capitan200", "El Capitan 200 miles", 2, T_ROAD_HIGH, 140, _EN_250,
       "_962c_88", "Minolta Toyota 88C-V Race Car '89",
       R("El Capitan", laps=51, on=PANORAMA), "66 laps", AI_EN_SUPER, *_S2,
       note="GT7 has no Group C Toyota; the Porsche 962 C is from the same class and years and costs the same."),
    en("en_newyork200", "New York 200 miles", 2, T_ROAD_HIGH, 150, _EN_250,
       "coronet_superbee_383_70", "Dodge Charger Super Bee 426 Hemi '71",
       R("New York", laps=58, on=WATKINS_GLEN), "76 laps", AI_EN_SUPER, *_S1),
]


# Prize money of GT7's own Power Pack races: race id -> what the GT4 event closest to it paid
def _pp(pay: tuple[int, ...], *races: int) -> dict[str, tuple[int, ...]]:
    return {str(r): pay for r in races}


_EN_PAY = {e["key"]: e["pay"] for e in ENDURANCE}
POWER_PACK_PAY: dict[str, tuple[int, ...]] = {
    **_pp(_T2500, 1012438, 1012788),                          # Baja bug: Beetle Cup
    **_pp(_T3000, 1012421, 1012422),                          # AE86 N2: Japanese 80's Festival
    **_pp(_T5000C, 1012418, 1012419, 1012786),                # Civic: Civic Race
    **_pp(_T5000C, 1012463),                                  # Nordschleife tourists: Schwarzwald League A
    **_pp(_T7500, 1012426, 1012427),                          # Kangoo: Megane Cup
    **_pp(_T7500, 1012432, 1012433, 1012790),                 # Porsche Cup: Boxer Spirit
    **_pp(_T7500, 1012792, 1012793),                          # JGTC 300: Japan Championship
    **_pp(_T10K, 1012439, 1012440),                           # Trans Am: All American Championship
    **_pp(_T10K, 1012435, 1012436),                           # Buick GNX: Stars & Stripes
    **_pp(_T10K, 1012441, 1012442),                           # Corvette: Vette! Vette! Vette!
    **_pp(_T10K, 1012443, 1012444, 1012452, 1012453),         # 70's touring cars, Le Mans Classic: World Classic
    **_pp(_T10K, 1012448, 1012449),                           # historic rally: Special Conditions Normal
    **_pp(_T10K, 1012454, 1012455, 1012456, 1012457, 1012459, 1012460),  # tuned FF, 300, 500 hp: Tuning Car GP
    **_pp(_T15K, 1012428, 1012430, 1012657),                  # DTM
    **_pp(_T15K, 1012423, 1012424),                           # JGTC 500: All Japan GT Championship
    **_pp(_T20K, 1012461, 1013214),                           # tuned 1000 hp: Dream Car Championship
    **_pp(_T20K, 1012446, 1012447, 1012789),                  # Group C: Like the Wind
    **_pp(GT4_PAY["gt_world_championship"], 1012450, 1012787, 1012791),  # GT1, Gr.3: GT World Championship
    **_pp(_EN_PAY["en_suzuka1000"], 1012425),                 # JGTC 500 Suzuka, 6 hours
    **_pp(_EN_PAY["en_infineon"], 1012451),                   # GT1 Spa, 8 hours: Infineon World Sports
    **_pp(_EN_PAY["en_sarthe24h_2"], 1012445),                # Group C Le Mans without chicanes, 24 hours
    **_pp(_EN_PAY["en_nur24h"], 1012465),                     # Gr.3 Nurburgring, 24 hours
}
