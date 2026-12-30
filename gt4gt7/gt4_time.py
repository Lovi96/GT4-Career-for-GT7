"""GT4's time of day for the races.

GT4 has no time per race: every course has one fixed sun, stored in the course's own file (and none at night). Each race
gets the hour at which the sun stands as high over its GT7 track as it did over the GT4 course, in the afternoon.
GT7 lights every track for a date of its own (Suzuka in June, Tokyo in October), unless the race sets one.
"""

from __future__ import annotations

from datetime import date
from math import acos, asin, ceil, cos, degrees, floor, pi, radians, sin

from .gt4_tracks import TRACKS

NIGHT = -10.0
# GT4 course -> height of its sun in degrees, read from GT4's course files. Lower than in the file where GT4 paints a
# warm evening or a sunset, which GT7 only does with a lower sun: Motegi (24), Seattle (22) and Swiss Alps (18).
GT4_SUN: dict[str, float] = {
    "Autumn Ring": 64, "Autumn Ring Full": 64, "Autumn Ring Mini": 42, "Motorland": 40, "Beginner Course": 45,
    "Grand Valley": 35, "Grand Valley East": 35, "Fuji 80s/90s": 43, "Fuji 2005": 43, "Suzuka": 30, "Suzuka East": 30,
    "Tsukuba": 44, "Laguna Seca": 44, "Nordschleife": 21, "Sarthe I": 30, "Sarthe II": 30, "Test Course": 29,
    "Trial Mountain": 31, "Deep Forest": 53, "High Speed Ring": 30, "Midfield Raceway": 35, "Hong Kong": 10,
    "Twin Ring Motegi East": 15, "Twin Ring Motegi West": 15, "Twin Ring Motegi Road": 15, "Twin Ring Motegi SS": 15,
    "Tokyo R246": 32, "Special Stage Route 5": NIGHT, "Clubman Stage Route 5": NIGHT, "Seoul Central": 45,
    "Opera Paris": 60, "Cote d'Azur": 60, "New York": 60, "Seattle": 8, "Infineon (sports)": 31,
    "Infineon (stock car)": 31, "Apricot Hill": 40, "El Capitan": 27,
    # Special Conditions
    "Citta di Aria": 61, "Costa di Amalfi": 23.5, "George V Paris Rally": NIGHT, "Grand Canyon Rally": 40,
    "Swiss Alps Rally": 8, "Tahiti Maze Rally": 30, "Cathedral Rocks Trail I": 27, "Cathedral Rocks Trail II": 27,
    "Ice Arena": 25, "Chamonix": 11,
}

# GT7 track (its folder without "GTCourse_") -> latitude, longitude, the date GT7 lights it for (month, day), hours ahead of
# UTC on that date (with summer time), and the earliest and latest hour GT7 has for it. All from COURSE_LAYOUT (@0x68, 0x70,
# 0xB8, 0xC0, 0xB0, 0xB4).
SKY: dict[str, tuple[float, float, tuple[int, int], int, float, float]] = {
    "autopolis": (33.04, 130.97, (8, 5), 9, 5.0, 19.83), "autumn": (37.43, 140.07, (11, 1), 9, 6.17, 16.5),
    "brandshatch": (51.36, 0.26, (8, 11), 1, 5.5, 20.5), "catalunya": (41.57, 2.26, (6, 18), 2, 6.0, 22.0),
    "daytona": (29.19, -81.07, (10, 19), -4, 0, 24), "deepforest": (46.76, 9.56, (8, 2), 2, 5.5, 21.5),
    "drivingPark": (35.11, 135.82, (8, 19), 9, 4.8, 19.2), "eifel_01": (48.52, 7.76, (6, 25), 2, 4.75, 22.48),
    "eiger": (46.59, 7.96, (6, 16), 2, 5.0, 22.0), "fuji": (35.37, 138.93, (7, 28), 9, 4.75, 18.66),
    "gilles_villeneuve": (45.5, -73.52, (6, 2), -4, 5.0, 21.0), "goodwood_circuit": (50.86, -0.75, (5, 18), 1, 5.0, 21.0),
    "grandvalley": (36.37, -121.9, (5, 6), -7, 5.75, 20.5), "highspeedring": (43.58, 144.38, (7, 20), 9, 3.47, 19.5),
    "interlagos_GP": (-23.7, -46.7, (11, 20), -3, 4.5, 19.0), "laguna": (36.58, -121.75, (10, 11), -7, 7.0, 19.0),
    "lake_louise": (51.47, -116.1, (3, 11), -6, 6.0, 22.0), "monza": (45.62, 9.29, (10, 10), 2, 7.67, 18.83),
    "mount_panorama": (-33.43, 149.55, (10, 21), 10, 0, 24), "nurburgring_nord": (50.35, 6.96, (5, 29), 2, 5.0, 22.0),
    "oval_01": (32.78, -96.8, (9, 21), -4, 0, 24), "oval_02": (37.47, -122.44, (10, 1), -7, 6.5, 19.5),
    "oval_03": (35.11, 136.96, (10, 14), 9, 5.5, 17.83), "permanent_01": (43.35, 16.96, (9, 16), 2, 6.25, 19.48),
    "permanent_02": (46.0, 8.64, (7, 11), 2, 5.5, 21.5), "redbullring": (47.22, 14.76, (4, 6), 2, 6.0, 20.08),
    "road_atlanta": (34.14, -83.82, (10, 10), -4, 0, 24), "routex_oval": (33.33, -117.52, (3, 25), -6, 0, 24),
    "sainte_croix": (43.76, 6.19, (7, 2), 3, 6.52, 22.91), "sardegna_road": (40.29, 9.46, (4, 3), 3, 8.0, 21.0),
    "sarthe": (47.96, 0.22, (6, 15), 3, 0, 24), "spa": (50.44, 5.97, (8, 27), 3, 8.17, 21.0),
    "sugo": (38.14, 140.78, (5, 31), 9, 4.0, 19.0), "suzuka": (34.84, 136.54, (6, 16), 9, 4.34, 19.66),
    "tokyo_expwy": (35.63, 139.78, (10, 18), 9, 0, 24), "trialmountain": (37.53, -119.67, (8, 22), -6, 6.75, 21.25),
    "tsukuba": (36.15, 139.92, (9, 11), 9, 4.84, 18.33), "watkins_glen": (42.34, -76.93, (7, 18), -3, 5.0, 22.5),
    "wilderness_01": (31.49, -110.86, (6, 6), -6, 6.0, 20.83), "wilderness_02_Layout02": (40.3, 9.44, (5, 16), 3, 6.59, 22.16),
    "wilderness_03_Layout01": (38.51, -104.54, (5, 31), -5, 0, 24), "willow": (34.88, -118.27, (5, 25), -7, 5.5, 20.5),
    "yas_marina": (24.47, 54.61, (12, 9), 4, 0, 24),
}
NO_SUMMER_TIME = ("autopolis", "autumn", "drivingPark", "fuji", "highspeedring", "oval_03", "sugo", "suzuka", "tokyo_expwy",
                  "tsukuba", "yas_marina", "mount_panorama", "interlagos_GP")
