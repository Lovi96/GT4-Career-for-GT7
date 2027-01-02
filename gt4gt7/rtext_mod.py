"""GT4 Career text & Event Target-PP Builder (gt4_text.bin).

Generates `<rygt>/data/<TITLE_ID>/gt7offline/gt4_text.bin` directly on the user's PC
using locally extracted EventTable.dmsb + gp/*.json metadata and 100% original
strings of our own (no copyrighted Sony/Polyphony text redistributed).

Binary format (little-endian, read once at GT7 boot by the native C hook):
  Header (32 bytes):
    u32 magic            = 0x54345447 ("GT4T")
    u32 version          = 1
    u32 text_count       = number of sorted Gt4TextEntry records
    u32 event_pp_count   = number of sorted Gt4EventPP records
    u32 text_entries_off = byte offset to Gt4TextEntry[text_count]
    u32 event_pp_off     = byte offset to Gt4EventPP[event_pp_count]
    u32 str_pool_off     = byte offset to NUL-terminated UTF-8 string pool
    u32 total_size       = total file length in bytes

  Gt4TextEntry (16 bytes, sorted ascending by key64):
    u64 key64   = ((u64)fnv1a(page) << 32) | fnv1a(key)
                  (page_hash == 0 marks a page-wildcard match for unique keys
                   such as QuestDetail_MB901_Title_)
    u32 str_off = offset into string pool
    u32 str_len = byte length INCLUDING trailing NUL (matches RTextStr::byte_length)

  Gt4EventPP (8 bytes, sorted ascending by code_hash):
    u32 code_hash = fnv1a(gp_event_code)
    u16 target_pp = race target/cap PP used for live GT4 A-Spec Underdog calculation
    u16 flags     = bit0: is_championship, bits1..3: required_license (0..5)
"""

from __future__ import annotations

import json
from pathlib import Path
import struct

from .dmsb import DmsbTable, load_dms_dir
from .gp_mod import (
    AUTUMN_RING_ONE_MAKE,
    CLASSIC_LAYOUT_SWAPS,
    GP_VANILLA_DIR,
    GR1_LOCK_STEMS,
    GR2_LOCK_STEMS,
    GR4_LOCK_STEMS,
    HISTORIC_RACE_STEMS,
    MR_CHALLENGE_STEMS,
    RR_CHALLENGE_STEMS,
    _infer_pp_cap,
    _is_test_event,
    required_license_for_event,
)

GT4_TXT_MAGIC = 0x54345447  # "GT4T"
GT4_TXT_VER = 1

LIC_TAGS: dict[int, str] = {
    0: "[Open]",
    1: "[NB]",
    2: "[NA]",
    3: "[IB]",
    4: "[IA]",
    5: "[S]",
}

# Authentic GT4 Hall sort order for EventFolder.dmsb @ 0x28 (World Circuits Event Directory)
# Groups all 41 career folders cleanly into Acts 1..6 (Hall I -> Hall V), promoting
# 44_-_World_Classic_Car_Week (Pre-1980 Historic Racing Car Cup) into the Directory!
GT4_EVENT_FOLDER_ORDER: dict[str, int] = {
    # Hall I — Beginner & Drivetrain (Open & National B)
    "01_-_SundayCup": 1,
    "02_-_SundayCup_Classic": 2,
    "Lightweight_K_Cup": 3,
    "Suzuki_Jimny": 4,
    "04_-_Japanese_FF_Challenge": 5,
    "07_-_Japanese_FR_Challenge": 6,
    "05_-_European_SundayCup_400": 7,
    "08_-_European_SundayCup_500": 8,
    "10_-_American_FR_Challenge": 9,
    "14_-_Japanese_4WD_Challenge": 10,
    "16_-_European_FR_Challenge": 11,
    "Silvia_Sisters": 12,
    "13_-_Japanese_ClubmanCup": 13,
    # Hall II — Amateur & Regional (National A)
    "11_-_American_SundayCup": 14,
    "17_-_European_ClubmanCup": 15,
    "20_-_American_ClubmanCup": 16,
    "Clubman_Cup_Plus": 17,
    "19_-_Pickup_Truck_Race": 18,
    "Historic_Sportcar_Masters": 19,
    "22_-_Porsche_Cup": 20,
    "23_-_Race_of_Turbo_Sportscars": 21,
    "25_-_Schwarzwald_League": 22,
    "26_-_Nissan_GT-R_Cup": 23,
    "Evolution_Meeting": 24,
    # Hall III — Professional (International B)
    "World_GT_Series_600": 25,
    "GT_Cup_Gr.4": 26,
    "World_GT_Series_700": 27,
    "29_-_Ferrari_Circuit_Challenge": 28,
    "28_-_World_Rally_Challenge": 29,
    "World_Rally_Challenge_Gr.B": 30,
    "Dirt_Champions": 31,
    # Hall IV — Extreme & GT3/GT500 (International A)
    "GT_Cup_Gr.3": 32,
    "World_GT_Series_800": 33,
    "48_-_World_Touring_Car_900": 34,
    "Neoclassic_Competition": 35,
    "Hypercar_Parade": 36,
    # Hall V — Pinnacle & Legends (Super License)
    "44_-_World_Classic_Car_Week": 37,
    "Gr.1_Prototype_Series": 38,
    "Super_Formula": 39,
    "Vision_Gran_Turismo_Trophy": 40,
    "50_-_X2019_Nations_Cup": 41,
    # Weekly slots kept cleanly at bottom
    "WeeklyChallenge": 44,
    "WeeklyChallenge_TimeTrial": 47,
    "WeeklyChallenge_Mission": 48,
}

