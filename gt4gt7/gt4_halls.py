"""GT4 halls and Special Conditions as GT7 World Circuits folders, race files and race books.

The plan (folders, books, races) comes from gt4_events.py. Each race reuses a vanilla World
Circuits event row and its race file (event id, title keys and result slot), chosen the same way
from the vanilla EventTable by build_mod (tables), gp_mod (race files) and rtext_mod (texts).
"""

from __future__ import annotations

import bisect
import copy
import re
import json
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Callable

from .dmsb import DmsbTable, load_dms_dir
from .gt4_events import (
    AI_GR4, AI_GRB, AI_GT3, AI_RALLY_ROAD, AI_SNOW_ROAD, AI_TYRE_SURFACE, AI_TYRES_RALLY, AI_UPGRADES, AI_WET_EASY, AI_WRC, ALLOWED, ENDURANCE, EVENTS, MAX_LENGTH,
    GT4_CHAMP_BONUS, GT4_PAY, GT4_SPECIAL_PAY, GT4_TRACK_M, GT4_TRACKS_IN_GT7, LOGO_IDS,
    LATE_ONE_MAKES, ONE_MAKES, RETIRED_ONE_MAKES, ROLLING_START, ROLLING_START_LAYOUTS, SAVED_EVENTS, SPECIAL_PACE, SPECIALS, SUB, T_GR4, T_GRB_DIRT, T_GRB_TARMAC, T_GT3, T_ROAD_MID, T_SNOW_GRB, T_SNOW_ROAD, WET_DONOR, ai_tyre, wear,
)
from .gt4_champs import CHAMPIONSHIPS, ROUND_IDS
from .gt4_luca import ENDING_LINE, LUCA
from .gt4_time import start_time
from .gt4_tracks import SOPHY_TRACKS, SOPHY_UNOFFICIAL_TRACKS, TRACKS
from .ai_paints import add_rows, front_styles, styles_of
from .liveries import AI_LIVERIES, FIXED_PRIZE_STYLES, PRIZE_STYLES, STYLE_BASE
from .paint import paint_counts, random_paint
from .rtext_mod import fnv1a_32
from .tile_pictures import LOGOS, NO_LOGO, NO_PICTURE, PICTURES

GRID = 16            # most common vanilla EntryMax (104 races), never above the track's limit
BOOK_SLOTS = 10      # MenuBookRace (rank, event) pairs
HIDDEN_FOLDER = "Misc"
# World Circuits-mode rows that other features use (demo, family mode, tests): never touched
KEEP_FOLDERS = ("Demo", "autodemo", "Dev_", "Family_Mode", "test", "Misc")
LIC_NAMES = {0: "none", 1: "B", 2: "A", 3: "IB", 4: "IA", 5: "S"}
TEMPLATE_QUEST = 912  # extra race book used as the template for every book's quest rows

# Folder hosts: the EventFolder row each GT4 folder takes over (internal name only; the directory
# shows the logo). Vanilla folders whose logo matches are used first.
TIER_NAMES = ("Easy", "Normal", "Hard")

# Target PP per event for the A-Spec / underdog bonus (GT4 had no PP; estimated from the AI field)
TARGET_PP = {
    "sunday_cup": 330, "ff_challenge": 450, "fr_challenge": 460, "4wd_challenge": 500, "mr_challenge": 500,
    "kcar_cup": 320, "spider_roadster": 430, "sports_truck": 380, "clubman_cup": 480, "tuning_gp": 620,
    "na_sport": 520, "turbo_sport": 560, "boxer_spirit": 520, "world_classics": 430, "world_compact": 380,
    "supercar_festival": 680, "gt_world_championship": 850, "gt_all_stars": 850, "dream_car": 820,
    "like_the_wind": 850, "pd_cup": 650, "formula_gt": 950, "circuit_tour": 850, "premium_lounge": 620,
    "all_american": 720, "stars_stripes": 650, "hot_rod": 520, "muscle_car": 450, "pan_euro": 610,
    "british_gt": 610, "british_lightweight": 470, "dtm": 790, "dtm_classic": 660, "la_festa": 560, "euro_classic": 420,
    "euro_hot_hatch": 430, "tous_france": 420, "1000_miles": 510, "schwarzwald_a": 470, "schwarzwald_b": 600,
    "japan_championship": 580, "all_japan_gt": 780, "70s_classics": 400, "80s_festival": 430,
    "90s_challenge": 520, "japanese_compact": 330,
    # one-makes: about the stock PP of the cars in the field
    "type_r_meeting": 500, "civic_race": 500, "club_re": 510, "nra_roadster": 430,
    "rx8_cup": 480, "red_r_emblem": 620, "silvia_sisters": 460, "club_z": 520, "evolution_meeting": 520,
    "stars_of_pleiades": 520, "copen_race": 300, "clio_trophy": 500, "megane_cup": 500, "alpine_cup": 450,
    "club_m": 540, "silver_arrow": 560, "tourist_trophy": 500, "gti_cup": 420, "vette": 580,
    "camaro_meeting": 540, "aston_carnival": 580, "cobra_cup": 570, "ferrari_vs_lamborghini": 650,
    "gta_cup": 420, "mini_meeting": 430, "beetle_cup": 170, "2cv_classics": 175,
    # endurance
    "en_roadster4h": 430, "en_tsukuba9h": 530, "en_newyork200": 570, "en_capitan200": 580, "en_laguna200": 590,
    "en_motegi8h": 630, "en_nur4h": 550, "en_grandvalley300": 730, "en_r246_300": 731, "en_suzuka1000": 732,
    "en_nur24h": 740, "en_ssw150": 850, "en_infineon": 850, "en_fuji1000": 860, "en_sarthe24h_2": 870,
    "en_sarthe24h_1": 880,
}
SPECIAL_PP = {"tarmac": (500, 680, 720), "dirt": (500, 680, 720), "snow": (480, 660, 700), "wet": (520, 650, 760)}


# --------------------------------------------------------------------------- plan
def _pay(e: dict) -> tuple[int, ...]:
    return e.get("pay") or GT4_PAY[e["key"]]


def _laps(code: int, mins: float, kph: float) -> int:
    """Laps for about mins minutes at kph."""
    return max(1, round(mins * 60 * kph / 3.6 / TRACKS[code][2]))


def _gt4_laps(gt4_laps: int, gt4_metres: int, code: int) -> int:
    """Laps on a substitute track that come closest to GT4's distance, by ratio (1.4x beats 0.7x)."""
    want = gt4_laps * gt4_metres / TRACKS[code][2]
    low = max(1, int(want))
    return low if want / low <= (low + 1) / want else low + 1


def _race_length(e: dict, r: dict) -> tuple[int, float]:
    """(laps, minutes) of a hall race: GT4's laps on GT4's track, GT4's distance on a substitute. The events
    GT4 didn't have run for about their minutes."""
    metres = TRACKS[r["code"]][2]
    if "minutes" in e:  # endurance: the race time where it's timed (laps are an estimate then), else the laps
        laps = r["laps"] or round(e["minutes"] * e["kph"] / 3.6 * 60 / metres)
        return laps, e["minutes"] or laps * metres / (e["kph"] / 3.6) / 60
    timed = _laps(r["code"], e["mins"], e["kph"])
    if r["laps"] or not r["gt4_laps"]:
        return r["laps"] or timed, e["mins"]
    track = r["gt4"].removesuffix(" (reverse)")
    same = track in GT4_TRACKS_IN_GT7 and r["code"] in SUB[track]
    laps = r["gt4_laps"] if same else _gt4_laps(r["gt4_laps"], GT4_TRACK_M[track], r["code"])
    if laps == 1 < r["gt4_laps"] and metres < 10_000:  # one lap feels too short where GT4 had two or more (not on Route X)
        laps = 2
    return laps, laps * metres / (e["kph"] / 3.6) / 60


def _special_races(s: dict) -> list[dict]:
    races = []
    surface = s["surface"]
    for t, tier in enumerate(TIER_NAMES):
        lic = (2, 3, 4)[t]
        if surface == "dirt":
            ai, tmpl, kph, tyre = (AI_RALLY_ROAD, AI_GRB, AI_WRC)[t], T_GRB_DIRT, 80, "Dirt"
        elif surface == "snow":
            ai, tmpl, kph, tyre = (AI_SNOW_ROAD, AI_GRB, AI_WRC)[t], (T_SNOW_ROAD, T_SNOW_GRB, T_SNOW_GRB)[t], 70, "Snow"
        elif surface == "wet":
            ai, tmpl, kph, tyre = (AI_WET_EASY, AI_GR4, AI_GT3)[t], (T_ROAD_MID, T_GR4, T_GT3)[t], 95, "Any"
        else:
            ai, tmpl, kph, tyre = (AI_RALLY_ROAD, AI_GRB, AI_WRC)[t], (T_ROAD_MID, T_GRB_TARMAC, T_GRB_TARMAC)[t], 100, "Any"
        dirs = [(s["fwd"], "")] + ([(s["rev"], " II")] if s["rev"] else [])
        for code, suffix in dirs:
            laps = _gt4_laps((2, 3, 5)[t], s["metres"], code)
            rival_tyre = AI_TYRE_SURFACE.get(surface) or AI_TYRES_RALLY[t]
            races.append(dict(
                # a World Circuits folder tile shows its next race's title, so it leads with the folder; in full
                # it would not fit on the one line that the book's page has for it
                title=f"Special: {re.sub(r' *[(].*[)]', '', s['name'])} {tier}{suffix}", code=code, laps=laps, lic=lic,
                tmpl=tmpl, ai=list(ai), ai_tyre=rival_tyre, pp_tyre=rival_tyre if surface in ("wet", "tarmac") else None, reg={}, tyre=tyre, p1=GT4_SPECIAL_PAY[t][0], pay=GT4_SPECIAL_PAY[t],
                mins=laps * TRACKS[code][2] / (kph / 3.6) / 60,
                wet=surface == "wet", gt4=f"{s['name']} {tier}" + (" (reverse)" if suffix else ""), gt4_laps=None,
                tier=tier, pp=SPECIAL_PP[surface][t], pace=SPECIAL_PACE.get((surface, tier), 0.0),
            ))
    return races


# installer options (set by configure_prizes before a build)
PRIZE_SEED: str | None = None   # None = GT4 prize cars; any text = random prize cars, no duplicates
HIDE_PRIZES = False             # keep the prize car out of race/book descriptions and Luca's offer


def configure_prizes(seed: str | None, hide: bool) -> None:
    global PRIZE_SEED, HIDE_PRIZES
    PRIZE_SEED, HIDE_PRIZES = seed, bool(hide)
    plan.cache_clear()


def prize_seed() -> str | None:
    return PRIZE_SEED


def _randomize_prizes(books: list[dict], seed: str) -> None:
    """Give every book random prize cars from the whole car list, each car at most once."""
    import random
    # the prize car that stays fixed (build_mod.LICENSE_PRIZES_V03 mission trophy) is left out
    pool = sorted(set(_car_names()) - {"escudo_pikespeak_98"})
    rng = random.Random(f"gt4-prizes:{seed}")
    rng.shuffle(pool)
    need = sum(len(b["prizes"]) for b in books) + len(LICENCE_PRIZE_KEYS)
    assert need <= len(pool), (need, len(pool))
    it = (c for c in pool if not c.startswith("car_color_sample"))  # GT7's paint test cars, not real prizes
    last = {e["key"] for e in ENDURANCE + LATE_ONE_MAKES}
    for b in (b for b in books if not b.get("championship") and b["key"] not in last):
        if b["hall"] != "Special Conditions":
            b["prizes"] = [next(it) for _ in b["prizes"]]
        elif b["key"] == b["event"]["key"]:  # the event's three books in a row, as when they were one
            for tier in (t for t in books if t["event"] is b["event"]):
                tier["prizes"] = [next(it)]
    # the licence prizes come from the same shuffled pool, after the books (no duplicates)
    _RANDOM_LICENCE.clear()
    _RANDOM_LICENCE.update({k: next(it) for k in LICENCE_PRIZE_KEYS})
    for b in books:  # last, so older seeds keep their other prizes
        if b.get("championship"):
            b["prizes"] = [next(it) for _ in b["prizes"]]
    for b in books:
        if b["key"] in last:
            b["prizes"] = [next(it) for _ in b["prizes"]]


