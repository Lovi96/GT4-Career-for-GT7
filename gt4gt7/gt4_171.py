"""The career on GT7 v1.71: stand-ins for the tracks, cars and pictures that came with 1.72 and 1.73.

gt4_events.py and the other data files describe the career for 1.73. apply() changes that data in place before a build
for 1.71, so everything else (event rows, books, laps, starts, prizes, texts) follows from it like on 1.73. 1.71 has no
Autumn Ring and no SUGO; each of the 23 races there moves to a track the event doesn't use yet, close in length and
theme, for GT4's distance. Races on the tracks 1.71 does have stay exactly as they are.
"""

from __future__ import annotations

from . import gt4_events, gt4_halls, gt4_luca, liveries, tile_pictures
from .gt4_events import BRANDS_HATCH, BRANDS_INDY, RED_BULL, RED_BULL_SHORT, R

MISSING_CARS = frozenset({
    "_2002_turbo_74", "_2cv_6_c_86", "f355_berlinetta_94", "gr_86_drift_24", "m5_05", "mugen_motul_civic_87",
    "nsx_gt4m_xx_hrc", "prelude_gt3m_xx", "prius_z_phev_23", "rx_vision_gt3_evo_26", "step_wgn_spada_pl_23",
    "u9_xtreme_26", "xiaomi_vision_gt_26",
})
MISSING_TRACKS = frozenset({1340, 1341, 1342, 1343, 1344, 1356, 1357, 1360, 1361, 1362, 1363})  # SUGO, Autumn Ring

# On the grids and as prizes. The Z8 has the M5's class, and its predecessor's engine; the tuned Civic is the nearest
# thing to the Mugen race car; the Renault 4 is the 2CV's rival.
CARS = {
    "f355_berlinetta_94": "f430_f1_06",
    "m5_05": "z8_01",
    "mugen_motul_civic_87": "rcr_civic_xx",
    "_2cv_6_c_86": "_4_gtl_85",
}

LAKE_MAGGIORE_SHORT, LAKE_MAGGIORE_SHORT_REV, LAKE_MAGGIORE_WEST_REV = 793, 791, 1233
AUTOPOLIS, AUTOPOLIS_SHORT, TSUKUBA, SUZUKA_EAST, DEEP_FOREST_REV = 896, 898, 471, 442, 747
# (event, race number) -> track
TRACK_SWAPS = {
    ("sunday_cup", 1): LAKE_MAGGIORE_SHORT_REV,
    ("sunday_cup", 5): BRANDS_INDY,
    ("4wd_challenge", 2): RED_BULL_SHORT,
    ("mr_challenge", 2): LAKE_MAGGIORE_WEST_REV,
    ("gt_all_stars", 4): DEEP_FOREST_REV,
    ("british_lightweight", 1): AUTOPOLIS_SHORT,
    ("la_festa", 1): LAKE_MAGGIORE_WEST_REV,
    ("schwarzwald_a", 3): RED_BULL,
    ("japan_championship", 4): AUTOPOLIS,
    ("all_japan_gt", 3): AUTOPOLIS_SHORT,
    ("70s_classics", 2): SUZUKA_EAST,
    ("80s_festival", 1): AUTOPOLIS,
    ("90s_challenge", 3): AUTOPOLIS_SHORT,
    ("japanese_compact", 2): LAKE_MAGGIORE_SHORT_REV,
    ("type_r_meeting", 2): DEEP_FOREST_REV,
    ("civic_race", 4): TSUKUBA,
    ("club_re", 2): AUTOPOLIS_SHORT,
    ("rx8_cup", 2): AUTOPOLIS,
    ("evolution_meeting", 3): TSUKUBA,
    ("copen_race", 3): SUZUKA_EAST,
    ("aston_carnival", 3): BRANDS_HATCH,
    ("2cv_classics", 3): LAKE_MAGGIORE_SHORT,
}
GT4_TRACK_M = {"Autumn Ring Mini": 1285, "Autumn Ring": 2950}

# (event, race number) -> picture, for the six that came with the two tracks
PICTURES = {
    ("sunday_cup", 1): 1202, ("mr_challenge", 4): 2705, ("pan_euro", 5): 2577, ("schwarzwald_b", 2): 1820,
    ("tous_france", 2): 3125, ("megane_cup", 3): 1453, ("megane_cup", 4): 2702, ("megane_cup", 5): 1453,
    ("all_japan_gt", 3): 1090, ("all_japan_gt", 7): 1216, ("gt_world_championship", 2): 1938,
    ("gt_world_championship", 6): 2588, ("gt_all_stars", 4): 1827, ("circuit_tour", 5): 3409,
}

# In place of the two 1.73 race files that 1.71 lacks (see _sunday_cup and _sunny_but_wet)
T_ROAD_LOW = "1001015"   # Sunday Cup, Trial Mountain
WET_DONOR = "1000054"    # licence test, Tsukuba in the wet

# The endurance races can't be saved on 1.71, so none runs longer than four hours: event -> clock. The 24-hour races
# keep their day and night by running it six times as fast, Motegi 8h and Tsukuba 9h fit their daylight the same way.
FOUR_HOURS = {
    "en_nur24h": (16, 0, 6.0), "en_sarthe24h_1": (16, 0, 6.0), "en_sarthe24h_2": (16, 0, 6.0),
    "en_motegi8h": (9, 0, 2.0), "en_tsukuba9h": (9, 0, 2.25), "en_suzuka1000": (10, 0, 1.0), "en_fuji1000": (10, 0, 1.0),
}
FOUR_HOURS_LUCA = {
    "en_nur24h": "Four hours here, but the clock runs a whole day and night. Learn the track before the sun goes down.",
    "en_suzuka1000": "Four hours at Suzuka. Take care of the left front tyre in the long corners and it will take care of you.",
    "en_sarthe24h_1": "A day and a night in four hours. Drive at a pace you can keep, and let the others have the accidents.",
}