# Clean original series display names (paired with Hall/License badge "[Open]".."[S]")
FOLDER_DISPLAY_NAMES: dict[str, str] = {
    "01_-_SundayCup": "Sunday Cup",
    "02_-_SundayCup_Classic": "Sunday Cup Classic",
    "Lightweight_K_Cup": "Lightweight K-Cup",
    "Suzuki_Jimny": "Jimny Cup",
    "04_-_Japanese_FF_Challenge": "Japanese FF Challenge 450",
    "07_-_Japanese_FR_Challenge": "Japanese FR Challenge 450",
    "05_-_European_SundayCup_400": "European Sunday Cup 400",
    "08_-_European_SundayCup_500": "European Sunday Cup 500",
    "06_-_Toyota_86_Meeting": "Toyota 86 Meeting",
    "07_-_Mazda_Roadster_Cup": "Mazda Roadster Cup",
    "10_-_American_FR_Challenge": "American FR Challenge 550",
    "11_-_American_SundayCup": "American Sunday Cup 600",
    "13_-_American_Muscle_Car_Week": "American Muscle Car Cup",
    "13_-_Japanese_ClubmanCup": "Japanese Clubman Cup 550",
    "14_-_Japanese_4WD_Challenge": "4WD Open Challenge 600",
    "16_-_European_FR_Challenge": "European FR Challenge 550",
    "17_-_European_ClubmanCup": "European Clubman Cup 600",
    "18_-_Honda_Type-R_Meeting": "Honda Type R Meeting",
    "19_-_Japanese_Tuned_Car_Battle": "Japanese Tuned Car Battle",
    "19_-_Pickup_Truck_Race": "Pickup Truck Race",
    "20_-_American_ClubmanCup": "American Clubman Cup 700",
    "22_-_Porsche_Cup": "Porsche Cup",
    "22_-_Renault_Sport_Trophy": "Renault Sport Trophy",
    "23_-_Race_of_Turbo_Sportscars": "Race of Turbo Sportscars",
    "25_-_Schwarzwald_League": "Schwarzwald League",
    "26_-_Nissan_GT-R_Cup": "Nissan GT-R Cup",
    "27_-_King_of_American_Customs": "King of American Customs",
    "28_-_World_Rally_Challenge": "World Rally Challenge",
    "29_-_Ferrari_Circuit_Challenge": "La Festa Cavallino",
    "30_-_Corvette_Meeting": "Corvette Meeting",
    "33_-_Dodge_Viper_V10_Week": "Dodge Viper V10 Cup",
    "37_-_Stars_&_Stripes": "Stars & Stripes",
    "41_-_La_Festa_Cavallino": "La Festa Cavallino",
    "44_-_World_Classic_Car_Week": "Historic Racing Car Cup ('79)",
    "45_-_World_Racing_Car_Trophy_Gr.4": "Gr.4 Racing Car Trophy",
    "47_-_World_Racing_Car_Trophy_Gr.3": "Gr.3 Racing Car Trophy",
    "48_-_World_Touring_Car_900": "World Touring Car 900",
    "50_-_X2019_Nations_Cup": "X2019 Nations Cup",
    "World_GT_Series_600": "World Touring Car 600",
    "World_GT_Series_700": "World Touring Car 700",
    "World_GT_Series_800": "World Touring Car 800",
    "World_Rally_Challenge_Gr.B": "World Rally Challenge Gr.B",
    "GT_Cup_Gr.3": "GT Cup Gr.3",
    "GT_Cup_Gr.4": "GT Cup Gr.4",
    "Dirt_Champions": "Dirt Champions",
    "Clubman_Cup_Plus": "Clubman Cup Plus",
    "Neoclassic_Competition": "Neo-Classic Competition",
    "Hypercar_Parade": "Hypercar Parade",
    "Silvia_Sisters": "Silvia Sisters",
    "Historic_Sportcar_Masters": "Historic Sports Car Masters",
    "Super_Formula": "Super Formula",
    "Gr.1_Prototype_Series": "Gr.1 Prototype Series",
    "Vision_Gran_Turismo_Trophy": "Vision Gran Turismo Trophy",
    "Evolution_Meeting": "Evolution Meeting",
    # Championships 01..11
    "Championship_01": "High Speed Ring Cup",
    "Championship_02": "Tokyo Highway Parade",
    "Championship_03": "Petit Alsace Cup",
    "Championship_04": "Trial Mountain Cup",
    "Championship_05": "Asia-Oceania Championship",
    "Championship_06": "European Championship",
    "Championship_07": "Pan-American Championship",
    "Championship_08": "World Touring Car 600 Champ.",
    "Championship_09": "World Touring Car 700 Champ.",
    "Championship_10": "World GT Series 800 Champ.",
    "Championship_11": "Legend Car Championship",
}

