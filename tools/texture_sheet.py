"""Put the textures of a dump (WII_RECOMP_TEXTURES_DUMP) together in one PNG, to look at them.

Usage:  python -I tools/texture_sheet.py folder output.png [width]
"""
import glob
import os
import struct
import sys
import zlib

W = int(sys.argv[3]) if len(sys.argv) > 3 else 1200
items = []
for path in glob.glob(os.path.join(sys.argv[1], '*.tga')):
    d = open(path, 'rb').read()
    w, h = struct.unpack('<HH', d[12:16])
    if w <= W:
        items.append((h, w, path, d[18:]))
items.sort(key=lambda i: (-i[0], -i[1]))
rows, x, y, line = [], 0, 0, 0
for h, w, path, px in items:
    if x + w > W:
        x, y, line = 0, y + line + 6, 0
    rows.append((x, y, w, h, px))
    x, line = x + w + 6, max(line, h)
H = y + line
out = bytearray(b'\x40\x40\x48' * (W * H))
for x, y, w, h, px in rows:
    for j in range(h):
        for i in range(w):
            b, g, r, a = px[(j * w + i) * 4:(j * w + i) * 4 + 4]
            if a:
                at = ((y + j) * W + x + i) * 3
                out[at:at + 3] = bytes((c * a + o * (255 - a)) // 255 for c, o in zip((r, g, b), out[at:at + 3]))
chunk = lambda t, x: struct.pack('>I', len(x)) + t + x + struct.pack('>I', zlib.crc32(t + x))
raw = b''.join(b'\0' + bytes(out[j * W * 3:(j + 1) * W * 3]) for j in range(H))
open(sys.argv[2], 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
print('%d textures, %dx%d' % (len(items), W, H))
