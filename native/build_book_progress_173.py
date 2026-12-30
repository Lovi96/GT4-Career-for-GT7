#!/usr/bin/env python3
"""Assemble gt4_book_progress_173.S into the 1.73 .gt4cc section (gt4_native_hook_173.json).

Idempotent: the three call sites are checked for their original or patched bytes.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parent
SRC = NATIVE / "gt4_book_progress_173.S"
JSON = NATIVE.parent / "gt4gt7" / "data" / "gt4_native_hook_173.json"
REGIONS = [(0x757, "sync_end", 0x795),  # old calendar day maths, replaced (see the .S)
           (0x795, "quest_end", 0x7e7),  # old milestone clamp of the day apply, replaced
           (0xafc, "hole_end", 0xb10),  # padding between the template tables (0xb0c+4.. is read)
           (2896, "rows_end", 3072), (4112, "code_end", 4352)]  # unused zero runs
REPLACED = {  # regions that held original code or an older build (only the start is checked)
    0x757: (bytes.fromhex("39f0730889f229c231c0eb1b39c60f8580000000443b5424"),
            bytes.fromhex("8b0dd3110000")),  # 61f5b44's sync_days
    0x795: (bytes.fromhex("8b44242831d2"),),  # day apply with milestone clamp
}
SITES = [  # (offset, original bytes, kind, label)
    (430, "4883660800", "call", "stub_reset"),
    (793, "4101542404", "call", "stub_row"),
    (0x275, "0f85d6000000", "jne", "stub_quest"),
    (0xe2d, "8d860cfeffff", "jmp", "stub_race"),
]
RACE_START_VA = 0x3ac04d8 - 0x10000  # race_day_173.S
RACE_RESULT_VA = 0x3ac0565 - 0x10000
READ_ALL_VA = 86192173  # gt7_read_all, as read_save_sig's own calls are fixed up
QUEST_STATUS_VA = 0x3a5d470 - 0x10000  # script GetQuestStatusByDataID's native lookup (exe RVA 0x3a5d470)
SELL_HOOK = {"name": "gt4_sell_gate", "va": 0x2173a2 - 0x10000, "orig_hex": "e8c9608403", "op": "e8",
             "sym": "gt4_sell_gate"}

TEXT_EXIT = (2700, bytes.fromhex("b801000000c3"))  # gt4_hook_rtext_get's "found" exit: a call to
TEXT_ALIAS_VA = 0x3ac027a - 0x10000  # text_alias_173.S, then sophy_labels_173.S, then stub_text
START_HOOK = {"name": "gt4_hook_on_race_start", "va": 0x385cbde - 0x10000, "orig_hex": "e83dc1feff", "op": "e8",
              "sym": "gt4_hook_on_race_start"}

RAW = [  # (offset, original, patched)
    (2600, bytes.fromhex("3c4375dd"), bytes.fromhex("3c439090")),
]


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        obj, elf, raw = (Path(td) / n for n in ("w.o", "w.elf", "w.bin"))
        subprocess.run(["as", "--64", "-o", str(obj), str(SRC)], check=True)
        subprocess.run(["ld", "-Ttext=0", "-e", "0", "-o", str(elf), str(obj)], check=True)
        subprocess.run(["objcopy", "-O", "binary", "-j", ".text", str(elf), str(raw)], check=True)
        img = raw.read_bytes()
        syms = {}
        for line in subprocess.check_output(["nm", str(elf)], text=True).splitlines():
            p = line.split()
            if len(p) == 3:
                syms[p[2]] = int(p[0], 16)

    j = json.loads(JSON.read_text(encoding="utf-8"))
    blob = bytearray.fromhex(j["section"]["hex"])
    for start, end_sym, limit in REGIONS:
        end = syms[end_sym]
        assert end <= limit, f"{end_sym} overflows: {end} > {limit}"
        cur = bytes(blob[start:end])
        # empty, or only earlier builds of these stubs (they start with stub_reset / stub_text)
        assert (not any(cur) or cur[:2] == img[start:start + 2]
                or cur.startswith(REPLACED.get(start, (b"-",)))), f"region {start} is already in use"
        blob[start:limit] = bytes(limit - start)
        blob[start:end] = img[start:end]
        print(f"region {start}..{end} ({end - start} of {limit - start} bytes)")
    for off, orig, kind, label in SITES:
        orig_b = bytes.fromhex(orig)
        rel = struct.pack("<i", syms[label] - (off + 5))
        if kind == "jne":
            new_b = b"\x0f\x85" + struct.pack("<i", syms[label] - (off + 6))
        else:
            new_b = (b"\xe8" if kind == "call" else b"\xe9") + rel + b"\x90" * (len(orig_b) - 5)
        cur = bytes(blob[off:off + len(orig_b)])
        op = 2 if kind == "jne" else 1  # an earlier build may point at another stub address
        assert cur == orig_b or cur[:op] == new_b[:op], f"unexpected bytes at {off}: {cur.hex()}"
        blob[off:off + len(orig_b)] = new_b
    # Wildcard (page-less) text entries applied only to keys starting with Q or C, so the Cafe
    # dialogue keys (Buddy_...) never matched: drop the `jne` so every key may use them.
    for off, orig, new in RAW:
        cur = bytes(blob[off:off + len(orig)])
        assert cur in (orig, new), f"unexpected bytes at {off}: {cur.hex()}"
        blob[off:off + len(orig)] = new
    off, orig = TEXT_EXIT
    assert blob[off:off + 6] == orig or blob[off] in (0xe8, 0xe9), "unexpected bytes at the text exit"
    blob[off:off + 6] = b"\xe8\0\0\0\0\x90"
    fixups = [f for f in j["section"]["fixups"]
              if f[0] != off + 1 and not any(start <= f[0] < limit for start, _, limit in REGIONS)]
    fixups.append([off + 1, off + 5, TEXT_ALIAS_VA])
    assert syms["stub_text"] == 0x1010
    fixups.append([syms["read_all_rel"], syms["read_all_rel"] + 4, READ_ALL_VA])
    fixups.append([syms["sell_rel"], syms["sell_rel"] + 4, QUEST_STATUS_VA])
    fixups.append([syms["race_result_rel"], syms["race_result_rel"] + 4, RACE_RESULT_VA])
    fixups.append([syms["race_start_rel"], syms["race_start_rel"] + 4, RACE_START_VA])
    j["section"]["fixups"] = sorted(fixups)
    j["section"]["hex"] = blob.hex()
    j["section"]["symbols"]["gt4_book_stub_text"] = syms["stub_text"]
    j["section"]["symbols"]["gt4_sell_gate"] = syms["sell_gate"]
    j["section"]["symbols"]["gt4_hook_on_race_start"] = syms["stub_start"]
    ours = [SELL_HOOK, START_HOOK]
    j["hooks"] = [h for h in j["hooks"] if h["name"] not in {o["name"] for o in ours}] + ours
    JSON.write_text(json.dumps(j, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