# Exact overrides for our repurposed / class-locked / classic-layout events
# stem -> (title, copy, target)
REPURPOSED_EVENT_TEXT: dict[str, tuple[str, str, str]] = {
    # 4 MR-Only Challenges (Act 1 National B)
    "1001310": (
        "[NB] MR Challenge 500",
        "Mid-engine, rear-wheel-drive sports cars only! Master lift-off oversteer at Deep Forest against classic MR rivals. Enter under-PP for GT4 A-Spec Underdog Credits!",
        "500 PP Cap | MR Drivetrain Only | Standing Start",
    ),
    "1001311": (
        "[NB] MR Challenge 500",
        "Mid-engine, rear-wheel-drive showdown on Sardegna Road B! Hard 500 PP ceiling with flat, non-rubber-band AI. Enter under-PP for A-Spec Underdog Credits!",
        "500 PP Cap | MR Drivetrain Only | Standing Start",
    ),
    "1003551": (
        "[NB] MR Challenge 550",
        "High-tempo mid-engine sprint at Catalunya National! Dial in your MR suspension and chase A-Spec Underdog points against classic European and Japanese exotics.",
        "550 PP Cap | MR Drivetrain Only | Standing Start",
    ),
    "1009959": (
        "[NB] MR Challenge 550",
        "Alpine switchbacks at Eiger Nordwand built for nimble mid-engine balance! MR cars only under 550 PP — bring a lighter underdog for up to +60% bonus credits.",
        "550 PP Cap | MR Drivetrain Only | Standing Start",
    ),
    # 3 RR-Only Challenges (Act 1 NB / Act 2 NA)
    "1001273": (
        "[NB] RR Classic Cup 450",
        "Rear-engine, rear-wheel-drive classics only! Tame pendulum physics in Gordini, Alpine A110, and classic 356/911 machines on Alsace Short.",
        "450 PP Cap | RR Drivetrain Only | Standing Start",
    ),
    "1012983": (
        "[NB] RR Challenge 500",
        "Fast, flowing Goodwood bends meet rear-engine heritage! RR cars only up to 500 PP with authentic standing-grid launch and honest AI.",
        "500 PP Cap | RR Drivetrain Only | Standing Start",
    ),
    "1001307": (
        "[NA] RR Grand Cup 650",
        "High-speed rear-engine showcase at Lago Maggiore! Classic and modern RR icons battle under a strict 650 PP ceiling.",
        "650 PP Cap | RR Drivetrain Only | Standing Start",
    ),
    # 3 Pre-1980 Historic Racing Car Cup events (Act 6 Super License)
    "1001117": (
        "[S] Historic Racing Car Cup ('79)",
        "The iconic GT4 Pinnacle showdown for pre-1980 racing legends at Brands Hatch! GT40, 330 P4, XJ13, Alpine A220, and Chaparral 2J collide.",
        "Pre-1980 (<=1979) | Super License | Standing Start",
    ),
    "1001118": (
        "[S] Historic Racing Car Cup ('79)",
        "Classic 1960s and 1970s racing machinery flat-out through Goodwood! Strict <=1979 year gate with flat, honest AI.",
        "Pre-1980 (<=1979) | Super License | Standing Start",
    ),
    "1001119": (
        "[S] Historic Racing Car Cup ('79)",
        "Deep Forest plays host to the ultimate pre-1980 Historic Racing Car Cup finale! Enter under-PP for massive GT4 A-Spec points and up to +60% bonus credits.",
        "Pre-1980 (<=1979) | Super License | Standing Start",
    ),
    # Classic No-Chicane Layout Swaps
    "1014011": (
        "[S] Gr.1 Le Mans (No-Chicane)",
        "Pure Gr.1 & Group C prototypes unleashed down the unbroken Mulsanne Straight at Classic Circuit de la Sarthe! 240+ mph slipstream warfare.",
        "Gr.1 Class Only | Sarthe No-Chicane | Super License",
    ),
    "1005685": (
        "[Open] Sunday Cup Classic (Monza '66)",
        "Day-1 classic road cars drafting flat-out through Monza's historic No-Chicane layout! Standing grid start and balanced microcar AI.",
        "335 PP Cap | Monza No-Chicane | Standing Start",
    ),
    "1001085": (
        "[IB] La Festa Cavallino (Monza '66)",
        "Prancing Horses roaring down Monza without chicanes! Pure Italian V8 and V12 speed in classic GT4 style.",
        "Ferrari Only | Monza No-Chicane | Int. B License",
    ),
    # 1.73 GT4 one-make races on reverse Autumn Ring (hidden vanilla one-make events, see gp_mod)
    "1000958": (
        "[NB] Type R Meeting",
        "GT4's Honda Type R one-make race returns to reverse Autumn Ring! Civic, Integra and NSX Type R from the EK '97 to the 2022 Civic battle in a pure Honda field.",
        "Honda Type R Only | 575 PP Cap | Natl. B",
    ),
    "1000930": (
        '[NB] Club "RE"',
        "Rotary only! GT4's RX-7 club meeting on reverse Autumn Ring: FC, FD, Spirit R, RE Amemiya and RX-8 Spirit R scream to the redline.",
        "Mazda Rotary Only | 575 PP Cap | Natl. B",
    ),
    "1000960": (
        "[Open] Lightweight K-Cup",
        "The K-Cup's Nordschleife epic, replayed on the full Autumn Ring Grand Prix circuit! Two laps at dusk in kei cars on Comfort tires against the same Beat, Cappuccino, Copen and S660 field.",
        "Kei Cars Only | 450 PP Cap | Comfort Tires | Open",
    ),
    # Endurance highlights
    "1002415": (
        "[IA] Le Mans 30-Min Endurance",
        "30-minute dynamic-weather endurance battle at Circuit de la Sarthe! Tire and fuel strategy matter under International A regulations.",
        "700 PP Cap | 30-Min Endurance | Int. A License",
    ),
    "1002616": (
        "[S] Spa-Francorchamps 1-Hour",
        "Full 24-hour day-to-night cycle compressed into one unforgettable hour at Spa! Super License endurance test with tactical rain & pits.",
        "800 PP Cap | 1-Hour Endurance | Super License",
    ),
}

