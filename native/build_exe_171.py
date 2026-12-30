#!/usr/bin/env python3
"""Move the 1.73 exe patches to GT7 1.71: writes gt4gt7/data/gt4_native_hook_171.json.

The game functions the mod touches are the same in both versions, only at other addresses (compared
instruction by instruction). So the 1.73 bytes (gt4_native_hook_173.json and patch_exe.EXTRA_PATCHES,
built from the sources in this folder) are the source here too: every call, jump and RIP-relative
access that leaves a patch is re-pointed with the table below. Five things differ in 1.71:
  - a widget's parent is at +0xa8 instead of +0xa0 (map_label_173.S);
  - the car valuation's list keeps the shop in rbx instead of r12 and a counter at -0xa8 instead of -0xc0
    (trade_in_list_173.S);
  - a licence's reward row is in r12 instead of r14 where its car is paid (livery_prize_173.S);
  - so are the other places in a widget (book_rows_173.S);
  - CollectorsLevelReward rows are 0x30 bytes instead of 0x38 (the bytes behind the patch stay).

Usage: build_exe_171.py <vanilla 1.71 exe>   (needs capstone)
"""
from __future__ import annotations

import json
from pathlib import Path
import struct
import sys

import capstone
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gt4gt7 import patch_exe  # noqa: E402

DATA = ROOT / "gt4gt7" / "data"
ELF0 = 0x10000

