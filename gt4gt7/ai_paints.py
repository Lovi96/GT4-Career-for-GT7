"""More colours for AI cars whose own ones make a dull grid.

GT7 stores a car repainted at GT Auto as a "style": a small folder with the paint numbers and empty sticker layers. Any
AI car can wear one through its StyleID. GT7 reads the styles of type 5 in StyleList.dmsb from the save data folder
(APP_DATA/livery/style/10000000/<number>), so the installer writes one folder per colour there. Dealers and prizes keep
to the factory paints.
"""

from __future__ import annotations

import json
import math
import shutil
import struct
import zlib
from pathlib import Path

from .liveries import STYLE_BASE

FIRST_STYLE = 60001  # GT7's own go up to about 5,200
STYLE_TYPE = 5       # "read it from APP_DATA"

# car -> (GT7's car id, PP, body parts, colours). A colour is a paint of GT Auto (PAINTCOLOR_SP.dmsb), or red, green, blue.
AI_PAINTS: dict[str, tuple[int, float, tuple[int, ...], tuple]] = {
    "rx8_spirit_r_12": (
        3427, 480.97,
        # front, rear, bonnet pins, exhaust, plates, wing, -, side skirts, tow hook, bulbs, grille, cage: 0 = as
        # new, 255 = the car has no such part to change
        (0, 0, 0, 0, 0, 0, 255, 255, 0, 0, 255, 0),
        (
            # with the three factory paints, 15 colours: one for every car of a full grid
            1929,          # Soul Red Crystal
            1495,          # Dynamic Blue Mica
            2849,          # Competition Yellow Mica
            771,           # TVR Reflex Purple
            1299,          # Vintage Red
            (4, 156, 242), # light blue, as on RE Amemiya's RX-7
            911,           # TVR Reflex Spice
            2078,          # 787B Orange
            773,           # TVR Chameleon Blue
            2851,          # Montego Blue Mica
            791,           # TVR Crystal Topaz Pearlescent
            (20, 130, 60), # green
        ),
    ),
}


def _ellipse(x: float, y: float, w: float, h: float) -> tuple[float, ...]:
    return tuple(round(v, 1) for k in range(24) for v in (x + w * math.cos(k * math.pi / 12), y + h * math.sin(k * math.pi / 12)))


# car -> (GT7's icon of it in a white paint, that paint, outlines on the icon of what isn't painted, and of what is after
# all, in front of those). The colours' icons are made from it (pictures.py).
WHITE_ICONS = {
    "rx8_spirit_r_12": (
        "/car/0001/0128/thumbnail/73_00.img", (254, 255, 250),  # Crystal White Pearl Mica
        (
            (266, 194, 300, 169, 340, 145, 370, 139, 430, 137, 467, 140, 441, 172, 419, 194),             # windscreen
            (438, 193, 457, 168, 476, 149, 500, 140, 532, 138, 547, 186, 525, 188),                       # door window
            (533, 139, 574, 149, 581, 157, 582, 178, 576, 184, 546, 187),                                 # rear window
            (240, 245, 262, 228, 290, 220, 322, 215, 331, 219, 327, 228, 308, 238),                       # headlights
            (126, 241, 134, 220, 142, 216, 148, 226, 138, 244),
            (240, 269, 258, 260, 306, 253, 305, 266, 293, 291, 257, 292),                                 # fog light
            (126, 251, 234, 250, 236, 257, 223, 285, 200, 294, 165, 294, 143, 286),                       # grille
            (408, 225, 432, 223, 431, 231, 418, 241),                                                     # side vent
            (668, 193, 677, 192, 683, 209, 672, 209),                                                     # tail light
            _ellipse(365, 286, 41, 60), _ellipse(639, 281, 34, 52),                                       # wheels
        ),
        ((461, 183, 463, 174, 473, 170, 497, 170, 500, 176, 497, 181, 480, 184),),                       # mirror
    ),
}

# Colours that start at the front of the car's one-make races, pole position first
FRONT_ROW = {"rx8_spirit_r_12": (771, 911, 773, 791)}


def style_numbers() -> list[tuple[int, str, object]]:
    """(style number, car, colour) of every colour."""
    out = [(car, c) for car, (_, _, _, colours) in AI_PAINTS.items() for c in colours]
    return [(FIRST_STYLE + k, car, c) for k, (car, c) in enumerate(out)]


def styles_of(car: str) -> list[int]:
    return [STYLE_BASE + n for n, label, _ in style_numbers() if label == car]


def front_styles(car: str) -> list[int]:
    of = {c: STYLE_BASE + n for n, label, c in style_numbers() if label == car}
    return [of[c] for c in FRONT_ROW.get(car, ())]