# Packed NUL-separated HUD format templates read by native C hook (zero .rodata bloat!)
# Order (19 NUL-terminated strings):
#   0..5  : Milestone names (Wk 10, 25, 50, 75, 99, 100)
#   6..8  : UCD normal (pvn, tip, hdr)
#   9..11 : UCD milestone (pvn, tip, hdr)
#   12..14: LCD (pvn, tip, hdr)
#   15    : Cafe pavilion label
#   16..18: Cafe tooltip (with underdog bonus, with A-Spec only, idle)
GT4_HUD_TEMPLATES: tuple[str, ...] = (
    "Group A!",
    "Le Mans!",
    "Group B!",
    "90s GT1!",
    "Black Beauties 1!",
    "Black Beauties 2!",
    "Used Cars (Wk %w D%d)",
    "Day %d | Wk %w/100 (Next: %rd)",
    "Used Cars - Day %d | Wk %w/100",
    "Used Cars (Wk %w *)",
    "MILESTONE WK %w: %m (Day %d)",
    "Used Cars - D%d Wk %w: %m",
    "Legend Cars (Wk %w)",
    "Wk %w/100 Legend Lot (Next: %rd)",
    "LEGEND CARS - Day %d | Wk %w/100",
    # \x01 = expanded again natively: %%e (-> %e) is the hall races won so far (of 441);
    # the current Cafe book ("Sunday Cup 3/5") is on the World Circuits label (WC_COUNTER_KEYS)
    "\x01%%e/441 races | %a A-Spec",
    "Last: +%l A-Spec (+%b%% Underdog!) | Total: %a | Wk %w",
    "Last: +%l A-Spec | Total: %a A-Spec | %e Events | Wk %w",
    "GT4 Career: %p%% (%e Events) | %a A-Spec | Wk %w/100",
)

# Native current-book progress (1.73 fork): hall race ids sit in the EventPP table as id ^ this
# value, and each book's line is a text entry at key64 BOOK_LINE_KEY + Cafe ordinal
HALL_ID_XOR = 0x47543448  # "GT4H"
BOOK_LINE_KEY = 0x47340000
# Our own keys that show just the current book line (page, key). GT7's text table doesn't have them:
# native/map_label_173.S makes the home map's World Circuits label use this one. GT7's own key for
# it, MAP_PVN_COURSES, is on many other screens (e.g. the Cafe book page), so it stays untouched.
WC_COUNTER_KEYS: list[tuple[str, str]] = [("MapView", "GT4_WC_PROGRESS")]

# Static UI overrides (page, key, text)
STATIC_UI_OVERRIDES: list[tuple[str, str, str]] = [
    # World Circuits UI polish
    ("GTWorldMenu", "GWM_EVENT_LIST", "GT4 Career Directory"),
    ("GTWorldMenu", "GWM_BONUS_RATIO", "A-Spec & Clean Race Bonus"),
    ("GTWorldMenu", "GWM_WEEKLY_CHALLENGE", "Weekly Specials"),
    ("QuestCommon", "QST_RECOMMEND_RACE", "Next Career Event"),
    ("QuestCommon", "QST_TARGET_GTPOINT", "Career Progress Target"),
    (
        "QuestCommon",
        "QST_CURRENT_RESIGN_DIALOG",
        "Switch your active Career Milestone?\r\nYour current milestone progress is saved.",
    ),
    # Leaving a championship: GT7's own question, and the one for the mod's, which go on later (ch_text in native/championships.c)
    (
        "QuickMenu",
        "QMN_QUERY_CHAMPIONSHIP_RETIRE",
        "\x05Are you sure you want to retire from the championship?\x00"
        "Leave the championship?\r\nThe races you have finished are saved. You can continue from the page of any of its races.",
    ),
]

