#!/usr/bin/env python3
"""Compile gt4_music.c and gt4_music_173.S into gt4music/data/gt4_music_173.json, which gt4tools puts into the exe.

    python3 gt4music/native/build_gt4_music_173.py
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parent
JSON = NATIVE.parent / "data" / "gt4_music_173.json"
ELF0 = 0x10000
GAME = {  # exe RVAs
    "g_read_sound_rest": 0x256da16, "g_load_sound_rest": 0x284ba86, "g_read_record_rest": 0x2574e86, "g_list_songs_rest": 0x2576e86,
    "g_set_text": 0x58370, "g_open": 0x3fd7fe0, "g_close": 0x3fd8010, "g_pread": 0x3fd8580, "g_usleep": 0x3fd7f40,
}
HOOKS = [  # (function, exe RVA, original bytes, opcode)
    ("music_read", 0x256da10, "554889e54157", "e9"),
    ("music_load", 0x284ba80, "554889e54157", "e9"),
    ("music_record", 0x2574e80, "554889e54157", "e9"),
    ("music_list", 0x2576e80, "554889e54157", "e9"),
]


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                        "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                        "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone", "-fno-math-errno",
                        str(NATIVE / "gt4_music.c"), "-o", str(d / "m.o")], check=True)
        subprocess.run(["as", "--64", "-o", str(d / "e.o"), str(NATIVE / "gt4_music_173.S")], check=True)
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
        "game": "1.73",
        "size": len(img),  # zeros behind the code are its data
        "hex": code.hex(),
        "fixups": sorted([syms[f"{n}_rel"], syms[f"{n}_rel"] + 4, rva - ELF0] for n, rva in GAME.items()),
        "symbols": {n: syms[n] for n, *_ in HOOKS},
        "hooks": [{"name": n, "va": rva - ELF0, "orig_hex": o, "op": op, "sym": n} for n, rva, o, op in HOOKS],
    }
    JSON.write_text(json.dumps(j, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(code)} bytes of code, {len(img)} with data")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