def prize_style(label: str) -> int:
    """The number of the finished version (liveries.py) a prize car comes as, 0 = the plain car. Random prizes: the
    plain car and each of its finished versions are equally likely."""
    import random
    if PRIZE_SEED is None:
        return FIXED_PRIZE_STYLES.get(label, 0)
    if not PRIZE_STYLES.get(label):
        return 0
    return random.Random(f"gt4-prize-livery:{PRIZE_SEED}:{label}").choice([0, *PRIZE_STYLES[label]])


LICENCE_PRIZE_KEYS = tuple(f"license_{l}_{t}" for l in ("b", "a", "ib", "ia", "s") for t in ("completed", "all_gold")) \
    + tuple(f"master_license_{l}_all_gold" for l in ("b", "a", "ib", "ia", "s"))
_RANDOM_LICENCE: dict[str, str] = {}


def random_licence_prizes() -> dict[str, str]:
    """RaceEventRewards key -> car label for the licence prizes when prize cars are randomized, else {}."""
    plan()
    return dict(_RANDOM_LICENCE) if PRIZE_SEED is not None else {}


@lru_cache(maxsize=8)
def _car_pp(tyre: str | None = None) -> dict[str, float]:
    """Stock PP of every AI car (gran-turismo.fandom.com), or that of the wet and tarmac rally races' cars on the given
    tyre (the first figure of GT7's own PerformanceInfo table, which has every car on every tyre: 5 = sports medium,
    8 = racing hard, 12 = intermediates)."""
    name = "gt7_car_pp_tyres.json" if tyre else "gt7_car_pp.json"
    pp = json.loads((Path(__file__).with_name("data") / name).read_text(encoding="utf-8"))
    return pp[tyre] if tyre else pp


def suggested_pp(race: dict) -> int:
    """Stock PP of the fastest AI car on the grid (in the wet races and tarmac rallies on its race tyres), shown on the race screens
    and the target the A-Spec points are counted from. race["pp"] stays the event's own level, which orders the Cafe books."""
    pp = _car_pp(race.get("pp_tyre"))
    return round(max(pp[c] for c in race["ai"]))


@lru_cache(maxsize=1)
def plan() -> dict:
    """Folders (directory order), books and races, all derived from gt4_events."""
    folders: list[dict] = []
    by_key: dict[str, dict] = {}
    books: list[dict] = []
    def _event_races(e):
        length = [_race_length(e, r) for r in e["races"]]
        return [dict(
            title=f"{e['name']} {i + 1}" if len(e["races"]) > 1 else e["name"],
            code=r["code"], laps=length[i][0], lic=e["lic"],
            tmpl=e["tmpl"], event=e["key"], ai=list(e["ai"]), reg=dict(e["reg"]), tyre=e["tyre"], ai_tyre=ai_tyre(e["key"]), p1=_pay(e)[0], pay=_pay(e),
            mins=length[i][1], wet=False, gt4=r["gt4"], gt4_laps=r["gt4_laps"], tier=None,
            pp=TARGET_PP[e["key"]], minutes=e.get("minutes", 0), clock=e.get("clock"),
        ) for i, r in enumerate(e["races"])]

    for e in EVENTS:
        fkey = e["folder"] or e["key"]
        if fkey not in by_key:
            by_key[fkey] = dict(key=fkey, logo=e["logo"], name=e["name"], hall=e["hall"], races=[])
            folders.append(by_key[fkey])
        f = by_key[fkey]
        races = _event_races(e)
        f["races"].extend(races)
        split = e["book_split"]
        parts = [(races[:split], e["prize"], e["gt4_prize"], " (part 1)"),
                 (races[split:], e["prize2"], e["gt4_prize2"], " (part 2)")] if split else \
                [(races, e["prize"], e["gt4_prize"], "")]
        for rs, prize, gt4p, suffix in parts:
            books.append(dict(key=e["key"] + suffix.strip().replace(" ", "_").replace("(", "").replace(")", ""),
                              name=e["name"] + suffix, hall=e["hall"], folder=fkey, races=rs, prizes=[prize],
                              gt4_prizes=[gt4p], lic=e["lic"], note=e["note"], event=e))
    for fkey, logo, fname in (("sc_tarmac", "world_rally", "Special Conditions: Tarmac & Wet"),
                              ("sc_dirt", "gtcup_dirt", "Special Conditions: Dirt & Snow")):
        f = dict(key=fkey, logo=logo, name=fname, hall="Special Conditions", races=[])
        folders.append(f)
        by_key[fkey] = f
    harder = []  # the Normal and Hard books: added last, so the other books keep their quests (Easy has the old one)
    for s in SPECIALS:
        fkey = "sc_dirt" if s["surface"] in ("dirt", "snow") else "sc_tarmac"
        rs = _special_races(s)
        by_key[fkey]["races"].extend(rs)
        # GT4 had an event of its own for every difficulty, each with its own prize car
        tiers = [dict(key=s["key"] + ("" if t == 0 else f"_{tier.lower()}"), name=f"{s['book_name']} {tier}",
                      hall="Special Conditions", folder=fkey, races=[r for r in rs if r["tier"] == tier], prizes=[s["prizes"][t]],
                      gt4_prizes=[s["gt4_prizes"][t]], lic=rs[0]["lic"] + t, note="", event=s, paint=f"{s['key']} {t}")
                 for t, tier in enumerate(TIER_NAMES)]
        books.append(tiers[0])
        harder.extend(tiers[1:])
    # one-makes: hosted in existing folders, listed after every other race and book so those keep
    # their vanilla event rows and Cafe quests
    late = []
    retired: set[int] = set()  # places in late order whose event rows stay unused
    slots = list(range(len(books)))
    n_slots = len(books)
    for k, e in enumerate(ONE_MAKES):
        if k in RETIRED_ONE_MAKES:
            n = len(late) + len(retired)
            retired.update(range(n, n + RETIRED_ONE_MAKES[k]))
            n_slots += 1
        slots.append(n_slots)
        n_slots += 1
        rs = _event_races(e)
        for r in rs:
            r["late"] = True
        by_key[e["folder"]]["races"].extend(rs)
        late.extend(rs)
        books.append(dict(key=e["key"], name=e["name"], hall=e["hall"], folder=e["folder"], races=rs,
                          prizes=[e["prize"]], gt4_prizes=[e["gt4_prize"]], lic=e["lic"], note=e["note"], event=e))
    # GT7's championships: a book each; their rounds stay outside "races", which are the hall races
    for n, c in enumerate(CHAMPIONSHIPS, 1):
        rounds = [dict(
            title=f"{c['name']}: Round {i}", stem=stem, code=code, laps=laps, lic=c["lic"], tmpl=c["tmpl"],
            event=c["key"], ai=list(c["ai"]), reg=dict(c["reg"]), tyre="Any", ai_tyre=c["ai_tyre"], p1=c["pay"][0], pay=c["pay"],
            mins=laps * TRACKS[code][2] / (c["kph"] / 3.6) / 60, wet=False, tier=None, folder=c["folder"], championship=n,
            pp=suggested_pp(c), seed=c["key"], picture=picture) for i, (stem, code, laps, picture) in enumerate(c["rounds"], 1)]
        slots.append(n_slots)
        n_slots += 1
        books.append(dict(key=c["key"], name=c["name"], hall="Championships", folder=c["folder"], races=rounds, championship=n,
                          prizes=[c["prize"]], gt4_prizes=[""], lic=c["lic"], note="", event=c))
    # GT4's Endurance Hall: added after them, so every other race and book keeps its event row and quest; its races
    # lead their folder. The late one-makes follow for the same reason.
    endurance = []
    for e in ENDURANCE + LATE_ONE_MAKES:
        slots.append(n_slots)
        n_slots += 1
        rs = _event_races(e)
        for r in rs:
            r["late"] = True
        late.extend(rs)
        if e in LATE_ONE_MAKES:
            in_folder = by_key[e["folder"]]["races"]
            # a hall event's races follow the folder's own event, before the one-makes the folder hosts
            at = len(in_folder) if e["hall"].endswith("One-Make") else sum(not r.get("late") for r in in_folder)
            in_folder[at:at] = rs
        else:
            endurance.extend(rs)
        books.append(dict(key=e["key"], name=e["name"], hall=e["hall"], folder=e["folder"], races=rs, prizes=[e["prize"]],
                          gt4_prizes=[e["gt4_prize"]], lic=e["lic"], note=e["note"], event=e))
    for b in harder:
        slots.append(n_slots)
        n_slots += 1
        books.append(b)
    assert len(folders) <= len(LOGO_IDS), len(folders)
    for i, f in enumerate(folders):
        f["type_id"] = LOGO_IDS[i]
    for b in books:  # GT4 championship bonus on top of the car (split books share it)
        bonus = GT4_CHAMP_BONUS.get(b["event"]["key"], 0)
        n_parts = 2 if b["event"].get("book_split") else 1
        b["bonus"] = bonus // n_parts
    if PRIZE_SEED is not None:
        _randomize_prizes(books, PRIZE_SEED)
    races = [r for f in folders for r in f["races"] if not r.get("late")] + late
    f = by_key[ENDURANCE[0]["folder"]]
    f["races"], f["name"] = endurance + f["races"], "Endurance"
    row = 0
    for i, r in enumerate(races):
        while row - (len(races) - len(late)) in retired:
            row += 1
        r["index"], r["row"] = i, row  # row: place in assign_stems' pool of vanilla event rows
        row += 1
    for f in folders:
        for r in f["races"]:
            r["folder"] = f["key"]
    for b in books:
        for r in b["races"]:
            r["book"], r["prize"] = b["key"], b["prizes"][0]
        if b.get("championship"):
            continue
        pictures = PICTURES[b["event"]["key"]] if b["hall"] == "Special Conditions" else PICTURES[b["key"]]
        if b["hall"] == "Special Conditions":  # listed for all three difficulties
            n, t = len(b["races"]), TIER_NAMES.index(b["races"][0]["tier"])
            assert len(pictures) == 3 * n, b["key"]
            pictures = pictures[t * n:(t + 1) * n]
        for r, picture in zip(b["races"], pictures, strict=True):
            r["picture"] = picture
    # Cafe order: one licence ladder (none, B, A, IB, IA, S); within a licence hall events, then
    # one-makes, then GT7's championships, each by suggested PP. The Gran Turismo World Championship (it plays the credits)
    # closes IA, then come Special Conditions and the endurance races. Sunday Cup opens the career, as in GT4. "slot" is the book's
    # place before sorting; it picks the quest id, so the order never changes which save progress
    # belongs to which book.
    for i, b in zip(slots, books, strict=True):
        b["slot"] = i
        lics = sorted({r["lic"] for r in b["races"]})
        b["lics"] = (lics[0], lics[-1])
    one_makes = {e["key"] for e in ONE_MAKES + LATE_ONE_MAKES if e["hall"].endswith("One-Make")}
    books.sort(key=lambda b: (b["key"] != "sunday_cup", ("Special Conditions", "Endurance Hall").index(b["hall"]) + 1
                              if b["hall"] in ("Special Conditions", "Endurance Hall") else 0, b["lics"], b["key"] == ENDING_BOOK,
                              bool(b.get("championship")), b["key"] in one_makes, 0 if b["hall"] == "Special Conditions" else b["races"][0]["pp"],
                              b["slot"]))
    return dict(folders=folders, books=books, races=races)


# --------------------------------------------------------------------------- vanilla row pool
def _tab(raw: dict, meta: dict, name: str) -> DmsbTable:
    m = meta[name]
    return DmsbTable.from_bytes(name, raw[name], m["row_size"], m["str_offsets"])


@lru_cache(maxsize=4)
def _vanilla(dms_dir: str):
    meta, raw = load_dms_dir(Path(dms_dir))
    return meta, raw


