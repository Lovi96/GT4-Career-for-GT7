#!/usr/bin/env python3
"""Compile gt4_map.c, gt4_cursor.c and gt4_map.S into data/gt4_map_173.json and _171.json: the .gt4mn section and its hooks
(gt4tools/exe.py).

    python3 gt4menu/native/build_gt4_map.py
"""
from __future__ import annotations

import json
from pathlib import Path
import struct
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parent
DATA = NATIVE.parent / "data"
ELF0 = 0x10000
GAME = {"1.73": {  # exe RVAs
    "g_draw_scene_rest": 0xc2b0e6, "g_search_rest": 0x1788c46, "g_draw_picture": 0x168bed0, "g_set_picture": 0x1694150,
    "g_own_picture": 0x1691ce0, "g_set_place": 0x174ef30, "g_read_rect": 0x174e6f0, "g_time": 0x3fd8290,
    "g_draw_widget": 0x16da6b0, "g_open": 0x3fd7fe0, "g_close": 0x3fd8010,
}, "1.71": {
    "g_draw_scene_rest": 0xbb8746, "g_search_rest": 0x18e98d6, "g_draw_picture": 0x17f2650, "g_set_picture": 0x17f8940,
    "g_own_picture": 0x17f65d0, "g_set_place": 0x18b0600, "g_read_rect": 0x18afdb0, "g_time": 0x3d68980,
    "g_draw_widget": 0x183fbf0, "g_open": 0x3d686d0, "g_close": 0x3d68700,
}}
HOOKS = {"1.73": [  # (function, exe RVA, original bytes, opcode)
    ("map_draw", 0xc2b0e0, "554889e54157", "e9"),
    ("map_own_picture", 0xc2b18a, "e8516ba600", "e8"),
    ("map_set_place", 0xc2c783, "e8a827b200", "e8"),
    ("map_search", 0x1788c40, "554889e54157", "e9"),
    ("cursor_draw", 0x16dc079, "e832e6ffff", "e8"),
], "1.71": [
    ("map_draw", 0xbb8740, "554889e54157", "e9"),
    ("map_own_picture", 0xbb87ea, "e8e1ddc300", "e8"),
    ("map_set_place", 0xbb9dc3, "e83868cf00", "e8"),
    ("map_search", 0x18e98d0, "554889e54157", "e9"),
    ("cursor_draw", 0x1841cd2, "e819dfffff", "e8"),
]}
RECTS = {  # the search's calls of g_read_rect
    "1.73": (0x1783b18, 0x17831e9, 0x1788fef, 0x1788353, 0x1787355, 0x1783e91, 0x17840fa, 0x1784958, 0x1784977, 0x178935e,
             0x1789a22),
    "1.71": (0x18e4828, 0x18e3f09, 0x18e9c7c, 0x18e9003, 0x18e7ffe, 0x18e4ba1, 0x18e4e0a, 0x18e561c, 0x18e563b, 0x18e9feb,
             0x18ea6f3),
}


def build(game: str) -> None:
    hooks = HOOKS[game] + [("map_read_rect", at, "e8" + struct.pack("<i", GAME[game]["g_read_rect"] - at - 5).hex(), "e8")
                           for at in RECTS[game]]
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        for name in ("gt4_map", "gt4_cursor"):
            subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                            "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                            "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone", "-fno-math-errno",
                            *(["-DGT7_171"] if game == "1.71" else []),
                            str(NATIVE / f"{name}.c"), "-o", str(d / f"{name}.o")], check=True)
            assert "R_X86_64_64" not in subprocess.check_output(["readelf", "-r", "-W", str(d / f"{name}.o")], text=True), "absolute addresses"
        subprocess.run(["as", "--64", "-o", str(d / "e.o"), str(NATIVE / "gt4_map.S")], check=True)
        (d / "l.ld").write_text("SECTIONS { . = 0; .all : { *(.text.entry) *(.text*) *(.rodata*) *(.data*) *(.bss*) *(COMMON) "
                                ". = ALIGN(16); all_end = .; } /DISCARD/ : { *(.note*) *(.comment) *(.eh_frame) } }\n")
        subprocess.run(["ld", "-static", "-e", "0", "-T", str(d / "l.ld"), "-o", str(d / "r.elf"), str(d / "e.o"),
                        str(d / "gt4_map.o"), str(d / "gt4_cursor.o")], check=True)
        assert ".got" not in subprocess.check_output(["readelf", "-S", "-W", str(d / "r.elf")], text=True), "absolute addresses"
        subprocess.run(["objcopy", "-O", "binary", "-j", ".all", "--set-section-flags", ".all=alloc,load,contents",
                        str(d / "r.elf"), str(d / "r.bin")], check=True)
        img = (d / "r.bin").read_bytes()
        syms = {}
        for line in subprocess.check_output(["nm", str(d / "r.elf")], text=True).splitlines():
            p = line.split()
            if len(p) == 3:
                syms[p[2]] = int(p[0], 16)
    code, size = img.rstrip(b"\0"), syms["all_end"]
    j = {
        "section": ".gt4mn",
        "game": game,
        "size": size,  # zeros behind the code are its data
        "hex": code.hex(),
        "fixups": sorted([syms[f"{n}_rel"], syms[f"{n}_rel"] + 4, rva - ELF0] for n, rva in GAME[game].items()),
        "symbols": {n: syms[n] for n, *_ in hooks},
        "hooks": [{"name": f"{n}_{rva:x}", "va": rva - ELF0, "orig_hex": o, "op": op, "sym": n} for n, rva, o, op in hooks],
    }
    (DATA / f"gt4_map_{game.replace('.', '')}.json").write_text(json.dumps(j, indent=1) + "\n", encoding="utf-8")
    print(f"{game}: {len(code)} bytes of code, {size} with data")


def main() -> int:
    for game in GAME:
        build(game)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
