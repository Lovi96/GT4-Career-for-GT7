"""Byte-exact parser and editor for GT7 offline gt7save.bin (CUSA24769 v1.71)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import shutil
import struct

from .paths import RygtPaths, default_rygt_root

DEFAULT_RYGT_ROOT = default_rygt_root()
DEFAULT_SAVE_PATH = RygtPaths.from_root(DEFAULT_RYGT_ROOT).save_bin

# PROGRESS payload offsets (relative to section payload start)
PROG_FACILITY_STATE_OFF = 0x02E  # 32 x i32be (-1=locked, 1=intro, 2=unlocked)
PROG_FACILITY_FLAG_OFF = 0x0AE   # 32 x i32be (1=locked/hidden, 0=unlocked)
PROG_FACILITY_COUNT = 32
PROG_PHASE_OFF = 0x14E           # u32be story/tutorial phase
PROG_CREDITS_OFF = 0x152         # u32be credits balance

# GARAGE payload offsets
GARAGE_HEADER_SIZE = 0x60        # 96-byte header
GARAGE_CAR_STRIDE = 0x200        # 512 bytes per car entry

# EVTRECIV payload offsets
EVTRECIV_HEADER_SIZE = 0x40      # 64-byte header
EVTRECIV_ENTRY_STRIDE = 0x60     # 96 bytes per completed event record


@dataclass
class SaveSection:
    index: int
    flag: int
    unk2: int
    name_raw: bytes  # exact 32 bytes preserved for byte-identical round-trip
    payload: bytearray

    @property
    def name(self) -> str:
        return self.name_raw.split(b"\x00", 1)[0].decode("ascii", "replace")


@dataclass
class EventRecord:
    slot_index: int
    event_id: int
    rank_or_state: int


class GT7Save:
    """In-memory representation of gt7save.bin with exact round-trip serialization."""

    def __init__(self, sections: list[SaveSection], trailing: bytes = b"") -> None:
        self.sections = sections
        self.trailing = trailing
        self._by_name = {s.name: s for s in sections}

    @classmethod
    def load(cls, path: Path = DEFAULT_SAVE_PATH) -> "GT7Save":
        data = Path(path).read_bytes()
        pos = 0
        sections: list[SaveSection] = []
        while pos + 56 <= len(data):
            idx, flag, plen, unk2 = struct.unpack_from("<QIIQ", data, pos)
            name_raw = data[pos + 24 : pos + 56]
            end = pos + 56 + plen
            if end > len(data):
                raise ValueError(
                    f"Truncated section {name_raw!r} at 0x{pos:x}: need {plen}B"
                )
            sections.append(
                SaveSection(idx, flag, unk2, name_raw, bytearray(data[pos + 56 : end]))
            )
            pos = end
        return cls(sections, data[pos:])

    def to_bytes(self) -> bytes:
        out = bytearray()
        for s in self.sections:
            out.extend(struct.pack("<QIIQ", s.index, s.flag, len(s.payload), s.unk2))
            out.extend(s.name_raw)
            out.extend(s.payload)
        out.extend(self.trailing)
        return bytes(out)

    def write(self, path: Path = DEFAULT_SAVE_PATH, backup: bool = True) -> Path | None:
        path = Path(path)
        bak_path = None
        if backup and path.exists():
            ts = datetime.now().strftime("%Y%m%d-%H%M%S")
            bak_dir = path.parent / "gt4_backups"
            bak_dir.mkdir(exist_ok=True)
            bak_path = bak_dir / f"gt7save-{ts}.bin"
            shutil.copy2(path, bak_path)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(self.to_bytes())
        tmp.replace(path)
        return bak_path

    def section(self, name: str) -> SaveSection:
        if name not in self._by_name:
            raise KeyError(f"Section {name!r} not found in save")
        return self._by_name[name]

    # --- PROGRESS helpers ---

    def get_credits(self) -> int:
        p = self.section("PROGRESS").payload
        return struct.unpack_from(">I", p, PROG_CREDITS_OFF)[0]

    def set_credits(self, credits: int) -> None:
        if not (0 <= credits <= 100_000_000):
            raise ValueError(f"Invalid credits value: {credits}")
        p = self.section("PROGRESS").payload
        struct.pack_into(">I", p, PROG_CREDITS_OFF, credits)

    def add_credits(self, delta: int) -> int:
        new_val = max(0, min(100_000_000, self.get_credits() + delta))
        self.set_credits(new_val)
        return new_val

    def get_phase(self) -> int:
        p = self.section("PROGRESS").payload
        return struct.unpack_from(">I", p, PROG_PHASE_OFF)[0]

    def unlock_all_pavilions(self) -> None:
        p = self.section("PROGRESS").payload
        for i in range(PROG_FACILITY_COUNT):
            struct.pack_into(">i", p, PROG_FACILITY_STATE_OFF + i * 4, 2)
            struct.pack_into(">i", p, PROG_FACILITY_FLAG_OFF + i * 4, 0)

    def count_unlocked_pavilions(self) -> int:
        p = self.section("PROGRESS").payload
        return sum(
            1
            for i in range(PROG_FACILITY_COUNT)
            if struct.unpack_from(">i", p, PROG_FACILITY_STATE_OFF + i * 4)[0] >= 1
        )

    # --- GARAGE helpers ---

    def get_garage_count(self) -> int:
        g = self.section("GARAGE").payload
        if len(g) < GARAGE_HEADER_SIZE + 2:
            return 0
        return struct.unpack_from(">H", g, GARAGE_HEADER_SIZE)[0]

    def get_garage_slot_ids(self) -> list[int]:
        g = self.section("GARAGE").payload
        count = self.get_garage_count()
        return [
            struct.unpack_from(">H", g, GARAGE_HEADER_SIZE + 2 + i * 2)[0]
            for i in range(count)
        ]

    # --- EVTRECIV helpers ---

    def get_event_records(self) -> list[EventRecord]:
        e = self.section("EVTRECIV").payload
        if len(e) < EVTRECIV_HEADER_SIZE + 2:
            return []
        count = struct.unpack_from(">H", e, EVTRECIV_HEADER_SIZE)[0]
        indices = [
            struct.unpack_from(">H", e, EVTRECIV_HEADER_SIZE + 2 + i * 2)[0]
            for i in range(count)
        ]
        entries_base = EVTRECIV_HEADER_SIZE + 2 + count * 2
        records: list[EventRecord] = []
        for i, slot_idx in enumerate(indices):
            off = entries_base + i * EVTRECIV_ENTRY_STRIDE
            if off + EVTRECIV_ENTRY_STRIDE > len(e):
                break
            entry = e[off : off + EVTRECIV_ENTRY_STRIDE]
            # +0x2e: state/rank byte, +0x2f..+0x36: u64be event_id
            rank_state = entry[0x2E]
            event_id = struct.unpack_from(">Q", entry, 0x2F)[0]
            records.append(EventRecord(slot_idx, event_id, rank_state))
        return records

    def summary(self) -> dict:
        return {
            "sections": len(self.sections),
            "size_bytes": len(self.to_bytes()),
            "credits": self.get_credits(),
            "phase": self.get_phase(),
            "unlocked_pavilions": self.count_unlocked_pavilions(),
            "garage_cars": self.get_garage_count(),
            "garage_slot_ids": self.get_garage_slot_ids(),
            "completed_events": [
                {"slot": r.slot_index, "event_id": r.event_id, "state": r.rank_or_state}
                for r in self.get_event_records()
            ],
        }