# Main-chain books turned into race books (see build_mod.RACE_BOOK_QUESTS): their vanilla
# description still talks about collecting three cars.
RACE_BOOK_DESCRIPTION_KEYS = ("MB601", "MB623")
RACE_BOOK_DESCRIPTION = "Finish 3rd or better in every race of the series to win the prize car."

# Tags of the Power Pack's credit and roulette ticket rewards (PowerPackTags.dmsb)
POWER_PACK_CREDIT_TAGS = ("1000万", "2500万", "5000万", "7500万", "1億")
POWER_PACK_TICKET_TAGS = tuple(f"{n}スター・ルーレットチケット" for n in range(1, 7)) + tuple(
    f"6スター・ルーレットチケット（{kind}）" for kind in ("エンジン", "パーツ", "クルマ"))
POWER_PACK_CREDIT_LABEL = "10,000 Cr."


def fnv1a_32(s: str) -> int:
    h = 2166136261
    for b in s.encode("utf-8"):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def make_key64(page: str, key: str) -> int:
    ph = fnv1a_32(page) if page else 0
    kh = fnv1a_32(key)
    return (ph << 32) | kh


def _infer_series_name_from_code(code: str, folder: str) -> str:
    if folder in FOLDER_DISPLAY_NAMES:
        return FOLDER_DISPLAY_NAMES[folder]
    lc = code.lower()
    if "sunday_classic" in lc:
        return "Sunday Cup Classic"
    if "european_sunday2" in lc:
        return "European Sunday Cup 500"
    if "european_sunday" in lc:
        return "European Sunday Cup 400"
    if "american_sunday" in lc:
        return "American Sunday Cup 600"
    if "sunday" in lc:
        return "Sunday Cup"
    if "k-cup" in lc:
        return "Lightweight K-Cup"
    if "jimny" in lc:
        return "Jimny Cup"
    if "japanese_ff" in lc:
        return "Japanese FF Challenge 450"
    if "japanese_fr" in lc:
        return "Japanese FR Challenge 450"
    if "japanese_4wd" in lc:
        return "4WD Open Challenge 600"
    if "japanese_clubman" in lc:
        return "Japanese Clubman Cup 550"
    if "european_fr" in lc:
        return "European FR Challenge 550"
    if "european_clubman" in lc:
        return "European Clubman Cup 600"
    if "american_fr" in lc:
        return "American FR Challenge 550"
    if "american_clubman" in lc:
        return "American Clubman Cup 700"
    if "clubman_plus" in lc or "clubmancup" in lc:
        return "Clubman Cup Plus"
    if "pickup" in lc:
        return "Pickup Truck Race"
    if "porsche" in lc:
        return "Porsche Cup"
    if "turbo" in lc:
        return "Race of Turbo Sportscars"
    if "schwarzwald" in lc:
        return "Schwarzwald League"
    if "gtr" in lc or "gt_r" in lc:
        return "Nissan GT-R Cup"
    if "ferrari" in lc or "la_festa_cavallino" in lc:
        return "La Festa Cavallino"
    if "historic_sportcar" in lc:
        return "Historic Sports Car Masters"
    if "world_classic_car_week" in lc:
        return "Historic Racing Car Cup ('79)"
    if "world_gt3" in lc or "gtcup_gt3" in lc or "wc_gr3" in lc:
        return "World Touring Car 800"
    if "world_gt2" in lc or "gtcup_gt4" in lc or "wc_gr4" in lc:
        return "World Touring Car 700"
    if "world_gt_" in lc or "worldsportscar600" in lc:
        return "World Touring Car 600"
    if "worldsportscar500" in lc:
        return "World Sportscar 500"
    if "worldsportscar700" in lc:
        return "World Sportscar 700"
    if "wtc900" in lc or "gr2" in lc:
        return "World Touring Car 900"
    if "gr1" in lc:
        return "Gr.1 Prototype Series"
    if "grb" in lc or "rally" in lc or "dirt" in lc:
        return "World Rally Challenge"
    if "neoclassic" in lc:
        return "Neo-Classic Competition"
    if "hypercar" in lc:
        return "Hypercar Parade"
    if "super_formula" in lc or "sf23" in lc or "sf19" in lc:
        return "Super Formula"
    if "vgt" in lc or "vision" in lc:
        return "Vision Gran Turismo Trophy"
    if "x2019" in lc:
        return "X2019 Nations Cup"
    if "silvia" in lc:
        return "Silvia Sisters"
    if "evolution" in lc:
        return "Evolution Meeting"
    if "roadster" in lc:
        return "Mazda Roadster Cup"
    if "toyota86" in lc:
        return "Toyota 86 Meeting"
    if "typer" in lc:
        return "Honda Type R Meeting"
    if "c_enjoyrace" in lc:
        return "High Speed Ring Cup"
    if "c_tokyohighway" in lc:
        return "Tokyo Highway Parade"
    if "c_petit" in lc:
        return "Petit Alsace Cup"
    if "c_trialmountain" in lc:
        return "Trial Mountain Cup"
    if "c_asia_oceania" in lc:
        return "Asia-Oceania Championship"
    if "c_europe" in lc:
        return "European Championship"
    if "c_americas" in lc:
        return "Pan-American Championship"
    if "c_world_gt3" in lc:
        return "World GT Series 800 Champ."
    if "c_world_gt2" in lc:
        return "World Touring Car 700 Champ."
    if "c_world_gt_" in lc:
        return "World Touring Car 600 Champ."
    if "c_legend_car" in lc:
        return "Legend Car Championship"
    return ""


