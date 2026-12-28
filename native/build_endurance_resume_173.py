#!/usr/bin/env python3
"""Compile endurance_resume.c and endurance_resume_173.S into the "resume" part of gt4_native_hook_173.json.

The code goes behind the older parts of the .gt4cc section, at offset 0x2000 (their data ends at 0x1940). GT7 1.71 has no
such part yet: there the races start over. Run it again after changing the endurance events:
    python3 native/build_endurance_resume_173.py <gt4_career_cache/vanilla folder>
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

NATIVE = Path(__file__).resolve().parent
sys.path.insert(0, str(NATIVE.parent))
from gt4gt7.gt4_halls import race_by_stem  # noqa: E402
from gt4gt7.rtext_mod import fnv1a_32  # noqa: E402

JSON = NATIVE.parent / "gt4gt7" / "data" / "gt4_native_hook_173.json"
OFFSET = 0x2000
ELF0 = 0x10000
DEFSYMS = {"GAME_DAY": 0x1128, "DAY_PAID": 6452}  # in the older parts of the section
GAME = {  # exe RVAs
    "g_next_phase": 0x385e060, "g_stored_entry": 0x1d7aee0,
    "g_lap_rest": 0x3859f96, "g_finish_rest": 0x385cca6, "g_send_race_start": 0x3848d20,
    "g_params": 0x3b5b820, "g_set_restore": 0x1d5d450, "g_fill_entry": 0x1cc7a90,
    "g_open": 0x3fd7fe0, "g_close": 0x3fd8010, "g_rename": 0x3fd8520, "g_read_all": 0x524302d, "g_write_all": 0x5242fd0,
}
HOOKS = [  # (entry, exe RVA, original bytes, opcode)
    ("hook_phase", 0x385ad26, "e835330000", "e8"),
    ("hook_entry", 0x1d403b8, "e823ab0300", "e8"),
    ("hook_lap", 0x3859f90, "554889e54157", "e9"),
    ("hook_finish", 0x385cca0, "554889e54157", "e9"),
]


def event_codes(vanilla: Path) -> list[str]:
    """EventCode of the 16 endurance races (they keep the one of the vanilla race file they take over)."""
    out = []
    for stem, race in race_by_stem(vanilla / "dmsdata").items():
        if race.get("event", "").startswith("en_"):
            gp = json.loads((vanilla / "gp" / "json" / f"{stem}.json").read_text(encoding="utf-8"))
            out.append(gp["GTParameter::EventParameter"]["EventCode"])
    return out


def main() -> int:
    j = json.loads(JSON.read_text(encoding="utf-8"))
    codes = event_codes(Path(sys.argv[1]))
    assert len(codes) == len(set(codes)) == 16 and all(codes)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "events.c").write_text("#include <stdint.h>\nconst uint32_t rs_events[16] = {%s};\n"
                                    % ", ".join(f"0x{fnv1a_32(c):08x}u" for c in codes))
        objs = []
        for src in (NATIVE / "endurance_resume.c", d / "events.c"):
            objs.append(d / (src.stem + ".o"))
            subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                            "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                            "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone",
                            "-ffunction-sections", "-I", str(NATIVE), str(src), "-o", str(objs[-1])], check=True)
        defs = [f"--defsym={k}={v:#x}" for k, v in DEFSYMS.items()]
        day = j["section"]["symbols"]["gt4_hook_on_race_start"]
        defs.append(f"--defsym=DAY_START={day:#x}")
        subprocess.run(["as", "--64", "-o", str(d / "e.o"), str(NATIVE / "endurance_resume_173.S")], check=True)
        (d / "l.ld").write_text("SECTIONS { . = %#x; .all : { *(.text.entry) *(.text*) *(.rodata*) *(.data*) *(.bss*) *(COMMON) "
                                ". = ALIGN(16); } /DISCARD/ : { *(.note*) *(.comment) *(.eh_frame) } }\n" % OFFSET)
        subprocess.run(["ld", "-static", "-e", "0", "-T", str(d / "l.ld"), *defs, "-o", str(d / "r.elf"), str(d / "e.o"),
                        *map(str, objs)], check=True)
        assert "R_X86" not in subprocess.check_output(["readelf", "-r", str(d / "r.elf")], text=True)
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
    j["resume"] = {
        "offset": OFFSET,
        "size": len(img),  # zeros behind the code are its data
        "hex": code.hex(),
        "fixups": sorted([syms[f"{n}_rel"], syms[f"{n}_rel"] + 4, rva - ELF0] for n, rva in GAME.items()),
        "symbols": {n: syms[n] for n, *_ in HOOKS} | {"gt4_hook_on_race_start": syms["hook_race_start"]},
        "hooks": [{"name": n, "va": rva - ELF0, "orig_hex": o, "op": op, "sym": n} for n, rva, o, op in HOOKS]
        # a call the first test build hooked: always the game's own again
        + [{"name": "unhooked", "va": 0x385a7b3 - ELF0, "orig_hex": "e808ff5dff", "new_hex": "e808ff5dff"}],
    }
    JSON.write_text(json.dumps(j, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(code)} bytes of code, {len(img)} with data, state at {syms['rs_mode']:#x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
