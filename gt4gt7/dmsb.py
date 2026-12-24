"""GT7 .dmsb binary table reader, editor, and serializer.

Format verified against GT7 v1.71 per-table DMS relocation setters (0x23f2e10..0x2406xxx):
  - Header (32 bytes):
      0x00: char[4]  "dmsb"
      0x04: uint32   version (1)
      0x08: uint32   row_count
      0x0c: uint32   reserved / flags
      0x10: uint64   rows_offset (relative to start of file; usually 0x20)
      0x18: uint64   string_pool_offset (relative to start of file; 0 if no strings)
  - Rows: row_count * row_size bytes at rows_offset.
    Each string field (listed in str_offsets) is a uint64 offset relative to string_pool_offset.
  - String pool: NUL-terminated UTF-8 strings starting at string_pool_offset.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import struct

DMSB_MAGIC = b"dmsb"
DMS_GPB_PREFIX = "/dmsdata/1e683cc48de38d7cea055f5801c54a505170ff28607b3cf81cd24e29b5254ea0/"
DMS_GPB_RELPATH = "dmsdata/1e683cc48de38d7cea055f5801c54a505170ff28607b3cf81cd24e29b5254ea0.gpb"


def dms_gpb_prefix(dms_dir: Path) -> str:
    """Archive prefix of the game the vanilla tables were extracted from (1.71 caches have no dms_hash)."""
    m = json.loads((Path(dms_dir) / "_manifest.json").read_text(encoding="utf-8"))
    return f"/dmsdata/{m['dms_hash']}/" if m.get("dms_hash") else DMS_GPB_PREFIX


@dataclass
class DmsbTable:
    name: str
    row_size: int
    str_offsets: list[int]
    version: int = 1
    reserved: int = 0
    rows_offset: int = 0x20
    has_string_pool: bool = False
    rows: list[bytearray] = field(default_factory=list)
    strings: list[dict[int, str]] = field(default_factory=list)

    @classmethod
    def from_bytes(cls, name: str, data: bytes, row_size: int, str_offsets: list[int]) -> "DmsbTable":
        if len(data) < 0x20 or data[:4] != DMSB_MAGIC:
            raise ValueError(f"{name}: invalid DMSB header")
        magic, ver, nrows, reserved, roff, soff = struct.unpack_from("<4sIIIQQ", data, 0)
        rows: list[bytearray] = []
        strings: list[dict[int, str]] = []
        for r in range(nrows):
            start = roff + r * row_size
            buf = bytearray(data[start : start + row_size])
            smap: dict[int, str] = {}
            if soff:
                for so in str_offsets:
                    rel = struct.unpack_from("<Q", buf, so)[0]
                    abs_off = soff + rel
                    nul = data.find(b"\x00", abs_off)
                    if nul == -1:
                        nul = len(data)
                    smap[so] = data[abs_off:nul].decode("utf-8", "replace")
            rows.append(buf)
            strings.append(smap)
        return cls(
            name=name,
            row_size=row_size,
            str_offsets=list(str_offsets),
            version=ver,
            reserved=reserved,
            rows_offset=roff,
            has_string_pool=bool(soff),
            rows=rows,
            strings=strings,
        )

    def get_i32(self, row_idx: int, off: int) -> int:
        return struct.unpack_from("<i", self.rows[row_idx], off)[0]

    def set_i32(self, row_idx: int, off: int, val: int) -> None:
        struct.pack_into("<i", self.rows[row_idx], off, val)

    def get_u32(self, row_idx: int, off: int) -> int:
        return struct.unpack_from("<I", self.rows[row_idx], off)[0]

    def set_u32(self, row_idx: int, off: int, val: int) -> None:
        struct.pack_into("<I", self.rows[row_idx], off, val)

    def get_f32(self, row_idx: int, off: int) -> float:
        return struct.unpack_from("<f", self.rows[row_idx], off)[0]

    def set_f32(self, row_idx: int, off: int, val: float) -> None:
        struct.pack_into("<f", self.rows[row_idx], off, val)

    def get_str(self, row_idx: int, off: int) -> str:
        return self.strings[row_idx].get(off, "")

    def set_str(self, row_idx: int, off: int, val: str) -> None:
        if off not in self.str_offsets:
            raise ValueError(f"{self.name}: offset {hex(off)} is not a string field")
        self.has_string_pool = True
        self.strings[row_idx][off] = val

    def to_bytes(self) -> bytes:
        nrows = len(self.rows)
        roff = max(self.rows_offset, 0x20)
        rows_bytes_len = nrows * self.row_size
        str_pool = bytearray()
        str_index: dict[str, int] = {}

        patched_rows = [bytearray(r) for r in self.rows]
        if self.has_string_pool:
            # Put empty string at offset 0 for neatness
            str_pool.append(0)
            str_index[""] = 0
            for r_idx, smap in enumerate(self.strings):
                for so in self.str_offsets:
                    s = smap.get(so, "")
                    if s not in str_index:
                        str_index[s] = len(str_pool)
                        str_pool.extend(s.encode("utf-8"))
                        str_pool.append(0)
                    struct.pack_into("<Q", patched_rows[r_idx], so, str_index[s])
            soff = roff + rows_bytes_len
        else:
            soff = 0

        out = bytearray()
        out.extend(struct.pack("<4sIIIQQ", DMSB_MAGIC, self.version, nrows, self.reserved, roff, soff))
        if len(out) < roff:
            out.extend(b"\x00" * (roff - len(out)))
        for pr in patched_rows:
            out.extend(pr)
        if soff:
            out.extend(str_pool)
        return bytes(out)


def load_dms_dir(dms_dir: Path) -> tuple[dict[str, dict], dict[str, bytes]]:
    """Load manifest metadata and raw bytes for all dumped .dmsb tables."""
    manifest = json.loads((dms_dir / "_manifest.json").read_text(encoding="utf-8"))
    meta = {t["name"]: t for t in manifest["tables"] if t and t.get("status") == "ok"}
    raw = {name: (dms_dir / name).read_bytes() for name in meta}
    return meta, raw