def _compute_target_pp_for_gp(stem: str, code: str, gp: dict) -> int:
    """Compute the exact target/cap PP matching gp_mod.py's transforms for A-Spec scoring."""
    if stem in MR_CHALLENGE_STEMS:
        return MR_CHALLENGE_STEMS[stem][0]
    if stem in RR_CHALLENGE_STEMS:
        return RR_CHALLENGE_STEMS[stem][0]
    if stem in GR4_LOCK_STEMS:
        return 660
    if stem in GR2_LOCK_STEMS:
        return 860
    if stem in GR1_LOCK_STEMS:
        return 950
    if stem in HISTORIC_RACE_STEMS:
        return 760
    if stem in AUTUMN_RING_ONE_MAKE:
        return AUTUMN_RING_ONE_MAKE[stem]["pp"]

    ep = gp.get("EventParameter") or {}
    reg = ep.get("RegulationParameter") or {}
    limit_pp = int(reg.get("LimitPP") or -1)
    if limit_pp > 0:
        return limit_pp
    rec_pp = int(ep.get("RecommendedPP") or -1)
    if rec_pp > 0:
        return rec_pp
    return _infer_pp_cap(code, ep, reg)


def event_title(stem: str, code: str, folder: str, mode: str = "") -> str:
    """Displayed World Circuits event title ("[NB] American FR Challenge 550"), or "" if left vanilla."""
    if stem in REPURPOSED_EVENT_TEXT:
        return REPURPOSED_EVENT_TEXT[stem][0]
    if stem in GR4_LOCK_STEMS:
        return "[IB] Gr.4 Touring Car Cup"
    if stem in GR2_LOCK_STEMS:
        return "[IA] Gr.2 GT500 Championship"
    if stem in GR1_LOCK_STEMS:
        return "[S] Gr.1 Prototype Series"
    if "japanese_4wd" in code.lower():
        return "[NB] 4WD Open Challenge 600"
    base_name = _infer_series_name_from_code(code, folder)
    if not base_name:
        return ""
    return f"{LIC_TAGS.get(required_license_for_event(stem, code, mode), '[NB]')} {base_name}"


