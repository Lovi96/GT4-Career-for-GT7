"""GT4's cursor as pictures for GT7's (native/gt4_cursor.c), made from the player's own GT4 files.

The pictures are 32x32 in projects/cursor/<region>/CursorRoot.gpb, with 16 colours and half a byte for each pixel. They are
made larger here, so that they are smooth on a large screen.
"""

from __future__ import annotations

import struct
import zlib

from .map_picture import files, png, weights

SIZE, LARGER = 32, 4


def _pixels(t: bytes) -> list[list[tuple[float, ...]]]:
    """Rows of (red, green, blue, alpha), the colours times the alpha."""
    pixels = colours = b""
    if t[:4] != b"Tex1":
        raise ValueError("the cursor is no picture")
    for i in range(struct.unpack_from("<H", t, 0x16)[0]):
        at, _, _, fmt, w, h = struct.unpack_from("<IHBBHH", t, 0x58 + 12 * i)
        if (fmt, w, h) == (0x14, SIZE, SIZE):
            pixels = t[at:at + w * h // 2]
        elif (fmt, w, h) == (0, 8, 2):
            colours = t[at:at + 64]
    if len(pixels) != SIZE * SIZE // 2 or len(colours) != 64:
        raise ValueError("the cursor has another format")
    table = []
    for r, g, b, a in struct.iter_unpack("4B", colours):
        alpha = min(a / 128, 1)  # 128 is full on the PS2
        table.append((r * alpha, g * alpha, b * alpha, alpha))
    flat = [table[n] for byte in pixels for n in (byte & 15, byte >> 4)]
    return [flat[y * SIZE:(y + 1) * SIZE] for y in range(SIZE)]


def _taller(rows: list[list[tuple[float, ...]]]) -> list[list[tuple[float, ...]]]:
    out = []
    for y in range(SIZE * LARGER):
        first, w = weights(y, SIZE, SIZE * LARGER)
        four = [rows[min(max(first + k, 0), SIZE - 1)] for k in range(4)]
        out.append([tuple(sum(f * v for f, v in zip(w, values)) for values in zip(*pixel)) for pixel in zip(*four)])
    return out


def make_cursors(cursor_root: bytes, names: tuple[str, ...]) -> dict[str, bytes]:
    """The PNG of image/cursor/<name>.png for each name."""
    named = files(cursor_root)
    out = {}
    for name in names:
        rows = _taller(_pixels(named[f"image/cursor/{name}.png".encode()]))
        rows = list(zip(*_taller(list(zip(*rows)))))  # the same the other way
        data = bytearray()
        for row in rows:
            data.append(0)
            for r, g, b, a in row:
                a = min(max(a, 0), 1)
                data += bytes(min(max(int(c / a + 0.5), 0), 255) if a > 1 / 510 else 0 for c in (r, g, b)) + bytes([int(a * 255 + 0.5)])
        out[name] = png(SIZE * LARGER, SIZE * LARGER, zlib.compress(bytes(data), 9))
    return out