def assign_stems(dms_dir: Path) -> list[int]:
    """Race index -> vanilla event id it takes over. Same answer for every caller."""
    meta, raw = _vanilla(str(dms_dir))
    et = _tab(raw, meta, "EventTable.dmsb")
    card_ids = {et.get_i32(r, 0x00) for r in range(len(et.rows)) if et.get_str(r, 0x08).startswith("GTCourse_")}
    title_users: dict[str, set[int]] = {}
    series: list[tuple[int, int]] = []  # (has card -> first, row order)
    seen: set[int] = set()
    for r in range(len(et.rows)):
        if et.get_str(r, 0x90) != "GTWorldRace" or et.get_str(r, 0x08).startswith(("GTCourse_",) + KEEP_FOLDERS):
            continue
        ev = et.get_i32(r, 0x00)
        title_users.setdefault(et.get_str(r, 0x20), set()).add(ev)
        if ev not in seen:
            seen.add(ev)
            series.append((0 if ev in card_ids else 1, r))
    from .gp_mod import AUTUMN_RING_ONE_MAKE  # rows the Autumn Ring one-make step rewires
    busy = {int(k) for k in AUTUMN_RING_ONE_MAKE} | {int(v["spare"]) for v in AUTUMN_RING_ONE_MAKE.values()}
    busy |= {1000961, 1000962, 1000963, 1000970}  # the removed Ferrari vs Lamborghini rows: keep stems stable
    pool = [et.get_i32(r, 0x00) for _, r in sorted(series)
            if len(title_users[et.get_str(r, 0x20)]) == 1 and et.get_str(r, 0x20)
            and et.get_i32(r, 0x00) not in busy]
    races = plan()["races"]
    if races[-1]["row"] >= len(pool):
        raise RuntimeError(f"GT4 halls need {races[-1]['row'] + 1} race rows, vanilla has {len(pool)}")
    out = [pool[r["row"]] for r in races]
    assert not set(out) & set(ROUND_IDS), "a hall race needs a championship round's event row"
    return out


def race_by_stem(dms_dir: Path) -> dict[str, dict]:
    stems = assign_stems(dms_dir)
    meta, raw = _vanilla(str(dms_dir))
    et = _tab(raw, meta, "EventTable.dmsb")
    tk = {}
    for r in range(len(et.rows)):
        tk.setdefault(et.get_i32(r, 0), et.get_str(r, 0x20))
    out = {}
    for s, r in zip(stems, plan()["races"]):
        out[str(s)] = dict(r, title_code=tk[s][:-6] if tk[s].endswith("_Title") else tk[s])
    for r in championship_rounds():
        out[str(r["stem"])] = dict(r, title_code=tk[r["stem"]].removesuffix("_Title"))
    return out


def championship_rounds() -> list[dict]:
    return [r for b in plan()["books"] if b.get("championship") for r in b["races"]]


# --------------------------------------------------------------------------- tables
def _sorted_by_id(t: DmsbTable) -> bool:
    ids = [t.get_i32(r, 0) for r in range(len(t.rows))]
    return all(a <= b for a, b in zip(ids, ids[1:]))


def _put_row(t: DmsbTable, row: bytearray, strs: dict, keep_sorted: bool) -> None:
    """Insert (replacing any row with the same id) keeping id order when the table has it."""
    rid = int.from_bytes(row[0:4], "little", signed=True)
    for r in range(len(t.rows)):
        if t.get_i32(r, 0) == rid:
            t.rows[r], t.strings[r] = row, strs
            return
    if keep_sorted:
        ids = [t.get_i32(r, 0) for r in range(len(t.rows))]
        at = bisect.bisect_right(ids, rid)
    else:
        at = len(t.rows)
    t.rows.insert(at, row)
    t.strings.insert(at, strs)


def _subst_ids(val: int, q: int) -> int:
    t = TEMPLATE_QUEST
    m = {t: q, 10000 + t: 10000 + q, 30000 + t: 30000 + q, 40000 + t: 40000 + q,
         t * 1000 + 1: q * 1000 + 1, t * 1000 + 2: q * 1000 + 2, t * 1000 + 3: q * 1000 + 3,
         t * 10000 + 1: q * 10000 + 1, t * 10000 + 2: q * 10000 + 2, t * 10000 + 9999: q * 10000 + 9999,
         t * 1000 + 100: q * 1000 + 100, t * 1000 + 200: q * 1000 + 200,
         401000 + t: 401000 + q, 402000 + t: 402000 + q, _msg_id(t): _msg_id(q)}
    return m.get(val, val)