def build_gt4_text_bin(
    dms_dir: Path,
    gp_dir: Path,
    out_path: Path,
    no_tickets: bool = False,
) -> dict[str, int]:
    """Generate `/data/gt7offline/gt4_text.bin` with all #2 & #4 RText overrides
    and #3 Event Target-PP table. Returns build statistics."""
    text_map: dict[int, tuple[str, str, str]] = {}  # key64 -> (page, key, value)
    pp_map: dict[int, tuple[str, int, int]] = {}    # code_hash -> (code, target_pp, flags)

    def add_text(page: str, key: str, value: str) -> None:
        k64 = make_key64(page, key)
        if k64 in text_map and (text_map[k64][0], text_map[k64][1]) != (page, key):
            raise RuntimeError(
                f"FNV-1a 64-bit collision between {(page, key)} and {text_map[k64][:2]}"
            )
        text_map[k64] = (page, key, value)

    # 1. Static UI strings + packed native HUD format templates
    for page, key, val in STATIC_UI_OVERRIDES:
        add_text(page, key, val)
    add_text("GT4Fmt", "tpl", "\x00".join(GT4_HUD_TEMPLATES))

    # 2. Race book descriptions (page_hash=0 so they match in any Cafe text slot)
    for mb in RACE_BOOK_DESCRIPTION_KEYS:
        add_text("", f"QuestDetail_{mb}_Description_", RACE_BOOK_DESCRIPTION)

    # Power Pack map: its credit rewards all pay the same (build_mod.level_power_pack_credits). GT7 names each
    # reward with a tag that is also its text key; without tickets those pay credits too.
    for amount in POWER_PACK_CREDIT_TAGS:
        add_text("", f"powerpack_{amount}クレジット", POWER_PACK_CREDIT_LABEL)
    if no_tickets:
        for stars in POWER_PACK_TICKET_TAGS:
            add_text("", f"powerpack_{stars}", POWER_PACK_CREDIT_LABEL)

    # 3. Scan locally extracted EventTable.dmsb + gp/*.json for ALL active WC & Championship events
    meta, raw = load_dms_dir(dms_dir)
    et_m = meta["EventTable.dmsb"]
    et = DmsbTable.from_bytes("EventTable.dmsb", raw["EventTable.dmsb"], et_m["row_size"], et_m["str_offsets"])
    gp_json_dir = gp_dir / "json" if (gp_dir / "json").is_dir() else gp_dir

    repurposed_count = 0
    tagged_events = 0
    event_pp_entries = 0

    # Collect stem -> best non-GTCourse folder first
    folder_by_stem: dict[str, str] = {}
    for r in range(len(et.rows)):
        gm = et.get_str(r, 0x90)
        if gm not in ("GTWorldRace", "GTWorldChampionship"):
            continue
        stem = str(et.get_i32(r, 0x00))
        folder = et.get_str(r, 0x08)
        if not folder.startswith("GTCourse_"):
            folder_by_stem[stem] = folder

    seen_title_keys: set[str] = set()
    for r in range(len(et.rows)):
        gm = et.get_str(r, 0x90)
        if gm not in ("GTWorldRace", "GTWorldChampionship"):
            continue
        ev_id = et.get_i32(r, 0x00)
        stem = str(ev_id)
        title_key = et.get_str(r, 0x20)
        code = title_key[:-6] if title_key.endswith("_Title") else title_key
        if not (code.startswith("wc") or code.startswith("gtw_")):
            continue
        if _is_test_event(code):
            continue

        req_lic = required_license_for_event(stem, code, gm)
        folder = folder_by_stem.get(stem, et.get_str(r, 0x08))
        title = event_title(stem, code, folder, gm)

        if title_key not in seen_title_keys:
            seen_title_keys.add(title_key)
            copy_key = f"{code}_Copy"
            target_key = f"{code}_EventTarget"

            if stem in REPURPOSED_EVENT_TEXT:
                _, c_str, tgt_str = REPURPOSED_EVENT_TEXT[stem]
                add_text("EventDescription", title_key, title)
                add_text("EventDescription", copy_key, c_str)
                add_text("EventDescription", target_key, tgt_str)
                repurposed_count += 1
            elif stem in GR4_LOCK_STEMS:
                add_text("EventDescription", title_key, title)
                add_text(
                    "EventDescription",
                    copy_key,
                    "Pure Gr.4 touring-car grid — zero tuned road-car cheese. Flat non-rubber-band AI; enter under-PP for GT4 A-Spec Underdog Credits!",
                )
                add_text("EventDescription", target_key, "Gr.4 Class Only | 660 PP Cap | Int. B")
                repurposed_count += 1
            elif stem in GR2_LOCK_STEMS:
                add_text("EventDescription", title_key, title)
                add_text(
                    "EventDescription",
                    copy_key,
                    "Dedicated Gr.2 Super GT & GT1 class battle! High-downforce racing with flat honest AI and live A-Spec Underdog rewards.",
                )
                add_text("EventDescription", target_key, "Gr.2 Class Only | 860 PP Cap | Int. A")
                repurposed_count += 1
            elif stem in GR1_LOCK_STEMS:
                add_text("EventDescription", title_key, title)
                add_text(
                    "EventDescription",
                    copy_key,
                    "Pure Gr.1 & Group C prototypes only! Authentic standing start and Super License competition.",
                )
                repurposed_count += 1
            elif "japanese_4wd" in code.lower():
                add_text("EventDescription", title_key, title)
                add_text(
                    "EventDescription",
                    copy_key,
                    "All-countries 4WD rally & street icons unlocked! Lancia Delta, Audi Quattro, Escort Cosworth, Evo, and Impreza battle head-to-head.",
                )
                repurposed_count += 1
            elif title:
                add_text("EventDescription", title_key, title)
                tagged_events += 1

        # Build Event Target-PP table entry from local gp/<stem>.json for live #3 A-Spec Underdog!
        gp_file = gp_json_dir / f"{stem}.json"
        if gp_file.exists():
            try:
                gp = json.loads(gp_file.read_text(encoding="utf-8"))
                gp_code = str(gp.get("EventCode") or code)
            except Exception:
                gp = {}
                gp_code = code
        else:
            gp = {}
            gp_code = code

        target_pp = _compute_target_pp_for_gp(stem, gp_code, gp)
        flags = (1 if gm == "GTWorldChampionship" else 0) | ((req_lic & 0x7) << 1)
        for cand in {gp_code, code}:
            if not cand:
                continue
            ch = fnv1a_32(cand)
            if ch in pp_map and pp_map[ch][0] != cand:
                # Extremely unlikely 32-bit collision — keep first deterministically
                continue
            if ch not in pp_map:
                pp_map[ch] = (cand, max(200, min(1200, int(target_pp))), flags)
                event_pp_entries += 1

    # Also scan gp/*.json directly for any active World Circuits / Championship GP not in EventTable
    if gp_json_dir.exists():
        for gp_file in sorted(gp_json_dir.glob("*.json")):
            stem = gp_file.stem
            try:
                gp = json.loads(gp_file.read_text(encoding="utf-8"))
            except Exception:
                continue
            gm = str(gp.get("GameMode") or "")
            if gm not in ("GTWorldRace", "GTWorldChampionship"):
                continue
            gp_code = str(gp.get("EventCode") or "")
            if not gp_code or _is_test_event(gp_code):
                continue
            ch = fnv1a_32(gp_code)
            if ch not in pp_map:
                req_lic = required_license_for_event(stem, gp_code, gm)
                target_pp = _compute_target_pp_for_gp(stem, gp_code, gp)
                flags = (1 if gm == "GTWorldChampionship" else 0) | ((req_lic & 0x7) << 1)
                pp_map[ch] = (gp_code, max(200, min(1200, int(target_pp))), flags)
                event_pp_entries += 1

    # GT4 halls: race titles, rules, book texts and Luca's lines; target PP for the A-Spec bonus
    from .gt4_halls import race_by_stem, race_texts, suggested_pp
    for page, key, val in race_texts(dms_dir):
        add_text(page, key, val)
    for stem, rc in race_by_stem(dms_dir).items():
        gp_file = gp_json_dir / f"{stem}.json"
        if not gp_file.exists():
            continue
        gp_code = str(json.loads(gp_file.read_text(encoding="utf-8"))["GTParameter::EventParameter"].get("EventCode") or "")
        for cand in {gp_code, rc.get("title_code", "")} - {""}:
            pp_map[fnv1a_32(cand)] = (cand, suggested_pp(rc), (rc["lic"] & 0x7) << 1)
    # The dealers' lines about cars GT7 never sold in their shop
    from .dealer_lines import dealer_texts
    for page, key, val in dealer_texts(dms_dir):
        add_text(page, key, val)
    # Active-book progress in the World Circuits label (native, see native/gt4_book_progress_173.S):
    # EventPP marks each hall race (id ^ "GT4H") with races << 8 | its book's Cafe ordinal, and text entries
    # 0x47340000 + quest id hold chr(0x20 + races) + chr(0x1F + ordinal & 127) + "Name %p/N".
    from .gt4_halls import book_progress_table
    hall_ord, book_lines = book_progress_table(dms_dir)
    for stem, ordinal in hall_ord.items():
        pp_map[(int(stem) ^ HALL_ID_XOR) & 0xFFFFFFFF] = (f"hall:{stem}", ordinal, 0)
    for qid, line in book_lines.items():
        text_map[BOOK_LINE_KEY + qid] = ("", f"book:{qid}", line)
    for page, key in WC_COUNTER_KEYS:
        add_text(page, key, "\x01%m")

    # Serialize binary blob
    sorted_text = sorted(text_map.items(), key=lambda kv: kv[0])
    sorted_pp = sorted(pp_map.items(), key=lambda kv: kv[0])

    str_pool = bytearray()
    str_cache: dict[str, tuple[int, int]] = {}
    text_entries_blob = bytearray()
    for k64, (_page, _key, val) in sorted_text:
        if val not in str_cache:
            raw_b = val.encode("utf-8") + b"\x00"
            off = len(str_pool)
            str_pool.extend(raw_b)
            str_cache[val] = (off, len(raw_b))
        s_off, s_len = str_cache[val]
        text_entries_blob.extend(struct.pack("<QII", k64, s_off, s_len))

    pp_entries_blob = bytearray()
    for ch, (_code, t_pp, flags) in sorted_pp:
        pp_entries_blob.extend(struct.pack("<IHH", ch, t_pp, flags))

    hdr_size = 32
    text_off = hdr_size
    pp_off = text_off + len(text_entries_blob)
    pool_off = pp_off + len(pp_entries_blob)
    total_size = pool_off + len(str_pool)

    hdr = struct.pack(
        "<8I",
        GT4_TXT_MAGIC,
        GT4_TXT_VER,
        len(sorted_text),
        len(sorted_pp),
        text_off,
        pp_off,
        pool_off,
        total_size,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".bin.tmp")
    tmp_path.write_bytes(hdr + text_entries_blob + pp_entries_blob + str_pool)
    tmp_path.replace(out_path)

    return {
        "text_entries": len(sorted_text),
        "repurposed_events": repurposed_count,
        "tagged_events": tagged_events,
        "event_pp_entries": len(sorted_pp),
        "file_bytes": total_size,
    }


