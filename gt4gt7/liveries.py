"""GT7's own finished cars: the liveries, tuning and body parts it made for its Power Pack races.

A dealer's or a race's car takes all of that from one number, the style: 2^60 + its row in StyleList.dmsb. The dealers
only get styles that have every file a car of the player's needs (style_edit_9.json, 4k_4.dat: the ones GT7 hands to the
player in its own races) and stickers on the body (a 4k_4.dat above 36,401 bytes). AI cars get by with fewer files.
"""

from __future__ import annotations

STYLE_BASE = 1 << 60

# (car, style, price) of the tuned road cars that turn up at the used dealer. Price: the car's own when new, plus
# 1,000 Cr for every PP the tuning adds.
RARE_USED_CARS: tuple[tuple[str, int, int], ...] = (
    ("civic_sir2_93", 3358, 25_000),
    ("s14_ks_aero_96", 3362, 35_000),
    ("mr2_gts_97", 3363, 40_000),
    ("alpine_a110_1600s_68", 4975, 100_000),
    ("trueno_gt_apex_shigeno_00", 4963, 130_000),
    ("_205_gti_88", 4576, 135_000),
    ("_5_turbo_80", 4462, 145_000),
    ("trueno_gt_apex_shigeno_00", 4538, 150_000),
    ("camaro_zl1_1le_18", 4557, 155_000),
    ("civic_si_extra_87", 4962, 165_000),
    ("corvette_z06_c5_01", 3494, 180_000),
    ("civic_si_extra_87", 4536, 180_000),
    ("civic_sir2_93", 4535, 200_000),
    ("celica_gt_four_94", 4964, 205_000),
    ("corvette_c8_stingray_20", 4555, 205_000),
    ("impreza_22b_98", 4540, 205_000),
    ("mr2_gts_97", 3410, 215_000),
    ("morris_mini_cooper_s_970_65", 4577, 215_000),
    ("levin_gt_apex_83", 3360, 225_000),
    ("corvette_coupe_63", 4972, 225_000),
    ("sierra_cosworth_rs500_87", 4967, 230_000),
    ("corvette_l46_350_69", 3493, 235_000),
    ("fairlady_240zg_71", 4566, 245_000),
    ("_4_gtl_85", 4966, 265_000),
    ("m3_sport_evo_89", 4572, 270_000),
    ("kpgc110_skyline_gtr_73", 4974, 270_000),
    ("abarth_595_ss_70", 4578, 275_000),
    ("_190e_evo2_91", 4571, 275_000),
    ("r32_gtr_nismo_90", 3429, 275_000),
    ("giulia_sprint_gt_67", 4567, 285_000),
    ("_356_a_1500_gs_carrera_56", 4968, 345_000),
    ("eckert_mustang_mach_40_xx", 4559, 360_000),
    ("f40_92", 3482, 805_000),
    ("f40_92", 4969, 810_000),
)
RARE_USED_CHANCE = 0.5  # of one of them being on sale in a week

# (car, style) of the racing cars at the Legend Cars, for the plain car's price, spread evenly over the rotation
LEGEND_RACERS: tuple[tuple[str, int], ...] = (
    ("stratos_73", 4463),
    ("_155_v6ti_dtm_93", 3465),
    ("mclaren_f1_gtr_lemans_95", 4965),
    ("camaro_z28_race_xx", 4970),
    ("gt40_mk1_66", 4430),
    ("_962c_88", 4700),
    ("s15_silvia_specr_tc_xx", 4541),
    ("viper_gt3_r_15", 4532),
    ("_155_v6ti_dtm_93", 4570),
    ("xj13_66", 4976),
    ("mclaren_f1_gtr_long_97", 3430),
)
# The same for cars nobody sells: only with random prize cars, when the Legend Cars sell the plain ones too
LEGEND_RACERS_PRIZE_CARS: tuple[tuple[str, int], ...] = (
    ("volkswagen_1200_d_race_xx", 4487),
    ("_911_sc_rally_xx", 4461),
    ("volkswagen_1200_d_race_xx", 2972),
    ("kpgc10_skyline_gtr_race_xx", 4565),
    ("volkswagen_1200_d_race_xx", 4471),
    ("levin_gt_tuned_xx", 4537),
    ("volkswagen_1200_d_race_xx", 5147),
    ("mustang_gt_race_xx", 4464),
)

# car -> its finished versions, for the random prize cars (gt4_171.apply takes out NOT_IN_171)
PRIZE_STYLES: dict[str, list[int]] = {}
for _car, _style, *_ in RARE_USED_CARS + LEGEND_RACERS + LEGEND_RACERS_PRIZE_CARS:
    PRIZE_STYLES.setdefault(_car, []).append(_style)

# Styles GT7 1.72 and 1.73 added
NOT_IN_171 = frozenset({4962, 4963, 4964, 4965, 4966, 4967, 4968, 4969, 4970, 4972, 4974, 4975, 4976, 5147})

# The same for the career's own prize cars, without random prizes: DTM Classic's 190 E in its DTM colours, at 665 PP
FIXED_PRIZE_STYLES: dict[str, int] = {"_190e_evo2_91": 4571}

# AI cars that race in a livery: event -> car -> (style, race number) of its 1st, 2nd... copy on the grid.
# DTM Classic: GT7's own DTM cars, all different. The 155s and the first 190 E have 664 to 665 PP, the others 653 to
# 655: the most GT7 has for those cars in racing colours.
AI_LIVERIES: dict[str, dict[str, list[tuple[int, int]]]] = {
    "dtm_classic": {
        "_155_v6ti_dtm_93": [(4570, 7), (3453, 1), (3454, 16), (3455, 37)],
        "_190e_evo2_91": [(4571, 24), (3443, 21), (3447, 23), (3448, 2)],
        "sierra_cosworth_rs500_87": [(3457, 15), (3458, 18), (3459, 26)],
        "m3_sport_evo_89": [(4572, 5), (3452, 29), (3449, 3), (3451, 6)],
    },
}
