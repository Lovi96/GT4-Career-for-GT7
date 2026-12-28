"""Adds our own code to "Gran Turismo 7.exe" and takes it out again.

Each converter has a data file per version of the game, with its code and the hooks into it, and its own section of the
exe. It changes nothing but the hooks' bytes, all checked before, so the converters, GT4 Career and other mods can be
installed and removed in any order.

Data file: "section" (its name), "game" (version), "hex" (the code), "size" (in memory, with the zeros behind the code),
"symbols" (name: offset), "fixups" ([field, next instruction, target], for calls into the game) and "hooks" (va, orig_hex,
op, sym: a call or jump to the symbol). Offsets count from the section's start; va and targets are .elf0 addresses.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import time

SECTION_FLAGS = 0xE0000020  # code | execute | read | write
ELF0_RVA = 0x10000  # .elf0 address = PE RVA - 0x10000
SPARE = 0x1000  # room in the file for a later version's code, so that it can stay in its section


def _align(v: int, a: int) -> int:
    return (v + a - 1) // a * a


class _Pe:
    def __init__(self, d: bytearray):
        if d[:2] != b"MZ":
            raise RuntimeError("Gran Turismo 7.exe is not a Windows program.")
        self.d = d
        self.pe = struct.unpack_from("<I", d, 0x3C)[0]
        self.count_at = self.pe + 6
        self.opt = self.pe + 24
        self.table = self.opt + struct.unpack_from("<H", d, self.pe + 20)[0]
        self.sec_align, self.file_align = struct.unpack_from("<II", d, self.opt + 32)

    def sections(self) -> list[tuple[int, bytes, int, int, int, int]]:
        """(header's place, name, address, size, place in the file, size in the file)"""
        out = []
        for i in range(struct.unpack_from("<H", self.d, self.count_at)[0]):
            o = self.table + 40 * i
            size, rva, raw, at = struct.unpack_from("<IIII", self.d, o + 8)
            out.append((o, bytes(self.d[o:o + 8]).rstrip(b"\0"), rva, size, at, raw))
        return out

    def find(self, name: bytes):
        return next((s for s in self.sections() if s[1] == name), None)

    def end(self) -> None:
        """SizeOfImage after a change of the sections."""
        last = self.sections()[-1]
        struct.pack_into("<I", self.d, self.opt + 56, _align(last[2] + last[3], self.sec_align))

    def drop_last(self) -> None:
        o, *_, at, _ = self.sections()[-1]
        self.d[o:o + 40] = b"\0" * 40
        struct.pack_into("<H", self.d, self.count_at, len(self.sections()) - 1)
        self.end()
        del self.d[at:]

    def add(self, name: bytes, size: int, raw: int) -> int:
        """A new section at the end; returns its place in the file."""
        secs = self.sections()
        o = self.table + 40 * len(secs)
        headers = struct.unpack_from("<I", self.d, self.opt + 60)[0]
        if o + 40 > headers or any(self.d[o:o + 40]):
            raise RuntimeError("Gran Turismo 7.exe has no room for another mod's code. Remove another mod first.")
        if struct.unpack_from("<II", self.d, self.opt + 112 + 8 * 4) != (0, 0):
            raise RuntimeError("Gran Turismo 7.exe is signed and can't be changed.")
        last = secs[-1]
        at = _align(max(len(self.d), last[4] + last[5]), self.file_align)
        raw = _align(raw, self.file_align)
        self.d.extend(b"\0" * (at + raw - len(self.d)))
        struct.pack_into("<8sIIIIIIHHI", self.d, o, name, max(size, raw), _align(last[2] + last[3], self.sec_align), raw, at,
                         0, 0, 0, 0, SECTION_FLAGS)
        struct.pack_into("<H", self.d, self.count_at, len(secs) + 1)
        self.end()
        return at


class ExeMod:
    def __init__(self, *data_files: Path):
        self.games = [json.loads(Path(f).read_text(encoding="utf-8")) for f in data_files]
        self.j = self.games[0]  # that of the exe's version, once _state() has seen it
        self.name = self.j["section"].encode()

    def _hooks(self, rva: int) -> list[tuple[int, bytes, bytes]]:
        """(.elf0 address, the game's bytes, ours) for our section at `rva`."""
        out = []
        for h in self.j["hooks"]:
            orig = bytes.fromhex(h["orig_hex"])
            rel = rva - ELF0_RVA + self.j["symbols"][h["sym"]] - (h["va"] + 5)
            out.append((h["va"], orig, bytes.fromhex(h["op"]) + struct.pack("<i", rel) + b"\x90" * (len(orig) - 5)))
        return out

    def _code(self, rva: int) -> bytes:
        code = bytearray.fromhex(self.j["hex"])
        for field, nxt, target in self.j["fixups"]:
            struct.pack_into("<i", code, field, target - (rva - ELF0_RVA + nxt))
        return bytes(code)

    def _state(self, d: bytearray) -> str:
        for self.j in self.games:
            if (state := self._state_of(d)) != "unsupported":
                break
        return state

    def _state_of(self, d: bytearray) -> str:
        pe = _Pe(d)
        elf0 = pe.find(b".elf0")
        if elf0 is None:
            return "unsupported"
        own = pe.find(self.name)
        hooks = self._hooks(own[2] if own else 0)
        now = [bytes(d[elf0[4] + va:elf0[4] + va + len(orig)]) for va, orig, _ in hooks]
        if all(n == orig for n, (_, orig, _) in zip(now, hooks)):
            return "none"
        if own and all(n == ours for n, (_, _, ours) in zip(now, hooks)):
            code = self._code(own[2])
            return "installed" if bytes(d[own[4]:own[4] + len(code)]) == code else "older"
        for n, (va, orig, ours) in zip(now, hooks):
            into = va + 5 + struct.unpack_from("<i", n, 1)[0] + ELF0_RVA
            if n != orig and not (n[0] == ours[0] and n[5:] == ours[5:] and own and own[2] <= into < own[2] + own[3]):
                return "unsupported"
        return "older"

    def state(self, exe: Path) -> str:
        """"none", "installed", "older" (an earlier version of this mod is in it) or "unsupported"."""
        return self._state(bytearray(Path(exe).read_bytes()))

    def _checked(self, exe: Path) -> tuple[bytearray, str]:
        d = bytearray(Path(exe).read_bytes())
        state = self._state(d)
        if state == "unsupported":
            raise RuntimeError(f"This needs GT7 {' or '.join(j['game'] for j in self.games)}, set up by RyGT. Your Gran Turismo 7.exe "
                               "is another version, or another mod has changed the same places in it.\nNothing was changed in it.")
        return d, state

    def install(self, exe: Path) -> bool:
        """False when it was in the exe already."""
        d, state = self._checked(exe)
        if state == "installed":
            return False
        pe = _Pe(d)
        code = bytes.fromhex(self.j["hex"])
        own = pe.find(self.name)
        if own and (own[5] < len(code) or own[3] < self.j["size"]):  # an older version's, too small now
            if pe.sections()[-1][0] == own[0]:
                pe.drop_last()
            else:  # another mod's section comes after it: it stays, unused
                struct.pack_into("8s", d, own[0], b".gt4old")
            own = None
        if own is None:
            pe.add(self.name, self.j["size"], len(code) + SPARE)
            own = pe.find(self.name)
        d[own[4]:own[4] + own[5]] = self._code(own[2]).ljust(own[5], b"\0")
        self._put(d, pe, own[2], True)
        if self._state(d) != "installed":
            raise RuntimeError("The changed exe did not pass the check. Nothing was changed.")
        _write(exe, d)
        return True

    def remove(self, exe: Path) -> bool:
        """False when it was not in the exe."""
        d, state = self._checked(exe)
        pe = _Pe(d)
        last = pe.sections()[-1][1] == self.name
        if state == "none" and not last:
            return False
        self._put(d, pe, 0, False)
        if last:
            pe.drop_last()  # otherwise it stays, unused, so that the section behind it keeps its place
        _write(exe, d)
        return state != "none"

    def _put(self, d: bytearray, pe: _Pe, rva: int, ours: bool) -> None:
        base = pe.find(b".elf0")[4]
        for va, orig, new in self._hooks(rva):
            d[base + va:base + va + len(orig)] = new if ours else orig


def _write(exe: Path, d: bytes) -> None:
    exe = Path(exe)
    tmp = exe.with_name(exe.name + ".gt4.tmp")
    tmp.write_bytes(d)
    for _ in range(25):
        try:
            os.replace(tmp, exe)
            return
        except PermissionError:
            time.sleep(0.25)
    tmp.unlink(missing_ok=True)
    raise RuntimeError(f"{exe} can't be changed. Close Gran Turismo 7 and the RyGT launcher first.")