def add_rows(table) -> None:
    """Add the styles to StyleList.dmsb."""
    for n, car, _ in style_numbers():
        table.rows.append(bytearray(table.row_size))
        table.strings.append({0x10: "GT4 Career", 0x20: ""})
        row = table.rows[-1]
        struct.pack_into("<Qi", row, 0, STYLE_BASE + n, AI_PAINTS[car][0])
        struct.pack_into("<i", row, 0x18, STYLE_TYPE)
        if table.row_size >= 0x30:  # 1.73 also keeps the PP here
            struct.pack_into("<d", row, 0x28, AI_PAINTS[car][1] / 1000)


def _empty_layer(size: int) -> bytes:
    """A fully transparent square texture (DDS, BC7), packed the way GT7 packs its sticker layers."""
    head = struct.pack("<4s7I44x", b"DDS ", 124, 0x81007, size, size, size * size, 0, 0)
    head += struct.pack("<2I4s5I5I", 32, 4, b"DX10", 0, 0, 0, 0, 0, 0x1000, 0, 0, 0, 0)
    head += struct.pack("<5I", 99, 3, 0, 1, 0)
    block = bytes.fromhex("2000000000000000acaaaaaa00000000")
    data = head + block * (size * size // 16)
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return struct.pack("<Ii", 0xFFF7EEC5, -len(data)) + c.compress(data) + c.flush()


def _style(car: str, colour) -> dict:
    car_id, _, parts, _ = AI_PAINTS[car]
    none = {"id": -1, "part": -1, "rgb": [0, 0, 0]}
    paint, rgb = (1, list(colour)) if isinstance(colour, tuple) else (colour, [0, 0, 0])
    # body, bonnet, mirrors, wing, aero, windows, windscreen banner; the last one is the roll cage
    paints = [{"id": paint, "part": k, "rgb": rgb} for k in range(7)] + [{"id": 1, "part": 7, "rgb": [16, 14, 16]}]
    custom = [0, 112, *struct.pack(">I", car_id), 0, 3, 255] + [0] * 24 + [255] * 9 + [0, 255, 255, *parts, 255]
    custom += [0] * (80 - len(custom))
    return {
        "author_": {"display_": "", "editable_": True, "id_": "", "official_": False},
        "custom_": {
            "buffer_": custom, "carCode_": car_id, "decal_roughness": 0.0,
            "decken": {"custom_id": 0, "custom_type": 0, "number": 0, "type": 0}, "default_livery": False,
            "driver_name": {"color": 0, "type": 0}, "hash_": [], "isWide_": 0, "light_cover": {"color": 0},
            "name_": "GT4 Career", "paint": paints, "tire_sticker": {"id_front": 0, "id_rear": 0},
            "wheel_paint": none, "window_sticker": {"custom_id": 0, "custom_type": 0},
        },
        "status_": 1, "styleId_": 0,
    }


def remove_styles(folder: Path) -> int:
    """Delete our styles below APP_DATA/livery, and the folders that are empty then."""
    root = folder / "livery" / "style" / "10000000"
    ours = [d for d in root.glob("6[0-9][0-9][0-9][0-9]") if (d / "style_0.json").exists()]
    for d in ours:
        shutil.rmtree(d)
    if ours:
        for d in (root, root.parent, root.parent.parent):
            if any(d.iterdir()):
                break
            d.rmdir()
    return len(ours)


def write_styles(folder: Path, icons: dict[int, Path]) -> int:
    """Write the files of every style below APP_DATA. icons: the car's picture for every style number."""
    remove_styles(folder)
    layers = {f"{name}.dat": _empty_layer(size) for name, size in (
        ("4k_4", 4096), ("2k_5", 2048), ("1k_6", 1024), ("256_7", 256), ("128_8", 128))}
    layers["4k_r.dat"] = layers["4k_4.dat"]
    for n, car, colour in style_numbers():
        d = folder / "livery" / "style" / "10000000" / str(n)
        d.mkdir(parents=True)
        for name, data in layers.items():
            (d / name).write_bytes(data)
        text = {"hash": "sSu1AzCd27kLZMCnUumxCiAk/ii9PXdFE9hkH7XBvHo=", "magic": 1398032724,
                "value": _style(car, colour), "version": 11}
        (d / "style_0.json").write_text(json.dumps(text, separators=(",", ":")), encoding="utf-8")
        # The car's parts: all as new. Without this file a race car forgets its style. GT7 reads it as a C string.
        parts = {"car_label": car, "basic_info": {"variation": 0}}
        (d / "cp.json").write_bytes(json.dumps(parts, separators=(",", ":")).encode() + b"\0")
        # The car's icon in the race page and the results. GT7 tells a PNG by its content, whatever the name says.
        if n in icons:
            shutil.copyfile(icons[n], d / "thumb_2.img")
    return len(style_numbers())