RENAULT_4 = dict(
    name="4L Classics",
    hall="Renault One-Make",
    note="GT4's 2HP - 2CV Classics. GT7 1.71 has no 2CV, so its rival, the Renault 4, runs instead.",
)
RENAULT_4_LUCA = (
    "Renault wanted a car for the farm on Monday, the office on Tuesday and the seaside on Sunday. They built it for "
    "more than thirty years and sold eight million. Nobody asked for a racing car, so naturally somebody raced it.",
    "It leans like a sailing boat, but it won't fall over. Never lift, never brake if you can help it.")

_applied = False


def _swap_cars(cars: list[str]) -> list[str]:
    return [CARS.get(c, c) for c in cars]


def apply() -> None:
    """Change the career data to GT7 1.71 (for the rest of this run)."""
    global _applied
    if _applied:
        return
    _applied = True

    gt4_events.GT4_TRACK_M.update(GT4_TRACK_M)
    swaps, pictures = dict(TRACK_SWAPS), dict(PICTURES)
    grids = set()
    for e in gt4_events.EVENTS + gt4_events.ONE_MAKES + gt4_events.ENDURANCE + gt4_events.LATE_ONE_MAKES:
        for i, race in enumerate(e["races"], 1):
            if (e["key"], i) in swaps:
                race["code"] = swaps.pop((e["key"], i))
        if id(e["ai"]) not in grids:  # some events share one list
            grids.add(id(e["ai"]))
            e["ai"][:] = _swap_cars(e["ai"])
        e["prize"] = CARS.get(e["prize"], e["prize"])
        if e["tmpl"] == gt4_events.T_ROAD_LOW:
            e["tmpl"] = T_ROAD_LOW
        allowed = e["reg"].get("AllowedCars")
        if isinstance(allowed, list):  # one-makes: their own grid and its brand
            e["reg"]["AllowedCars"] = sorted(set(_swap_cars(allowed)) - MISSING_CARS)
    for cars in gt4_events.ALLOWED.values():  # themes the stand-ins may not fit
        cars[:] = [c for c in cars if c not in MISSING_CARS]

    fvl = next(e for e in gt4_events.ONE_MAKES if e["key"] == "ferrari_vs_lamborghini")
    fvl["races"][3] = R("Red Bull Ring", laps=4, on=RED_BULL)  # Autumn Ring Full's 17 km
    renault = next(e for e in gt4_events.LATE_ONE_MAKES if e["key"] == "2cv_classics")
    renault.update(RENAULT_4)
    gt4_halls.TARGET_PP["2cv_classics"] = 190
    gt4_luca.LUCA["2cv_classics"] = RENAULT_4_LUCA
    gt4_halls.SAVED_EVERY_LAP = False
    for e in gt4_events.ENDURANCE:
        if e["key"] in FOUR_HOURS:
            e.update(mins=240, minutes=240, clock=FOUR_HOURS[e["key"]])
            e["races"][0]["laps"] = None
    for key, advice in FOUR_HOURS_LUCA.items():
        gt4_luca.LUCA[key] = (gt4_luca.LUCA[key][0], advice)

    for (event, race), picture in pictures.items():
        tile_pictures.PICTURES[event][race - 1] = picture
    for car in MISSING_CARS:
        gt4_halls._car_names().pop(car, None)  # the pool of random prize cars
    for styles in liveries.PRIZE_STYLES.values():
        styles[:] = [s for s in styles if s not in liveries.NOT_IN_171]
    gt4_halls.WET_DONOR = WET_DONOR
    gt4_halls.TEMPLATE_FIXES.update({T_ROAD_LOW: _sunday_cup, WET_DONOR: _sunny_but_wet})
    gt4_halls.plan.cache_clear()
    assert not swaps, swaps


def _sunday_cup(data: dict) -> None:
    """What 1.73's own Autumn Ring Mini race sets differently and the career keeps."""
    data["GTParameter::EntryListParameter"]["EnemySortType"] = "PPDescend"


def _sunny_but_wet(data: dict) -> None:
    """Clear sky, standing water, no rain: what 1.73's own wet Tsukuba race sets."""
    data["GTParameter::TrackParameter"].update(
        Year=2020, Month=4, Day=1, Hour=14, Minute=30, DayTimeProgressSpeed=0.0, OverrideTime=True, OverrideDay=False,
        WeatherID=0)
    curves = dict(MainIndex=1.0, ClearSkyWeight=1.0, CumulusDensityHF=0.95, CumulusDensityLF=0.95, FogStrength=0.0,
                  MaxPrecipitation=0.0, ParamPrecAreaLocality=0.0, ParamPrecTrendFragment=0.0,
                  ParamPrecTrendPeakSharpness=0.0)
    wp = data["GTParameter::WeatherParameter"]
    wp["ScheduleList"] = {k: [gt4_halls._curve(t, curves[k], curves[k], curves[k]) for t in (0.0, 1.0)] if k in curves else []
                          for k in wp["ScheduleList"]}
    wp.update(UseSchedule=True, FixConditionAtStartTime=False, TimeSec=86400.0, TimeProgressScale=1.0,
              Precipitation=0.0, FixedPrecipitation=0.0, FakePrecipitation=-1.0, Puddle=0.65, PuddleOuter=0.65,
              WaterRetention=1.0, WaterRetentionOuter=1.0, SurfaceCarsEffect=1.0, SurfaceTimeSpeedIn=1.0,
              SurfaceTimeSpeedOut=1.0, FixedRandomSeed=[0, 0, 0], PresetList=[],
              DebugFlag=False)
