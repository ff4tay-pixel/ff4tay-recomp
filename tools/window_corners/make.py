"""Draw the corners of the game's windows at 16 times their size, as textures/windows/8x8_9_2b6df40c68da7d98.tga.

Usage:  python -I tools/window_corners/make.py [preview.png]
0x800438AC draws the sides of a window as lines (three bands, 2 units each: F8F8F8, C8C8C8, 202020), but each corner is a
quarter of an 8x8 texture, 4x4 texels enlarged to 8x8 units. Here a corner is an arc of radius 8 with the same three bands,
so it meets the lines exactly. The light comes from the top left: the white band is outside on the top and the left, and
inside on the bottom and the right, and it crosses the border along the other two corners.
The preview has a window with the original corners (left) and with these (right), as at resolution 2, enlarged 4 times;
it needs the original in build/textures_dump.
"""
import math
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAME = '8x8_9_2b6df40c68da7d98.tga'
SIDE, SAMPLES = 128, 6  # Pixels of the picture; samples across each one.
WHITE, GRAY, DARK = 0xF8, 0xC8, 0x20
OUTER, INNER = 8.0, 2.0  # Units from the center of the arc; inside, the game's own line and background show.


def band(x, y):
    """The gray at a point of the 16x16 units of the four corners, and if the border covers it."""
    dx, dy = x - 8, y - 8
    r = math.hypot(dx, dy)
    across = min(1.0, max(-1.0, 1 - 2 * (r - INNER) / (OUTER - INNER)))  # -1 outside, 1 inside.
    if (dx < 0) == (dy < 0):
        light = -2 / 3 if dx < 0 else 2 / 3
    else:  # From the lit side (top or left) to the dark one.
        lit, unlit = (abs(dy), abs(dx)) if dy < 0 else (abs(dx), abs(dy))
        t = math.atan2(unlit, lit) / (math.pi / 2)
        light = -2 / 3 + 4 / 3 * t * t * (3 - 2 * t)
    away = abs(across - light)
    return WHITE if away <= 1 / 3 else GRAY if away <= 1 else DARK, INNER <= r <= OUTER


def picture():
    out = bytearray()
    for j in range(SIDE):
        for i in range(SIDE):
            grays = [band((i + (a + .5) / SAMPLES) * 16 / SIDE, (j + (b + .5) / SAMPLES) * 16 / SIDE) for a in range(SAMPLES) for b in range(SAMPLES)]
            covered = [g for g, inside in grays if inside]
            used = covered or [g for g, _ in grays]  # Clear pixels keep the color beside them, so that no edge is tinted.
            gray = round(sum(used) / len(used))
            out += bytes((gray, gray, gray, round(255 * len(covered) / len(grays))))
    return out


def tga(side, pixels):
    return struct.pack('<3B5x4H2B', 0, 0, 2, 0, 0, side, side, 32, 0x28) + pixels


def window(side, pixels, scale=2, w=60, h=40):
    """A window as the game draws it, on a gray ground: rows of RGB."""
    def color(n):
        return (n, n, n)
    rows = [[(90, 110, 80)] * ((w + 8) * scale) for _ in range((h + 8) * scale)]

    def fill(x, y, fw, fh, c):
        for j in range(int(y * scale), int((y + fh) * scale)):
            for i in range(int(x * scale), int((x + fw) * scale)):
                rows[j + 4 * scale][i + 4 * scale] = c
    for y in range(4, h - 4):
        t = (y - 4) / (h - 8)
        fill(4, y, w - 8, 1, tuple(round(a + (b - a) * t) for a, b in ((0x41, 0x1B), (0x41, 0x1B), (0xD7, 0x57))))
    for i in range(6):
        c = color((WHITE, GRAY, DARK)[i // 2])
        fill(8, i, w - 16, 1, c), fill(8, h - 6 + i, w - 16, 1, c), fill(i, 8, 1, h - 16, c), fill(w - 6 + i, 8, 1, h - 16, c)
    line = (0x25, 0x25, 0x77)
    for a in (6, 7):
        fill(a, a, w - 2 * a, 1, line), fill(a, h - a - 1, w - 2 * a, 1, line), fill(a, a, 1, h - 2 * a, line), fill(w - a - 1, a, 1, h - 2 * a, line)
    n = 16 * scale
    for j in range(n):
        for i in range(n):
            u0, u1, v0, v1 = i * side // n, max(i * side // n + 1, (i + 1) * side // n), j * side // n, max(j * side // n + 1, (j + 1) * side // n)
            some = [pixels[(v * side + u) * 4:(v * side + u) * 4 + 4] for v in range(v0, v1) for u in range(u0, u1)]
            b, g, r, a = (sum(p[k] for p in some) / len(some) for k in range(4))
            x = i + 4 * scale + (w * scale - n if i >= n // 2 else 0)
            y = j + 4 * scale + (h * scale - n if j >= n // 2 else 0)
            rows[y][x] = tuple(round(o + (c - o) * a / 255) for o, c in zip(rows[y][x], (r, g, b)))
    return rows


def png(path, rows, zoom=4):
    raw = b''.join((b'\0' + b''.join(bytes(p) * zoom for p in row)) * zoom for row in rows)

    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', len(rows[0]) * zoom, len(rows) * zoom, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


new = picture()
target = os.path.join(ROOT, 'textures', 'windows', NAME)
os.makedirs(os.path.dirname(target), exist_ok=True)
with open(target, 'wb') as f:
    f.write(tga(SIDE, new))
print(target)
if len(sys.argv) > 1:
    with open(os.path.join(ROOT, 'build', 'textures_dump', NAME), 'rb') as f:
        old = f.read()[18:]
    png(sys.argv[1], [a + b for a, b in zip(window(8, old), window(SIDE, new))])
    print(sys.argv[1])