# 1.73 exe RVA -> 1.71 exe RVA
SITES = {
    0x3a9886e: 0x3868065,  # race books offered before the ending
    0x3a5c3f7: 0x382b9f7,  # GetAcceptableMenuBooks
    0x3abfd50: 0x38d48e0,  # UpdateTradeInMarketAsync
    0x3ac0100: 0x38d4c90,  # its download callback
    0x3ac433c: 0x38d91c1,  # car valuation, call per car
    0x2ca5aae: 0x163ee75, 0x2d285e4: 0x16b14e4,  # starting credits
    0x3d4b5b0: 0x3b118f0,  # CanSellCar
    0x3abfe40: 0x38d49d0,  # padding behind the trade-in replacement
    0x3c31e53: 0x3a19303,  # world circuits Initialize
    0x2dcbb21: 0x173f641, 0x2dcbcd1: 0x173f7f1, 0x2dcbe81: 0x173f9a1,  # Is...Unlocked
    0x2c296f9: 0x1596b39, 0x2c2982d: 0x1596c6d,  # mission stages
    0x3dc4120: 0x3b7e3e0,  # one sale per model per 24 h
    0x2172ae: 0x1c1b8e, 0x2172dd: 0x1c1bbd, 0xebf99: 0xccb39,  # GetQuest, GetQuestByDataID, garage car
    0xcc0f40: 0xc4b050, 0xcc15b0: 0xc4b680,  # GetCarThumbnail73, GetTextCarShortName
    0x3e41bb0: 0x3bfb200, 0x3e41cc0: 0x3bfb310,  # trade-in list download
    0x1722e54: 0x1886ea4,  # text widget SetKey
    0x3c32af8: 0x3a1a308, 0x3c32b77: 0x3a1a387,  # GetRaceEventType
    0x3a65180: 0x3834764,  # race book page
    0x3e31e28: 0x3beb478,  # livery picture type
    0x3ac0200: 0x38d4d90, 0x167e9c8: 0x17e52a8,  # used_livery_picture_173.S
    0x3ac02b0: 0x38d4e40, 0x3a8fbdc: 0x385f122, 0x3a8ff4b: 0x385f4ef, 0x3ea912f: 0x3c60389,  # livery_prize_173.S
    0x3ac03f0: 0x38d4f80, 0x3ac0950: 0x38d56bb, 0x3ac0ac5: 0x38d5830,  # trade_in_list_173.S
    0x3ac04d8: 0x38d5068,  # race_day_173.S
    0x3abfeb0: 0x38d4a40,  # sophy_labels_173.S
    0x3ac027a: 0x38d4e0a,  # text_alias_173.S
    0x3e41dc3: 0x3bfb413, 0x2e43075: 0x1aba615,  # ai_turbo_173.S
    0x3abffff: 0x38d4b8f, 0x3e41e29: 0x3bfb479, 0x3ac058b: 0x38d511b, 0x175e49b: 0x18bfa1b,  # book_rows_173.S
}
TARGETS = {
    0x3ab3f40: 0x38c93e0, 0x3fd4bc0: 0x3d653a0, 0x3fd4bd0: 0x3d653b0, 0xb1fb10: 0xab33e0,
    0x3acb470: 0x38e05d0, 0x6c628f8: 0x63cb108, 0x6c62900: 0x63cb110,  # car index begin, end
    0x3ac4620: 0x381cea0, 0x3c30f30: 0x3a18440, 0xf21660: 0xea5100, 0x45d80: 0x45d60,
    0x2da66c0: 0x1741ad0, 0x2dcb9d0: 0x173f4f0, 0x2dcbb80: 0x173f6a0, 0x3c33f20: 0x3a1b690,
    0x3a5c450: 0x382ba50, 0x3a7e4c0: 0x384da90, 0x3e220: 0x3e150, 0x2b97860: 0x15050d0,
    0x2b99f80: 0x1507b60, 0x3a5c460: 0x382ba60, 0x3a31f90: 0x38016a0, 0x16c8d10: 0x182e930,
    0x167e9cf: 0x17e52af, 0x2ab2180: 0x226d6c0, 0x3a48ed0: 0x3818470, 0x3ac1220: 0x38d5db0,
    0x3a90d70: 0x38604b0, 0x3d4acb0: 0x3b10ff0, 0x252210: 0x201e20, 0x3c84220: 0x3a65350, 0x1158e0: 0x58ab0,
    0x68ee0: 0x57bc0, 0x2ab3760: 0x226eca0, 0x2ab36b0: 0x226ebf0, 0x3fd49f0: 0x3d651d0,  # livery_prize_173.S
    0x3848d20: 0x36ba030,  # reports a race start
    0x3447500: 0x33274c0,  # rtext_get
    0x209a190: 0x2374960,  # the frame function RyGT hooks for Sophy
    0x2ab6940: 0x2271d30, 0x2aca610: 0x22854a0, 0x2acaa40: 0x22858b0,  # ai_turbo_173.S
}
STATE = (0x72abff0, 0x6ddfff0)  # 16 unused bytes at the end of the game's data
# .gt4cc fixups: 1.73 .elf0 address -> 1.71 .elf0 address
FIXUPS = {
    0x3fc7fe0: 0x3d586d0, 0x3fc8010: 0x3d58700, 0x3fc8520: 0x3d58c00,  # open, close, rename
    0x3fc4a60: 0x3d55240, 0x3fc49f0: 0x3d551d0,  # malloc, free
    0x523302d: 0x4f2ab8d, 0x5232fd0: 0x4f2ab30,  # read_all, write_all
    0x52312a0: 0x15cfa86, 0x5231bd0: 0x15d62f0,  # build_save_paths, save_milestones
    0x196e940: 0x15973e0, 0x5233340: 0x4f2afbf,  # pjson parse_file, get_key
    0x5232e50: 0x3a4e636, 0x5232c40: 0x37a4bbf,  # rotate_cars, load_shop_fallback
    0x3437506: 0x33174c6, 0x3a4e390: 0x381d920,  # rtext_get, get_riding_car_pp
    0x2d966c0: 0x1731ad0, 0x2db5820: 0x1729f10, 0x2db58e0: 0x1729fd0,  # player status, free credits
    0x3dbb2b0: 0x3b75390, 0x3a4d470: 0x381ca60,  # notify_race_result, quest status
    0x3ab04d8: 0x38c5068, 0x3ab0565: 0x38c50f5,  # race_day_173.S
    0x3ab027a: 0x38c4e0a,  # text_alias_173.S
}
NEW_HOOKS = {"gt4_sell_gate": 0x1c1c82, "gt4_hook_on_race_start": 0x36d1d3d}
# where the data behind a patch's code starts
DATA_START = {0x3ac0100: lambda b: len(b) - 80, 0x3dc4120: lambda b: b.index(b"/APP_DATA") - 4,
              0x3e41cc0: lambda b: b.index(b"MAP_PVN_COURSES")}
ROW_STEP = (0x2c296f9, 0x2c2982d)
LIST_SHOP = (bytes.fromhex("498b7c2450"), bytes.fromhex("488b7b5090"))
LIST_COUNTER = (bytes.fromhex("488b8d40ffffff"), bytes.fromhex("488b8d58ffffff"))
LICENCE_ROW = (bytes.fromhex("418b763c90"), bytes.fromhex("418b74243c"))
# the widgets of a book's page: opacity, first child, next one
WIDGET_ROWS = {0x3abffff: [("8987e8000000", "8987f0000000")],
               0x3e41e29: [("488bbff0020000", "488bbff8020000"), ("488bbfb0000000", "488bbfb8000000")]}
WIDGET_PARENT = (bytes.fromhex("488bbfa0000000"), bytes.fromhex("488bbfa8000000"))

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True