# Where the track's own date has no such sun within its hours, the race gets another: the longest day or a winter's night
MIDSUMMER, WINTER = (6, 21), (2, 1)
# SUGO has no lights and is pitch black after sunset: always 2 pm
FIXED_HOUR = {1340: 14}


def _sun(sun: float, place: tuple, day: tuple[int, int], utc: int, mins: float) -> tuple[int, float]:
    """(clock time in 5-minute steps since midnight, height of the sun then) nearest to the height `sun`."""
    lat, lon, _, _, first, last = place
    n = (date(2021, *day) - date(2021, 1, 1)).days
    g = 2 * pi * (n + 0.5) / 365
    decl = 0.006918 - 0.399912 * cos(g) + 0.070257 * sin(g) - 0.006758 * cos(2 * g) + 0.000907 * sin(2 * g)
    eot = 3.8197 * (0.000075 + 0.001868 * cos(g) - 0.032077 * sin(g) - 0.014615 * cos(2 * g) - 0.040849 * sin(2 * g))  # hours
    noon = 12 + utc - lon / 15 - eot
    lat = radians(lat)
    x = (sin(radians(sun)) - sin(lat) * sin(decl)) / (cos(lat) * cos(decl))
    from_noon = degrees(acos(max(-1.0, min(1.0, x)))) / 15  # 0 where the sun never gets that high
    hour = noon + from_noon
    if sun > 0 and hour + mins / 60 > last:
        hour = noon - from_noon
    five = max(ceil(first * 12), min(round(hour * 12), floor((last - mins / 60) * 12)))
    height = asin(sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(radians((five / 12 - noon) * 15)))
    return five, degrees(height)


def _course(gt4: str) -> str:
    """The GT4 course in a race's note: "Suzuka (reverse)", "Chamonix Easy", "Ice Arena (Whistler) Hard"."""
    name = gt4.split(",")[0].removesuffix(" (reverse)")
    for tier in (" Easy", " Normal", " Hard"):
        if name.endswith(tier):
            name = name.removesuffix(tier).split(" (")[0]
    return name


def start_time(gt4: str, code: int, mins: float) -> tuple[int, int, tuple[int, int] | None] | None:
    """Hour, minute and date (None = the track's own) a race on GT4 course `gt4` starts at on GT7 course `code`; None for a
    course GT4 didn't have. A race too long for the track's evening starts in the morning, with the sun at the same height."""
    sun = GT4_SUN.get(_course(gt4))
    if sun is None:
        return None
    if code in FIXED_HOUR:
        return FIXED_HOUR[code], 0, None
    track = TRACKS[code][3].removeprefix("GTCourse_")
    place = SKY[track]
    five, height = _sun(sun, place, place[2], place[3], mins)
    day = None
    if abs(height - sun) > 3:
        other = MIDSUMMER if height < sun else WINTER
        utc = place[3] - (other == WINTER and track not in NO_SUMMER_TIME)
        utc += other == MIDSUMMER and track == "autumn"  # GT7 gives it summer time, but not on its own date, 1 November
        five2, height2 = _sun(sun, place, other, utc, mins)
        if abs(height2 - sun) < abs(height - sun):
            five, day = five2, other
    return five // 12 % 24, five % 12 * 5, day
