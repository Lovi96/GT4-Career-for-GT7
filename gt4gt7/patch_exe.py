"""GT4 Career exe patches for GT7 v1.73 and v1.71 as RyGT sets them up (Offline mode profile).

Each version has its own data file (data/gt4_native_hook_<version>.json) with the same parts at that version's
addresses: four redirects to our table and race archives, nine hooks into our code, and the temporary gp.gpb preload
stub used during extraction. Our code and its state live in an appended PE section, `.gt4cc`, because the 1.73
executable has no room left inside .elf0. EXTRA_PATCHES below holds the plain byte patches for 1.73; the 1.71 ones are
made from them by native/build_exe_171.py and sit in its data file.

Calls from our code into the game are stored as fixups (field offset, next instruction offset, target .elf0 address)
and resolved against the section's address when it is added.
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import struct
import time
from typing import Iterator

DATA_DIR = Path(__file__).resolve().parent / "data"
GAMES = ("1.73", "1.71")
SECTION_NAME = b".gt4cc"
SECTION_FLAGS = 0xE0000020  # code | execute | read | write
REQUIREMENT = ("GT4 Career needs GT7 1.73 or 1.71, set up by RyGT with its Offline mode profile. If another mod has changed the "
               "exe, uninstall that mod first.")
ELF0_RVA = 0x10000  # .elf0 address = PE RVA - 0x10000 (also its file offset in RyGT builds)


@lru_cache(maxsize=None)
def data(game: str) -> dict:
    return json.loads((DATA_DIR / f"gt4_native_hook_{game.replace('.', '')}.json").read_text(encoding="utf-8"))


Patch = tuple[int, bytes, bytes]  # (.elf0 address, original bytes, patched bytes)


@lru_cache(maxsize=None)
def extra_patches(game: str) -> list[Patch]:
    if game == "1.73":
        return EXTRA_PATCHES
    return [(p["va"], bytes.fromhex(p["orig_hex"]), bytes.fromhex(p["new_hex"])) for p in data(game)["extra_patches"]]


def _align(v: int, a: int) -> int:
    return (v + a - 1) // a * a


class _Pe:
    def __init__(self, d: bytearray):
        if d[:2] != b"MZ":
            raise ValueError("not a Windows executable")
        self.d = d
        self.pe = struct.unpack_from("<I", d, 0x3C)[0]
        self.nsec_at = self.pe + 6
        self.opt = self.pe + 24
        self.sec_table = self.opt + struct.unpack_from("<H", d, self.pe + 20)[0]

    def sections(self) -> list[tuple[int, bytes, int, int, int, int]]:
        out = []
        for i in range(struct.unpack_from("<H", self.d, self.nsec_at)[0]):
            o = self.sec_table + 40 * i
            vsz, va, rsz, rptr = struct.unpack_from("<IIII", self.d, o + 8)
            out.append((o, bytes(self.d[o:o + 8]).rstrip(b"\0"), va, vsz, rptr, rsz))
        return out

    def elf0(self) -> tuple[int, int]:
        for _, name, va, _, rptr, _ in self.sections():
            if name == b".elf0":
                return rptr, va
        raise ValueError("no .elf0 section: not a RyGT game executable")

    def ours(self):
        for s in self.sections():
            if s[1] == SECTION_NAME:
                return s
        return None


def _elf_patches(game: str, sec_rva: int | None) -> list[Patch]:
    """Redirects and hooks."""
    j = data(game)
    sym = j["section"]["symbols"]
    out = [(r["va"], bytes.fromhex(r["orig_hex"]), bytes.fromhex(r["new_hex"])) for r in j["redirects"]]
    for h in j["hooks"]:
        orig = bytes.fromhex(h["orig_hex"])
        if "new_hex" in h:
            new = bytes.fromhex(h["new_hex"])
        elif sec_rva is None:
            new = b""
        else:
            target = sec_rva - ELF0_RVA + sym[h["sym"]]
            rel = struct.pack("<i", target - (h["va"] + 5))
            new = bytes.fromhex(h["op"]) + rel + b"\x90" * (len(orig) - 5)
        out.append((h["va"], orig, new))
    return out


# Plain byte patches of 1.73 outside the hook set. _state() ignores them, so a GT7 exe patched by an
# older build still counts as "patched" and just gains these on reinstall.
# (.elf0 address, original bytes, patched bytes)
EXTRA_PATCHES: list[Patch] = [
    # Race books (Quests kind 5) are offered only after book 699 (the ending) is cleared:
    # exe RVA 0x3a9886e `je` -> NOPs, so they appear from day one.
    (0x3a8886e, bytes.fromhex("0f847ff9ffff"), bytes.fromhex("909090909090")),
    # Every book is open from day one, so the Cafe's "New menu book acquired." pages after a
    # turn-in would list every unstarted book, every time: GetAcceptableMenuBooks' script entry
    # (RVA 0x3a5c3f0) skips its native call and returns an empty list. The Cafe book list uses
    # GetCafeQuests and the badge HaveNewMenuBook, so neither changes.
    (0x3a4c3f7, bytes.fromhex("e834f60100"), bytes.fromhex("9090909090")),
    # Offline car selling. The used-car trade-in price list is normally filled only from a daily
    # download (asset.gt7.../trade_in/YYYYMMDD.json); offline it stays empty and the appraisal
    # screen says "There are no cars for you to sell." UpdateTradeInMarketAsync (RVA 0x3abfd50)
    # is replaced in place (source: native/trade_in_offline_173.S): when the price map is empty it
    # fills it like GT4, from the car list prices at 25% (rounded to 10, 2,500 if the list price is
    # 0; tuning parts 25%), then calls the completion callback with true.
    (0x3aafd50,
     bytes.fromhex("554889e54157415641554154534881eca80000004c8b3585aeee014989ff498b06488945d0e8c641ffff4889c34883c3204889dfe8374e510085c0740789c7e83c4e5100488d7da848c747200f00000048c7471800000000c6470800488d356d3f530031d2e8b68559fc488dbd30ffffff4c89fee8679e5efcc68560ffffff0048c7459000000000bf50000000e87e4c51004989c4488d0554beea014c89e7498904244883c7104c8dbd30ffffff4c89fee82a9e5efc8a8560ffffff4c8dad70ffffff4d8965204188442440488d75a84c89efe8881d3800488b7d904885ff7417488b0731f64c39ef400f95c6ff502048c7459000000000488bbd50ffffff4885ff740f488b0731f64c39ff400f95c6ff5020488b45c84883f810721b488b7db0480501f0ffff483dffefffff7704488b7ff8e8684b51004889dfe880fc05fd498b06483b45d075124881c4a80000005b415c415d415e415f5dc3e800845100"),
     bytes.fromhex("554889e54157415641554154534883ec584989ffe8d741ffff4889c3488d7b20e84b4e510085c0740789c7e8504e510048837b58000f85840000004c8b25662b1a034c8b2d672b1a034d39ec7371418b04248944245089442420498b4c24088b4138c1e80283c00531d2b90a000000f7f16bc00a85c07505b8c409000089442424c74424280000803e31c08944242c48894424304889442438488944244048894424484889e7488d7348488d542450488d4c2420e867b600004983c410eb8a488d7b20e8f8fc05fd498b7f204885ff7410c644245401488b07488d742454ff50104883c4585b415c415d415e415f5dc3cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc")),
    # GT4 pays less for a car and its parts the further it has driven (source:
    # native/trade_in_mileage_173.S, in the price list's download callback, dead since the patch above).
    (0x3ab0100,
     bytes.fromhex("554889e54157415641554154534883ec384c8b2dd8aaee014889fb498b4500488945d0488b7e08488b46104829f84883f8400f85db000000807b4000750a837f34000f8575020000c745b800000000c745c80100000048837f20107206488b7f08eb044883c708488d75b8e8d0e7ebfd84c00f8470010000e8033effff4989c64983c6484c89f7e87453ffff4989c74885c00f84fa0200004d8d77204c89f7e81c4a510085c0740789c7e8214a5100488b55c08b75b84983c7484c89ffe84eb10000c645a001488b"),
     bytes.fromhex("488b064885c0746a488b40104885c074618b48084c8d055d000000413b0876064983c008ebf5458b40044c8b8de8feffff4d8b4910418b41d4490fafc031d2b9e803000048f7f16bc00a85c07505b80a000000418941d4416bc019c5fa2ac0b810270000c5f22ac8c5fa5ec1c4c17a1141dce9a944000090df673500550000009f37a000500000005f070b014e000000bf0e16024d0000001f1621034c000000df2437054b000000ff3a5808410000007f58840c320000007f93dc1423000000ffffffff0a000000")),
    (0x3ab433c, bytes.fromhex("e8df020000"), bytes.fromhex("e8bfbdffff")),
    # A new career starts with GT4's 10,000 Cr: the default free credits in both constructors of the
    # player status (RVA 0x2ca5aae and 0x2d285e4, 20,000 -> 10,000). Existing saves keep their money.
    (0x2c95aae, bytes.fromhex("48c7873c010000204e0000"), bytes.fromhex("48c7873c01000010270000")),
    (0x2d185e4, bytes.fromhex("48c78724010000204e0000"), bytes.fromhex("48c7872401000010270000")),
    # CanSellCar (RVA 0x3d4b5b0): drop the "one sale per model per 24 h" quota.
    (0x3d3b5b0, bytes.fromhex("89f7e9698b0700"), bytes.fromhex("b001c390909090")),
    # Everything open from the first boot of a new career, no Cafe visit needed. The world circuits'
    # Initialize calls our code (source: native/unlock_all_173.S), which unlocks every track,
    # event folder and championship through the game's own functions before the event list is
    # built. It sits in the 0xcc padding the trade-in patch above leaves, so it must come after it.
    (0x3aafe40, bytes.fromhex("cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"),
     bytes.fromhex("5341544883ec38e8e41017004889e731f6e80a1846fd488b5c2408448b6308488b5b10e858682eff4889c78b33e85ebb30ff4883c33841ffcc75e8488b7c24104885ff7405e8f65e58fc6a305be82e682eff4889c789dee8e4bc30ffffcb75ed4883c438415c5be974401700")),
    (0x3c21e53, bytes.fromhex("e8d8f0ffff"), bytes.fromhex("e8e8dfe8ff")),
    # IsLocationUnlocked, IsEventTypeUnlocked, IsChampionshipUnlocked: `setne al` -> `mov al,1`,
    # so nothing shows a lock even where the save's lists have not been filled yet.
    (0x2dbbb21, bytes.fromhex("0f95c0"), bytes.fromhex("b00190")),
    (0x2dbbcd1, bytes.fromhex("0f95c0"), bytes.fromhex("b00190")),
    (0x2dbbe81, bytes.fromhex("0f95c0"), bytes.fromhex("b00190")),
    # Mission stages 2-9 open at collector levels 10-23 (CollectorsLevelReward @0x14). GT4 had no
    # levels: the stage's required level reads 0 (RVA 0x2c29670) and it is always unlocked
    # (RVA 0x2c29790, `cmovle ebx,edx` -> `mov ebx,edx`).
    (0x2c196f9, bytes.fromhex("8b1a4883c238"), bytes.fromhex("31db4883c238")),
    (0x2c1982d, bytes.fromhex("0f4eda4883c638"), bytes.fromhex("89d3904883c638")),
    # The race book page (source: native/book_page_173.S): its three fixed rows follow the player
    # through the book's races, and with "hide prize cars" on the prize is a question mark; the delivery
    # scene at turn-in reveals it. Replaces the quota check behind CanSellCar, dead since the patch
    # above.
    (0x3db4120,
     bytes.fromhex("554889e54157415641554154534881ec880000004c8b25b56abe014189fe498b0424488945d0e825c0fcfe4c8d7d804889c34c89ffe826e0cefe4489f74c89fee86b4dc8ff84c0752d31db488d7d80e83cf5cefe498b0424483b45d00f859c00000089d84881c4880000005b415c415d415e415f5dc3488b4580488b00448bb008020000e877d3fcff488d957cffffff4889c64489b55cffffff488dbd60ffffff4989c54489324881c6500500004c8bb840050000448bb048050000e8df0eb7fd488d8560ffffff488b4010493b855805000074084c8b7818448b70248bb55cffffff4889df4489f24c89f941b801000000e89995fcfe89c3e94dffffffe88d4021000f0beb00488d7d804889c3e87df4cefe4889dfe8d54021000f0b909090"),
     bytes.fromhex("534889f3e82783c9ff84c00f84aa0000004881c3c801000048837be0000f84980000004154504c8b234c3b630874104c89e7e869a3cbff4983c43084c075ea488b4be0837964017529488b8bc0feffff483b8bc8feffff7419488b11837a1003750a488d15740000004889114883c138ebde4983ec60488b4308480570ffffff4939c44c0f47e0488b3b4939fc76290f10070f104f100f105720488d7730488b4b084829f1f3a40f11070f114f100f1157204983ec30ebcf58415c5bc3488b4e08488b068b308b1181fef1ffff7f0f856c36ddfe488d351e000000e920a027fc488b068b3081fef1ffff7f750383ceffe96b5dddfef1ffff7f2f4150505f444154412f6774345f6d7973746572795f6361722e706e6700909090909090909090")),
    (0x2072ae, bytes.fromhex("e89d518403"), bytes.fromhex("e86dceba03")),
    (0xcb0f40, bytes.fromhex("488b4e08488b06"), bytes.fromhex("e9983210039090")),
    (0xcb15b0, bytes.fromhex("488b068b30"), bytes.fromhex("e94b2c1003")),
    # Books that pay several cars (Special Conditions): the turn-in played the first car's delivery
    # scene once per car. Source: native/multi_car_delivery_173.S, in the trade-in list download,
    # dead since the offline selling patch above.
    (0x3e31bb0,
     bytes.fromhex("554889e54157415641554154534881ec980000004c8b2d2590b6014c8db570ffffff4889f34989ff488d353fee68004c89f7498b4500488945d0e831c61ffc488d7da84c89f64889d931d2e8a0fbffff488b45904883f810721e488bbd78ffffff480501f0ffff483dffefffff7704488b7ff8e8c82d190048837dc0000f84bf000000488d9d40ffffff48c74320000000004889df4c89fee8634c7ffc48c7459000000000bf40000000e8012e19004989c7488b8560ffffff488d0d3865b50149890f49c74730000000004885c074184839d80f84aa0000004989473048c78560ffffff000000004c8da570ffffff4d897c2420488d7da84c89e6e870ceffff488b7d904885ff7417488b"),
     bytes.fromhex("534889f3e8a7a8c1ffc5f9efc0c5fa7f052ba446034885c07e4d488b8b88000000488b93900000004c8d0511a446034d8d480c4839d1731c488b31837e100375138b76184189304983c0044883c1384d39c872df833de9a3460300750ac705d9a34603000000005bc353415441550fb7de4989d44c8d2dc5a34603e86003bfff41837d0000747e410fb74d0c85c9751f498b0c24488b098b8908020000413b4d0075626641895d0c41c6450e01eb5639cb7552410fb6750e01de4c89e2e81e03bfff410fb6550e498b0c24488b098b8908020000413b4c9500740f89de4c89e2e8fb02bfff410fb6550effc24188550e83fa03740841837c950000750841c7450000000000415d415c5bc3")),
    (0x2072dd, bytes.fromhex("e87e518403"), bytes.fromhex("e8cea8c203")),
    (0xdbf99, bytes.fromhex("e8f25f9403"), bytes.fromhex("e87b5cd503")),
    # The World Circuits label on the home map (and no other screen) shows the current Cafe book's
    # progress. Source: native/map_label_173.S, behind the code above in the same unused function.
    (0x3e31cc0,
     bytes.fromhex("e7400f95c6ff502048c7459000000000488bbd60ffffff4885ff7416488d8540ffffff488b1f31f64839c7400f95c6ff5320488b45c84883f810721b488b7db0480501f0ffff483dffefffff7704488b7ff8e8d92c1900498b4500483b45d0754d4881c4980000005b415c415d415e415f5dc3488b034d89fc4983c4104889df4c89e6ff5008488bbd60ffffff498947304885ff0f843effffff488b0731f64839df400f95c6ff5020e91fffffffe83d6519000f0b498b7f304989c54885ff7417488b0731f64c39e7400f95c6ff502049c74730000000004c89efe8f02b19004c89ffe8482c1900e8232d1900eb124989c7e8c92b1900eb0f4889c7e86fb71ffc0f0b"),
     bytes.fromhex("53415441554156504889fb4989f44989d54989ce488379180f0f8588000000488d410848837920107203488b00488b158d000000483b10756e488b1588000000483b5007756141b820000000488bbfa00000004885ff744f488b47284885c07426488378180b751f48837820107318488b155a000000483b5008750b8b15550000003b500f740741ffc875c0eb194889df4c89e64c89ea488d0d3d000000e8ad6f88fd84c075114889df4c89e64c89ea4c89f1e8986f88fd59415e415d415c5bc34d41505f50564e5f434f55525345534d617056696577526f6f7400000000000000004754345f57435f50524f4752455353000f000000000000000f00000000000000")),
    (0x1712e54, bytes.fromhex("e8b75efaff"), bytes.fromhex("e867ee7102")),
    # Every race and book its own event logo instead of its folder's: the tables hold how far the
    # EventType row with the logo is from the folder's. Source: native/race_logo_173.S.
    (0x3c22af8, bytes.fromhex("48b8ffffffffffffff1f4839c60f87b4000000"), bytes.fromhex("eb11418b969c000000480353284c8931eb6f90")),
    (0x3c22b77, bytes.fromhex("4c8931488b432848894108"), bytes.fromhex("eb81488951080f1f440000")),
    (0x3a55180, bytes.fromhex("4885d20f84d7020000488953088b3a"), bytes.fromhex("8b3a418b4f044801ca488953086690")),
]


# Patched bytes of earlier 1.73 builds that a later one changed: put back to the original first, so
# reinstalling over them (or uninstalling) works. (.elf0 address, old patched bytes)
SUPERSEDED: list[tuple[int, bytes]] = [
    # the offline price list up to test84, which paid 50%: with the unlock-all code behind it, and
    # from before that existed
    (0x3aafd50, bytes.fromhex("554889e54157415641554154534883ec584989ffe8d741ffff4889c3488d7b20e84b4e510085c0740789c7e8504e510048837b58000f85830000004c8b25662b1a034c8b2d672b1a034d39ec7370418b04248944245089442420498b4c24088b4138d1e883c03231d2b964000000f7f16bc06485c07505b88813000089442424c74424280000003f31c08944242c48894424304889442438488944244048894424484889e7488d7348488d542450488d4c2420e868b600004983c410eb8b488d7b20e8f9fc05fd498b7f204885ff7410c644245401488b07488d742454ff50104883c4585b415c415d415e415f5dc3cc5341544883ec38e8e41017004889e731f6e80a1846fd488b5c2408448b6308488b5b10e858682eff4889c78b33e85ebb30ff4883c33841ffcc75e8488b7c24104885ff7405e8f65e58fc6a305be82e682eff4889c789dee8e4bc30ffffcb75ed4883c438415c5be974401700cccccccc")),
    (0x3aafd50, bytes.fromhex("554889e54157415641554154534883ec584989ffe8d741ffff4889c3488d7b20e84b4e510085c0740789c7e8504e510048837b58000f85830000004c8b25662b1a034c8b2d672b1a034d39ec7370418b04248944245089442420498b4c24088b4138d1e883c03231d2b964000000f7f16bc06485c07505b88813000089442424c74424280000003f31c08944242c48894424304889442438488944244048894424484889e7488d7348488d542450488d4c2420e868b600004983c410eb8b488d7b20e8f9fc05fd498b7f204885ff7410c644245401488b07488d742454ff50104883c4585b415c415d415e415f5dc3cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc")),
    # test47's book page code, which pointed at GT7's own (white) question mark icon
    (0x3db4120,
     bytes.fromhex("534889f3e82783c9ff84c00f84aa0000004881c3c801000048837be0000f84980000004154504c8b234c3b630874434c89e7e869a3cbff4983c43084c075ea488b4be0837964017529488b8bc0feffff483b8bc8feffff7419488b11837a1003750a488d15740000004889114883c138ebde4983ec60488b4308480570ffffff4939c44c0f47e0488b3b4939fc76290f10070f104f100f105720488d7730488b4b084829f1f3a40f11070f114f100f1157204983ec30ebcf58415c5bc3488b4e08488b068b308b1181fef1ffff7f0f856c36ddfe488d351e000000e920a027fc488b068b3081fef1ffff7f750383ceffe96b5dddfef1ffff7f2f696d6167652f346b2f73706f72742f69636f6e5f7175657374696f6e6d61726b2e7376670090")),
    # test48-50's book page code, which showed the hidden car once every race was done
    (0x3db4120,
     bytes.fromhex("534889f3e82783c9ff84c00f84aa0000004881c3c801000048837be0000f84980000004154504c8b234c3b630874434c89e7e869a3cbff4983c43084c075ea488b4be0837964017529488b8bc0feffff483b8bc8feffff7419488b11837a1003750a488d15740000004889114883c138ebde4983ec60488b4308480570ffffff4939c44c0f47e0488b3b4939fc76290f10070f104f100f105720488d7730488b4b084829f1f3a40f11070f114f100f1157204983ec30ebcf58415c5bc3488b4e08488b068b308b1181fef1ffff7f0f856c36ddfe488d351e000000e920a027fc488b068b3081fef1ffff7f750383ceffe96b5dddfef1ffff7f2f4150505f444154412f6774345f6d7973746572795f6361722e706e6700909090909090909090")),
    # test51's book page code, which also showed the car in the archive
    (0x3db4120, bytes.fromhex("534889f3488915c57e4e03e82083c9ff84c00f84c90000004881c3c801000048837be0000f84b70000004154504c8b234c3b630874104c89e7e862a3cbff4983c43084c075ea488b4be0837964017548488b8bc0feffff488b35727e4e03483b8bc8feffff7431488b11837a100375228b421883be50010000037405b8f1ffff7f894128c7412c00000040488d51104889114883c138ebc64983ec60488b4308480570ffffff4939c44c0f47e0488b3b4939fc76290f10070f104f100f105720488d7730488b4b084829f1f3a40f11070f114f100f1157204983ec30ebcf58415c5bc390909090909090909090909090909090909090909090909090909090909090909090909090909090909090909090909090909090909090909090909090")),
    (0xcb0f40, bytes.fromhex("e96b0c18039090")),
    (0xcb15b0, bytes.fromhex("e948061803")),
]

# Patches of earlier 1.73 builds that are no longer used: always undone. (.elf0 address, original, patched)
RETIRED: list[Patch] = [
    # test51's second piece of book page code
    (0x3e31bb0,
     bytes.fromhex("554889e54157415641554154534881ec980000004c8b2d2590b6014c8db570ffffff4889f34989ff488d353fee68004c89f7498b4500488945d0e831c61ffc488d7da84c89f64889d931d2e8a0fbffff488b45904883f810721e488bbd78ffffff480501f0ffff483dffefffff7704488b7ff8e8c82d190048837dc0000f84bf"),
     bytes.fromhex("488b4e08488b068b308b1181fa000000400f85995cd5fe81fef1ffff7f750c488d353c000000e945c61ffc31d2488b050ca4460383b850010000030f856f5cd5fec6805001000002e9635cd5fe488b068b3081fef1ffff7f750383ceffe96e83d5fe2f4150505f444154412f6774345f6d7973746572795f6361722e706e6700")),
]


def _extras(d: bytearray, game: str, forward: bool) -> bool:
    raw, _ = _Pe(d).elf0()
    changed = False
    patches = extra_patches(game)
    for va, old in SUPERSEDED if game == "1.73" else ():
        if bytes(d[raw + va:raw + va + len(old)]) == old:
            d[raw + va:raw + va + len(old)] = next(o for a, o, _ in EXTRA_PATCHES if a == va)
            changed = True
    for va, orig, old in RETIRED if game == "1.73" else ():
        if bytes(d[raw + va:raw + va + len(old)]) == old:
            d[raw + va:raw + va + len(old)] = orig
            changed = True
    # undone in reverse order: later patches may sit in space an earlier one freed
    for va, orig, new in patches if forward else reversed(patches):
        frm, to = (orig, new) if forward else (new, orig)
        if bytes(d[raw + va:raw + va + len(frm)]) == frm:
            d[raw + va:raw + va + len(frm)] = to
            changed = True
    return changed


def _section_blob(game: str, sec_rva: int) -> bytes:
    s = data(game)["section"]
    blob = bytearray.fromhex(s["hex"])
    base = sec_rva - ELF0_RVA
    for field, nxt, target in s["fixups"]:
        struct.pack_into("<i", blob, field, target - (base + nxt))
    return bytes(blob)


def _state(d: bytearray, game: str) -> str:
    pe = _Pe(d)
    raw, _ = pe.elf0()
    sec = pe.ours()
    cur = []
    for va, orig, _ in _elf_patches(game, None):
        cur.append(bytes(d[raw + va:raw + va + len(orig)]))
    if all(c == o for c, (_, o, _) in zip(cur, _elf_patches(game, None))):
        # A .gt4cc section with nothing jumping to it is left over from a restore that had to keep
        # it (another mod's section came after it); apply reuses it.
        return "vanilla"
    if sec is None:
        return "unsupported"
    want = [n for _, _, n in _elf_patches(game, sec[2])]
    if cur == want:
        blob = _section_blob(game, sec[2])
        if bytes(d[sec[4]:sec[4] + len(blob)]) == blob:
            return "patched"
        # Our hooks jump into our section, but it holds an older build of the caves (an
        # install from before a fix): apply rewrites the section in place.
        return "patched_older"
    return "unsupported"


def _identify(d: bytearray) -> tuple[str | None, str]:
    """(game version, state) of an exe; (None, "unsupported") when it is neither version."""
    for game in GAMES:
        st = _state(d, game)
        if st != "unsupported":
            return game, st
    return None, "unsupported"


@lru_cache(maxsize=8)
def _game_version(path: str, mtime: int, size: int) -> str | None:
    try:
        return _identify(bytearray(Path(path).read_bytes()))[0]
    except (OSError, ValueError, struct.error):
        return None


def game_version(exe_path: Path) -> str | None:
    """"1.73" or "1.71" (vanilla, or patched by this or an earlier build), None for anything else."""
    try:
        st = Path(exe_path).stat()
    except OSError:
        return None
    return _game_version(str(exe_path), st.st_mtime_ns, st.st_size)


def exe_status(exe_path: Path) -> str:
    """'vanilla', 'patched', 'patched_older', 'missing' or 'unsupported'."""
    exe_path = Path(exe_path)
    if not exe_path.exists():
        return "missing"
    return _identify(bytearray(exe_path.read_bytes()))[1]


def ensure_exe_backup(exe_path: Path, bak_path: Path) -> bool:
    """Create a vanilla .exe backup if missing. Never overwrites an existing backup."""
    exe_path, bak_path = Path(exe_path), Path(bak_path)
    if bak_path.exists():
        return False
    st = exe_status(exe_path)
    if st != "vanilla":
        raise RuntimeError(f"Refusing to create vanilla backup because {exe_path.name} is in state '{st}'.")
    shutil.copy2(exe_path, bak_path)
    return True


def _write(exe_path: Path, d: bytes) -> None:
    tmp = exe_path.with_name(exe_path.name + ".gt4.tmp")
    tmp.write_bytes(d)
    for _ in range(25):
        try:
            os.replace(tmp, exe_path)
            return
        except PermissionError:
            time.sleep(0.25)
    tmp.unlink(missing_ok=True)
    raise PermissionError(
        f"Could not write {exe_path}. Please make sure Gran Turismo 7 and RyGTLauncher are completely closed."
    )


def apply_exe_patch(exe_path: Path, bak_path: Path) -> str:
    exe_path = Path(exe_path)
    d = bytearray(exe_path.read_bytes())
    game, st = _identify(d)
    if st == "patched":
        if _extras(d, game, True):
            _write(exe_path, bytes(d))
        return "already_patched"
    if st not in ("vanilla", "patched_older"):
        raise RuntimeError(
            f"Unsupported Gran Turismo 7.exe binary.\n{REQUIREMENT}\nNo files were modified."
        )
    if st == "vanilla" and not Path(bak_path).exists():
        shutil.copy2(exe_path, bak_path)
    pe = _Pe(d)
    old = pe.ours()
    blob_len = len(_section_blob(game, 0))
    if old is not None and old[3] >= blob_len:
        rva = old[2]
        d[old[4]:old[4] + blob_len] = _section_blob(game, rva)
        return _finish_apply(exe_path, d, pe, game, rva)
    if old is not None:
        raise RuntimeError("Unexpected .gt4cc section in Gran Turismo 7.exe. No files were modified.")
    secs = pe.sections()
    sec_align, file_align = struct.unpack_from("<II", d, pe.opt + 32)
    size_of_headers = struct.unpack_from("<I", d, pe.opt + 60)[0]
    if struct.unpack_from("<II", d, pe.opt + 112 + 8 * 4) != (0, 0):
        raise RuntimeError("the exe is signed; refusing to change it")
    new_hdr = pe.sec_table + 40 * len(secs)
    if new_hdr + 40 > size_of_headers or any(d[new_hdr:new_hdr + 40]):
        raise RuntimeError("no room for another section header")
    last = secs[-1]
    rva = _align(last[2] + last[3], sec_align)
    raw_at = _align(max(len(d), last[4] + last[5]), file_align)
    blob = _section_blob(game, rva)
    raw_size = _align(len(blob), file_align)
    d.extend(b"\0" * (raw_at - len(d)))
    d.extend(blob + b"\0" * (raw_size - len(blob)))
    struct.pack_into("<8sIIIIIIHHI", d, new_hdr, SECTION_NAME, len(blob), rva,
                     raw_size, raw_at, 0, 0, 0, 0, SECTION_FLAGS)
    struct.pack_into("<H", d, pe.nsec_at, len(secs) + 1)
    struct.pack_into("<I", d, pe.opt + 56, _align(rva + len(blob), sec_align))  # SizeOfImage
    return _finish_apply(exe_path, d, pe, game, rva)


def _finish_apply(exe_path: Path, d: bytearray, pe: "_Pe", game: str, rva: int) -> str:
    raw, _ = pe.elf0()
    for va, orig, new in _elf_patches(game, rva):
        d[raw + va:raw + va + len(orig)] = new
    _extras(d, game, True)
    if _state(d, game) != "patched":
        raise RuntimeError("Post-patch verification failed")
    _write(exe_path, bytes(d))
    return "patched"


def restore_exe(exe_path: Path, bak_path: Path) -> str:
    exe_path = Path(exe_path)
    bak_path = Path(bak_path)
    d = bytearray(exe_path.read_bytes())
    game, st = _identify(d)
    reverted_extras = game is not None and _extras(d, game, False)
    if st == "vanilla":
        pe = _Pe(d)
        sec = pe.ours()
        if sec is not None and pe.sections()[-1][4] == sec[4]:
            _drop_last_section(d, pe)  # a kept, unused .gt4cc that is now last
            _write(exe_path, bytes(d))
            return "reverted_in_place"
        if reverted_extras:
            _write(exe_path, bytes(d))
            return "reverted_in_place"
        return "already_vanilla"
    # Revert in place when possible: a backup copy would also undo other mods installed since
    # (Instant Gifts appends its own section on 1.73 too).
    if st not in ("patched", "patched_older") and bak_path.exists() and exe_status(bak_path) == "vanilla":
        for _ in range(25):
            try:
                shutil.copy2(bak_path, exe_path)
                return "restored_from_backup"
            except PermissionError:
                time.sleep(0.25)
        raise PermissionError(f"Could not restore {exe_path}. Close Gran Turismo 7 first.")
    if st not in ("patched", "patched_older"):
        raise RuntimeError(f"Cannot restore {exe_path}: no backup found and the exe is not recognised")
    pe = _Pe(d)
    raw, _ = pe.elf0()
    rptr = pe.ours()[4]
    for va, orig, _ in _elf_patches(game, None):
        d[raw + va:raw + va + len(orig)] = orig
    if pe.sections()[-1][4] != rptr:
        # Another mod appended a section after ours: keep ours as unused bytes so theirs stays put.
        _write(exe_path, bytes(d))
        return "reverted_in_place"
    _drop_last_section(d, pe)
    _write(exe_path, bytes(d))
    return "reverted_in_place"


def _drop_last_section(d: bytearray, pe: "_Pe") -> None:
    hdr, _, _, _, rptr, _ = pe.sections()[-1]
    sec_align = struct.unpack_from("<I", d, pe.opt + 32)[0]
    d[hdr:hdr + 40] = b"\0" * 40
    struct.pack_into("<H", d, pe.nsec_at, len(pe.sections()) - 1)
    prev = _Pe(d).sections()[-1]
    struct.pack_into("<I", d, pe.opt + 56, _align(prev[2] + prev[3], sec_align))
    del d[rptr:]


@contextmanager
def temporary_gp_preload_hook(exe_path: Path) -> Iterator[None]:
    """Install the 46-byte gp.gpb preload stub on a vanilla exe, always restoring it."""
    exe_path = Path(exe_path)
    d = bytearray(exe_path.read_bytes())
    game, _ = _identify(d)
    if game is None:
        raise RuntimeError(f"Unsupported Gran Turismo 7.exe binary.\n{REQUIREMENT}")
    g = data(game)["gp_preload"]
    stub = bytes.fromhex(g["stub_hex"])
    orig_call = bytes.fromhex(g["orig_call_hex"])
    new_call = bytes.fromhex(g["new_call_hex"])
    raw, _ = _Pe(d).elf0()
    installed = False
    try:
        with exe_path.open("r+b") as f:
            f.seek(raw + g["call_va"])
            if f.read(len(orig_call)) != orig_call:
                raise RuntimeError(f"Unexpected call bytes at 0x{g['call_va']:x} (expected GT7 v{game}).")
            f.seek(raw + g["cave_va"])
            if f.read(len(stub)) != b"\0" * len(stub):
                raise RuntimeError(f"Code cave at 0x{g['cave_va']:x} is not empty; refusing to apply temporary hook.")
            f.seek(raw + g["cave_va"])
            f.write(stub)
            f.seek(raw + g["call_va"])
            f.write(new_call)
            installed = True
        yield
    finally:
        if installed:
            with exe_path.open("r+b") as f:
                f.seek(raw + g["call_va"])
                f.write(orig_call)
                f.seek(raw + g["cave_va"])
                f.write(b"\0" * len(stub))
