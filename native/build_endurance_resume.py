#!/usr/bin/env python3
"""Compile endurance_resume.c, championships.c, book_jumps.c and endurance_resume.S into the "resume" part of gt4_native_hook_173.json.

The code goes behind the older parts of the .gt4cc section, at offset 0x1f00 (where their data ends). Run it again after
changing the races that are saved, or the championships and their races:
    python3 native/build_endurance_resume.py <gt4_career_cache/vanilla folder>
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

NATIVE = Path(__file__).resolve().parent
sys.path.insert(0, str(NATIVE.parent))
from gt4gt7.gt4_events import SAVED_EVENTS  # noqa: E402
from gt4gt7.gt4_halls import TRACKS, championship_series, page_title, plan, race_by_stem  # noqa: E402
from gt4gt7.rtext_mod import fnv1a_32  # noqa: E402

DATA = NATIVE.parent / "gt4gt7" / "data"
OFFSET = 0x1f00
ELF0 = 0x10000
DEFSYMS = {"GAME_DAY": 0x1128, "DAY_PAID": 6452}  # in the older parts of the section
GAME = {  # exe RVAs
    "g_next_phase": 0x385e060, "g_stored_entry": 0x1d7aee0,
    "g_lap_rest": 0x3859f96, "g_finish_rest": 0x385cca6, "g_send_race_start": 0x3848d20, "g_start_clock": 0x1d72120,
    "g_params": 0x3b5b820, "g_set_restore": 0x1d5d450, "g_fill_entry": 0x1cc7a90,
    "g_open": 0x3fd7fe0, "g_close": 0x3fd8010, "g_rename": 0x3fd8520, "g_read_all": 0x524302d, "g_write_all": 0x5242fd0,
    "g_list_rest": 0x1847896, "g_cafe_quests": 0x3a5c3b0, "g_race_list": 0x3c252b0,
    "g_set_key": 0x1722de0, "g_set_image": 0x1694150, "g_set_text": 0x1722700, "g_set_font": 0x1731850, "g_insert_child": 0x177e6d0, "g_pack_alignment_y": 0x1764840,
    "g_lock_rest": 0x175e2a7, "g_set_sky": 0x20b7840, "g_score_rest": 0x368b8e6,
    "g_words_rest": 0x1722c46, "g_clock_rest": 0x1cd3316, "g_start_sky": 0x1cd5d30, "g_make_ready": 0x1cd6bb0, "g_new_clouds": 0x2e4c210, "g_car_name": 0x2b99f80, "g_free": 0x3fd49f0,
    # championships.c
    "g_user": 0x2da66c0, "g_playing": 0x2dc90a0, "g_set_playing": 0x2dc9150, "g_set_round": 0x2dc9240, "g_folder": 0x2dc9870,
    "g_rankings": 0x2dc9350, "g_set_rankings": 0x3c21a10, "g_enter": 0x3c21d60, "g_proceed": 0x3c23240,
    "g_records": 0x2d82970, "g_record": 0x2d82450, "g_add_record": 0x2d814a0, "g_set_record": 0x2d817f0, "g_push": 0x460d0,
    "g_instruction": 0x347e370, "g_symbol": 0x29c9c30, "g_symbol_index": 0x29926a0, "g_folder_events": 0x2bda3c0,
    "g_prize_rest": 0x3c23006, "g_number_rest": 0x2bf0306, "g_event_rest": 0x2e1aa56, "g_code_rest": 0x2993a36, "g_hot_event": 0x3c371b0, "g_mod_text": 0x3ac027a,
    # folders.c
    "g_types": 0x2dcbfc0,
}
HOOKS = [  # (entry, exe RVA, original bytes, opcode)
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
    ("hook_playing", 0x3c1fd4d, "e94e931aff", "e9"),
    ("hook_set_playing", 0x3c1fd78, "e9d3931aff", "e9"),
    ("hook_rounds", 0x3c21b34, "e88788fbfe", "e8"),
    ("hook_prize", 0x3c23000, "554889e54157", "e9"),
    ("hook_number", 0x2bf0300, "554889e54157", "e9"),
    ("hook_proceed", 0x3c1ff76, "e9c5320000", "e9"),
    ("hook_event", 0x2e1aa50, "554889e54157", "e9"),
    ("hook_code", 0x2993a30, "554889e54157", "e9"),
    ("hook_ask", 0x29fbbc, "e9ef759903", "e9"),
    ("hook_types", 0x3c31ad1, "e8eaa419ff", "e8"),
    ("hook_frame", 0x2bda0fb, "e8d0bf46fd", "e8"),
    ("hook_by_frame", 0x2bd9d15, "488d9098000000", "e8"),
]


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


ROUND = 0x54363030  # a race as a championship's round is saved apart: its code's hash ^ this. 1000 Miles! and Formula GT are championships


# Names of TRACKS that are no names, or longer than the page has room for
TRACK_NAMES = {
    "sugo": "Sportsland SUGO", "daytona_roadcourse": "Daytona Road Course", "watkins_glen_long": "Watkins Glen Long Course",
    "watkins_glen_short": "Watkins Glen Short Course", "r_deepforest": "Deep Forest Raceway Reverse",
    "r_trialmountain": "Trial Mountain Circuit Reverse", "r_eiger": "Eiger Nordwand Reverse", "monza": "Autodromo Nazionale Monza",
    "r_wls_streets": "Streets of Willow Springs Reverse", "fuji": "Fuji International Speedway", "fuji_gt": "Fuji International Speedway (Short)",
    "highspeedring": "High Speed Ring", "r_highspeedring": "High Speed Ring Reverse", "r_permanent_02_west": "Lake Maggiore West Reverse",
    "r_sainte_croix_B": "Circuit de Sainte-Croix B Reverse", "sainte_croix_B": "Circuit de Sainte-Croix B",
    "grandvalley": "Grand Valley Highway 1", "interlagos_GP": "Autódromo de Interlagos", "catalunya_GP": "Circuit de Barcelona-Catalunya",
}


def championship_tables(vanilla: Path) -> tuple[str, list[str]]:
    """The C tables of championships.c: its series with their races, and the compiler flags with their numbers."""
    stem_of = {(r["event"], r["title"]): s for s, r in race_by_stem(vanilla / "dmsdata").items() if "event" in r}
    series, events, titles, at, names = [], [], [], [], b""
    offset: dict[bytes, int] = {}
    for b in championship_series():
        series.append(f"{{0x{fnv1a_32(b['key']):08x}u, {b['bonus']}, {len(events)}, {len(b['races'])}}}")
        for r in b["races"]:
            events.append(stem_of[r["event"], r["title"]])
            titles.append(f"0x{fnv1a_32(page_title(r)):08x}u")
            track = TRACKS[r["code"]]
            name = TRACK_NAMES.get(track[0], track[5]).encode() + b"\0"
            if name not in offset:
                offset[name] = len(names)
                names += name
            at.append(offset[name])
    assert len(set(titles)) == len(set(events)) == len(events)
    return ("#include <stdint.h>\ntypedef struct { uint32_t key, bonus; uint16_t first, count; } Series;\n"
            f"const Series ch_series[] = {{{', '.join(series)}}};\nconst int32_t ch_events[] = {{{', '.join(events)}}};\n"
            f"const uint32_t ch_titles[] = {{{', '.join(titles)}}};\nconst uint16_t ch_track_at[] = {{{', '.join(map(str, at))}}};\n"
            f"const char ch_tracks[] = {{{', '.join(f'(char){c}' for c in names)}}};\n"), [f"-DCH_SERIES={len(series)}", f"-DCH_RACES={len(events)}"]


def build(races: list[tuple[str, str, int]], tables: str, numbers: list[str]) -> None:
    path = DATA / "gt4_native_hook_173.json"
    j = json.loads(path.read_text(encoding="utf-8"))
    long = [(fnv1a_32(code), fnv1a_32(title), length) for code, title, length in races]
    places = long + [(code ^ ROUND, 0, length) for (code, _, length), (_, title, _) in zip(long, races) if f"0x{fnv1a_32(title):08x}u" in tables]
    assert len(places) == 35 + 4 + 15 and len({p[0] for p in places}) == len(places), len(places)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "events.c").write_text("#include <stdint.h>\nconst uint32_t rs_events[PLACES] = {%s}, rs_titles[PLACES] = {%s};\n"
                                    "const int16_t rs_length[PLACES] = {%s};\n"
                                    % (*(", ".join(f"0x{p[k]:08x}u" for p in places) for k in (0, 1)), ", ".join(str(p[2]) for p in places)))
        (d / "series.c").write_text(tables)
        objs = []
        for src in (NATIVE / "endurance_resume.c", NATIVE / "championships.c", NATIVE / "folders.c", NATIVE / "book_jumps.c", d / "events.c", d / "series.c"):
            objs.append(d / (src.stem + ".o"))
            subprocess.run(["gcc", "-c", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIE",
                            "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
                            "-fno-tree-loop-distribute-patterns", "-fcf-protection=none", "-mno-red-zone",
                            "-ffunction-sections", *(["-DTRACE"] if "--trace" in sys.argv else []), f"-DPLACES={len(places)}u", f"-DROUND={ROUND:#x}u", f"-DFOLDER_LAST={max(f['type_id'] for f in plan()['folders'])}", *numbers, "-I", str(NATIVE), str(src), "-o", str(objs[-1])], check=True)
        # the code may be loaded anywhere: a table of pointers would still hold the addresses of the file
        assert "R_X86_64_64" not in subprocess.check_output(["readelf", "-r", "-W", *map(str, objs)], text=True), "pointers in the data"
        defs = [f"--defsym={k}={v:#x}" for k, v in DEFSYMS.items()]
        day = j["section"]["symbols"]["gt4_hook_on_race_start"]
        defs.append(f"--defsym=DAY_START={day:#x}")
        subprocess.run(["as", "--64", "-o", str(d / "e.o"), str(NATIVE / "endurance_resume.S")], check=True)
        (d / "l.ld").write_text("SECTIONS { . = %#x; .all : { *(.text.entry) *(.text*) *(SORT_BY_ALIGNMENT(.rodata*)) *(.data*) *(.bss*) *(COMMON) "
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
    assert OFFSET + len(code) <= 0x9000, len(code)  # no hard limit: patch_exe.py makes the section as big as this needs
    j["resume"] = {
        "offset": OFFSET,
        "size": len(img),  # zeros behind the code are its data
        "hex": code.hex(),
        "fixups": sorted([syms[f"{n}_rel"], syms[f"{n}_rel"] + 4, rva - ELF0] for n, rva in GAME.items()),
        "symbols": {n: syms[n] for n, *_ in HOOKS} | {"gt4_hook_on_race_start": syms["hook_race_start"]},
        "calls": [[0xa8d, syms["hook_mod_text"]]],  # of the section's own code, the mod's texts
        "hooks": [{"name": n, "va": rva - ELF0, "orig_hex": o, "op": op, "sym": n} for n, rva, o, op in HOOKS],
    }
    # a call the first test build hooked: always the game's own again
    j["resume"]["hooks"].append({"name": "unhooked", "va": 0x385a7b3 - ELF0, "orig_hex": "e808ff5dff", "new_hex": "e808ff5dff"})
    path.write_text(json.dumps(j, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(code)} bytes of code, {len(img)} with data, state at {syms['rs_mode']:#x}")


def main() -> int:
    vanilla = Path(sys.argv[1])
    races = saved_races(vanilla)
    for k in (0, 1):
        assert len(races) == len({r[k] for r in races}) == 35 and all(r[k] for r in races)
    build(races, *championship_tables(vanilla))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