def load_gt4_text_bin(path: Path) -> tuple[dict[int, str], dict[int, tuple[int, int]]]:
    """Parse gt4_text.bin back into (text_by_key64, pp_by_code_hash) for unit tests."""
    data = path.read_bytes()
    magic, ver, n_txt, n_pp, t_off, p_off, s_off, tot = struct.unpack_from("<8I", data, 0)
    assert magic == GT4_TXT_MAGIC, f"bad magic: {magic:#x}"
    assert ver == GT4_TXT_VER, f"bad ver: {ver}"
    assert tot == len(data), f"size mismatch: {tot} != {len(data)}"

    texts: dict[int, str] = {}
    prev_k = -1
    for i in range(n_txt):
        k64, off, slen = struct.unpack_from("<QII", data, t_off + i * 16)
        assert k64 > prev_k, "text entries not strictly sorted"
        prev_k = k64
        raw = data[s_off + off : s_off + off + slen]
        assert raw.endswith(b"\x00"), "missing NUL terminator"
        texts[k64] = raw[:-1].decode("utf-8")

    pps: dict[int, tuple[int, int]] = {}
    prev_h = -1
    for i in range(n_pp):
        ch, t_pp, flags = struct.unpack_from("<IHH", data, p_off + i * 8)
        assert ch > prev_h, "event_pp entries not strictly sorted"
        prev_h = ch
        pps[ch] = (t_pp, flags)

    return texts, pps