def move(blob: bytes, src: int, dst: int, code_len: int) -> bytes:
    """blob, built for RVA src, for RVA dst."""
    def target(t: int) -> int:
        if t in TARGETS:
            return TARGETS[t]
        if STATE[0] <= t < STATE[0] + 16:
            return STATE[1] + t - STATE[0]
        for va, _, new in patch_exe.EXTRA_PATCHES:
            if va + ELF0 <= t < va + ELF0 + len(new) and va + ELF0 in SITES:
                return SITES[va + ELF0] + t - va - ELF0
        raise SystemExit(f"no 1.71 address for {t:#x} (patch {src:#x})")

    out = bytearray(blob)
    done = 0
    for i in md.disasm(blob[:code_len], src):
        done += i.size
        at = i.address - src
        end = i.address + i.size
        for o in i.operands:
            branch = o.type == X86_OP_IMM and (i.group(capstone.CS_GRP_JUMP) or i.group(capstone.CS_GRP_CALL))
            if branch:
                t, field = o.imm, at + i.size - 4
            elif o.type == X86_OP_MEM and o.mem.base == X86_REG_RIP:
                t, field = end + o.mem.disp, at + i.disp_offset
            else:
                continue
            if src <= t < src + len(blob):
                continue  # inside the patch
            if branch and i.size < 5:
                near = SITES.get(src, dst) + t - src  # a short jump stays inside the same function
                assert near - (dst + at + i.size) == t - end
                continue
            struct.pack_into("<i", out, field, target(t) - (dst + at + i.size))
    assert done == code_len, f"{src:#x}: {done} of {code_len} code bytes read"
    return bytes(out)


def main() -> int:
    d71 = Path(sys.argv[1]).read_bytes()
    j73 = json.loads((DATA / "gt4_native_hook_173.json").read_text(encoding="utf-8"))
    j71 = json.loads((DATA / "gt4_native_hook_171.json").read_text(encoding="utf-8"))
    extras = []
    freed: dict[int, bytes] = {}  # 1.71 bytes that an earlier patch leaves
    for va, orig, new in patch_exe.EXTRA_PATCHES:
        src, dst = va + ELF0, SITES[va + ELF0]
        cur = d71[dst:dst + len(orig)]
        for a, b in freed.items():
            if a <= dst < a + len(b):
                cur = b[dst - a:dst - a + len(orig)]
        b = move(new, src, dst, DATA_START.get(src, len)(new))
        if src in ROW_STEP:  # `add reg, row size` behind the patched instruction
            b = b[:-4] + cur[-4:]
        if src == 0x3e41cc0:
            assert b.count(WIDGET_PARENT[0]) == 1
            b = b.replace(*WIDGET_PARENT)
        if src == 0x3ac03f0:
            assert b.count(LIST_SHOP[0]) == b.count(LIST_COUNTER[0]) == 1
            b = b.replace(*LIST_SHOP).replace(*LIST_COUNTER)
        if src == 0x3ac02b0:
            assert b.count(LICENCE_ROW[0]) == 1
            b = b.replace(*LICENCE_ROW)
        for old, own in WIDGET_ROWS.get(src, ()):
            assert b.count(bytes.fromhex(old)) == 1
            b = b.replace(bytes.fromhex(old), bytes.fromhex(own))
        freed[dst] = b
        extras.append({"va": dst - ELF0, "orig_hex": cur.hex(), "new_hex": b.hex()})
    sec = dict(j73["section"])
    sec["fixups"] = [[f, n, FIXUPS[t]] for f, n, t in sec["fixups"]]
    old = {h["name"]: h for h in j71["hooks"]}
    hooks = []
    for h in j73["hooks"]:
        h = dict(h)
        if h["name"] in NEW_HOOKS:
            at = NEW_HOOKS[h["name"]]
            h["va"], h["orig_hex"] = at - ELF0, d71[at:at + 5].hex()
        else:
            h["va"], h["orig_hex"] = old[h["name"]]["va"], old[h["name"]]["orig_hex"]
        raw = bytes.fromhex(h["orig_hex"])
        assert d71[h["va"] + ELF0:h["va"] + ELF0 + len(raw)] == raw, h["name"]
        if "new_hex" in h:
            assert h["new_hex"] == old[h["name"]]["new_hex"]
        hooks.append(h)
    out = {
        "version": "GT7_1.71_v10",
        "game_version": "1.71",
        "note": "Made by native/build_exe_171.py from the 1.73 patches; same layout as gt4_native_hook_173.json.",
        "dms_hash": "1e683cc48de38d7cea055f5801c54a505170ff28607b3cf81cd24e29b5254ea0",
        "save_name": "gt7save.bin",
        "quests_bss_va": 0x6DB0C30,
        "gp_holder_bss_va": 0x6357840,
        "redirects": j71["redirects"],
        "section": sec,
        "hooks": hooks,
        "gp_preload": j71["gp_preload"],
        "extra_patches": extras,
        "resume": j71["resume"],  # build_endurance_resume.py's
    }
    (DATA / "gt4_native_hook_171.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"{len(hooks)} hooks, {len(sec['fixups'])} fixups, {len(extras)} patches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
