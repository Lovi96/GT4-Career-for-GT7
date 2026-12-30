#!/usr/bin/env python3
"""Compile gt4_music.c and gt4_music.S into gt4music/data/gt4_music_173.json and _171.json, which gt4tools puts into the exe.

    python3 gt4music/native/build_gt4_music.py
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parent
DATA = NATIVE.parent / "data"
ELF0 = 0x10000
GAME = {"1.73": {  # exe RVAs
    "g_read_sound_rest": 0x256da16, "g_load_sound_rest": 0x284ba86, "g_read_record_rest": 0x2574e86, "g_list_songs_rest": 0x2576e86,
    "g_load_library_rest": 0x2574606,
    "g_set_text": 0x58370, "g_open": 0x3fd7fe0, "g_close": 0x3fd8010, "g_pread": 0x3fd8580, "g_usleep": 0x3fd7f40,
}, "1.71": {
    "g_read_sound_rest": 0x280fbd6, "g_load_sound_rest": 0x2af0876, "g_read_record_rest": 0x28170d6, "g_list_songs_rest": 0x28190b6,
    "g_load_library_rest": 0x2816856,
    "g_set_text": 0x49ab0, "g_open": 0x3d686d0, "g_close": 0x3d68700, "g_pread": 0x3d68c60, "g_usleep": 0x3d68630,
}}
HOOKS = {"1.73": [  # (function, exe RVA, original bytes, opcode)
    ("music_read", 0x256da10, "554889e54157", "e9"),
    ("music_load", 0x284ba80, "554889e54157", "e9"),
    ("music_record", 0x2574e80, "554889e54157", "e9"),
    ("music_library", 0x2574600, "554889e54157", "e9"),
    ("music_list", 0x2576e80, "554889e54157", "e9"),
], "1.71": [
    ("music_read", 0x280fbd0, "554889e54157", "e9"),
    ("music_load", 0x2af0870, "554889e54157", "e9"),
    ("music_record", 0x28170d0, "554889e54157", "e9"),
    ("music_library", 0x2816850, "554889e54157", "e9"),
    ("music_list", 0x28190b0, "554889e54157", "e9"),
]}


def build(game: str) -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                        "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                        "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone", "-fno-math-errno",
                        str(NATIVE / "gt4_music.c"), "-o", str(d / "m.o")], check=True)
        subprocess.run(["as", "--64", "-o", str(d / "e.o"), str(NATIVE / "gt4_music.S")], check=True)
        (d / "l.ld").write_text("SECTIONS { . = 0; .all : { *(.text.entry) *(.text*) *(.rodata*) *(.data*) *(.bss*) *(COMMON) "
                                ". = ALIGN(16); } /DISCARD/ : { *(.note*) *(.comment) *(.eh_frame) } }\n")
        subprocess.run(["ld", "-static", "-e", "0", "-T", str(d / "l.ld"), "-o", str(d / "r.elf"), str(d / "e.o"),
                        str(d / "m.o")], check=True)
        assert "R_X86_64_64" not in subprocess.check_output(["readelf", "-r", "-W", str(d / "m.o")], text=True), "absolute addresses"
        assert ".got" not in subprocess.check_output(["readelf", "-S", "-W", str(d / "r.elf")], text=True), "absolute addresses"
        subprocess.run(["objcopy", "-O", "binary", "-j", ".all", "--set-section-flags", ".all=alloc,load,contents",
                        str(d / "r.elf"), str(d / "r.bin")], check=True)
        img = (d / "r.bin").read_bytes()
        syms = {}
        for line in subprocess.check_output(["nm", str(d / "r.elf")], text=True).splitlines():
            p = line.split()
            if len(p) == 3:
                syms[p[2]] = int(p[0], 16)
    code = img.rstrip(b"\0")
    j = {
        "section": ".gt4mu",
        "game": game,
        "size": len(img),  # zeros behind the code are its data
        "hex": code.hex(),
        "fixups": sorted([syms[f"{n}_rel"], syms[f"{n}_rel"] + 4, rva - ELF0] for n, rva in GAME[game].items()),
        "symbols": {n: syms[n] for n, *_ in HOOKS[game]},
        "hooks": [{"name": n, "va": rva - ELF0, "orig_hex": o, "op": op, "sym": n} for n, rva, o, op in HOOKS[game]],
    }
    (DATA / f"gt4_music_{game.replace('.', '')}.json").write_text(json.dumps(j, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{game}: {len(code)} bytes of code, {len(img)} with data")


def main() -> int:
    for game in GAME:
        build(game)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
