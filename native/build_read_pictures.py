#!/usr/bin/env python3
"""Compile read_pictures.c into gt4gt7/data/read_pictures.json (1.73 and 1.71).

    python3 native/build_read_pictures.py
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parent
DATA = NATIVE.parent / "gt4gt7" / "data"
ELF0 = 0x10000
BEHIND = 0x100  # from the start of the gp preload stub
GAME = {  # exe RVAs
    "1.73": {"g_open": 0x3fd7fe0, "g_close": 0x3fd8010, "g_write_all": 0x5242fd0, "g_load": 0x329e480, "g_free": 0x3fd7560},
    "1.71": {"g_open": 0x3d686d0, "g_close": 0x3d68700, "g_write_all": 0x4f3ab30, "g_load": 0x317d600, "g_free": 0x3d67c60},
}


def build(game: str) -> dict:
    hook = json.loads((DATA / f"gt4_native_hook_{game.replace('.', '')}.json").read_text(encoding="utf-8"))["gp_preload"]
    at = hook["cave_va"] + BEHIND
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                        "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                        "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone",
                        str(NATIVE / "read_pictures.c"), "-o", str(d / "r.o")], check=True)
        (d / "l.ld").write_text("SECTIONS { . = %#x; .all : { *(.text.entry) *(.text*) *(.rodata*) paths = .; } =0 "
                                "/DISCARD/ : { *(.note*) *(.comment) *(.eh_frame) } }\n" % (at + ELF0))
        subprocess.run(["ld", "-static", "-e", "0", "-T", str(d / "l.ld"), *(f"--defsym={k}={v:#x}" for k, v in GAME[game].items()),
                        "-o", str(d / "r.elf"), str(d / "r.o")], check=True)
        out = subprocess.check_output(["readelf", "-S", "-W", str(d / "r.elf")], text=True)
        assert not any(s in out for s in (".got", ".data", ".bss")), "needs memory it can write to"
        subprocess.run(["objcopy", "-O", "binary", "-j", ".all", str(d / "r.elf"), str(d / "r.bin")], check=True)
        code = (d / "r.bin").read_bytes()
    stub = bytes.fromhex(hook["stub_hex"])
    assert stub[-2:] == b"\x5b\xc3" and len(stub) + 4 <= BEHIND  # pop rbx; ret -> pop rbx; jmp read_pictures
    return {"va": at, "stub_end_hex": (b"\x5b\xe9" + (at - hook["cave_va"] - len(stub) - 4).to_bytes(4, "little")).hex(),
            "hex": code.hex()}


if __name__ == "__main__":
    out = {game: build(game) for game in GAME}
    (DATA / "read_pictures.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print({g: len(v["hex"]) // 2 for g, v in out.items()})
