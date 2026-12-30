"""The dealers' lines about cars GT7 never sold in their shop.

GT7 only has a line for the cars a shop really sold; for any other car the dealer says the name of the text
("Buddy_ContentCar_UsedCarOwner_normal_..."). Such a car gets what another shop in GT7 says about it: the entry
in gt4_text.bin only names that text (native/text_alias_173.S), so it comes in the player's language.
"""
from __future__ import annotations

from pathlib import Path
import struct

from .dmsb import DmsbTable, load_dms_dir

USED, LEGEND, BRAND = "UsedCarOwner", "Hagerty", "BrandCentralOwner"  # LEGEND: the Legend Cars speak as Hagerty
SHOPS = (USED, LEGEND, BRAND)

# shop -> the shop whose line it takes -> cars
LINES_FROM: dict[str, dict[str, list[str]]] = {
    USED: {
        BRAND: """
        _208_gti_ps_14 _4c_launch_14 _650s_coupe_14 _812_superfast_19 _911_gt3_rs_16 a45_amg_4m_13
        alphard_el_4wd_18 alpine_a110_prm_17 atenza_sedan_xd_l_15 aventador_lp700_4_11 brz_s_15 brz_sti_sport_18
        c_hr_s_18 camaro_ss_16 camaro_zl1_1le_18 carry_kc_12 caterham_seven_sl_r500_12 cayman_gt4_16
        challenger_srt_demon_18 charger_srt_hellcat_15 civic_r_15 clio_rs_220_edc_trophy_15
        clio_rs_220_edc_trophy_16 corvette_c7_14 corvette_c7_zr1_19 corvette_c8_stingray_20 crown_athlete_g_13
        db11_16 ds3_racing_11 eckert_mustang_mach_40_xx f12_berlinetta_12 f150_svt_raptor_11 f8_tributo_19
        f_type_r_coupe_14 focus_rs_18 focus_st_15 genesis_coupe_38_track_13 golf_gti_14 gtr_17 gtr_nismo_17
        hiace_van_dx_16 huracan_lp610_4_15 i3_15 jimny_sierra_jc_18 jimny_xc_18 lancer_evo_final_15 lc500_17
        lfa_10 m2_comp_18 m4_14 mazda3_x_burgundy_19 megane_renaultsport_11 mercedes_amg_c63_s_15
        mercedes_amg_gt_r_17 mercedes_amg_gt_s_14 mustang_gt_premium_fastback_15 nsx_17 polo_gti_14
        r8_v10_plus_16 rc_f_14 rcz_gt_line_15 roadster_s_15 rx8_spirit_r_12 s660_15 shelby_gt350r_16 supra_rz_19
        swift_sports_17 taycan_turbo_s_20 tesla_model_s_sig_perf_12 toyota_86_grmn_16 toyota_86_gt_15
        toyota_86_gt_16 tts_coupe_14 tundra_trd_pro_19 urus_18 v40_t5_rdesign_13 v8_vantage_s_15 vantage_18
        viper_gts_13 wrx_sti_s_14
    """.split(),
        LEGEND: """
        _190e_evo2_91 _356_a_1500_gs_carrera_56 corvette_coupe_63 f40_92 kpgc110_skyline_gtr_73 nismo400r_95
        r8_gordini_rally_66
    """.split(),
    },
    LEGEND: {
        USED: """
        _512bb_76 _911_carrera_rs_cs_95 bmw_30_csl_73 civic_r_97_rm coronet_superbee_383_70
        corvette_convertible_69 corvette_l46_350_69 countach_25th_88 diablo_gt_00 dino_246gt_69 stratos_73
    """.split(),
        BRAND: """
        camaro_z28_race_xx gr010_hybrid_21_ovs22 rx_vision_gt3_concept_20_stl s15_silvia_specr_tc_xx
        viper_gt3_r_15 x2019_comp_19_25anv
    """.split(),
    },
}
# special editions without a line of their own anywhere: the ordinary car's
SAME_AS = {
    "gr010_hybrid_21_ovs22": "gr010_hybrid_21",
    "rx_vision_gt3_concept_20_stl": "rx_vision_gt3_concept_20",
    "x2019_comp_19_25anv": "x2019_comp_19",
}
# the Power Pack's cars, which no shop in GT7 sells (here the Legend Cars do when the prize cars are random)
OWN_LINES: dict[str, str] = {
    "_911_sc_rally_xx": "A 911 Turbo of the 930 generation, made ready for rallies. An engine in the back, a big turbo "
                        "and loose gravel: this one keeps its driver busy.",
    "kpgc10_skyline_gtr_race_xx": "A Skyline GT-R of the KPGC10 generation, tuned for racing. The first GT-Rs made "
                                  "their name on the race track, so it suits this one well.",
    "levin_gt_tuned_xx": "A tuned AE86 Levin. Light, simple and rear-wheel drive: there is hardly a better car to "
                         "learn sliding with.",
    "mustang_gt_race_xx": "A 2015 Ford Mustang turned into a racing car. All of the noise, and none of the comforts "
                          "of the one you see on the street.",
    "supra_rz_lm_road_xx": "A Supra of the JZA80 generation that looks as if it came straight from the race track. "
                           "You may still drive it on the road.",
    "volkswagen_1200_d_race_xx": "A 1966 Beetle made ready for the desert. Simple, light and tough: just what you "
                                 "want when the next workshop is far away.",
}


