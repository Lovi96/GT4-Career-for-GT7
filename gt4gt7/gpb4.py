"""GT7 GPB4 ('4bpg') archive reader and writer.

Format verified against GT7 v1.71 PDISTD::Gpb::relocate (0x3184fd0) and
PDISTD::Gpb::initialize (0x3185510):
  - Header (32 bytes):
      0x00: char[4]  "4bpg"
      0x04: uint32   flags (0)
      0x08: uint64   base_addr (0 on disk; set to RAM addr in-place on load)
      0x10: uint32   entry_count
      0x14: uint32[3] reserved (0, 0, 0)
  - Entry table (entry_count * 32 bytes at 0x20, sorted by ASCII key for bsearch):
      0x00: uint64   name_offset (from start of file)
      0x08: uint64   data_offset (from start of file)
      0x10: uint64   reserved (zeroed by relocate)
      0x18: uint64   data_size
  - Name pool: NUL-terminated ASCII keys
  - Data payloads: 16-byte aligned raw blobs
"""

from __future__ import annotations

import struct

GPB4_MAGIC = b"4bpg"
HEADER_SIZE = 32
ENTRY_SIZE = 32


def _align(n: int, boundary: int = 16) -> int:
    return (n + boundary - 1) & ~(boundary - 1)


def pack_gpb4(entries: dict[str, bytes] | list[tuple[str, bytes]], flags: int = 0) -> bytes:
    """Pack {name: payload} into a valid unrelocated GPB4 ('4bpg') archive."""
    items = list(entries.items()) if isinstance(entries, dict) else list(entries)
    # Must be strictly sorted by ASCII/UTF-8 byte order for GT7's bsearch + strcmp!
    items.sort(key=lambda kv: kv[0].encode("utf-8"))

    count = len(items)
    names_start = HEADER_SIZE + count * ENTRY_SIZE

    name_offsets: list[int] = []
    name_blob = bytearray()
    for name, _ in items:
        name_offsets.append(names_start + len(name_blob))
        name_blob.extend(name.encode("utf-8"))
        name_blob.append(0)

    # PDISTD::Gpb::loadFile (0x3185030) reads header+0x1c bytes first (header+table+names),
    # then streams each entry's payload sequentially in 128-byte-aligned chunks!
    # Using 128-byte alignment for data_start and each payload satisfies BOTH Gpb::loadFile
    # AND DMSCache::impl::loadGpb (which loads the whole file at once and uses data_offset).
    data_start = _align(names_start + len(name_blob), 128)
    data_offsets: list[int] = []
    data_blob = bytearray()
    for _, payload in items:
        data_offsets.append(data_start + len(data_blob))
        data_blob.extend(payload)
        pad = _align(len(data_blob), 128) - len(data_blob)
        if pad:
            data_blob.extend(b"\x00" * pad)

    out = bytearray()
    out.extend(struct.pack("<4sIQIIII", GPB4_MAGIC, flags, 0, count, 0, 0, data_start))
    for i, (_, payload) in enumerate(items):
        out.extend(struct.pack("<4Q", name_offsets[i], data_offsets[i], 0, len(payload)))
    out.extend(name_blob)
    if len(out) < data_start:
        out.extend(b"\x00" * (data_start - len(out)))
    out.extend(data_blob)
    return bytes(out)


def unpack_gpb4(blob: bytes) -> dict[str, bytes]:
    """Unpack an unrelocated GPB4 ('4bpg') archive into {name: payload}."""
    if len(blob) < HEADER_SIZE or blob[:4] != GPB4_MAGIC:
        raise ValueError("Not a GPB4 ('4bpg') archive")
    magic, flags, base_addr, count = struct.unpack_from("<4sIQI", blob, 0)
    if base_addr != 0:
        raise ValueError(f"Expected unrelocated GPB4 (base_addr=0), got {hex(base_addr)}")
    out: dict[str, bytes] = {}
    for i in range(count):
        n_off, d_off, _, d_size = struct.unpack_from("<4Q", blob, HEADER_SIZE + i * ENTRY_SIZE)
        nul = blob.index(b"\x00", n_off)
        name = blob[n_off:nul].decode("utf-8")
        out[name] = blob[d_off : d_off + d_size]
    return out
