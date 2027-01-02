#!/usr/bin/env python3
"""Build and install the GT4 Career archives:
  1. Native 311-table GPB4 database -> download0/APP_DATA/gt4_dmsdata.gpb
     - PavilionLevel.dmsb: All World Map pavilions unlocked from Level 0
     - TuningShopLevel.dmsb: Every tab unlocked at Level 0, as GT4 had no level gates
       (the Race Shop button and wet tyres need Extreme)
     - CollectorsLevelReward.dmsb: GT Auto Engine Swaps unlocked at Level 0
     - LocationUnlock.dmsb: Remove Collector-Level walls on update circuits
     - InvitationCar.dmsb: Clear all 10 roulette RNG car locks (22.61M Cr of hypercars!)
     - Quests.dmsb: Disable all 29 forced hand-holding tutorial popups (id < 200 -> req=9 Never)
     - CarCodeList.dmsb: Sync @0x38 base prices for all 106 UCD & repriced LCD cars
       (eliminates the 90-car buy-and-sell infinite credit arbitrage glitch!)
     - CleanRaceBonusCoeff.dmsb: Rebalance Clean Race Bonus from +50% -> +25% (0.25)
     - RaceEventRewards.dmsb:
         * Circuit Experience bonuses at GT4 pay (gp_mod.circuit_experience_bonus)
         * Re-tier License prizes cleanly to match Acts 1-6 without eclipsing starters
           or causing a 12M Cr zero-shopping surplus
  2. Native 1,352-race GPB4 archive -> download0/APP_DATA/gt4_gp.gpb
  3. 100-week GT4 Used Car Lot + Rebalanced Legend Car Dealer -> shop_catalog_1710.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct

from .dmsb import DmsbTable, dms_gpb_prefix, load_dms_dir
from .gp_mod import (
    AUTUMN_RING_HOST_FOLDER,
    AUTUMN_RING_ONE_MAKE,
    CLASSIC_LAYOUT_SWAPS,
    GP_VANILLA_DIR,
    HISTORIC_RACE_STEMS,
    MR_CHALLENGE_STEMS,
    OUT_GP_GPB,
    RR_CHALLENGE_STEMS,
    build_gt4_gp_gpb,
    circuit_experience_bonus,
    required_license_for_event,
)
from .dealer_lines import add_dealer_rows
from .gpb4 import pack_gpb4
from .paths import INSTALLER_ROOT, RygtPaths, default_rygt_root
from .rtext_mod import GT4_EVENT_FOLDER_ORDER, build_gt4_text_bin, event_title
from . import ai_paints, gt4_171, pictures
from .gt4_halls import apply_tables as apply_gt4_halls, configure_prizes, prize_seed as hall_prize_seed, prize_style, random_licence_prizes
from .paint import paint_counts, random_paint

# Folders that are not in the vanilla directory (@0x28 == 0): borrow an unused EventType
# id so they get a logo/unlock id. 24 = 'classic_gt'.
GT4_FOLDER_FALLBACK_TYPE: dict[str, int] = {"44_-_World_Classic_Car_Week": 24}
from .shop import (
    DEFAULT_VANILLA_PATH,
    BRAND_PRICE_OVERRIDES,
    GIFT_CAR_VALUES,
    LEGEND_PRICE_OVERRIDES,
    PRIZE_CAR_VALUES,
    SPECS_BY_LABEL,
    generate_day_lot,
    legend_prices,
    write_all_100_week_lots,
)

PROJECT_ROOT = INSTALLER_ROOT
DMS_VANILLA_DIR = PROJECT_ROOT / "data/extracted/dmsdata"
GT7_DB_DIR = PROJECT_ROOT / "data/gt7db"

RYGT_DIR = default_rygt_root()
_DEFAULT_PATHS = RygtPaths.from_root(RYGT_DIR)
OUT_DMS_GPB = _DEFAULT_PATHS.dms_gpb
OUT_SHOP_JSON = _DEFAULT_PATHS.shop_catalog

# License & Mission prize table (all labels verified in CarCodeList.dmsb,
# ZERO duplicates with Hall event prizes or Day-1 starters; ALL 5 Prize-Only Unicorns natively earnable!)
LICENSE_PRIZES_V03: dict[str, str] = {
    # GT4 career fork: GT4's licence prizes were mostly worthless concepts; none are in GT7, so each
    # slot gets a cheap GT7 car in the same spirit that is no prize anywhere else (completion = GT4's
    # completion prize, all gold = GT4's all-gold prize; GT7 has no all-silver slot).
    "license_b_completed": "polo_gti_14",              # VW Lupo 1.4 '02
    "license_b_all_gold": "beat_91",                   # Honda S500 '63
    "license_a_completed": "camaro_ss_16",             # Pontiac Sunfire GXP Concept '02 (GM)
    "license_a_all_gold": "r33_gtr_v_97",              # Nissan Skyline GT-R '01
    "license_ib_completed": "s_fr_racing_16",          # Nike One 2022 (concept)
    "license_ib_all_gold": "r8_gordini_rally_66",  # Jensen-Healey Interceptor Mk.III '74 (a European classic; the Mini is the Mini meeting's prize)
    "license_ia_completed": "s14_ks_aero_96",          # NISMO 270R '94 (S14 Silvia)
    "license_ia_all_gold": "supra_30gt_turbo_a_88",    # Dome Zero '78 (Japanese wedge GT)
    "license_s_completed": "mustang_mach1_71",         # Mercury Cougar XR-7 '67 (Ford pony car)
    "license_s_all_gold": "_500_f_68",                 # Ford Model T Tourer '15 (antique runabout)
    # Native in-game trophy home for Prize-Only Unicorn #2 (Escudo)
    "mission_7_all_gold": "escudo_pikespeak_98",       # Human Comedy 1-Hour Endurances All-Gold!
    # GT4 career fork: master licence all-gold prizes = GT4-era legends, by far the dearest for S
    # (completion rows stay empty, as in vanilla). None of these is a prize anywhere else.
    "master_license_b_all_gold": "_2000_gt_67",        # Toyota 2000GT (the Dino 246 GT is the 1000 Miles! prize)
    "master_license_a_all_gold": "countach_25th_88",   # Countach 25th Anniversary '88, 250,000
    "master_license_ib_all_gold": "_300sl_coupe_54",   # 300 SL Coupe '54, 237,700
    "master_license_ia_all_gold": "gt40_mk1_66",       # GT40 Mark I '66, 675,000
    "master_license_s_all_gold": "_787b_91",           # 787B '91, 3,500,000
}

# Brand Central Prize-Only Unicorns: clear CarFlags.dmsb byte[0x14] = 0 so they CANNOT be bought!
# Only with the standard prize cars: with random ones nothing is prize-only.
BRAND_CENTRAL_LOCKED_UNICORNS: frozenset[str] = frozenset({
    # GT4 career fork: the Tomahawk X is no longer the Master IA prize, so it stays buyable
    "srt_tr_vision_gt_35",
    "srt_lr_vision_gt_35",
    "srt_st_vision_gt_35",
    # GT4 career fork: the X2019 is no longer a licence prize, so it stays buyable
    "x2014_std_14",
    "rx_vision_gt3_concept_20",  # RX-8 Cup's prize, only won there
})

# Native Per-Cup GT4 Hall Prize Cars — Tier B: All 10 World Circuits Championships (3-card picker!)
CHAMPIONSHIP_PRIZES_V05: dict[str, str] = {
    # Champ 1: High Speed Ring Cup (Act 1 Opener)
    "WC_C_1_1": "a112_abarth_85",
    "WC_C_1_2": "sports_800_65",
    "WC_C_1_3": "s800_66",
    # Champ 2: Tokyo Highway Parade (Act 1 FF/Tuner)
    "WC_C_2_1": "integra_r_95",
    "WC_C_2_2": "civic_r_97",
    "WC_C_2_3": "integra_r_98",
    # Champ 3: Petit Alsace Cup (Act 1 MR/RR)
    "WC_C_3_1": "_5_turbo_80",
    "WC_C_3_2": "alpine_a110_1600s_68",
    "WC_C_3_3": "clio_sport_v6_00",
    # Champ 4: Trial Mountain Cup (Act 1 Clubman Graduation)
    "WC_C_4_1": "lancer_evo3_gsr_95",
    "WC_C_4_2": "_180sx_x_96",
    "WC_C_4_3": "celica_gt_four_94",
    # Champ 5: Asia-Oceania Championship (Act 2 Japan)
    "WC_C_5_1": "supra_rz_97",
    "WC_C_5_2": "rx7_r_91",
    "WC_C_5_3": "r32_gtr_v2_94",
    # Champ 6: European Championship (Act 2 Europe)
    "WC_C_6_1": "m3_89",
    "WC_C_6_2": "m3_97",
    "WC_C_6_3": "alpine_a110_prm_17",
    # Champ 7: Pan-American Championship (Act 2 USA)
    "WC_C_7_1": "mustang_mach1_71",
    "WC_C_7_2": "corvette_zr1_90",
    "WC_C_7_3": "viper_gts_02",
    # Champ 8: World Touring Car 600 Championship (Act 3 Gr.4)
    "WC_C_8_1": "_155_v6ti_dtm_93",
    "WC_C_8_2": "v8_vantage_gt4m_xx",
    "WC_C_8_3": "castrol_toms_supra_97",
    # Champ 9: World Touring Car 700 Championship (Act 3 Rally & Supercar)
    "WC_C_9_1": "quattro_s1_pikespeak_87",
    "WC_C_9_2": "_205_t16_wrc_ev2_86",
    "WC_C_9_3": "_458_italia_09",
    # Champ 10: World GT Series 800 Championship (Act 4 GT3 & GT1)
    "WC_C_10_1": "_911_rsr_17",
    "WC_C_10_2": "clk_lm_98",
    "WC_C_10_3": "alpine_a220_68",
}

# Native Per-Cup GT4 Hall Prize Cars — Tier C: All 12 Bonus Race Menu Books (MB901..MB912)
# Flipped from Roulette Tickets (type=9) -> Direct GT4 Trophy Car Rewards (type=3), Collector Level 0!
BONUS_CUP_PRIZES_V05: dict[str, str] = {
    "MB901_REWARD_0": "s800_66",                  # Lightweight K-Cup
    "MB902_REWARD_0": "sports_800_65",            # Sunday Cup, all races (race book prototype)
    "MB903_REWARD_0": "mp4_4_88",                 # Gr.1 Prototype Series (Prize-Only Unicorn!)
    "MB904_REWARD_0": "_787b_91",                 # Neo-Classic Competition (Group C legend!)
    "MB905_REWARD_0": "escudo_pikespeak_98",      # Hypercar Parade (Prize-Only Unicorn!)
    "MB906_REWARD_0": "_180sx_x_96",              # Silvia Sisters
    "MB907_REWARD_0": "mustang_mach1_71",         # Historic Sports Car Masters
    "MB908_REWARD_0": "mazda_lm55_vision_gt_14",  # Super Formula Cup (VGT bridge!)
    "MB909_REWARD_0": "zonda_r_09",               # World Touring Car 900 (Track Hypercar!)
    "MB910_REWARD_0": "chaparral_2j_race_70",     # Nations Cup / X2019 (Prize-Only Unicorn!)
    "MB911_REWARD_0": "_5_turbo_80",              # Suzuki Jimny Cup
    "MB912_REWARD_0": "_155_v6ti_dtm_93",         # Evolution Meeting (Gr.4 DTM icon!)
}

# Native Per-Cup GT4 Hall Prize Cars — Tier D: Act-1/Act-2 Single-Cup Race Podium Drops
# Synced 1-to-1 across BOTH CommonReward.dmsb (MBxxx_CARCOLLECTION_0..2) AND CarCollection.dmsb!
ACT1_COLLECTION_PRIZES_V05: dict[int, tuple[str, tuple[str, str, str]]] = {
    11: ("MB601_CARCOLLECTION_", ("sports_800_65", "copen_activetop_02", "a112_abarth_85")),          # Sunday Cup
    12: ("MB623_CARCOLLECTION_", ("a112_abarth_85", "morris_mini_cooper_s_970_65", "s800_66")),       # Sunday Cup Classic
    13: ("MB611_CARCOLLECTION_", ("civic_r_97", "integra_r_95", "integra_r_98")),                     # FF Challenge
    14: ("MB604_CARCOLLECTION_", ("abarth_595_ss_70", "r8_gordini_rally_66", "alpine_a110_1600s_68")),# RR Classic / Euro 400
    15: ("MB602_CARCOLLECTION_", ("levin_gt_apex_83", "_180sx_x_96", "lancer_evo3_gsr_95")),          # FR Challenge
    16: ("MB624_CARCOLLECTION_", ("beat_91", "_5_turbo_80", "clio_sport_v6_00")),                     # MR Challenge
    20: ("MB622_CARCOLLECTION_", ("celica_gt_four_94", "lancer_evo4_96", "impreza_coupe_wrx_sti6_99")),# 4WD Challenge
}


# Free roam: menu books whose only rewards are unlocks (no-ops once every track, folder and
# championship is open) pay out a roulette ticket instead. Stars follow the vanilla ticket curve
# by Cafe order (books 1-10: 1*, 11-18: 2*, 19-26: 3*, 27-38: 4*).
# reward row converted -> (GiftItem id, ticket stars)
FREEROAM_TRACK_BOOK_TICKETS: dict[str, tuple[int, int]] = {
    "MB603_REWARD_0": (10603, 1),  # #2  Try License (B-1)
    "MB609_REWARD_0": (10609, 1),  # #4  Championship 1
    "MB616_REWARD_0": (10610, 1),  # #6  Own a tuned FF car (400-430 PP)
    "MB613_REWARD_0": (10613, 1),  # #8  Wash a car
    "MB629_REWARD_0": (10629, 2),  # #12 Championship 3 (was a pavilion level)
    "MB620_REWARD_0": (10620, 2),  # #13 Try a mission
    "MB625_REWARD_0": (10625, 2),  # #16 Scapes photo
    "MB639_REWARD_0": (10639, 2),  # #17 Championship 4
    "MB649_REWARD_0": (10649, 3),  # #21 Championship 5
    "MB626_REWARD_0": (10626, 3),  # #24 Try Circuit Experience
    "MB659_REWARD_0": (10659, 3),  # #25 Championship 6
    "MB664_REWARD_0": (10664, 4),  # #28 Wide-body American car
    "MB674_REWARD_1": (10674, 4),  # #30 Porsche at 650 PP
    "MB679_REWARD_0": (10679, 4),  # #33 Championship 8
    "MB689_REWARD_0": (10689, 4),  # #36 Championship 9
}
# Also applied in Menu Book mode: rows that are no-ops there too (pavilions are all open already).
FREEROAM_UNLOCK_SCRIPT = (
    "try { main::gt7::CommonControls::PlayerStatusControl().UnlockAllLocation(); } catch (e) {\n"
    "  try { main::GTGameSystem::PlayerStatus::MSystemBehavior().UnlockAllLocation(); } catch (e2) {}\n}\n"
    "try {\n  var wcb = main::GTGameSystem::WorldMap::MWorldCircuitBehavior();\n"
    "  wcb.UnlockAllEventType();\n  wcb.UnlockAllChampionship();\n} catch (e) {}\n"
)

TICKETS_IN_ALL_MODES: frozenset[str] = frozenset({"MB629_REWARD_0"})

# Update tracks (Watkins Glen ... Autumn Ring) are unlocked in vanilla only by Collector Level,
# and step 4 removes those gates, which means they never unlock (tested in-game: a new menu book
# career opens only the book tracks). So each one becomes a reward of the first menu book that
# opens a race on it. Opening one location also opens the other layouts of its track (rows of
# LocationUnlock with the same track folder), as the Nurburgring layouts do with the Nordschleife.
# Spare CommonReward rows (dev test rows and legacy LOCATION_* rows no table points at) carry them.
# (spare CommonReward id, location id, QuestRewards id that gets it)
UPDATE_TRACK_UNLOCKS: tuple[tuple[int, int, int], ...] = (
    (8,  228, 10601),  # Autumn Ring (all layouts): book 1 accepted (Sunday Cup on the Mini layout)
    (15, 14,  603),    # Watkins Glen: book 2 completed (opens Clubman Cup Plus)
    (19, 227, 10604),  # SUGO: book 7 accepted (opens European Sunday Cup 400)
    (24, 16,  10604),  # Grand Valley: book 7 accepted (European Sunday Cup 400)
    (25, 156, 10624),  # Eiger Nordwand: book 11 accepted (European Sunday Cup 500)
    (28, 15,  10633),  # Road Atlanta: book 14 accepted (American FR Challenge)
    (32, 17,  10622),  # Lake Louise: book 19 accepted (Japanese 4WD Challenge)
    (7,  40,  10682),  # Gilles Villeneuve: book 34 accepted (Schwarzwald League)
    (36, 158, 10693),  # Yas Marina: book 38 accepted (Ferrari Circuit Challenge)
)


def _unlock_update_tracks(raw: dict[str, bytes], meta: dict) -> int:
    def tab(n: str) -> DmsbTable:
        m = meta[n]
        return DmsbTable.from_bytes(n, raw[n], m["row_size"], m["str_offsets"])

    cr, qr, lu = tab("CommonReward.dmsb"), tab("QuestRewards.dmsb"), tab("LocationUnlock.dmsb")
    known_locations = {lu.get_i32(r, 0x00) for r in range(len(lu.rows))}
    cr_row = {cr.get_i32(r, 0x00): r for r in range(len(cr.rows))}
    qr_row = {qr.get_i32(r, 0x00): r for r in range(len(qr.rows))}
    template = next(r for r in range(len(cr.rows)) if cr.get_str(r, 0x08) == "MB601_UNLOCK_0")
    done = 0
    for spare_id, location, reward_id in UPDATE_TRACK_UNLOCKS:
        if location not in known_locations or spare_id not in cr_row or reward_id not in qr_row:
            continue  # e.g. SUGO and Autumn Ring before 1.72/1.73
        r, q = cr_row[spare_id], qr_row[reward_id]
        slot = next((o for o in range(0x20, 0x38, 4) if qr.get_i32(q, o) in (0, spare_id)), None)
        if slot is None:
            continue
        cr.rows[r][0x10:] = cr.rows[template][0x10:]  # type 8 (location) row layout
        cr.set_i32(r, 0x34, location)
        qr.set_i32(q, slot, spare_id)
        done += 1
    raw["CommonReward.dmsb"], raw["QuestRewards.dmsb"] = cr.to_bytes(), qr.to_bytes()
    return done


def skip_chore_books(raw: dict[str, bytes], meta: dict) -> list[tuple[int, int, int]]:
    """Free roam: drop task-type menu books (Quests @0x18 == 4) from the Cafe chain.

    The book after each chore now starts when the chore's predecessor is completed, the chore is
    set to 'Never', and the chore's completion rewards move into the next book's reward group.
    Returns (chore, next_book, rewards_moved) per skipped book.
    """
    def tab(n: str) -> DmsbTable:
        return DmsbTable.from_bytes(n, raw[n], meta[n]["row_size"], meta[n]["str_offsets"])

    q, comb, qr = tab("Quests.dmsb"), tab("QuestRequirementConbinations.dmsb"), tab("QuestRewards.dmsb")
    comb_row = {comb.get_i32(r, 0x00): r for r in range(len(comb.rows))}
    qr_row = {qr.get_i32(r, 0x00): r for r in range(len(qr.rows))}
    done = lambda qid: qid * 10000 + 9999  # "MBxxx completed" requirement id
    books = sorted(
        (q.get_i32(r, 0x10), r) for r in range(len(q.rows)) if q.get_str(r, 0x08).startswith("MB")
    )
    out = []
    for _order, r in books:
        if q.get_i32(r, 0x18) != 4:
            continue
        chore = q.get_i32(r, 0x00)
        start = comb_row.get(q.get_i32(r, 0x14))
        if start is None:
            continue
        prev_done = comb.get_i32(start, 0x10)  # requirement that opened the chore
        # Books that open once the chore is completed
        nxt = [
            rr for rr in range(len(q.rows))
            if q.get_i32(rr, 0x14) in comb_row and comb.get_i32(comb_row[q.get_i32(rr, 0x14)], 0x10) == done(chore)
        ]
        if len(nxt) != 1:
            continue  # end of chain or branching: keep the chore
        nr = nxt[0]
        comb.set_i32(comb_row[q.get_i32(nr, 0x14)], 0x10, prev_done)
        q.set_i32(r, 0x14, 9)  # QuestRequirements 9 = Never
        # Move the chore's completion rewards into the next book's free reward slots
        src, dst = qr_row.get(q.get_i32(r, 0x1c)), qr_row.get(q.get_i32(nr, 0x1c))
        moved = 0
        if src is not None and dst is not None:
            slots = range(0x20, 0x38, 4)
            for so in slots:
                rid = qr.get_i32(src, so)
                free = [d for d in slots if qr.get_i32(dst, d) == 0]
                if rid and free:
                    qr.set_i32(dst, free[0], rid)
                    qr.set_i32(src, so, 0)
                    moved += 1
        out.append((chore, q.get_i32(nr, 0x00), moved))
    raw["Quests.dmsb"], raw["QuestRequirementConbinations.dmsb"], raw["QuestRewards.dmsb"] = (
        q.to_bytes(), comb.to_bytes(), qr.to_bytes())
    return out


# Race books: MenuBookRace id -> series folder. The book lists every race in that folder.
RACE_BOOK_SERIES: dict[int, str] = {
    1: "Lightweight_K_Cup",  # MB901
    2: "01_-_SundayCup",     # MB902 (was Vision GT Trophy)
}
RACE_BOOK_SLOTS = 10  # (type, event id) pairs from @0x14; vanilla fills 3

# Main Cafe books turned into race books (Quests @0x18 kind 5, @0x68 = MenuBookRace id).
# Extra Menus stay hidden until the main chain is done, so the test lives in the chain.
# quest id -> (MenuBookRace id, prize car label for its REWARD_0 row)
RACE_BOOK_QUESTS: dict[int, tuple[int, str]] = {
    601: (2, "sports_800_65"),  # book 1: Sunday Cup, all races
    623: (1, "s800_66"),        # next book: Lightweight K-Cup, all races
}


def fill_race_books(raw: dict[str, bytes], meta: dict) -> int:
    """Point each RACE_BOOK_SERIES book at all races of its series (and the series' folder)."""
    et_m, ef_m, mbr_m = meta["EventTable.dmsb"], meta["EventFolder.dmsb"], meta["MenuBookRace.dmsb"]
    et = DmsbTable.from_bytes("EventTable.dmsb", raw["EventTable.dmsb"], et_m["row_size"], et_m["str_offsets"])
    ef = DmsbTable.from_bytes("EventFolder.dmsb", raw["EventFolder.dmsb"], ef_m["row_size"], ef_m["str_offsets"])
    mbr = DmsbTable.from_bytes("MenuBookRace.dmsb", raw["MenuBookRace.dmsb"], mbr_m["row_size"], mbr_m["str_offsets"])
    folder_type = {ef.get_str(r, 0x08): ef.get_i32(r, 0x28) for r in range(len(ef.rows))}
    filled = 0
    for r in range(len(mbr.rows)):
        folder = RACE_BOOK_SERIES.get(mbr.get_i32(r, 0x00))
        if not folder:
            continue
        races = sorted({
            et.get_i32(e, 0x00) for e in range(len(et.rows))
            if et.get_str(e, 0x08) == folder and et.get_str(e, 0x90) == "GTWorldRace"
        })
        if not races:
            continue
        if len(races) > RACE_BOOK_SLOTS:
            print(f"  Note: {folder} has {len(races)} races; its book lists the first {RACE_BOOK_SLOTS}.")
            races = races[:RACE_BOOK_SLOTS]
        if folder_type.get(folder):
            mbr.set_i32(r, 0x10, folder_type[folder])
        for i in range(RACE_BOOK_SLOTS):
            ev = races[i] if i < len(races) else 0
            mbr.set_i32(r, 0x14 + 8 * i, 3 if ev else 0)
            mbr.set_i32(r, 0x18 + 8 * i, ev)
        filled += 1
    raw["MenuBookRace.dmsb"] = mbr.to_bytes()

    q_m, cr_m, cc_m = meta["Quests.dmsb"], meta["CommonReward.dmsb"], meta["CarCodeList.dmsb"]
    q = DmsbTable.from_bytes("Quests.dmsb", raw["Quests.dmsb"], q_m["row_size"], q_m["str_offsets"])
    cr = DmsbTable.from_bytes("CommonReward.dmsb", raw["CommonReward.dmsb"], cr_m["row_size"], cr_m["str_offsets"])
    cc = DmsbTable.from_bytes("CarCodeList.dmsb", raw["CarCodeList.dmsb"], cc_m["row_size"], cc_m["str_offsets"])
    car_id = {cc.get_str(r, 0x08): cc.get_i32(r, 0x00) for r in range(len(cc.rows))}
    reward_row = {cr.get_str(r, 0x08): r for r in range(len(cr.rows))}
    for r in range(len(q.rows)):
        spec = RACE_BOOK_QUESTS.get(q.get_i32(r, 0x00))
        if not spec:
            continue
        q.set_i32(r, 0x18, 5)        # book kind: race book
        q.set_i32(r, 0x68, spec[0])  # MenuBookRace id
        rr = reward_row[f"MB{q.get_i32(r, 0x00)}_REWARD_0"]
        cr.set_i32(rr, 0x10, 3)      # car reward, same shape as MB901_REWARD_0
        cr.set_i32(rr, 0x18, car_id[spec[1]])
        cr.set_i32(rr, 0x1c, -2)
        cr.set_i32(rr, 0x38, 0)
    raw["Quests.dmsb"], raw["CommonReward.dmsb"] = q.to_bytes(), cr.to_bytes()

    # A book's step checks are script expressions. Collection books ask
    # IsQuestCarCollectionCompleted (true at once for a book with no collection) and wait for
    # the collection message; race books ask IsQuestRaceCompleted and the quest status (as MB901).
    rs_m = meta["RequirementStatusTypes.dmsb"]
    rs = DmsbTable.from_bytes("RequirementStatusTypes.dmsb", raw["RequirementStatusTypes.dmsb"],
                              rs_m["row_size"], rs_m["str_offsets"])
    for r in range(len(rs.rows)):
        qid, step = divmod(rs.get_i32(r, 0x00), 10000)
        if qid not in RACE_BOOK_QUESTS:
            continue
        if step == 2:
            rs.set_str(r, 0x10, f"b.IsQuestRaceCompleted({qid})")
            rs.set_str(r, 0x18, "==")
            rs.set_str(r, 0x20, "true")
        elif step == 9999:
            rs.set_str(r, 0x10, f"b.GetQuestStatusByDataID({qid})")
            rs.set_str(r, 0x18, ">=")
            rs.set_str(r, 0x20, "GTGame.UserData::QUESTSTATUS::QUEST_STATUS_COMPLETE")
    raw["RequirementStatusTypes.dmsb"] = rs.to_bytes()
    return filled


def _add_autumn_ring_one_make(et: DmsbTable) -> int:
    def folder_rows(folder: str) -> list[int]:
        return [r for r in range(len(et.rows)) if et.get_str(r, 0x08) == folder]

    def move_to_block_end(r: int, folder: str) -> int:
        row, strs = et.rows.pop(r), et.strings.pop(r)
        at = max(folder_rows(folder)) + 1
        et.rows.insert(at, row)
        et.strings.insert(at, strs)
        return at

    if not folder_rows("GTCourse_autumn"):  # no Autumn Ring before 1.73
        return 0
    added = 0
    for stem, spec in AUTUMN_RING_ONE_MAKE.items():
        course_folder = spec.get("course", "GTCourse_autumn")
        course = folder_rows(course_folder)
        if not course:
            continue
        course_id = et.get_i32(course[0], 0x10)
        host_folder = spec.get("host", AUTUMN_RING_HOST_FOLDER)
        host = folder_rows(host_folder)
        if not host:
            continue
        host_id = et.get_i32(host[0], 0x10)
        ev = next((r for r in range(len(et.rows)) if et.get_i32(r, 0x00) == int(stem)), None)
        spare = next((r for r in range(len(et.rows)) if et.get_i32(r, 0x00) == int(spec["spare"])), None)
        if ev is None or spare is None:
            continue
        et.set_str(ev, 0x08, host_folder)
        et.set_i32(ev, 0x10, host_id)
        et.set_str(ev, 0x18, spec["track"][1])
        et.set_str(ev, 0xA0, spec["banner"])
        row_id = et.get_i32(spare, 0x98)
        et.rows[spare], et.strings[spare] = bytearray(et.rows[ev]), dict(et.strings[ev])
        et.set_str(spare, 0x08, course_folder)
        et.set_i32(spare, 0x10, course_id)
        et.set_i32(spare, 0x98, row_id)
        ev = move_to_block_end(ev, host_folder)
        et.set_i32(ev, 0x14, len(folder_rows(host_folder)) - 1)
        spare = next(r for r in range(len(et.rows)) if et.get_i32(r, 0x00) == int(stem) and et.get_str(r, 0x08) == course_folder)
        move_to_block_end(spare, course_folder)  # 10c sorts the track cards and sets @0x14
        added += 1
    return added


def build_gt4_dms_tables(
    dms_dir: Path = DMS_VANILLA_DIR, campaign: str = "menubook", skip_chores: bool = False,
    vanilla_shop: Path | None = None,
) -> tuple[dict[str, bytes], dict[str, int]]:
    """Apply the table changes to the 311 vanilla .dmsb tables.
    Returns (table_bytes_by_name, summary_counts)."""
    meta, raw = load_dms_dir(dms_dir)
    stats: dict[str, int] = {}

    # 1. PavilionLevel.dmsb: unlock all World Map pavilions at every level (0..11 match level 12)
    pl_m = meta["PavilionLevel.dmsb"]
    pl = DmsbTable.from_bytes("PavilionLevel.dmsb", raw["PavilionLevel.dmsb"], pl_m["row_size"], pl_m["str_offsets"])
    full_unlock_row = pl.rows[12]
    pav_changed = 0
    for r in range(12):
        pl.rows[r][0x18:0x58] = full_unlock_row[0x18:0x58]
        pav_changed += 1
    raw["PavilionLevel.dmsb"] = pl.to_bytes()
    stats["pavilion_levels_unlocked"] = pav_changed

    # 2. TuningShopLevel.dmsb: every tab at Lv 0, as GT4 had no level gates. The game also shows
    # the Race Shop button on race menus only once the Extreme tab is open, and the intermediate,
    # wet and snow tyres are in that tab (needed for the random rain).
    ts_m = meta["TuningShopLevel.dmsb"]
    ts = DmsbTable.from_bytes("TuningShopLevel.dmsb", raw["TuningShopLevel.dmsb"], ts_m["row_size"], ts_m["str_offsets"])
    ts_changed = 0
    for r in range(len(ts.rows)):
        if ts.get_i32(r, 0x10) != 0:
            ts.set_i32(r, 0x10, 0)
            ts_changed += 1
    raw["TuningShopLevel.dmsb"] = ts.to_bytes()
    stats["tuning_tabs_rebalanced"] = ts_changed

    # 3. CollectorsLevelReward.dmsb: move the Engine Swap unlock (@0x2c=1) from Level 50 -> Level 0
    clr_m = meta["CollectorsLevelReward.dmsb"]
    clr = DmsbTable.from_bytes("CollectorsLevelReward.dmsb", raw["CollectorsLevelReward.dmsb"], clr_m["row_size"], clr_m["str_offsets"])
    for r in range(len(clr.rows)):
        if clr.get_i32(r, 0x00) == 0:
            clr.set_i32(r, 0x2c, 1)
        elif clr.get_i32(r, 0x2c) == 1:
            clr.set_i32(r, 0x2c, -1)
    raw["CollectorsLevelReward.dmsb"] = clr.to_bytes()

    # 4. LocationUnlock.dmsb: remove Collector-Level gates (i_04 > 0 -> -1)
    lu_m = meta["LocationUnlock.dmsb"]
    lu = DmsbTable.from_bytes("LocationUnlock.dmsb", raw["LocationUnlock.dmsb"], lu_m["row_size"], lu_m["str_offsets"])
    lu_changed = 0
    for r in range(len(lu.rows)):
        if lu.get_i32(r, 0x04) > 0:
            lu.set_i32(r, 0x04, -1)
            lu_changed += 1
    raw["LocationUnlock.dmsb"] = lu.to_bytes()
    stats["location_level_gates_removed"] = lu_changed

    # 5. InvitationCar.dmsb: neutralize all 10 roulette RNG invitation locks safely
    # (keep nrows=10 intact for DMSB binary-search safety; set car_id=-1 & label="" so no car matches!)
    inv_m = meta["InvitationCar.dmsb"]
    inv = DmsbTable.from_bytes("InvitationCar.dmsb", raw["InvitationCar.dmsb"], inv_m["row_size"], inv_m["str_offsets"])
    inv_cleared = 0
    for r in range(len(inv.rows)):
        inv.set_i32(r, 0x00, -1)
        inv.set_str(r, 0x08, "")
        inv_cleared += 1
    raw["InvitationCar.dmsb"] = inv.to_bytes()
    stats["invitations_cleared"] = inv_cleared

    # 6. Quests.dmsb: disable all 29 forced tutorial popups (id < 200 -> req = 9 'Never')
    # AND unlock all 12 Bonus Race Menu Books (MB901..MB912: Collector Level @0x78 -> 0!)
    q_m = meta["Quests.dmsb"]
    q = DmsbTable.from_bytes("Quests.dmsb", raw["Quests.dmsb"], q_m["row_size"], q_m["str_offsets"])
    tut_disabled = 0
    bonus_unlocked = 0
    for r in range(len(q.rows)):
        qid = q.get_i32(r, 0x00)
        if 0 < qid < 200:
            q.set_i32(r, 0x14, 9)  # QuestRequirements id=9 ('Never')
            tut_disabled += 1
        elif 901 <= qid <= 912:
            if q.get_i32(r, 0x78) != 0:
                q.set_i32(r, 0x78, 0)  # Remove Collector Level 20-50 wall (gated by Licenses instead!)
                bonus_unlocked += 1
    q.set_str(0, 0x20, "GT4_IN_GT7_V08_ACTIVE")
    raw["Quests.dmsb"] = q.to_bytes()
    stats["tutorial_quests_disabled"] = tut_disabled
    stats["bonus_cups_unlocked"] = bonus_unlocked

    # 7. CarCodeList.dmsb: sync @0x38 base prices for ALL 89 LCD cars + ALL 106 UCD cars
    # (eliminates 100% of UCD AND Legend Car Dealer buy-and-sell infinite credit arbitrage!)
    cc_m = meta["CarCodeList.dmsb"]
    cc = DmsbTable.from_bytes("CarCodeList.dmsb", raw["CarCodeList.dmsb"], cc_m["row_size"], cc_m["str_offsets"])
    price_sync_map: dict[str, int] = {}
    shop_path = vanilla_shop or DEFAULT_VANILLA_PATH
    if shop_path.exists():
        # Include ALL generated LCD car prices (so zero undervalued RyGT <=1M classics remain!)
        price_sync_map.update(legend_prices(json.loads(shop_path.read_text(encoding="utf-8"))))
    price_sync_map.update(LEGEND_PRICE_OVERRIDES)
    price_sync_map.update(BRAND_PRICE_OVERRIDES)
    if hall_prize_seed() is None:
        price_sync_map.update(PRIZE_CAR_VALUES)
    else:  # random prize cars: every car is worth something
        price_sync_map.update({lbl: v for lbl, v in PRIZE_CAR_VALUES.items() if v})
        price_sync_map.update(GIFT_CAR_VALUES)
    for lbl, spec in SPECS_BY_LABEL.items():
        # price when new: the game buys cars back for 25% of it x the mileage factor the dealer uses too
        price_sync_map[lbl] = spec.base_price
    prices_synced = 0
    for r in range(len(cc.rows)):
        lbl = cc.get_str(r, 0x08)
        if lbl in price_sync_map:
            new_p = int(price_sync_map[lbl])
            if cc.get_i32(r, 0x38) != new_p:
                cc.set_i32(r, 0x38, new_p)
                prices_synced += 1
    raw["CarCodeList.dmsb"] = cc.to_bytes()
    stats["car_base_prices_synced"] = prices_synced

    # 7b. CarFlags.dmsb: lock game-breaking Prize-Only Unicorns out of Brand Central (byte[0x14]=0)
    cf_m = meta["CarFlags.dmsb"]
    cf = DmsbTable.from_bytes("CarFlags.dmsb", raw["CarFlags.dmsb"], cf_m["row_size"], cf_m["str_offsets"])
    unicorns_locked = 0
    target_cf_keys = {f"cf_{lbl}" for lbl in BRAND_CENTRAL_LOCKED_UNICORNS} if hall_prize_seed() is None else set()
    for r in range(len(cf.rows)):
        if cf.get_str(r, 0x08) in target_cf_keys and cf.rows[r][0x14] != 0:
            cf.rows[r][0x14] = 0
            unicorns_locked += 1
    raw["CarFlags.dmsb"] = cf.to_bytes()
    stats["brand_central_unicorns_locked"] = unicorns_locked

    # 7c. LotteryCar*.dmsb: the roulette can't give a car that is only won in its event. Its row becomes a
    # copy of a neighbour's, so the row count and the order by car id stay as they were.
    event_only = {lbl for lbl, v in PRIZE_CAR_VALUES.items() if not v} if hall_prize_seed() is None else set()
    lottery_swapped = 0
    for name in ("LotteryCarS.dmsb", "LotteryCarM.dmsb", "LotteryCarL.dmsb", "LotteryCarBirthday.dmsb"):
        lo_m = meta[name]
        lo = DmsbTable.from_bytes(name, raw[name], lo_m["row_size"], lo_m["str_offsets"])
        for r in range(1, len(lo.rows)):
            if lo.get_str(r, 0x08) in event_only:
                lo.rows[r][:] = lo.rows[r - 1]
                lo.set_str(r, 0x08, lo.get_str(r - 1, 0x08))
                lottery_swapped += 1
        raw[name] = lo.to_bytes()
    stats["lottery_event_cars_swapped"] = lottery_swapped

    # 8. CleanRaceBonusCoeff.dmsb: rebalance Clean Race Bonus from +50% -> +25% (float64 @ 0x08)
    crb_m = meta["CleanRaceBonusCoeff.dmsb"]
    crb = DmsbTable.from_bytes("CleanRaceBonusCoeff.dmsb", raw["CleanRaceBonusCoeff.dmsb"], crb_m["row_size"], crb_m["str_offsets"])
    struct.pack_into("<d", crb.rows[0], 0x08, 0.25)
    raw["CleanRaceBonusCoeff.dmsb"] = crb.to_bytes()
    stats["clean_race_bonus_pct"] = 25

    # 9. RaceEventRewards.dmsb: licence prizes, and Circuit Experience at GT4 pay (GT7: 70 million in all)
    rr_m = meta["RaceEventRewards.dmsb"]
    rr = DmsbTable.from_bytes("RaceEventRewards.dmsb", raw["RaceEventRewards.dmsb"], rr_m["row_size"], rr_m["str_offsets"])
    prizes_updated = 0
    ce_scaled = 0
    ce_total_after = 0
    random_prizes = random_licence_prizes()
    lic_prizes = {**LICENSE_PRIZES_V03, **random_prizes}  # randomized prize cars cover licences too
    for r in range(len(rr.rows)):
        key = rr.get_str(r, 0x08)
        if key in lic_prizes:
            rr.set_str(r, 0x20, lic_prizes[key])
            # @0x28 = paint index; GT7's own was for the car it replaces
            rr.set_i32(r, 0x28, random_paint(hall_prize_seed(), key, lic_prizes[key]) if key in random_prizes
                       else rr.get_i32(r, 0x28) % paint_counts().get(lic_prizes[key], 1))
            rr.set_i32(r, 0x3c, prize_style(lic_prizes[key]))  # as in the books' rewards
            prizes_updated += 1
        elif key.startswith("ce_"):
            old_cr = rr.get_i32(r, 0x34)
            if old_cr > 0:
                new_cr = circuit_experience_bonus(old_cr, key.endswith("_gold"))
                rr.set_i32(r, 0x34, new_cr)
                ce_scaled += 1
                ce_total_after += new_cr
    raw["RaceEventRewards.dmsb"] = rr.to_bytes()
    stats["license_prizes_updated"] = prizes_updated
    stats["ce_rewards_scaled"] = ce_scaled
    stats["ce_total_credits"] = ce_total_after

    # 10. EventTable.dmsb: wire NATIVE Hard License Gating (@0x64 required_license_level_ 0..5)
    # across ALL active World Circuits & Championship rows (both series folder & GTCourse_* rows!)
    # AND update banner cars (@0xa0) on repurposed MR / RR / Historic Racing events.
    et_m = meta["EventTable.dmsb"]
    et = DmsbTable.from_bytes("EventTable.dmsb", raw["EventTable.dmsb"], et_m["row_size"], et_m["str_offsets"])
    ev_gated = 0
    ev_banners = 0
    for r in range(len(et.rows)):
        gm = et.get_str(r, 0x90)
        if gm == "CircuitExperience":
            # Option 1B: gate Circuit Experience behind National A (2) so Day 1 has zero CE ATM exploit!
            if et.get_i32(r, 0x64) < 2:
                et.set_i32(r, 0x64, 2)
                ev_gated += 1
            continue
        if gm not in ("GTWorldRace", "GTWorldChampionship"):
            continue
        ev_id = et.get_i32(r, 0x00)
        stem = str(ev_id)
        title = et.get_str(r, 0x20)
        code = title[:-6] if title.endswith("_Title") else title
        if not (code.startswith("wc") or code.startswith("gtw_")):
            continue
        req_lic = required_license_for_event(stem, code, gm)
        if et.get_i32(r, 0x64) != req_lic:
            et.set_i32(r, 0x64, req_lic)
            if req_lic > 0:
                ev_gated += 1
        # Update World Circuits card banner car on repurposed events so they look authentic!
        if stem in MR_CHALLENGE_STEMS:
            et.set_str(r, 0xa0, "mr2_gts_97")
            ev_banners += 1
        elif stem in RR_CHALLENGE_STEMS:
            et.set_str(r, 0xa0, "alpine_a110_1600s_68" if stem == "1001273" else "_911_carrera_rs_73")
            ev_banners += 1
        elif stem in HISTORIC_RACE_STEMS:
            et.set_str(r, 0xa0, "_330_p4_67")
            ev_banners += 1
        # Sync EventTable.dmsb @ 0x18 layout label on BOTH rows for Classic No-Chicane Swaps!
        if stem in CLASSIC_LAYOUT_SWAPS:
            et.set_str(r, 0x18, CLASSIC_LAYOUT_SWAPS[stem][1])
            ev_banners += 1

    # 10b. 1.73: GT4 one-make races on Autumn Ring. Each hidden one-make event row moves into the
    #      host folder (folder id @0x10, slot @0x14, track @0x18) and its unused sibling row becomes
    #      the Autumn Ring track-screen card (same event id @0x00/@0x04, own row id @0x98).
    stats["autumn_ring_one_make"] = _add_autumn_ring_one_make(et)

    # 10c. Track screens (GTCourse_* folders): license ascending, then A-Z. The game shows the
    #      cards in table row order, so rows are reordered within each block (@0x14 kept in step).
    series_folder = {
        et.get_i32(r, 0x00): et.get_str(r, 0x08)
        for r in range(len(et.rows))
        if not et.get_str(r, 0x08).startswith("GTCourse_")
    }

    def _course_key(r: int) -> tuple[int, str]:
        title = et.get_str(r, 0x20)
        code = title[:-6] if title.endswith("_Title") else title
        ev = et.get_i32(r, 0x00)
        name = event_title(str(ev), code, series_folder.get(ev, ""), et.get_str(r, 0x90)) or code
        return et.get_i32(r, 0x64), name.split("] ", 1)[-1].lower()

    course_rows: dict[str, list[int]] = {}
    for r in range(len(et.rows)):
        if et.get_str(r, 0x08).startswith("GTCourse_"):
            course_rows.setdefault(et.get_str(r, 0x08), []).append(r)
    for rows in course_rows.values():
        order = sorted(rows, key=_course_key)
        moved = [(et.rows[r], et.strings[r]) for r in order]
        for i, (slot, (row, strs)) in enumerate(zip(rows, moved)):
            et.rows[slot], et.strings[slot] = row, strs
            et.set_i32(slot, 0x14, i)
    stats["track_screens_sorted"] = len(course_rows)
    raw["EventTable.dmsb"] = et.to_bytes()
    stats["event_table_license_gated"] = ev_gated
    stats["event_table_banners_updated"] = ev_banners

    # 10b. GT4 Hall order for the World Circuits Event Directory.
    # EventFolder.dmsb @0x28 is the folder's EventType id, not a free sort key: the directory
    # sorts by it, but the same id also picks the folder logo (EventType.dmsb name), which
    # folder a Cafe/menu-book unlock opens (CommonReward type 7 @0x30) and which folder a bonus
    # menu book points at (MenuBookRace @0x10). So renumber all of them with one permutation.
    ef_m = meta["EventFolder.dmsb"]
    ef = DmsbTable.from_bytes("EventFolder.dmsb", raw["EventFolder.dmsb"], ef_m["row_size"], ef_m["str_offsets"])
    et_type_m = meta["EventType.dmsb"]
    ety = DmsbTable.from_bytes("EventType.dmsb", raw["EventType.dmsb"], et_type_m["row_size"], et_type_m["str_offsets"])
    type_name = {ety.get_i32(r, 0x00): ety.get_str(r, 0x08) for r in range(len(ety.rows))}
    all_ids = sorted(type_name)

    perm: dict[int, int] = {}  # vanilla EventType id -> GT4 Hall id
    for r in range(len(ef.rows)):
        fname = ef.get_str(r, 0x08)
        if fname not in GT4_EVENT_FOLDER_ORDER:
            continue
        old_id = ef.get_i32(r, 0x28) or GT4_FOLDER_FALLBACK_TYPE.get(fname, 0)
        if old_id:
            perm[old_id] = GT4_EVENT_FOLDER_ORDER[fname]
    # Fill the rest so the mapping stays one-to-one over every EventType id.
    free_new = [i for i in all_ids if i not in set(perm.values())]
    for old_id in all_ids:
        if old_id not in perm:
            perm[old_id] = free_new.pop(0)

    ef_reordered = 0
    for r in range(len(ef.rows)):
        fname = ef.get_str(r, 0x08)
        old_id = ef.get_i32(r, 0x28) or (GT4_FOLDER_FALLBACK_TYPE.get(fname, 0) if fname in GT4_EVENT_FOLDER_ORDER else 0)
        if old_id and perm[old_id] != ef.get_i32(r, 0x28):
            ef.set_i32(r, 0x28, perm[old_id])
            ef_reordered += 1
    raw["EventFolder.dmsb"] = ef.to_bytes()

    # Logos follow the folder: row with new id gets the vanilla type name of its old id.
    new_name = {perm[o]: n for o, n in type_name.items()}
    for r in range(len(ety.rows)):
        ety.set_str(r, 0x08, new_name[ety.get_i32(r, 0x00)])
    raw["EventType.dmsb"] = ety.to_bytes()

    # Unlock rewards (type 7) and bonus menu book folder links follow the folder too.
    cr7_m = meta["CommonReward.dmsb"]
    cr7 = DmsbTable.from_bytes("CommonReward.dmsb", raw["CommonReward.dmsb"], cr7_m["row_size"], cr7_m["str_offsets"])
    for r in range(len(cr7.rows)):
        if cr7.get_i32(r, 0x10) == 7 and cr7.get_i32(r, 0x30) in perm:
            cr7.set_i32(r, 0x30, perm[cr7.get_i32(r, 0x30)])
    raw["CommonReward.dmsb"] = cr7.to_bytes()
    mbr_m = meta["MenuBookRace.dmsb"]
    mbr = DmsbTable.from_bytes("MenuBookRace.dmsb", raw["MenuBookRace.dmsb"], mbr_m["row_size"], mbr_m["str_offsets"])
    for r in range(len(mbr.rows)):
        if mbr.get_i32(r, 0x10) in perm:
            mbr.set_i32(r, 0x10, perm[mbr.get_i32(r, 0x10)])
    raw["MenuBookRace.dmsb"] = mbr.to_bytes()
    stats["event_folders_reordered"] = ef_reordered


    # 11. CommonReward.dmsb & CarCollection.dmsb: wire ALL Native Per-Cup GT4 Prize Cars!
    # Build canonical label -> car_id map from CarCodeList.dmsb
    car_id_by_label = {cc.get_str(r, 0x08): cc.get_i32(r, 0x00) for r in range(len(cc.rows))}
    cr_m = meta["CommonReward.dmsb"]
    cr = DmsbTable.from_bytes("CommonReward.dmsb", raw["CommonReward.dmsb"], cr_m["row_size"], cr_m["str_offsets"])

    # Combine Tier B (Championship 1..10), Tier C (MB901..912 direct cars), Tier D (Act 1-2 single-cup drops)
    reward_car_map: dict[str, str] = {}
    reward_car_map.update(CHAMPIONSHIP_PRIZES_V05)
    reward_car_map.update(BONUS_CUP_PRIZES_V05)
    for _cid, (prefix, trio) in ACT1_COLLECTION_PRIZES_V05.items():
        for idx, lbl in enumerate(trio):
            reward_car_map[f"{prefix}{idx}"] = lbl

    cup_prizes_wired = 0
    sm_rewards_scaled = 0
    for r in range(len(cr.rows)):
        rname = cr.get_str(r, 0x08)
        if rname in reward_car_map:
            lbl = reward_car_map[rname]
            cid = car_id_by_label[lbl]
            cr.set_i32(r, 0x10, 3)    # CommonRewardType 3 = Car Reward!
            cr.set_i32(r, 0x18, cid)  # CarCodeList.id
            if rname in BONUS_CUP_PRIZES_V05:
                cr.set_i32(r, 0x1c, -2)  # Matches vanilla MB901_REWARD_0 car delivery flag
                cr.set_i32(r, 0x38, 0)   # Clear old roulette ticket ID
            cup_prizes_wired += 1
        elif rname.startswith("SM_REWARD_CREDIT_") and cr.get_i32(r, 0x10) == 1:
            # Option 1B: scale Sector Master / Circuit Experience completion credit bonuses to 15%
            old_cr = cr.get_i32(r, 0x14)
            if old_cr > 0:
                new_cr = max(1_500, int(round(old_cr * 0.15 / 500.0) * 500))
                cr.set_i32(r, 0x14, new_cr)
                sm_rewards_scaled += 1
    raw["CommonReward.dmsb"] = cr.to_bytes()
    stats["cup_prizes_wired"] = cup_prizes_wired
    stats["sm_rewards_scaled"] = sm_rewards_scaled

    # Sync CarCollection.dmsb (@0x40, @0x48, @0x50) so Act-1 Menu Books expect the exact dropped cars!
    col_m = meta["CarCollection.dmsb"]
    col = DmsbTable.from_bytes("CarCollection.dmsb", raw["CarCollection.dmsb"], col_m["row_size"], col_m["str_offsets"])
    collections_synced = 0
    for r in range(len(col.rows)):
        col_id = col.get_i32(r, 0x00)
        if col_id in ACT1_COLLECTION_PRIZES_V05:
            _prefix, trio = ACT1_COLLECTION_PRIZES_V05[col_id]
            for idx, off in enumerate((0x40, 0x48, 0x50)):
                col.set_i32(r, off, car_id_by_label[trio[idx]])
            collections_synced += 1
    raw["CarCollection.dmsb"] = col.to_bytes()
    stats["car_collections_synced"] = collections_synced

    # 12. Unlock-only menu books give a roulette ticket instead (free roam: all pre-unlocked;
    #     every mode: books whose only reward is a pavilion level, since the mod opens all pavilions).
    cr = DmsbTable.from_bytes("CommonReward.dmsb", raw["CommonReward.dmsb"], cr_m["row_size"], cr_m["str_offsets"])
    gi_m = meta["GiftItem.dmsb"]
    gi = DmsbTable.from_bytes("GiftItem.dmsb", raw["GiftItem.dmsb"], gi_m["row_size"], gi_m["str_offsets"])
    gift_row = {gi.get_i32(r, 0x00): r for r in range(len(gi.rows))}
    swapped = 0
    for r in range(len(cr.rows)):
        name = cr.get_str(r, 0x08)
        spec = FREEROAM_TRACK_BOOK_TICKETS.get(name) if campaign == "freeroam" or name in TICKETS_IN_ALL_MODES else None
        if spec and cr.get_i32(r, 0x10) in (8, 12) and spec[0] in gift_row:
            cr.set_i32(r, 0x10, 9)         # CommonRewardType 9 = gift / roulette ticket
            cr.set_i32(r, 0x18, -1)
            cr.set_i32(r, 0x1c, -1)
            cr.set_i32(r, 0x34, 0)         # clear location id
            cr.set_i32(r, 0x38, spec[0])   # GiftItem id
            gi.set_i32(gift_row[spec[0]], 0x28, spec[1])  # RouletteTicket id = stars
            swapped += 1
    raw["CommonReward.dmsb"] = cr.to_bytes()
    raw["GiftItem.dmsb"] = gi.to_bytes()
    stats["unlock_only_books_ticketed"] = swapped
    stats["update_tracks_on_menu_books"] = _unlock_update_tracks(raw, meta)
    if campaign == "freeroam" and skip_chores:
        stats["freeroam_chores_skipped"] = len(skip_chore_books(raw, meta))

    # 13. Free roam: every Cafe accept/complete script also calls the game's own unlock-all
    #     functions (the ones its debug menu uses), so new and existing careers open up in-game.
    if campaign == "freeroam":
        qa_m = meta["QuestStepActions.dmsb"]
        qa = DmsbTable.from_bytes("QuestStepActions.dmsb", raw["QuestStepActions.dmsb"], qa_m["row_size"], qa_m["str_offsets"])
        hooked = 0
        for r in range(len(qa.rows)):
            src = qa.get_str(r, 0x10)
            if "GTCafeAcceptMenuBook(" in src or "GTCafeCompleteMenuBookAndAcquireQuestReward(" in src:
                qa.set_str(r, 0x10, FREEROAM_UNLOCK_SCRIPT + src)
                hooked += 1
        raw["QuestStepActions.dmsb"] = qa.to_bytes()
        stats["freeroam_unlock_hooks"] = hooked

    # 14. GT4 career: every GT4 hall event and Special Conditions event as a World Circuits folder,
    #     one Cafe race book per event (all of its races, one prize car), on top of free roam.
    stats.update(apply_gt4_halls(raw, meta, dms_dir))

    stats["total_tables"] = len(raw)

    return raw, stats


TICKET_CREDITS = 10_000  # what a reward pays instead of its roulette ticket


def remove_roulette_tickets(raw: dict[str, bytes], meta: dict) -> int:
    """Turn every roulette ticket reward (the Extra Menus' among them) into credits.

    The daily workout's ticket is not a table reward: patch_exe.NO_TICKET_PATCH turns that one off."""
    def tab(name: str) -> DmsbTable:
        return DmsbTable.from_bytes(name, raw[name], meta[name]["row_size"], meta[name]["str_offsets"])

    gi, cr = tab("GiftItem.dmsb"), tab("CommonReward.dmsb")
    tickets = {gi.get_i32(r, 0x00) for r in range(len(gi.rows)) if gi.get_i32(r, 0x10) == 4}  # 4 = roulette ticket
    changed = 0
    for r in range(len(cr.rows)):
        if cr.get_i32(r, 0x10) == 9 and cr.get_i32(r, 0x38) in tickets:  # 9 = gift
            cr.set_i32(r, 0x10, 1)  # 1 = credits
            cr.set_i32(r, 0x14, TICKET_CREDITS)
            cr.set_i32(r, 0x38, 0)
            changed += 1
    raw["CommonReward.dmsb"] = cr.to_bytes()
    return changed


POWER_PACK_CREDITS = 10_000  # what every credit reward on the Power Pack's map pays


def level_power_pack_credits(raw: dict[str, bytes], meta: dict) -> int:
    """The Power Pack's credit rewards (100,000 to 1,000,000 Cr in GT7) all pay the same small sum."""
    m = meta["CommonReward.dmsb"]
    cr = DmsbTable.from_bytes("CommonReward.dmsb", raw["CommonReward.dmsb"], m["row_size"], m["str_offsets"])
    changed = 0
    for r in range(len(cr.rows)):
        if cr.get_i32(r, 0x10) == 1 and cr.get_str(r, 0x08).startswith("PP_REWARD_CREDIT_"):  # 1 = credits
            cr.set_i32(r, 0x14, POWER_PACK_CREDITS)
            changed += 1
    raw["CommonReward.dmsb"] = cr.to_bytes()
    return changed


def build_gt4_dms_gpb(
    dms_dir: Path = DMS_VANILLA_DIR, campaign: str = "menubook", skip_chores: bool = False,
    vanilla_shop: Path | None = None, no_tickets: bool = False,
) -> tuple[bytes, dict[str, int]]:
    raw, stats = build_gt4_dms_tables(dms_dir, campaign, skip_chores, vanilla_shop)
    stats["power_pack_credits"] = level_power_pack_credits(raw, load_dms_dir(dms_dir)[0])
    stats["dealer_rows"] = add_dealer_rows(raw, load_dms_dir(dms_dir)[0])
    if no_tickets:
        stats["tickets_removed"] = remove_roulette_tickets(raw, load_dms_dir(dms_dir)[0])
    prefix = dms_gpb_prefix(dms_dir)
    entries = {prefix + name: blob for name, blob in raw.items()}
    return pack_gpb4(entries), stats


def build_and_write_bundle(
    paths: RygtPaths,
    *,
    dms_dir: Path | None = None,
    gp_dir: Path | None = None,
    game_day: int = 1,
    dms_only: bool = False,
    campaign: str = "menubook",
    skip_chores: bool = False,
    used_seed: str | None = None,
    used_day1: bool = False,
    prize_seed: str | None = None,
    hide_prizes: bool = False,
    no_tickets: bool = False,
) -> dict[str, object]:
    """Build and write gt4_dmsdata.gpb, gt4_gp.gpb, and shop_catalog_1710.json for a RyGT install.

    used_seed: None keeps the standard used car rotation; any string shuffles it reproducibly.
    used_day1: with a seed, also swap the Day-1 cars for same-tier, same-drivetrain ones.
    prize_seed: None keeps the GT4 prize cars; any string picks random ones (no duplicates).
    hide_prizes: keep prize cars out of race/book descriptions and Luca's offer lines.
    no_tickets: rewards pay credits instead of roulette tickets.
    """
    if not paths.is_173:
        gt4_171.apply()
    configure_prizes(prize_seed, hide_prizes)
    src_dms = dms_dir or paths.vanilla_dms_dir
    src_gp = gp_dir or paths.vanilla_gp_dir

    vanilla_shop = paths.shop_bak if paths.shop_bak.exists() else paths.shop_catalog
    gpb, stats = build_gt4_dms_gpb(src_dms, campaign, skip_chores, vanilla_shop, no_tickets)
    paths.dms_gpb.parent.mkdir(parents=True, exist_ok=True)
    paths.dms_gpb.write_bytes(gpb)
    paths.mystery_car_png.write_bytes((Path(__file__).parent / "data" / "gt4_mystery_car.png").read_bytes())
    for old in paths.used_photos:
        old.unlink()
    photos, icons, wrong = pictures.make(paths)
    for style, photo in photos.items():
        (paths.app_data_dir / f"gt4_used_{style}.jpg").write_bytes(photo.read_bytes())
    ai_paints.write_styles(paths.app_data_dir, icons)
    if wrong:
        print(f"  [!] Some car pictures of the used dealer and the RX-8 races could not be made: {wrong}.")
        print("      The career works without them. Run the installer again to give it another try.")

    gp_stats: dict[str, int] | None = None
    gp_size = 0
    if (src_gp / "_manifest.json").exists():
        gp_gpb, gp_stats = build_gt4_gp_gpb(src_gp, src_dms)
        paths.gp_gpb.parent.mkdir(parents=True, exist_ok=True)
        paths.gp_gpb.write_bytes(gp_gpb)
        gp_size = len(gp_gpb)

    ucd_count = 0
    lcd_count = 0
    weeks_info: dict[str, int] | None = None
    text_stats: dict[str, int] | None = None
    if not dms_only:
        lot = generate_day_lot(
            game_day=game_day, vanilla_catalog_path=vanilla_shop, is_173=paths.is_173, seed=used_seed,
            day1=used_day1,
        )
        paths.shop_catalog.parent.mkdir(parents=True, exist_ok=True)
        paths.shop_catalog.write_text(json.dumps(lot, indent=2) + "\n", encoding="utf-8")
        ucd_count = len(lot["used_car_dealer"]["online_car_shop"]["cars"])
        lcd_count = len(lot["legend_car_dealer"]["online_car_shop"]["cars"])
        weeks_info = write_all_100_week_lots(
            paths.weeks_dir, vanilla_catalog_path=vanilla_shop, is_173=paths.is_173, seed=used_seed,
            day1=used_day1,
        )
        text_stats = build_gt4_text_bin(src_dms, src_gp, paths.text_bin, no_tickets)

    return {
        "dms_size": len(gpb),
        "dms_stats": stats,
        "gp_size": gp_size,
        "gp_stats": gp_stats,
        "ucd_count": ucd_count,
        "lcd_count": lcd_count,
        "weeks_info": weeks_info,
        "text_stats": text_stats,
        "game_day": game_day,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build & install the GT4 Career archives")
    ap.add_argument("--rygt", type=Path, default=None, help="Path to RyGT directory")
    ap.add_argument("--day", type=int, default=1, help="Used Car Lot GT4 day number (default: 1)")
    ap.add_argument("--dms-only", action="store_true", help="Only rebuild gt4_dmsdata.gpb")
    args = ap.parse_args()

    paths = RygtPaths.from_root(args.rygt) if args.rygt else _DEFAULT_PATHS
    dms_src = paths.vanilla_dms_dir if paths.has_vanilla_dms_cache() else DMS_VANILLA_DIR
    gp_src = paths.vanilla_gp_dir if paths.has_vanilla_gp_cache() else GP_VANILLA_DIR
    res = build_and_write_bundle(
        paths, dms_dir=dms_src, gp_dir=gp_src, game_day=args.day, dms_only=args.dms_only
    )
    print(f"Wrote {paths.dms_gpb} ({res['dms_size']:,} bytes): {res['dms_stats']}")
    if res["gp_stats"] is not None:
        print(f"Wrote {paths.gp_gpb} ({res['gp_size']:,} bytes): {res['gp_stats']}")
    if not args.dms_only:
        print(
            f"Wrote {paths.shop_catalog} (GT4 Day {args.day}: "
            f"{res['ucd_count']} UCD + {res['lcd_count']} LCD cars)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