def _table(shop: str, raw: dict[str, bytes], meta: dict) -> DmsbTable:
    name = f"{shop}CarDescriptionMessages.dmsb"
    return DmsbTable.from_bytes(name, raw[name], meta[name]["row_size"], meta[name]["str_offsets"])


def _car_ids(raw: dict[str, bytes], meta: dict) -> dict[str, int]:
    m = meta["CarCodeList.dmsb"]
    cc = DmsbTable.from_bytes("CarCodeList.dmsb", raw["CarCodeList.dmsb"], m["row_size"], m["str_offsets"])
    return {cc.get_str(r, 0x08): cc.get_i32(r, 0) for r in range(len(cc.rows))}


def _cars(shop: str) -> list[str]:
    cars = [c for of in LINES_FROM[shop].values() for c in of]
    return cars + (list(OWN_LINES) if shop == LEGEND else [])


def _missing(shop: str, tab: DmsbTable, raw: dict[str, bytes], meta: dict) -> list[tuple[int, int, str]]:
    """(row id, car id, car) for the cars GT7's table of this shop leaves out."""
    known = {tab.get_str(r, 0x40) for r in range(len(tab.rows))}
    next_id = max(tab.get_i32(r, 0) for r in range(len(tab.rows))) + 1
    ids = _car_ids(raw, meta)
    cars = [c for c in _cars(shop) if c not in known and c in ids]
    return [(next_id + i, ids[c], c) for i, c in enumerate(cars)]


def _key(shop: str, car: str, row_id: int) -> str:
    return f"Buddy_ContentCar_{shop}_normal_{car}_{row_id}"


def add_dealer_rows(raw: dict[str, bytes], meta: dict) -> int:
    """Cars GT7's dealer tables leave out get a row, so the dealer has something to say about them."""
    added = 0
    for shop in LINES_FROM:
        tab = _table(shop, raw, meta)
        for row_id, car_id, car in _missing(shop, tab, raw, meta):
            tab.rows.append(bytearray(tab.rows[-1]))
            tab.strings.append({0x08: f"{shop}_{car}", 0x38: _key(shop, car, row_id), 0x40: car})
            struct.pack_into("<i", tab.rows[-1], 0, row_id)
            struct.pack_into("<i", tab.rows[-1], 0x18, car_id)
            added += 1
        raw[tab.name] = tab.to_bytes()
    return added


def dealer_texts(dms_dir: Path) -> list[tuple[str, str, str]]:
    """(page, key, value) for gt4_text.bin, from GT7's own tables."""
    from .gt4_halls import luca_lines
    meta, raw = load_dms_dir(dms_dir)
    keys: dict[str, dict[str, str]] = {}
    for shop in SHOPS:
        tab = _table(shop, raw, meta)
        keys[shop] = {tab.get_str(r, 0x40): tab.get_str(r, 0x38) for r in range(len(tab.rows))}
        if shop in LINES_FROM:
            keys[shop].update({car: _key(shop, car, row_id) for row_id, _, car in _missing(shop, tab, raw, meta)})
    out = []
    for shop, sources in LINES_FROM.items():
        for source, cars in sources.items():
            for car in cars:
                line = keys[source].get(SAME_AS.get(car, car))
                if car in keys[shop] and line:
                    out.append(("", keys[shop][car], f"\x04BuddyContentCar{source}\0{line}"))
    out += [("", keys[LEGEND][car], luca_lines(text)) for car, text in OWN_LINES.items() if car in keys[LEGEND]]
    return out