def _msg_id(q: int) -> int:
    """Completion message id the Cafe passes to GTCafeCompleteMenuBookAndAcquireQuestReward."""
    return (10 + q // 100) * 10000 + (q % 100) * 100 + 98


def _subst_str(s: str, q: int) -> str:
    t = TEMPLATE_QUEST
    return (s.replace(f"MB{t}", f"MB{q}").replace(f"({t},", f"({q},").replace(f"({t})", f"({q})")
            .replace(f"{t}002", f"{q}002").replace(str(_msg_id(t)), str(_msg_id(q)))
            .replace(str(401000 + t), str(401000 + q)).replace(str(402000 + t), str(402000 + q)))


ENDING_QUEST, ENDING_BOOK = 699, "gt_world_championship"


def logo_hash(logo: str) -> int:
    """23 bits that tell native/book_jumps.c whose races a track screen shows, from the name of the track's logo picture."""
    return fnv1a_32(logo) & 0x7FFFFF


def book_category(b: dict) -> int:
    """Where L1 and R1 stop in the Cafe's list and among a track's races (native/book_jumps.c): 0 the first books,
    1-5 their licence, 6 Special Conditions, 7 Endurance."""
    return 7 if b["key"].startswith("en_") else 6 if b["folder"].startswith("sc_") else b["lic"]


def book_title(b: dict) -> str:
    """Cafe title with the licence the book needs: "[B] Clubman Cup (5 races)"."""
    tag = f"[{LIC_NAMES[b['lic']]}] " if b["lic"] else ""
    n = len(b["races"])
    word = "round" if b.get("championship") else "race"
    return f"{tag}{b['name']} ({n} {word}{'s' if n > 1 else ''})"


def book_quests(n_books: int, q: DmsbTable) -> list[int]:
    """Quest id of each plan() book, in plan (Cafe) order. The ids are handed out by the books'
    "slot": every vanilla menu book first, then new ones from 913."""
    books = sorted((q.get_i32(r, 0x10), q.get_i32(r, 0x00)) for r in range(len(q.rows))
                   if q.get_str(r, 0x08).startswith("MB"))
    ids = [qid for _, qid in books]
    nxt = max(ids) + 1
    books = plan()["books"]
    assert len(books) == n_books, (len(books), n_books)
    n_slots = max(b["slot"] for b in books) + 1
    while len(ids) < n_slots:
        ids.append(nxt)
        nxt += 1
    ids = ids[:n_slots]
    # Turning in quest 699 plays GT7's ending movie (the Cafe script's IsEndingQuest is "id == 699",
    # nothing else starts it), so it hosts GT4's crown event, the Gran Turismo World Championship.
    a, b = ids.index(ENDING_QUEST), next(b["slot"] for b in books if b["key"] == ENDING_BOOK)
    ids[a], ids[b] = ids[b], ids[a]
    return [ids[b["slot"]] for b in books]


def apply_tables(raw: dict, meta: dict, dms_dir: Path) -> dict[str, int]:
    """Rebuild World Circuits folders, events and Cafe books for the GT4 halls (free roam)."""
    p = plan()
    stems = assign_stems(dms_dir)
    stats: dict[str, int] = {}

    cc = _tab(raw, meta, "CarCodeList.dmsb")
    car_id = {cc.get_str(r, 0x08): cc.get_i32(r, 0x00) for r in range(len(cc.rows))}

    # ---- folders: GT4 folder -> EventFolder row and EventType id / logo
    ef = _tab(raw, meta, "EventFolder.dmsb")
    ety = _tab(raw, meta, "EventType.dmsb")
    v_meta, v_raw = _vanilla(str(dms_dir))
    v_ef = _tab(v_raw, v_meta, "EventFolder.dmsb")
    v_ety = _tab(v_raw, v_meta, "EventType.dmsb")
    v_logo = {v_ety.get_i32(r, 0): v_ety.get_str(r, 0x08) for r in range(len(v_ety.rows))}
    folder_of_logo = {}
    for r in range(len(v_ef.rows)):
        t = v_ef.get_i32(r, 0x28)
        if t and v_logo.get(t) and not v_ef.get_str(r, 0x08).startswith("Weekly"):
            folder_of_logo.setdefault(v_logo[t], v_ef.get_str(r, 0x08))
    # Hidden vanilla one-make folders host the GT4 folders whose logo has no folder of its own
    spare_hosts = ["41_-_La_Festa_Cavallino", "44_-_World_Classic_Car_Week", "13_-_American_Muscle_Car_Week",
                   "38_-_Japan_Cup", "22_-_Renault_Sport_Trophy", "06_-_Toyota_86_Meeting",
                   "07_-_Mazda_Roadster_Cup", "27_-_King_of_American_Customs"]
    ef_row = {ef.get_str(r, 0x08): r for r in range(len(ef.rows))}
    ef_id = {ef.get_str(r, 0x08): ef.get_i32(r, 0x00) for r in range(len(ef.rows))}
    host: dict[str, str] = {}
    used = set()
    for f in p["folders"]:
        h = folder_of_logo.get(f["logo"])
        if h and h not in used:
            host[f["key"]] = h
            used.add(h)
    for f in p["folders"]:
        if f["key"] not in host:
            h = next(x for x in spare_hosts if x in ef_row and x not in used)
            host[f["key"]] = h
            used.add(h)
    for r in range(len(ef.rows)):
        name = ef.get_str(r, 0x08)
        if name.startswith("Weekly"):
            continue
        ef.set_i32(r, 0x28, 0)
    for f in p["folders"]:
        f["host"] = host[f["key"]]
        f["host_id"] = ef_id[host[f["key"]]]
        ef.set_i32(ef_row[host[f["key"]]], 0x28, f["type_id"])
    raw["EventFolder.dmsb"] = ef.to_bytes()
    # Types no folder uses get spare labels. They, and the rows added below, stay out of the directory.
    logo_by_type = dict(v_logo)
    for f in p["folders"]:
        logo_by_type[f["type_id"]] = LOGOS.get(f["races"][0]["book"], NO_LOGO)
    for r in range(len(ety.rows)):
        ety.set_str(r, 0x08, logo_by_type[ety.get_i32(r, 0x00)])
    # One more row per logo: races and books point at these (native/race_logo_173.S)
    type_row = {ety.get_i32(r, 0x00): r for r in range(len(ety.rows))}
    logo_row: dict[str, int] = {}
    for logo in sorted({*LOGOS.values(), NO_LOGO}):
        logo_row[logo] = len(ety.rows)
        ety.rows.append(bytearray(ety.row_size))
        ety.strings.append({0x08: logo})
        ety.set_i32(len(ety.rows) - 1, 0x00, max(type_row) + len(logo_row))
    # from the folder's type row to the race's logo row, in bytes
    folder_type = {f["key"]: f["type_id"] for f in p["folders"]}
    logo_off = {b["key"]: (logo_row[LOGOS.get(b["event"]["key"] if b["hall"] == "Special Conditions" else b["key"], NO_LOGO)] - type_row[folder_type[b["folder"]]]) * ety.row_size
                for b in p["books"]}
    raw["EventType.dmsb"] = ety.to_bytes()
    stats["gt4_folders"] = len(p["folders"])

    # ---- more colours for the AI's cars
    sl = _tab(raw, meta, "StyleList.dmsb")
    add_rows(sl)
    raw["StyleList.dmsb"] = sl.to_bytes()

    # ---- events: each race takes over one vanilla event row (+ a track-screen card)
    et = _tab(raw, meta, "EventTable.dmsb")
    champ_order = _apply_championships(raw, meta, et, ef_id)
    race_of = {s: r for s, r in zip(stems, p["races"])}
    folder_of = {f["key"]: f for f in p["folders"]}
    misc_id = ef_id[HIDDEN_FOLDER]
    series_row: dict[int, int] = {}
    card_row: dict[int, int] = {}
    for r in range(len(et.rows)):
        if et.get_str(r, 0x90) != "GTWorldRace":
            continue
        ev = et.get_i32(r, 0x00)
        if et.get_str(r, 0x08).startswith("GTCourse_"):
            card_row.setdefault(ev, r)
        else:
            series_row.setdefault(ev, r)
    # rows nobody uses: everything else in World Circuits mode goes to the hidden folder
    spare: list[int] = []
    for r in range(len(et.rows)):
        if et.get_str(r, 0x90) != "GTWorldRace" or et.get_str(r, 0x08).startswith(KEEP_FOLDERS):
            continue
        ev = et.get_i32(r, 0x00)
        if ev in race_of and (series_row.get(ev) == r or card_row.get(ev) == r):
            continue
        et.set_str(r, 0x08, HIDDEN_FOLDER)
        et.set_i32(r, 0x10, misc_id)
        spare.append(r)
    cards_made = 0
    category = {b["key"]: book_category(b) for b in p["books"]}
    cl = _tab(raw, meta, "COURSE_LAYOUT.dmsb")
    logo = {cl.get_i32(r, 0x00): logo_hash(cl.get_str(r, 0x158)) for r in range(len(cl.rows))}
    for ev, race in race_of.items():
        f = folder_of[race["folder"]]
        label, _layout, _len, course_folder, _mx, _nm = TRACKS[race["code"]]
        sr = series_row[ev]
        et.set_str(sr, 0x08, f["host"])
        et.set_i32(sr, 0x10, f["host_id"])
        et.set_str(sr, 0x18, label)
        et.set_i32(sr, 0x64, race["lic"])
        # tile car: the prize car, or (prizes hidden) the race's first AI car
        et.set_str(sr, 0xA0, race["ai"][0] if HIDE_PRIZES and race["ai"] else race["prize"])
        cr = card_row.get(ev)
        if cr is None:
            if spare:
                cr = spare.pop()
            else:  # no unused row left: add one
                et.rows.append(bytearray(et.rows[sr]))
                et.strings.append(dict(et.strings[sr]))
                cr = len(et.rows) - 1
                stats["gt4_cards_added"] = stats.get("gt4_cards_added", 0) + 1
            cards_made += 1
        # The picture number: the same for the folder tile and the track-screen card. Blank ones get
        # a number of their own that has no picture, because "New" badges are kept per number.
        et.set_i32(sr, 0x98, race["picture"] or NO_PICTURE + race["row"])
        et.set_i32(sr, 0x9C, logo_off[race["book"]])
        et.set_i32(sr, 0xBC, category[race["book"]] | logo[race["code"]] << 8)  # GT7 leaves it 0, native/book_jumps.c reads it
        et.rows[cr], et.strings[cr] = bytearray(et.rows[sr]), dict(et.strings[sr])
        et.set_str(cr, 0x08, course_folder)
        et.set_i32(cr, 0x10, ef_id[course_folder])
    # regroup rows by folder (first-appearance order) so every folder is one contiguous block
    order: list[str] = []
    groups: dict[str, list[int]] = {}
    for r in range(len(et.rows)):
        name = et.get_str(r, 0x08)
        if name not in groups:
            groups[name] = []
            order.append(name)
        groups[name].append(r)
    host_folder = {f["host"]: f for f in p["folders"]}
    place = {r["index"]: i for f in p["folders"] for i, r in enumerate(f["races"])}
    idx_of = {s: place[race_of[s]["index"]] for s in race_of}

    def card_key(r: int):
        ev = et.get_i32(r, 0x00)
        rc = race_of.get(ev)
        return (et.get_i32(r, 0xBC) & 0xFF or et.get_i32(r, 0x64), rc["title"].lower() if rc else "~", r)

    rows, strs = [], []
    for name in order:
        rs = groups[name]
        if name in host_folder:
            rs = sorted(rs, key=lambda r: idx_of.get(et.get_i32(r, 0x00), 10 ** 6))
        elif name.startswith("GTCourse_"):
            rs = sorted(rs, key=card_key)
        elif name in champ_order:
            rs = sorted(rs, key=lambda r: champ_order[name].index(et.get_i32(r, 0x00)))
        for i, r in enumerate(rs):
            if name in host_folder or name.startswith("GTCourse_"):
                et.set_i32(r, 0x14, i)
            rows.append(et.rows[r])
            strs.append(et.strings[r])
    et.rows, et.strings = rows, strs
    raw["EventTable.dmsb"] = et.to_bytes()
    stats["gt4_races"] = len(race_of)
    stats["gt4_cards_made"] = cards_made

    # ---- books
    stats.update(_apply_books(raw, meta, p, stems, car_id, logo_off))
    stats.update(_scale_upgrade_prices(raw, meta))
    stats.update(_gt_auto_prices(raw, meta))
    return stats


def championship_messages(qid: int) -> tuple[int, int]:
    """Luca's line ids when a championship ends: as champion (also the book's own line at turn-in), and not."""
    return _msg_id(qid), _msg_id(qid) - 3


def _apply_championships(raw: dict, meta: dict, et: DmsbTable, ef_id: dict[str, int]) -> dict[str, list[int]]:
    """GT7's ten championships: rounds in EventTable, championship bonus in GTWChampionship. -> folder: event ids."""
    by_quest = dict(zip((b["key"] for b in plan()["books"]), book_quests(len(plan()["books"]), _tab(raw, meta, "Quests.dmsb"))))
    gc = _tab(raw, meta, "GTWChampionship.dmsb")
    ids = set(ROUND_IDS)
    folders = {f"Championship_{n:02d}": c for n, c in enumerate(CHAMPIONSHIPS, 1)}
    first: dict[int, int] = {}
    model: dict[str, int] = {}
    for r in range(len(et.rows)):
        name, ev = et.get_str(r, 0x08), et.get_i32(r, 0x00)
        if name in folders:
            model.setdefault(name, r)
        if ev not in ids:
            continue
        if name.startswith("GTCourse_") or ev in first:  # track screens list hall races only
            et.set_str(r, 0x08, HIDDEN_FOLDER)
            et.set_i32(r, 0x10, ef_id[HIDDEN_FOLDER])
        else:
            first[ev] = r
    assert set(first) == ids and set(model) == set(folders)
    models = {name: (bytearray(et.rows[r]), dict(et.strings[r])) for name, r in model.items()}
    for name, c in folders.items():
        for i, (ev, code, _laps_, picture) in enumerate(c["rounds"]):
            r = first[ev]
            own = [(o, et.get_str(r, o)) for o in (0x20, 0x68, 0x70, 0x78)]
            index = et.get_i32(r, 0x04)
            et.rows[r], et.strings[r] = bytearray(models[name][0]), dict(models[name][1])
            for o, v in own:
                et.set_str(r, o, v)
            et.set_i32(r, 0x00, ev)
            et.set_i32(r, 0x04, index)
            et.set_i32(r, 0x14, i)
            et.set_str(r, 0x18, TRACKS[code][0])
            et.set_i32(r, 0x64, c["lic"])
            et.set_i32(r, 0x98, picture)
            et.set_i32(r, 0x9C, 0)
            et.set_str(r, 0xA0, c["ai"][0])
    for r in range(len(gc.rows)):  # final ranking pays the champion only, as in GT4
        c = CHAMPIONSHIPS[gc.get_i32(r, 0x00) - 1]
        for k in range(20):
            gc.set_i32(r, 0x18 + 4 * k, 0 if k else c["bonus"])
        for o, msg in zip((0x68, 0x6C), championship_messages(by_quest[c["key"]])):
            gc.set_i32(r, o, msg)
    raw["GTWChampionship.dmsb"] = gc.to_bytes()
    return {name: [x[0] for x in c["rounds"]] for name, c in folders.items()}


# TUNING_PARTS_PRICE column -> GT4's price of that part, from GT4's own part tables (the typical car's; they hardly
# vary, so neither do these). The columns follow GT7's PartsCategory order.
GT4_PART_PRICES: dict[int, int] = {
    0x18: 4600, 0x1C: 4600,                                  # brakes
    0x28: 10300,                                             # brake controller
    0x50: 5600, 0x54: 5600, 0x58: 10200, 0x5C: 10200,        # close, super close, full custom gearboxes
    0x68: 3100, 0x6C: 7200, 0x70: 16000,                     # sports, semi-racing, racing suspension
    0x7C: 4250, 0x80: 4250, 0x84: 6300, 0x88: 4250,          # LSDs, fully adjustable third
    0x98: 5100, 0x9C: 6000, 0xA0: 6800,                      # sports tyres (S1-S3)
    0xA4: 10500, 0xA8: 22500, 0xAC: 35000,                   # racing tyres (R2-R4)
    0xBC: 22250, 0xC0: 22250,                                # dirt, snow tyres
    0xC8: 1100, 0xCC: 5300, 0xD0: 12000, 0xD4: 21000,        # weight reduction (GT4 had three stages: 1, 2 and 4)
    0xF4: 1250,                                              # sports computer
    0x120: 4600, 0x124: 13000, 0x128: 42500, 0x12C: 85000,   # turbo stages
    0x138: 2000, 0x13C: 3200, 0x140: 5600,                   # clutch and flywheel, two parts in GT4
    0x148: 3000,                                             # carbon propeller shaft
    0x150: 1550, 0x154: 2850, 0x158: 4600,                   # mufflers
    0x160: 1800, 0x164: 3000,                                # intercoolers
    0x16C: 13000, 0x170: 13000,                              # superchargers
    0x198: 5000,                                             # nitrous
}
# Displacement and engine tuning (0xE0-0xEC, 0x100-0x118): GT7's own prices already match GT4's port polish
# (5,250), displacement (8,500), engine balance (11,000) and NA tuning (4,700 / 12,000), so they stay.
GT7_PRICED_PARTS = frozenset(range(0xE0, 0xF0, 4)) | frozenset(range(0x100, 0x11C, 4))
# Parts GT4 didn't sell: GT7's tuning parts cost about 1.5x GT4's on average.
UPGRADE_PRICE_SCALE = 0.65


def _round_price(v: float) -> int:
    """Round to a shop-looking price: 50s below 1,000, 100s below 5,000, 500s below 20,000,
    1,000s below 100,000, then 5,000s (546 -> 550, 2,730 -> 2,700, 7,995 -> 8,000)."""
    for limit, step in ((1000, 50), (5000, 100), (20000, 500), (100000, 1000)):
        if v < limit:
            return max(step, int(round(v / step)) * step)
    return int(round(v / 5000)) * 5000


def _scale_upgrade_prices(raw: dict, meta: dict) -> dict[str, int]:
    """TUNING_PARTS_PRICE.dmsb: one row per car price band, one i32 price per part. Small values
    are row ids, indices and sentinels (123), not prices, and stay as they are."""
    t = _tab(raw, meta, "TUNING_PARTS_PRICE.dmsb")
    n = 0
    for r in range(len(t.rows)):
        for off in range(0x10, len(t.rows[r]), 4):
            v = t.get_i32(r, off)
            if v < 200:
                continue
            scale = 1.0 if off in GT7_PRICED_PARTS else UPGRADE_PRICE_SCALE
            t.set_i32(r, off, GT4_PART_PRICES.get(off) or _round_price(v * scale))
            n += 1
    raw["TUNING_PARTS_PRICE.dmsb"] = t.to_bytes()
    return {"gt4_upgrade_prices_scaled": n}


# GT Auto, from GT4's own menu script: one price for every car. Its wheel shop charged 500 for any wheel, its wing
# shop 1,200 for any wing (500 to take one off, GT7's price too), and the tuning shop 50,000 for the body refresh.
GT4_CAR_WASH, GT4_OIL_CHANGE, GT4_BODY_REFRESH = 50, 50, 50000
GT4_WHEEL, GT4_WING = 500, 1200
WINGS = range(35, 40)  # GTAutoCustomPartsItem order: two custom wings, three GT wings
ROLL_CAGES = range(60, 65)


def _gt_auto_prices(raw: dict, meta: dict) -> dict[str, int]:
    """MAINTENANCE_PRICE and CUSTOM_PARTS_PRICE (one row per car price band) and WheelPriceCategory. GT4 had no engine
    overhaul, wide body or roll cage: those follow the other parts GT4 didn't sell. Its only bodywork was wings, so
    no bumper, skirt or grille costs more than one."""
    t = _tab(raw, meta, "MAINTENANCE_PRICE.dmsb")
    for r in range(len(t.rows)):
        t.set_i32(r, 0x10, GT4_CAR_WASH)
        t.set_i32(r, 0x14, GT4_OIL_CHANGE)
        t.set_i32(r, 0x1C, GT4_BODY_REFRESH)
        for off in (0x18, 0x20):  # engine overhaul, wide body
            t.set_i32(r, off, _round_price(t.get_i32(r, off) * UPGRADE_PRICE_SCALE))
    raw["MAINTENANCE_PRICE.dmsb"] = t.to_bytes()

    t = _tab(raw, meta, "CUSTOM_PARTS_PRICE.dmsb")
    for r in range(len(t.rows)):
        for item in range(65):
            off = 0x10 + 4 * item
            v = t.get_i32(r, off)
            if not v:  # the car's own part, or not sold
                continue
            if item in WINGS:
                v = GT4_WING
            elif item in ROLL_CAGES:
                v = _round_price(v * UPGRADE_PRICE_SCALE)
            else:
                v = min(v, GT4_WING)
            t.set_i32(r, off, v)
    raw["CUSTOM_PARTS_PRICE.dmsb"] = t.to_bytes()

    t = _tab(raw, meta, "WheelPriceCategory.dmsb")
    wheels = [r for r in range(len(t.rows)) if t.get_i32(r, 0x14)]
    for r in wheels:
        t.set_i32(r, 0x14, GT4_WHEEL)
    raw["WheelPriceCategory.dmsb"] = t.to_bytes()
    return {"gt4_wheel_prices": len(wheels)}


def _apply_books(raw, meta, p, stems, car_id, logo_off: dict[str, int]) -> dict[str, int]:
    stem_of = {r["index"]: s for s, r in zip(stems, p["races"])}
    type_of = {f["key"]: f["type_id"] for f in p["folders"]}
    names = ["Quests.dmsb", "QuestRequirementConbinations.dmsb", "QuestRequirements.dmsb", "QuestRewards.dmsb",
             "QuestStepActions.dmsb", "QuestSteps.dmsb", "RequirementStatusTypes.dmsb", "CommonReward.dmsb",
             "QuestMessages.dmsb", "GTCafeMenuMessages.dmsb", "MenuBookRace.dmsb"]
    T = {n: _tab(raw, meta, n) for n in names}
    sorted_tab = {n: _sorted_by_id(T[n]) for n in names}
    q = T["Quests.dmsb"]
    qids = book_quests(len(p["books"]), q)
    t = TEMPLATE_QUEST

    def template_rows(name: str, pred) -> list[tuple[bytearray, dict]]:
        tb = T[name]
        return [(bytearray(tb.rows[r]), dict(tb.strings[r])) for r in range(len(tb.rows)) if pred(tb, r)]

    def owned(tb: DmsbTable, r: int, qid: int) -> bool:
        rid = tb.get_i32(r, 0)
        name = tb.strings[r].get(8, "")
        return (name.startswith(f"MB{qid}_") or name == f"MB{qid}"
                or name.endswith(f"MenuBookMB{qid}") or name.endswith(f"QuestRewardMB{qid}")
                or rid in (qid * 10000 + 1, qid * 10000 + 2, qid * 10000 + 9999))

    tmpl = {n: template_rows(n, lambda tb, r, n=n: owned(tb, r, t))
            for n in ("QuestRequirementConbinations.dmsb", "QuestRequirements.dmsb", "QuestRewards.dmsb",
                      "QuestStepActions.dmsb", "QuestSteps.dmsb", "RequirementStatusTypes.dmsb")}
    q_t = next(r for r in range(len(q.rows)) if q.get_i32(r, 0) == t)
    q_tmpl = (bytearray(q.rows[q_t]), dict(q.strings[q_t]))
    cr = T["CommonReward.dmsb"]

    def cr_copy(pred):
        r = next(r for r in range(len(cr.rows)) if pred(r))
        return bytearray(cr.rows[r]), dict(cr.strings[r])

    unlock_t = cr_copy(lambda r: cr.get_str(r, 8) == f"MB{t}_UNLOCK_0")
    reward_t = cr_copy(lambda r: cr.get_str(r, 8) == f"MB{t}_REWARD_0")
    qm, gm = T["QuestMessages.dmsb"], T["GTCafeMenuMessages.dmsb"]
    qm_t = next(r for r in range(len(qm.rows)) if qm.get_i32(r, 0) == _msg_id(t))
    gm_t = {k: next(r for r in range(len(gm.rows)) if gm.get_i32(r, 0) == k + t) for k in (401000, 402000)}

    def clone(row, strs, qid):
        row = bytearray(row)
        strs = {k: _subst_str(v, qid) for k, v in strs.items()}
        for off in range(0, len(row) - 3, 4):
            if off in strs or off - 4 in strs:
                continue
            v = int.from_bytes(row[off:off + 4], "little", signed=True)
            nv = _subst_ids(v, qid)
            if nv != v:
                row[off:off + 4] = nv.to_bytes(4, "little", signed=True)
        return row, strs

    def set_i(row, off, v):
        row[off:off + 4] = int(v).to_bytes(4, "little", signed=True)

    # drop each book's old step/requirement/reward rows, then write the race-book set
    book_ids = set(qids)
    for n in ("QuestRequirementConbinations.dmsb", "QuestRequirements.dmsb", "QuestRewards.dmsb",
              "QuestStepActions.dmsb", "QuestSteps.dmsb", "RequirementStatusTypes.dmsb", "CommonReward.dmsb"):
        tb = T[n]

        def gone(r, tb=tb, n=n):
            if n == "CommonReward.dmsb":  # only the book's own payout/unlock rows (collections keep theirs)
                nm = tb.get_str(r, 8)
                return any(nm.startswith((f"MB{b}_REWARD_", f"MB{b}_UNLOCK_")) for b in book_ids)
            return any(owned(tb, r, b) for b in book_ids)

        keep = [r for r in range(len(tb.rows)) if not gone(r)]
        tb.rows = [tb.rows[r] for r in keep]
        tb.strings = [tb.strings[r] for r in keep]

    mbr = T["MenuBookRace.dmsb"]
    mbr_t = (bytearray(mbr.rows[0]), dict(mbr.strings[0]))
    mbr.rows, mbr.strings = [], []
    out_books = []
    for i, (b, qid) in enumerate(zip(p["books"], qids)):
        mbr_id = i + 1
        # Quests row
        row, strs = clone(*q_tmpl, qid)
        set_i(row, 0x10, i + 1)      # Cafe order
        set_i(row, 0x14, 1)          # start requirement: Always
        set_i(row, 0x18, 5)          # race book
        set_i(row, 0x68, mbr_id)
        set_i(row, 0x78, 0)          # no collector level gate
        set_i(row, 0x7c, book_category(b))  # unused by the game, read by native/book_jumps.c
        strs[0x08] = f"MB{qid}_GT4_{b['key']}"
        _put_row(q, row, strs, sorted_tab["Quests.dmsb"])
        for n, rows in tmpl.items():
            for r0, s0 in rows:
                row, strs = clone(r0, s0, qid)
                _put_row(T[n], row, strs, sorted_tab[n])
        # rewards: one car per GT4 prize; unlock: the folder
        qr = T["QuestRewards.dmsb"]
        rew_ids = []
        for k, label in enumerate(b["prizes"]):
            row, strs = clone(*reward_t, qid)
            rid = qid * 1000 + 200 + k
            set_i(row, 0, rid)
            set_i(row, 0x10, 3)
            set_i(row, 0x18, car_id[label])
            # paint index; the fixed prizes keep -2, which one of GT7's own rewards uses too
            set_i(row, 0x1c, -2 if PRIZE_SEED is None else random_paint(PRIZE_SEED, f"book {b.get('paint') or f'{b["key"]} {k}'}", label))
            set_i(row, 0x38, 0)
            set_i(row, 0x3c, prize_style(label))  # unused by the game, read by native/livery_prize_173.S
            strs[0x08] = f"MB{qid}_REWARD_{k}"
            _put_row(cr, row, strs, sorted_tab["CommonReward.dmsb"])
            rew_ids.append(rid)
        if b.get("bonus"):  # GT4 championship bonus: a credits reward (type 1, amount @0x14)
            k = len(rew_ids)
            row, strs = clone(*reward_t, qid)
            rid = qid * 1000 + 200 + k
            set_i(row, 0, rid)
            set_i(row, 0x10, 1)
            set_i(row, 0x14, b["bonus"])
            set_i(row, 0x18, -1)
            set_i(row, 0x1c, -1)
            set_i(row, 0x38, 0)
            strs[0x08] = f"MB{qid}_REWARD_{k}"
            _put_row(cr, row, strs, sorted_tab["CommonReward.dmsb"])
            rew_ids.append(rid)
        assert len(rew_ids) <= 6, b["key"]
        row, strs = clone(*unlock_t, qid)
        set_i(row, 0x30, type_of[b["folder"]])
        _put_row(cr, row, strs, sorted_tab["CommonReward.dmsb"])
        for r in range(len(qr.rows)):
            if qr.get_i32(r, 0) == qid:
                for k in range(6):
                    qr.set_i32(r, 0x20 + 4 * k, rew_ids[k] if k < len(rew_ids) else 0)
            elif qr.get_i32(r, 0) == 10000 + qid:
                qr.set_i32(r, 0x20, qid * 1000 + 100)
                qr.set_i32(r, 0x24, 0)
        # step checks: race book (all races done), then quest status
        rs = T["RequirementStatusTypes.dmsb"]
        for r in range(len(rs.rows)):
            qq, step = divmod(rs.get_i32(r, 0), 10000)
            if qq == qid and step == 2:
                if b.get("championship"):  # champion (0-based, -1 = never finished), as GT4 asked
                    res = f"b.GetChampionshipResult({b['championship']})"
                    rs.set_str(r, 0x10, f"{res} < 0 ? 255 : {res}")
                    rs.set_str(r, 0x18, "<=")
                    rs.set_str(r, 0x20, "0")
                else:
                    rs.set_str(r, 0x10, f"b.IsQuestRaceCompleted({qid})")
                    rs.set_str(r, 0x18, "==")
                    rs.set_str(r, 0x20, "true")
        # messages for new books
        if not any(qm.get_i32(r, 0) == _msg_id(qid) for r in range(len(qm.rows))):
            row, strs = clone(bytearray(qm.rows[qm_t]), dict(qm.strings[qm_t]), qid)
            _put_row(qm, row, strs, sorted_tab["QuestMessages.dmsb"])
        if b.get("championship"):  # a second line for a championship that ends without the title
            won, lost = championship_messages(qid)
            r0 = next(r for r in range(len(qm.rows)) if qm.get_i32(r, 0) == won)
            row, strs = bytearray(qm.rows[r0]), {k: v.replace(str(won), str(lost)) for k, v in qm.strings[r0].items()}
            set_i(row, 0, lost)
            _put_row(qm, row, strs, sorted_tab["QuestMessages.dmsb"])
        for k, r0 in gm_t.items():
            if not any(gm.get_i32(r, 0) == k + qid for r in range(len(gm.rows))):
                row, strs = clone(bytearray(gm.rows[r0]), dict(gm.strings[r0]), qid)
                _put_row(gm, row, strs, sorted_tab["GTCafeMenuMessages.dmsb"])
        # MenuBookRace row: the book's races (rank 1 = win them, as in GT4; GT7's own books take 3, the podium)
        row, strs = bytearray(mbr_t[0]), dict(mbr_t[1])
        row[:] = bytes(len(row))
        set_i(row, 0, mbr_id)
        set_i(row, 0x04, logo_off[b["key"]])
        set_i(row, 0x10, type_of[b["folder"]])
        assert len(b["races"]) <= BOOK_SLOTS, b["key"]
        for k, rc in enumerate(b["races"]):
            set_i(row, 0x14 + 8 * k, 1)
            set_i(row, 0x18 + 8 * k, rc.get("stem") or stem_of[rc["index"]])
        # @0x64 is unused by the game: 1 tells native/book_page_173.S to hide the prize car
        set_i(row, 0x64, 1 if HIDE_PRIZES else 0)
        strs[0x08] = b["name"]
        mbr.rows.append(row)
        mbr.strings.append(strs)
        out_books.append((qid, b))
    # the Quests rows themselves follow the Cafe order too, as in the vanilla table
    at = [r for r in range(len(q.rows)) if q.get_i32(r, 0) in book_ids]
    rows = sorted(((bytearray(q.rows[r]), q.strings[r]) for r in at),
                  key=lambda x: int.from_bytes(x[0][0x10:0x14], "little"))
    for r, (row, strs) in zip(at, rows):
        q.rows[r], q.strings[r] = row, strs
    for n, tb in T.items():
        raw[n] = tb.to_bytes()
    return {"gt4_books": len(out_books), "gt4_new_quests": sum(1 for q_ in qids if q_ > TEMPLATE_QUEST)}


def book_messages(dms_dir: Path) -> list[tuple[int, dict, str]]:
    """(quest id, book, completion text key) for every book, as the tables will hold them."""
    meta, raw = _vanilla(str(dms_dir))
    q = _tab(raw, meta, "Quests.dmsb")
    qm = _tab(raw, meta, "QuestMessages.dmsb")
    key_of = {qm.get_i32(r, 0): qm.get_str(r, 0x38) for r in range(len(qm.rows))}
    tkey = key_of[_msg_id(TEMPLATE_QUEST)]
    out = []
    books = plan()["books"]
    for qid, b in zip(book_quests(len(books), q), books):
        out.append((qid, b, key_of.get(_msg_id(qid)) or _subst_str(tkey, qid)))
    return out


# --------------------------------------------------------------------------- race files
def _paint(seed: str, car: str, k: int) -> int:
    """ColorVariation for the k-th AI copy of car in a race: a race-dependent start colour, then
    the next colours in turn, so a one-make grid shows the car's whole range. Numbers after the
    car's own colours are the ones of ai_paints."""
    n = paint_counts().get(car, 1) + len(styles_of(car))
    return (zlib.crc32(f"{seed}/{car}".encode()) + k) % n


# Ordinary GT7 AI drivers (no RivalID in any vanilla race) that stand in for the e-sports drivers.
_STAND_INS = [
    ("D. Ishida", "JP"), ("P. Gentry", "US"), ("U. Gerber", "DE"), ("E. Mantovani", "IT"), ("F. Montgomery", "GB"),
    ("P. Aubert", "FR"), ("J. Saenz", "ES"), ("B. Hughes", "CA"), ("C. Healy", "AU"), ("S. Rodrigo", "BR"),
    ("V. Bakker", "NL"), ("H. Ayala", "MX"), ("S. Hynninen", "FI"), ("C. Allain", "BE"), ("W. Meszaros", "HU"),
    ("G. White", "NZ"), ("M. Chang", "KR"), ("D. Brunner", "AT"), ("B. Sousa", "PT"), ("G. Athanasiadis", "GR"),
    ("T. Baginski", "PL"), ("S. Christensen", "DK"), ("O. Persson", "SE"), ("S. Ono", "JP"), ("L. Gonzales", "US"),
    ("M. Braun", "DE"), ("L. Salerno", "IT"), ("J. Bennett", "GB"), ("L. Clement", "FR"), ("Y. Kumagai", "JP"),
]


def _no_esports(entries: list, seed: str) -> None:
    """Real e-sports drivers (RivalID: their face and comments) become ordinary ones. The skill
    values live in the same entry and stay, so the AI drives as before."""
    drivers = [d.get("GTParameter::EntryDriverParameter", d) for e in entries
               for d in e.get("GTParameter::EntryParameter", e).get("Drivers", [])]
    used = {d.get("DriverName") for d in drivers}
    k = zlib.crc32(str(seed).encode())
    free = [x for x in _STAND_INS[k % len(_STAND_INS):] + _STAND_INS[:k % len(_STAND_INS)] if x[0] not in used]
    for d in drivers:
        if d.get("RivalID"):
            d["DriverName"], d["DriverCountry"] = free.pop(0)
            d["RivalID"] = 0


def _entry_list(tmpl_entries: list, cars: list[str], n: int, tyre: str, seed: str = "",
                liveries: dict | None = None, upgrades: dict | None = None, pp_tyre: str | None = None) -> list:
    out = []
    seen: dict[str, int] = {}
    # a one-make race with colours that start at the front: those first, then the others in turn
    turns: dict[str, list[int]] = {}
    if len(set(cars)) == 1 and front_styles(cars[0]):
        car, own = cars[0], paint_counts().get(cars[0], 1)
        front = [own + styles_of(car).index(s) for s in front_styles(car)]
        turns[car] = front + [p for p in (_paint(seed, car, k) for k in range(own + len(styles_of(car)))) if p not in front]
    for i in range(n):
        e = copy.deepcopy(tmpl_entries[i % len(tmpl_entries)])
        ent = e.get("GTParameter::EntryParameter", e)
        car = cars[i % len(cars)]
        ent["CarLabel"] = car
        k = seen.get(car, 0)
        seen[car] = k + 1
        cc = ent.setdefault("CarCustom", {})
        paint, own = turns[car][k] if car in turns else _paint(seed, car, k), paint_counts().get(car, 1)
        cc["ColorVariation"] = paint if paint < own else 0
        cc["RandomVariation"] = False
        ent["StyleID"] = 0 if paint < own else styles_of(car)[paint - own]
        if k < len((liveries or {}).get(car, ())):  # the livery brings the car's tuning and paint too
            style, number = liveries[car][k]
            ent["StyleID"], ent["Number"] = STYLE_BASE + style, number
            cc.update(ColorVariation=0, CustomDeckenNumber=number, UseCustomDecken=False)
        # templates carry vanilla's odds of a car showing up (10 = 1 in 10), 0 = always on the grid
        ent["SelectionProbability"] = 0
        ent["TireFront"] = ent["TireRear"] = f"TIRE_CATEGORY_{(upgrades or {}).get(car, tyre)}"
        if car in (upgrades or {}):  # tells our patch to fit the turbo; the game ignores it without custom BoP
            ent["CustomBoPPower"] = 200.0
        out.append(e)
    _no_esports(out, seed)
    # "Main Rival Cars" on the race screen = the first four different models in this list, so the
    # four fastest go first. The grid follows the list only with StackType Order (build_race_json).
    label = lambda e: e.get("GTParameter::EntryParameter", e)["CarLabel"]
    lead = []
    pp = _car_pp(pp_tyre)
    for car in sorted(seen, key=lambda c: -pp[c])[:4]:
        lead.append(next(e for e in out if label(e) == car))
    return lead + [e for e in out if not any(e is x for x in lead)]


@lru_cache(maxsize=64)
def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _course_index(json_dir: str) -> dict[int, list[str]]:
    idx: dict[int, list[str]] = {}
    for f in sorted(Path(json_dir).glob("*.json")):
        try:
            d = _load_json(str(f))
        except Exception:
            continue
        ep = d.get("GTParameter::EventParameter", {})
        if ep.get("GameMode") != "GTWorldRace":
            continue
        tp = d.get("GTParameter::TrackParameter", {})
        idx.setdefault(int(tp.get("CourseCode") or 0), []).append(str(f))
    return idx


# Random rain, rolled by the game at every race load (FixedRandomSeed 0 = new seeds each load).
# Only RAIN_TRACKS get it: every other track carries GT7's NeverRain flag (COURSE_LAYOUT @0x1ac).
# With that flag cleared rain does fall there, but the road never gets wet, so they stay sunny.
# Rain falls only where the MainIndex curve goes below 0; the game draws about one random value
# n per curve per load, shared by its keyframes: index = Center + n * (Center - Min) for n < 0.
# RAIN_TRACKS hold 144 of the 342 races, so 29% of their loads turn wet (n < -0.227), which keeps
# rain at 1 in 8 over the whole career; half of those rain from the start (n < -0.434).
RAIN_TRACKS = frozenset({
    10, 442,                  # Suzuka, East
    11, 1069,                 # High Speed Ring
    16, 837,                  # Fuji
    95, 348,                  # Nordschleife, Nürburgring 24h
    351, 361, 450, 451,       # Tokyo Expressway Central, East
    454, 854,                 # Sarthe
    471,                      # Tsukuba
    847, 853,                 # Dragon Trail Gardens
    896, 898,                 # Autopolis
    1340,                     # SUGO
    462,                      # Spa
    470, 846,                 # Red Bull Ring
})
RAIN_SCHEDULE_DONOR = "1004678"   # vanilla Grand Valley race with a full dynamic weather schedule


def _curve(rate: float, center: float, lo: float, hi: float) -> dict:
    return {"GTParameter::WeatherCurveParameter": {"Center": center, "Max": hi, "Min": lo, "SequenceRate": rate}}


RAIN_MAIN_INDEX = [_curve(0.0, 3.47, -4.53, 3.47), _curve(0.1, 3.47, -4.53, 3.47),
                   _curve(0.6, 1.82, -6.18, 1.82), _curve(1.0, 1.82, -6.18, 1.82)]
# Peak rain, rolled separately: usually 5-14 (vanilla's rainy races centre on about 8), and 20 or
# more, a real downpour, in roughly 1 of 10 wet races.
RAIN_MAX_PRECIPITATION = [_curve(0.0, 8.0, 1.0, 32.0)]


def _showers(seed: str, mins: float) -> list[dict]:
    """MainIndex curve of an endurance race: dry with three spells when rain can fall, laid out per race. The game's
    one roll per load still decides, so as many loads turn wet as everywhere else (n < -0.227): those get at
    least two showers, the wetter of them (n < -0.35) all three. A lower roll also makes them longer.
    A shower is 17-31 minutes in a race of four hours, 41-76 in one of 24."""
    import random
    scale = min(1.0, (240 / mins) ** 0.5)
    rng = random.Random(f"showers:{seed}")
    deep = rng.randrange(3)  # the shower that needs the lower roll
    curve = [_curve(0.0, 1.5, 1.5, 1.5)]
    for k, (lo, hi) in enumerate(((0.05, 0.16), (0.36, 0.50), (0.68, 0.79))):
        start, length = rng.uniform(lo, hi), scale * rng.uniform(0.07, 0.13)
        wet = 8 * (0.35 if k == deep else 0.2275)
        edge = 0.03 * scale
        for at, v in ((start - edge, None), (start, wet), (start + length, wet), (start + length + edge, None)):
            at = round(at, 3)
            curve.append(_curve(at, 1.5, 1.5, 1.5) if v is None else _curve(at, wet, wet - 8, wet))
    return curve + [_curve(1.0, 1.5, 1.5, 1.5)]


# Left empty in races that can rain: the game then works the clouds out from MainIndex (sunny at 1, rain below 0).
# With curves here it uses only those, and our schedules' come from dry races.
CLOUD_CURVES = ("ClearSkyWeight", "CumulusDensity", "CumulusDensityHF", "CumulusDensityLF", "FogStrength")

# fixed clear sky, a combination vanilla races use
SUNNY_SCHEDULE = {k: [_curve(0.0, v, v, v), _curve(1.0, v, v, v)] for k, v in
                  {"MainIndex": 1.0, "ClearSkyWeight": 0.9, "CumulusDensityHF": 0.5, "CumulusDensityLF": 0.7}.items()}


def _set_weather(data: dict, json_dir: Path, mins: float, showers: str | None = None) -> None:
    """Random rain where the track supports it, a clear sky everywhere else. showers: a seed, for showers that come and go."""
    wp = data.get("GTParameter::WeatherParameter")
    donor = _load_json(str(json_dir / f"{RAIN_SCHEDULE_DONOR}.json"))["GTParameter::WeatherParameter"]
    if not isinstance(wp, dict):
        wp = data["GTParameter::WeatherParameter"] = copy.deepcopy(donor)
    sl = wp.get("ScheduleList")
    if data["GTParameter::TrackParameter"]["CourseCode"] in RAIN_TRACKS:
        if not isinstance(sl, dict) or not any(sl.values()):
            sl = copy.deepcopy(donor["ScheduleList"])
        sl["MainIndex"] = _showers(showers, mins) if showers else copy.deepcopy(RAIN_MAIN_INDEX)
        sl["MaxPrecipitation"] = copy.deepcopy(RAIN_MAX_PRECIPITATION)
        for k in CLOUD_CURVES:
            if k in sl:
                sl[k] = []
    else:
        sl = {k: copy.deepcopy(SUNNY_SCHEDULE.get(k, [])) for k in donor["ScheduleList"]}
    wp["ScheduleList"] = sl
    wp.update(UseSchedule=True, FixConditionAtStartTime=False,
              # the schedule runs over the race's expected length by elapsed time; no vanilla race uses
              # ScheduleRaceProgress, so it is left off
              ScheduleRaceProgress=False, TimeProgressScale=1.0, TimeSec=max(60.0, float(mins) * 60.0),
              FixedRandomSeed=[0, 0, 0], Precipitation=0.0, FixedPrecipitation=0.0, FakePrecipitation=-1.0,
              Puddle=0.0, PuddleOuter=0.0, PresetList=[])
    data["GTParameter::TrackParameter"]["WeatherID"] = 0
    if data["GTParameter::TrackParameter"]["CourseCode"] in RAIN_TRACKS:
        # on in GT7's own races that can rain; with both off it rains under a clear sky
        wp["DebugFlag"] = True
        data["GTParameter::TrackParameter"]["OverrideTime"] = True


# vanilla race file -> what to change in it before use (gt4_171.py fills this for GT7 1.71)
TEMPLATE_FIXES: dict[str, Callable[[dict], None]] = {}


def build_race_json(stem: str, race: dict, json_dir: Path, base: dict) -> dict:
    """The race file for one GT4 race, on top of the vanilla file of the event it takes over."""
    tmpl = _load_json(str(json_dir / f"{race['tmpl']}.json"))
    data = copy.deepcopy(tmpl)
    TEMPLATE_FIXES.get(race["tmpl"], lambda d: None)(data)
    ep = data["GTParameter::EventParameter"]
    ep["EventID"] = base["GTParameter::EventParameter"]["EventID"]
    ep["EventCode"] = base["GTParameter::EventParameter"]["EventCode"]
    label, layout, length, _folder, max_cars, _name = TRACKS[race["code"]]
    grid = min(GRID, max_cars)

    # track, time of day and weather from a vanilla race on the same layout when there is one
    tp = data["GTParameter::TrackParameter"]
    donors = _course_index(str(json_dir)).get(race["code"], [])
    donor = None
    for dp in donors:
        d = _load_json(dp)
        if int(d["GTParameter::TrackParameter"].get("WeatherID") or 0) == 0:
            donor = d
            break
    if donor is None and donors:
        donor = _load_json(donors[0])
    if race.get("wet"):
        donor = copy.deepcopy(_load_json(str(json_dir / f"{WET_DONOR}.json")))
        TEMPLATE_FIXES.get(WET_DONOR, lambda d: None)(donor)
    if donor is not None:
        data["GTParameter::TrackParameter"] = tp = copy.deepcopy(donor["GTParameter::TrackParameter"])
        data["GTParameter::WeatherParameter"] = copy.deepcopy(donor["GTParameter::WeatherParameter"])
    else:
        tp["WeatherID"] = 0
    tp["CourseCode"], tp["CourseLabel"], tp["CourseLayout"] = race["code"], label, layout
    if race.get("clock"):
        tp["Hour"], tp["Minute"], tp["DayTimeProgressSpeed"] = race["clock"]
        tp["OverrideTime"] = True
    elif not race.get("wet") and (start := start_time(race.get("gt4", ""), race["code"], race["mins"])):
        tp["Hour"], tp["Minute"], day = start
        tp["OverrideDay"] = day is not None
        if day:
            tp["Month"], tp["Day"] = day
        tp["DayTimeProgressSpeed"], tp["OverrideTime"], tp["WeatherID"] = 1.0, True, 0  # no sky made for another hour
    if race.get("tier") is None:  # every race but Special Conditions
        _set_weather(data, json_dir, race["mins"], race["event"] if race.get("clock") else None)

    # race length, start, wear
    rp = data["GTParameter::RaceParameter"]
    minutes = race.get("minutes") or 0  # a timed race, set up as in GT7's own one-hour Spa race
    rp["RaceLimitLaps"] = 0 if minutes else race["laps"]
    rp["RaceLimitMinute"] = minutes
    rp["CompleteType"] = "CompleteByTime" if minutes else "CompleteByLaps"
    if minutes:
        rp["FinishType"] = "FastestVehicle"
    # 1x, or what makes GT4's long races need its pit stops; templates' race multipliers are not carried over
    rp["ConsumeTire"], rp["ConsumeFuel"] = wear(race.get("event"), race["laps"] * length / 1000)
    rp["GridList"] = list(range(grid)) + [-1] * (len(rp.get("GridList") or []) - grid)
    pit = data.get("GTParameter::PitParameter")
    if isinstance(pit, dict):
        pit["EnablePit"] = True
        if not pit.get("RefuelingSpeed") or rp["ConsumeTire"] > 1:
            pit["RefuelingSpeed"] = 10.0

    # field: 16 cars (15 AI), player starts further back the longer the race
    ep["EntryMax"] = grid
    ep["RacersMax"] = grid
    el = data["GTParameter::EntryListParameter"]
    el["Entries"] = _entry_list(el["Entries"], race["ai"], grid - 1, race["ai_tyre"], race.get("seed", stem),
                                AI_LIVERIES.get(race.get("event")), AI_UPGRADES.get(race.get("event")),
                                race.get("pp_tyre"))
    mins = race["mins"]
    # 3 minutes: 6th (never further forward), 4: 8th, 5: 10th, 8: 12th, 12: 14th, longer: last.
    start = next((place for limit, place in ((3, 5), (4, 7)) if mins <= limit),
                 9 if mins <= 5 else 11 if mins <= 8 else 13 if mins <= 12 else grid - 1)
    el["PlayerGrid"] = min(start, grid - 1)
    el["EnemiesFromGarage"] = []
    if len(set(race["ai"])) == 1 and front_styles(race["ai"][0]):  # the grid in the order of the list, no shuffling
        el.update(StackType="Order", EnemySortType="None", EnemyShuffleIntensity=0, EnemySortFluctuation=0)

    # rules
    reg = data["GTParameter::RegulationParameter"]
    reg.update(dict(AllowedCars=[], BannedCars=[], Tuners=[], Countries=[], CarTypes=[], CarClass="CAR_CLASS_INVALID",
                    DrivetrainType="INVALID", AspirationType="INVALID", Year=[-1, -1], Length=[-1, -1],
                    Weight=[-1, -1], HorsePower=[-1, -1], PerformancePoint=[-1, -1], Tire=race["tyre"],
                    Compounds=[], RequiredCompounds=[], UseBalanceOfPower=False, BalanceOfPower="BOP_NONE"))
    for k, v in race["reg"].items():
        reg[k] = list(ALLOWED[v]) if k == "AllowedCars" and isinstance(v, str) else v
    pac = ep.get("PlayerAvailableCars")
    if isinstance(pac, dict):
        pac.update({"BannedCarLabel": [], "CarLabel": [], "Manufacturer": [], "Price": [-1, -1]})
    dr = data.get("GTParameter::DriverRegulationParameter")
    if isinstance(dr, dict):
        dr["MinimumLicense"] = race["lic"]

    # GT4 had no PP and never locked parts or settings: the target is only shown as the
    # recommended PP, and the templates' part bans and locked setups are lifted
    reg["PerformancePoint"] = [-1, -1]
    ep["RecommendedPP"] = suggested_pp(race)
    reg.update(LimitEngineSwap="NoLimit", LimitUltimateParts=False, LimitNOS="NoLimit", LimitWideFender="NoLimit")
    if isinstance(reg.get("LimitSettingsDetails"), dict):
        reg["LimitSettingsDetails"] = dict.fromkeys(reg["LimitSettingsDetails"], True)

    # GT4's start type for the track: a standing grid or a rolling start; ovals, endurance races and the 1000 Miles
    # always roll. Both keep 15 m between the cars, so the leader is as far ahead either way. Rolling speed: GT7's
    # usual 80 km/h, 60 at Autumn Ring.
    from .gp_mod import _is_oval
    oval = _is_oval(label) and "infield" not in label
    rolling = (oval or (race.get("event") or "").startswith(("en_", "1000_miles")) or label in ROLLING_START_LAYOUTS
               or label.removeprefix("r_").startswith(ROLLING_START))
    rp["StartType"] = "StartRolling" if rolling else "StartGrid"
    rp["TimeToStart"] = 6000
    st = rp.get("Start")
    if isinstance(st, dict):
        st.update(Method="Grid", EnableFlying=False, StartV=-1.0 if rolling else 0.0, GridColumn=1, GapV=15.0)
        if rolling:
            st["StartSpeed"] = max(80.0, st.get("StartSpeed") or 0.0) if oval else 60.0 if "autumn" in label else 80.0

    # The long races have rules: small time penalties for cutting corners, served at the track's penalty line as in
    # GT7's own races with one, and light damage. "Middle" hurts engine, suspension and body in a crash and heals by
    # itself after 30 seconds; "Weak", which most of GT7's races have, never hurts a car and "Strong" needs a pit stop.
    if (race.get("event") or "").startswith("en_") or race.get("event") in SAVED_EVENTS:
        data["GTParameter::PenaltyParameter"].update(PenaltyLevel=1, EnablePenaltyLine=True, UsePresetPenaltyLine=True,
                                                     EnablePenaltyConsumptionBySelf=False)
        rp.update(EnableDamage=True, BehaviorDamage="Middle")

    # prize money: GT4's own table for 1st..6th, nothing below (as in GT4)
    ep["PrizeTable"] = list(race["pay"]) + [0] * max(18, len(ep.get("PrizeTable") or []) - 6)
    ep["GameMode"] = "GTWorldChampionship" if race.get("championship") else "GTWorldRace"
    # The template's own three to six race songs would come up in every race made from it. Without them the game
    # picks from all of its race songs, as in most of its races. The jingles in the list stay.
    if ep.get("MusicEventList"):
        ep["MusicEventList"] = [m for m in ep["MusicEventList"]
                                if m["GTParameter::MusicEvent"].get("Trigger") != "OnRaceStarted"]
    _set_ai_difficulty(data, race.get("pace", 0.0))
    return data


# AI pace offset in % for the player's difficulty setting, the same in every race.
AI_PACE = {"Normal": -3.0, "Easy": -6.0, "Hard": 0.0}
# Racecraft of every AI driver: chase as hard as in GT7's toughest races (GT3 cup, Clubman Cup Plus; the usual
# value is 0), defend fully, never make way.
AI_RACECRAFT = {"AggressiveChasing": 5, "AggressiveGiveWay": 0, "MakewayLevel": 0, "SkillBlocking": 100,
                 # mistakes only under pressure: with a car closing in, or just after being passed. GT7's own
                 # races use 1-5 here (mostly 2-5); never while driving alone.
                 "BattleMissLevelGetCaught": 2, "BattleMissLevelOvertaken": 2}


def _set_ai_difficulty(data: dict, extra: float = 0.0) -> None:
    """Hard = every AI driver at full skill and full pace; Normal and Easy only slow them down.

    The six global boost tables are two race stages each for Normal, Easy and Hard (in that order);
    both stages get the same flat offset (plus the race's own extra pace), so there is no rubber
    band. The driver skills hold for every difficulty, so the template race's weaker drivers are
    raised to 100 (105 stays)."""
    bp = data["GTParameter::BoostParameter"]
    bp.update(by_entry_=False, enable_global_=True, difficulty_level_="Normal")
    for wrap, pace in zip(bp["global_"], [p for p in AI_PACE.values() for _ in range(2)], strict=True):
        wrap["GTParameter::BoostTable"].update(ratio_=[pace + extra] * 4, distance_=[0.0] * 4)
    for wrap in data["GTParameter::EntryListParameter"]["Entries"]:
        for dw in wrap["GTParameter::EntryParameter"]["Drivers"]:
            drv = dw["GTParameter::EntryDriverParameter"]
            for k, v in drv.items():
                if k.startswith("Skill"):
                    drv[k] = max(100, v)
                elif k.startswith(("BattleMissLevel", "BattleLocalBoost")):  # see AI_RACECRAFT; small catch-up boosts
                    drv[k] = 0
            drv["BSpecSkillRandomScale"] = 0
            drv.update(AI_RACECRAFT)


# --------------------------------------------------------------------------- texts
def _line_width(text: str) -> float:
    """About how wide a line is in a common sans serif font, in average letters."""
    return sum(0.45 if c in "ijlI.,:;'’!| " else 0.6 if c in "ftr()-\"" else 1.5 if c in "mwMW" else 1.25 if c.isupper() else 1
               for c in text)


# The speech box squeezes a line that is too long instead of wrapping it. This one is as long as a line may get.
LUCA_LINE = _line_width("Engine in front, driven wheels at the back. The front tyres steer, the rear tyres push, and each has "
                        "one job to do.")


def luca_lines(text: str) -> str:
    """Text in lines no wider than LUCA_LINE, two on a page as in GT7's own lines.

    The first line ends after a sentence if it can, else after a comma or the like, else at a word near the middle."""
    text = " ".join(text.split())

    def cost(i: int) -> int:
        words = text[:i]
        if re.search(r"[.!?]['\")]?$", words) and not text[i + 1].islower():
            kind = 0
        elif words[-1] in ",;:":
            kind = 1000
        else:  # not "in // 1973"
            kind = 1030 if len(words.split()[-1]) > 3 else 1070
        return kind + abs(len(text) - 2 * i)

    cuts = [m.start() for m in re.finditer(" ", text) if _line_width(text[:m.start()]) <= LUCA_LINE]
    fitting = [i for i in cuts if _line_width(text[i + 1:]) <= LUCA_LINE]
    best = min(fitting, key=cost, default=None)
    if _line_width(text) <= LUCA_LINE * (0.85 if best and cost(best) < 1000 else 1):
        return text
    if best:
        return f"{text[:best]}\r\n{text[best + 1:]}"
    page = max((i for i in cuts if cost(i) < 1000), default=cuts[-1])  # three lines or more: go on on the next page
    return f"{text[:page]}<p/>\r\n{luca_lines(text[page + 1:])}"


def race_texts(dms_dir: Path) -> list[tuple[str, str, str]]:
    """(page, key, value) overrides: race titles, book titles/descriptions, Luca's lines."""
    meta, raw = _vanilla(str(dms_dir))
    et = _tab(raw, meta, "EventTable.dmsb")
    title_key = {}
    for r in range(len(et.rows)):
        title_key.setdefault(et.get_i32(r, 0), et.get_str(r, 0x20))
    out = []
    stems = assign_stems(dms_dir)
    p = plan()
    for s, rc in [*zip(stems, p["races"]), *((r["stem"], r) for r in championship_rounds())]:
        tk = title_key[s]
        code = tk[:-6] if tk.endswith("_Title") else tk
        tag = f"[{LIC_NAMES[rc['lic']]}] " if rc["lic"] else ""
        mm = _max_length(rc)
        rule = f"Only cars up to {mm:,} mm long. " if mm else ""
        name = f"{tag}{rc['title']}{f' (max {mm:,} mm)' if mm else ''}"
        out.append(("EventDescription", tk, _sophy_text(rc, name, " (Sophy)")))
        if rc.get("championship"):
            copy_text = "Win the championship for its Cafe book."
            if not HIDE_PRIZES:
                copy_text += f" Prize car: {prize_name(rc['prize'])}."
        else:
            copy_text = f"{rule}GT4: {rc['gt4']}."
            if not HIDE_PRIZES:
                whole = "" if "clock" in rc and rc["clock"] else " for the whole series"
                copy_text += f" Prize car{whole}: {prize_name(rc['prize'])}."
            if (rc.get("event") or "").startswith(("en_", *SAVED_EVENTS)):
                copy_text += " Saved every lap: go on later with the same car."
        out.append(("EventDescription", f"{code}_Copy", _sophy_text(rc, copy_text, f" {SOPHY_LINE}")))
        out.append(("EventDescription", f"{code}_EventTarget", _sophy_text(rc, _rule_text(rc), " | Sophy AI")))
    meta, raw = _vanilla(str(dms_dir))
    other_keys: dict[int, list[str]] = {}
    for t, col in (("QuestMessages.dmsb", 0x38), ("GTCafeMenuMessages.dmsb", 0x40)):
        tb = _tab(raw, meta, t)
        for r in range(len(tb.rows)):
            m = re.search(r"_MB(\d+)_\d+$", tb.get_str(r, col))
            if m and tb.get_str(r, col).startswith("Buddy_"):
                other_keys.setdefault(int(m.group(1)), []).append(tb.get_str(r, col))
    for qid, b, done_key in book_messages(dms_dir):
        n = len(b["races"])
        out.append(("", f"QuestDetail_MB{qid}_Title_", book_title(b)))
        out.append(("", f"CollectionName_MB{qid}_Simple_", book_title(b)))
        prizes = ", ".join(prize_name(c) for c in b["prizes"])
        many = len(b["prizes"]) > 1
        shown = ("mystery prize cars" if many else "a mystery prize car") if HIDE_PRIZES else prizes
        if b.get("bonus"):
            shown += f" and a {b['bonus']:,} Cr. championship bonus"
        champ = b.get("championship")
        out.append(("", f"QuestDetail_MB{qid}_Description_",
                    f"World Circuits, Championships: win the {b['name']} title ({n} rounds) to get {shown}. The "
                    f"champion also gets {b['event']['bonus']:,} Cr. A result you already have counts." if champ else
                    f"{b['hall']}: win {f'all {n} races of ' if n > 1 else ''}{b['name']} to get {shown}. "
                    f"{'Wins you already have count' if n > 1 else 'A win you already have counts'}."))
        learn_more, start = b["event"]["luca"] if champ else LUCA[b["key"]]
        out.append(("", f"Buddy_MenuGTCafe_CafeMaster_normal_MB{qid}_{401000 + qid}", learn_more))
        # the book intro animation takes its title/number from this tag (no "/>": the game ignores that form)
        out.append(("", f"Buddy_MenuGTCafe_CafeMaster_normal_MB{qid}_{402000 + qid}", f"<qprop id={qid}>{start}"))
        # any other Cafe line of this quest (vanilla main-chain books have extra ones about cars)
        for key in other_keys.get(qid, ()):
            if key == done_key or key.endswith((f"_{401000 + qid}", f"_{402000 + qid}")):
                continue
            if qid == ENDING_QUEST and key.endswith("_403699"):  # the farewell before the ending movie
                out.append(("", key, ENDING_LINE))
                continue
            if qid == ENDING_QUEST and "_CafeMaster_" not in key:  # the ending's guests keep GT7's own lines
                continue
            out.append(("", key, start))
        won = f"the prize car{'s' if many else ''}" if HIDE_PRIZES else f"the {prizes}"
        if champ:
            out.append(("", done_key, f"You are the {b['name']} champion. That is the whole championship done, and with its "
                                      f"Cafe book {won} {'are' if many else 'is'} yours. Well driven."))
            won_id, lost_id = championship_messages(qid)
            out.append(("", done_key.replace(str(won_id), str(lost_id)),
                        f"So that was {b['name']}, but you need the title for the Cafe book. The points start from zero "
                        f"again next time, so have some coffee and go back."))
            continue
        out.append(("", done_key,
                    f"You won {'every race of ' if n > 1 else ''}{b['name']}. That is the whole {'series' if n > 1 else 'race'} "
                    f"done, and {won} "
                    f"{'are' if many else 'is'} yours. Well driven."))
    for i, (page, key, text) in enumerate(out):
        if key.startswith("Buddy_"):
            tag, line = re.match(r"(<qprop [^>]*>)?(.*)", text, re.S).groups()
            out[i] = (page, key, (tag or "") + luca_lines(line.replace("!.", "!")))
    return out


SOPHY_LINE = "Gran Turismo Sophy drives the AI cars in this race."


def _sophy_text(rc: dict, text: str, extra: str) -> str:
    """A race's text, plus a second version with `extra` that the game shows while RyGT lets Gran Turismo Sophy drive
    on this layout (checked in the game, see native/sophy_labels_173.S)."""
    if rc["code"] in SOPHY_TRACKS:
        return f"\x02{text}\0{text}{extra}"
    if rc["code"] in SOPHY_UNOFFICIAL_TRACKS:
        return f"\x03{text}\0{text}{extra}"
    return text


def _max_length(rc: dict) -> int:
    """Maximum car length in mm of a race whose car list is a length rule, else 0."""
    cars = rc["reg"].get("AllowedCars")
    return MAX_LENGTH.get(cars, 0) if isinstance(cars, str) else 0


def _rule_text(rc: dict) -> str:
    bits = [f"Licence {LIC_NAMES[rc['lic']]}" if rc["lic"] else "No licence"]
    reg = rc["reg"]
    if "DrivetrainType" in reg:
        bits.append({"AWD": "4WD"}.get(reg["DrivetrainType"], reg["DrivetrainType"]) + " only")
    if "AspirationType" in reg:
        bits.append({"NA": "Naturally aspirated", "TURBO": "Turbo"}[reg["AspirationType"]] + " only")
    if "Countries" in reg and len(reg["Countries"]) < 4:
        bits.append("/".join(c.upper() for c in reg["Countries"]) + " cars")
    elif "Countries" in reg:
        bits.append("European cars")
    if "Year" in reg:
        lo, hi = reg["Year"]
        bits.append(f"{lo}-{hi}" if lo > 0 else f"up to {hi}")
    if _max_length(rc):
        bits.append(f"max {_max_length(rc):,} mm long")
    if "Weight" in reg:
        bits.append(f"max {reg['Weight'][1]} kg")
    if "HorsePower" in reg:
        lo, hi = reg["HorsePower"]
        bits.append(f"{lo}-{hi} hp" if hi > 0 else f"{lo}+ hp")
    elif "AllowedCars" in reg:
        bits.append("listed cars only")
    if reg.get("CarTypes") == ["ROAD_CAR"]:
        bits.append("road cars")
    if rc["tyre"] != "Any":
        bits.append(f"{rc['tyre']} tyres")
    minutes = rc.get("minutes")
    bits.append(f"{rc['laps']} laps" if not minutes else f"{minutes // 60} hours" if minutes % 60 == 0 else f"{minutes} minutes")
    bits.append(f"Suggested {suggested_pp(rc)} PP")
    return " | ".join(bits)


@lru_cache(maxsize=1)
def _car_names() -> dict[str, str]:
    p = Path(__file__).with_name("data") / "gt4_car_names.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def car_name(label: str) -> str:
    return _car_names().get(label, label)


def prize_name(label: str) -> str:
    return car_name(label) + (" (racing livery)" if prize_style(label) else "")


def book_progress_table(dms_dir: Path) -> tuple[dict[str, int], dict[int, str]]:
    """For the native active-book line: hall race stem -> races in its book << 8 | book ordinal
    (Cafe order, from 1), and
    book quest id -> chr(0x20 + races) + chr(0x1F + ordinal & 127) + "Name %p/N". Quest id 0 (no
    active book) gets the plain place name, since this line replaces the World Circuits label."""
    p = plan()
    stem_of = {r["index"]: s for s, r in zip(assign_stems(dms_dir), p["races"])}
    meta, raw = _vanilla(str(dms_dir))
    qids = book_quests(len(p["books"]), _tab(raw, meta, "Quests.dmsb"))
    ords: dict[str, int] = {}
    lines: dict[int, str] = {0: "  World Circuits"}
    i = 0
    for qid, b in zip(qids, p["books"]):
        if b.get("championship"):  # no race wins to count: only the name, and no ordinal
            lines[qid] = "  " + b["name"]
            continue
        # The native code reads the ordinal as (character - 0x1F) & 127: 1..96 are the characters 0x20..0x7F,
        # 98..127 are 0x01..0x1E, and 97 would be the string's end
        i += 1 if i != 96 else 2
        assert i <= 127, "the native counts end at ordinal 127"
        n = len(b["races"])
        for r in b["races"]:
            ords[str(stem_of[r["index"]])] = n << 8 | i
        lines[qid] = chr(0x20 + n) + chr(0x1F + i & 127) + f"{b['name']} %p/{n}"
    return ords, lines
