#!/usr/bin/env python3
"""Compile endurance_resume.c, endurance_resume.S and book_jumps.c into the "resume" part of gt4_native_hook_173.json and _171.json.

The code goes behind the older parts of the .gt4cc section, at offset 0x1f00 (where their data ends). The game's
functions it uses are the same in both versions, at other addresses. Run it again after changing the races that are saved:
    python3 native/build_endurance_resume.py <gt4_career_cache/vanilla folder> <gt4_career_cache_171/vanilla folder>
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

NATIVE = Path(__file__).resolve().parent
sys.path.insert(0, str(NATIVE.parent))
from gt4gt7 import gt4_171  # noqa: E402
from gt4gt7.gt4_events import SAVED_EVENTS  # noqa: E402
from gt4gt7.gt4_halls import race_by_stem  # noqa: E402
from gt4gt7.rtext_mod import fnv1a_32  # noqa: E402

DATA = NATIVE.parent / "gt4gt7" / "data"
OFFSET = 0x1f00
ELF0 = 0x10000
DEFSYMS = {"GAME_DAY": 0x1128, "DAY_PAID": 6452}  # in the older parts of the section
GAME = {"1.73": {  # exe RVAs
    "g_next_phase": 0x385e060, "g_stored_entry": 0x1d7aee0,
    "g_lap_rest": 0x3859f96, "g_finish_rest": 0x385cca6, "g_send_race_start": 0x3848d20, "g_start_clock": 0x1d72120,
    "g_params": 0x3b5b820, "g_set_restore": 0x1d5d450, "g_fill_entry": 0x1cc7a90,
    "g_open": 0x3fd7fe0, "g_close": 0x3fd8010, "g_rename": 0x3fd8520, "g_read_all": 0x524302d, "g_write_all": 0x5242fd0,
    "g_list_rest": 0x1847896, "g_cafe_quests": 0x3a5c3b0, "g_race_list": 0x3c252b0,
    "g_set_key": 0x1722de0, "g_set_text": 0x1722700, "g_insert_child": 0x177e6d0, "g_pack_alignment_y": 0x1764840,
    "g_lock_rest": 0x175e2a7, "g_set_sky": 0x20b7840, "g_score_rest": 0x368b8e6,
    "g_words_rest": 0x1722c46, "g_clock_rest": 0x1cd3316, "g_start_sky": 0x1cd5d30, "g_make_ready": 0x1cd6bb0, "g_new_clouds": 0x2e4c210, "g_car_name": 0x2b99f80, "g_free": 0x3fd49f0,
}, "1.71": {
    "g_next_phase": 0x36d3420, "g_stored_entry": 0x1f7aa10,
    "g_lap_rest": 0x36cfea6, "g_finish_rest": 0x36d1e76, "g_send_race_start": 0x36ba030, "g_start_clock": 0x1f711a0,
    "g_params": 0x3953770, "g_set_restore": 0x1f5c0f0, "g_fill_entry": 0x1eab8b0,
    "g_open": 0x3d686d0, "g_close": 0x3d68700, "g_rename": 0x3d68c00, "g_read_all": 0x4f3ab8d, "g_write_all": 0x4f3ab30,
    "g_list_rest": 0x19a7e16, "g_cafe_quests": 0x382b9b0, "g_race_list": 0x3a0cd00,
    "g_set_key": 0x1886e30, "g_set_text": 0x1886a70, "g_insert_child": 0x18df580, "g_pack_alignment_y": 0x18c5dc0,
    "g_lock_rest": 0x18bf827, "g_set_sky": 0x238eb60, "g_score_rest": 0x1b8bc76,
    "g_words_rest": 0x1886c96, "g_clock_rest": 0x1eb6c76, "g_start_sky": 0x1eb9560, "g_make_ready": 0x1eba3d0, "g_new_clouds": 0x1ac3a10, "g_car_name": 0x1507b60, "g_free": 0x3d651d0,
}}
HOOKS = {"1.73": [  # (entry, exe RVA, original bytes, opcode)
    ("hook_phase", 0x385ad26, "e835330000", "e8"),
    ("hook_entry", 0x1d403b8, "e823ab0300", "e8"),
    ("hook_lap", 0x3859f90, "554889e54157", "e9"),
    ("hook_finish", 0x385cca0, "554889e54157", "e9"),
    ("hook_quests", 0x216e39, "e872558403", "e8"),
    ("hook_races", 0x29bafc, "e9af979803", "e9"),
    ("hook_list_key", 0x1847890, "554889e54157", "e9"),
    ("hook_text", 0x171cf97, "e8445e0000", "e8"),
    ("hook_lock", 0x175e2a0, "488b8740020000", "e9"),
    ("hook_score", 0x368b8e0, "554889e54157", "e9"),
    ("hook_words", 0x1722c40, "554889e54157", "e9"),
    ("hook_green", 0x1d3148f, "e88c0c0400", "e8"),
    ("hook_clock", 0x1cd3310, "554889e54157", "e9"),
    ("hook_scene", 0x23645ee, "ff90a8000000", "e8"),
    ("hook_scene", 0x20d9449, "ff90a8000000", "e8"),
    ("hook_scene", 0x20d946b, "ff90a8000000", "e8"),
    ("hook_scene", 0x3668e3a, "ff90a8000000", "e8"),
    ("hook_weather", 0x1cd67c8, "e863f5ffff", "e8"),
    ("hook_ready", 0x2e319b3, "e8f851eafe", "e8"),
    ("hook_laps", 0x3878d81, "ff5118410fb7570a", "e8"),
    ("hook_rows", 0x38790ba, "442b46308b5060", "e8"),
    ("hook_laps_again", 0x3879844, "ff50180fb7c0", "e8"),
], "1.71": [
    ("hook_phase", 0x36d0a86, "e895290000", "e8"),
    ("hook_entry", 0x1f3e83f, "e8ccc10300", "e8"),
    ("hook_lap", 0x36cfea0, "554889e54157", "e9"),
    ("hook_finish", 0x36d1e70, "554889e54157", "e9"),
    ("hook_quests", 0x1c1749, "e862a26603", "e8"),
    ("hook_races", 0x22a49c, "e95f287e03", "e9"),
    ("hook_list_key", 0x19a7e10, "554889e54157", "e9"),
    ("hook_text", 0x18825c7, "e864480000", "e8"),
    ("hook_lock", 0x18bf820, "488b874c020000", "e9"),
    ("hook_score", 0x1b8bc70, "554889e54157", "e9"),
    ("hook_words", 0x1886c90, "554889e54157", "e9"),
    ("hook_green", 0x1f2f3e7, "e8b41d0400", "e8"),
    ("hook_clock", 0x1eb6c70, "554889e54157", "e9"),
    ("hook_scene", 0x263aa1e, "ff90a8000000", "e8"),
    ("hook_scene", 0x23aff49, "ff90a8000000", "e8"),
    ("hook_scene", 0x23aff6b, "ff90a8000000", "e8"),
    ("hook_scene", 0x3552838, "ff90a8000000", "e8"),
    ("hook_weather", 0x1eb9ff8, "e863f5ffff", "e8"),
    ("hook_ready", 0x1aa8e13, "e8b8154100", "e8"),
    ("hook_laps", 0x36ef0e7, "ff50180fb7f8", "e8"),
    ("hook_rows", 0x36ef3f3, "2b7230448b6060", "e8"),
    ("hook_laps_again", 0x36ef7b1, "ff50180fb7c0", "e8"),
]}


def saved_races(vanilla: Path) -> list[tuple[str, str, int]]:
    """EventCode, name, and laps or minus the minutes of the long races (they keep the one of the vanilla race file they take over). Their order is that of
    gt4_resume.bin: the 16 endurance races come first, as in 1.3.0; new events go last."""
    out = []
    races = race_by_stem(vanilla / "dmsdata")
    for kind in ("en_", *SAVED_EVENTS):
        for stem, race in races.items():
            if race.get("event", "").startswith(kind):
                gp = json.loads((vanilla / "gp" / "json" / f"{stem}.json").read_text(encoding="utf-8"))
                out.append((gp["GTParameter::EventParameter"]["EventCode"], race["title"], -race["minutes"] or race["laps"]))
    return out


def build(game: str, races: list[tuple[str, str, int]]) -> None:
    path = DATA / f"gt4_native_hook_{game.replace('.', '')}.json"
    j = json.loads(path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "events.c").write_text("#include <stdint.h>\nconst uint32_t rs_events[PLACES] = {%s}, rs_titles[PLACES] = {%s};\n"
                                    "const int16_t rs_length[PLACES] = {%s};\n"
                                    % (*(", ".join(f"0x{fnv1a_32(r[k]):08x}u" for r in races) for k in (0, 1)),
                                       ", ".join(str(r[2]) for r in races)))
        objs = []
        for src in (NATIVE / "endurance_resume.c", NATIVE / "book_jumps.c", d / "events.c"):
            objs.append(d / (src.stem + ".o"))
            subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                            "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                            "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone",
                            "-ffunction-sections", f"-DPLACES={len(races)}u", *(["-DGT7_171"] if game == "1.71" else []), "-I", str(NATIVE), str(src), "-o", str(objs[-1])], check=True)
        defs = [f"--defsym={k}={v:#x}" for k, v in DEFSYMS.items()]
        day = j["section"]["symbols"]["gt4_hook_on_race_start"]
        defs.append(f"--defsym=DAY_START={day:#x}")
        subprocess.run(["as", "--64", *(["--defsym", "GT7_171=1"] if game == "1.71" else []), "-o", str(d / "e.o"), str(NATIVE / "endurance_resume.S")], check=True)
        (d / "l.ld").write_text("SECTIONS { . = %#x; .all : { *(.text.entry) *(.text*) *(.rodata*) *(.data*) *(.bss*) *(COMMON) "
                                ". = ALIGN(16); } =0 /DISCARD/ : { *(.note*) *(.comment) *(.eh_frame) } }\n" % OFFSET)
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
    assert OFFSET + len(code) <= 0x5000, len(code)
    j["resume"] = {
        "offset": OFFSET,
        "size": len(img),  # zeros behind the code are its data
        "hex": code.hex(),
        "fixups": sorted([syms[f"{n}_rel"], syms[f"{n}_rel"] + 4, rva - ELF0] for n, rva in GAME[game].items()),
        "symbols": {n: syms[n] for n, *_ in HOOKS[game]} | {"gt4_hook_on_race_start": syms["hook_race_start"]},
        "hooks": [{"name": n, "va": rva - ELF0, "orig_hex": o, "op": op, "sym": n} for n, rva, o, op in HOOKS[game]],
    }
    if game == "1.73":  # a call the first test build hooked: always the game's own again
        j["resume"]["hooks"].append({"name": "unhooked", "va": 0x385a7b3 - ELF0, "orig_hex": "e808ff5dff", "new_hex": "e808ff5dff"})
    path.write_text(json.dumps(j, indent=1, ensure_ascii=game == "1.71") + "\n", encoding="utf-8")
    print(f"{game}: {len(code)} bytes of code, {len(img)} with data, state at {syms['rs_mode']:#x}")


def main() -> int:
    for game, vanilla in zip(GAME, sys.argv[1:], strict=True):
        if game == "1.71":
            gt4_171.apply()  # last: it changes the career for the rest of this run
        races = saved_races(Path(vanilla))
        for k in (0, 1):
            assert len(races) == len({r[k] for r in races}) == 35 and all(r[k] for r in races)
        build(game, races)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
