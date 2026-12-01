"""Generate a 128x128 SI Beads Manager icon (dependency-free PNG writer).

Draws a small phosphor-green DAG (one top bead branching to two) on a deep-space
background. Uses only the standard library (zlib + struct) so it runs anywhere.
Run once:  python tools/make_icon.py
"""

from __future__ import annotations

import math
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "icon.png")
W = H = 128
BG = (4, 6, 10)
GREEN = (77, 255, 166)


def make() -> bytes:
    img = [[BG] * W for _ in range(H)]

    def setpx(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            img[y][x] = c

    def blend(x, y, c, a):
        if 0 <= x < W and 0 <= y < H:
            r = img[y][x]
            setpx(x, y, (
                int(c[0] * a + r[0] * (1 - a)),
                int(c[1] * a + r[1] * (1 - a)),
                int(c[2] * a + r[2] * (1 - a)),
            ))

    def circle(cx, cy, r, c):
        for y in range(int(cy - r - 2), int(cy + r + 3)):
            for x in range(int(cx - r - 2), int(cx + r + 3)):
                d = math.hypot(x - cx, y - cy)
                if d <= r:
                    setpx(x, y, c)
                elif d <= r + 1.5:
                    blend(x, y, c, 0.5)

    def line(x0, y0, x1, y1, c, w=1):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) * 2 + 1
        for i in range(steps + 1):
            t = i / steps
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            for dx in (-w, 0, w):
                for dy in (-w, 0, w):
                    setpx(int(x) + dx, int(y) + dy, c)

    top = (64, 42)
    bl = (40, 90)
    br = (88, 90)
    line(*top, *bl, GREEN, 1)
    line(*top, *br, GREEN, 1)
    circle(*top, 11, GREEN)
    circle(*bl, 11, GREEN)
    circle(*br, 11, GREEN)

    def chunk(tag: bytes, data: bytes) -> bytes:
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    raw = bytearray()
    for row in img:
        raw.append(0)  # filter type 0
        for r, g, b in row:
            raw += bytes((r, g, b))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    return png


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as fh:
        fh.write(make())
    print(f"wrote {OUT}")
