"""GT4's GT Mode map as the picture of GT7's World Map (native/gt4_map.c), made from the player's own GT4 files.

The map is 16 pictures of 360x270 in projects/gtmode/<region>/TopRoot.gpb, a file of GT4's unpacked GT4.VOL. That file
("gpb2") begins with a list of names and places; a picture ("Tex1") has a list of what the PS2 copies to its video memory:
here the pixels, a byte each, and their 256 colours.
"""

from __future__ import annotations

import struct
import zlib

TILE_W, TILE_H, COLUMNS, ROWS = 360, 270, 4, 4
WIDTH, HEIGHT = 2560, 1440  # 16:9 like the screen: the 4:3 map is too wide in it, which showing a part of it undoes


def files(d: bytes) -> dict[bytes, bytes]:
    if d[:4] != b"gpb2":
        raise ValueError("it is no file of GT4's menus")
    files = {}
    for i in range(struct.unpack_from("<I", d, 12)[0]):
        name, at, size, _ = struct.unpack_from("<4I", d, 16 + 16 * i)
        files[d[name:d.index(b"\0", name)]] = d[at:at + size]
    return files


def _tiles(d: bytes) -> list[bytes]:
    named = files(d)
    return [named[b"image/gtmode/map/2005map%d.png" % (i + 1)] for i in range(COLUMNS * ROWS)]


def _tile_rows(t: bytes) -> list[bytes]:
    """Rows of RGB."""
    if t[:4] != b"Tex1":
        raise ValueError("a part of the map is no picture")
    pixels = colours = b""
    for i in range(struct.unpack_from("<H", t, 0x16)[0]):
        at, _, _, fmt, w, h = struct.unpack_from("<IHBBHH", t, 0x58 + 12 * i)
        if (fmt, w, h) == (0x13, TILE_W, TILE_H):
            pixels = t[at:at + w * h]
        elif (fmt, w, h) == (0, 16, 16):
            colours = t[at:at + 1024]
    if len(pixels) != TILE_W * TILE_H or len(colours) != 1024:
        raise ValueError("a part of the map has another format")
    # The PS2 keeps the second and third eight of every 32 colours the other way round.
    order = [i & 0xE7 | (i & 8) << 1 | (i & 16) >> 1 for i in range(256)]
    planes = [pixels.translate(bytes(colours[o * 4 + c] for o in order)) for c in range(3)]
    rgb = bytearray(3 * len(pixels))
    for c in range(3):
        rgb[c::3] = planes[c]
    return [bytes(rgb[y * 3 * TILE_W:(y + 1) * 3 * TILE_W]) for y in range(TILE_H)]


def weights(step: int, count_in: int, count_out: int) -> tuple[int, list[float]]:
    """Catmull-Rom: the first of the four lines, and their weights."""
    place = (step + 0.5) * count_in / count_out - 0.5
    whole = int(place // 1)
    t = place - whole
    return whole - 1, [((-0.5 * t + 1) * t - 0.5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2) * t + 0.5) * t,
                       (0.5 * t - 0.5) * t * t]


def _wider(row: bytes, width: int) -> list[float]:
    """9 pixels become 16: the same 16 sets of weights again and again."""
    r = row[:3] * 2 + row + row[-3:] * 2
    out = [0.0] * (WIDTH * 3)
    for step in range(16):
        first, (a, b, c, d) = weights(step, 9, 16)
        for ch in range(3):
            i = (first + 2) * 3 + ch
            n = width // 9
            p, q, s, t = (r[i + 3 * k::27][:n] for k in range(4))
            out[step * 3 + ch::48] = [a * e + b * f + c * g + d * h for e, f, g, h in zip(p, q, s, t)]
    return out


def png(width: int, height: int, pixels: bytes) -> bytes:
    """pixels: packed already, RGBA."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", pixels) + chunk(b"IEND", b""))


def make_png(top_root: bytes) -> bytes:
    rows: list[bytes] = []
    tiles = [_tile_rows(t) for t in _tiles(top_root)]
    for y in range(ROWS):
        rows += [b"".join(parts) for parts in zip(*tiles[y * COLUMNS:(y + 1) * COLUMNS])]
    width, height = TILE_W * COLUMNS, TILE_H * ROWS
    assert (width * 16, HEIGHT) == (WIDTH * 9, 1440)
    wide = [_wider(r, width) for r in rows]
    z = zlib.compressobj(6)
    data = []
    clip = bytes([0] * 256 + list(range(256)) + [255] * 256)  # the curve goes a little over both ends
    for y in range(HEIGHT):
        first, (a, b, c, d) = weights(y, height, HEIGHT)
        p, q, r, s = (wide[min(max(first + k, 0), height - 1)] for k in range(4))
        a0 = 256.5
        rgb = bytes([clip[int(a * e + b * f + c * g + d * h + a0)] for e, f, g, h in zip(p, q, r, s)])
        line = bytearray(b"\xff" * (WIDTH * 4))  # with an alpha channel, like the game's own
        for ch in range(3):
            line[ch::4] = rgb[ch::3]
        data.append(z.compress(b"\0" + bytes(line)))
    data.append(z.flush())
    return png(WIDTH, HEIGHT, b"".join(data))
