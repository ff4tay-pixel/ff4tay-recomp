"""HD portraits: take the game's 56x64 portraits out, and turn enlarged ones into replacement textures.

Usage:  python -I tools/portraits.py export [folder]             (default build/portraits/original)
        python -I tools/portraits.py import folder [target]      (default textures/portraits)

export writes one PNG for each portrait, ready for an enlarger (Upscayl): opaque, with the colors of the edge carried
into the empty part, so no halo of the background gets into the face. The real outline is put back by import.
import takes PNGs with the same names (a suffix added by the enlarger is fine), of any size, and writes the TGAs that
textures.c looks for. Each character gets three: normal, petrified (gray) and KO (a bluish negative). The game makes the last two
from the normal palette (0x80064784, modes 0, 1 and 4), so they are different textures; here the same sums are done on the big picture.

Where they come from: fap/FACE_<n> in res.bin (content 2 of the game) and FACE_37 in data_gil.bin (Edward's Tale). A
character shows FACE_<record+0x24C - 2> with palette record+0x250. FACE_B is the pig and FACE_K the frog, 8 palettes each.
"""
import glob
import os
import re
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TITLES = os.path.join(os.path.dirname(ROOT), 'recomp-tools', 'wii-recomp', 'wii', 'nand', 'title')
W, H = 56, 64
STONE, KO = 0x40, 0x80  # Status bits
KO_COLOR = 0x60, 0x60, 0x40

# (face, palette): name. From the character records of a memory dump; those with _maybe come from the picture only.
NAMES = {('0', 0): 'cecil', ('1', 0): 'hooded_man', ('2', 0): 'rosa', ('3', 0): 'rydia', ('4', 0): 'cid', ('5', 0): 'edward', ('6', 0): 'yang',
         ('7', 0): 'palom', ('8', 0): 'porom', ('9', 0): 'edge', ('10', 0): 'fusoya', ('11', 0): 'golbez', ('12', 0): 'ceodore', ('13', 0): 'ursula',
         ('14', 0): 'luca', ('15', 0): 'leonora', ('16', 0): 'harley', ('17', 0): 'kain_dark', ('18', 0): 'gekkou', ('19', 0): 'izayoi',
         ('20', 0): 'zangetsu', ('21', 0): 'tsukinowa', ('22', 0): 'calca', ('23', 0): 'brina', ('24', 0): 'kain_holy_dragoon', ('25', 0): 'elder',
         ('26', 0): 'black_mage', ('27', 0): 'white_mage', ('28', 0): 'palom_child_maybe', ('29', 0): 'porom_child_maybe', ('30', 0): 'monk',
         ('30', 1): 'monk_2', ('31', 0): 'biggs', ('31', 1): 'wedge', ('31', 2): 'soldier_green', ('37', 0): 'soldier_damcyan'}
NAMES.update({(face, p): '%s_%d' % (name, p) for face, name in (('B', 'pig'), ('K', 'frog')) for p in range(8)})


def file_name(face, palette):
    return 'face%s_%d_%s.png' % (face.zfill(2), palette, NAMES[face, palette])


def lz(d, p):
    """Nintendo LZ, types 0x10 and 0x11."""
    kind, size = d[p], d[p + 1] | d[p + 2] << 8 | d[p + 3] << 16
    p += 4
    if not size:
        size = int.from_bytes(d[p:p + 4], 'little')
        p += 4
    out = bytearray()
    while len(out) < size:
        flags = d[p]
        p += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if not flags & 0x80 >> bit:
                out.append(d[p])
                p += 1
                continue
            top = d[p] >> 4
            if kind == 0x10:
                length = top + 3
            elif top == 0:
                length = ((d[p] & 15) << 4 | d[p + 1] >> 4) + 0x11
                p += 1
            elif top == 1:
                length = ((d[p] & 15) << 12 | d[p + 1] << 4 | d[p + 2] >> 4) + 0x111
                p += 2
            else:
                length = top + 1
            back = ((d[p] & 15) << 8 | d[p + 1]) + 1
            p += 2
            for _ in range(length):
                out.append(out[-back])
    return bytes(out[:size])


def from_archive(app, wanted):
    """A file of a U8 archive."""
    d = open(os.path.join(TITLES, *app.split('/')), 'rb').read()
    root = struct.unpack('>I', d[4:8])[0]
    count = struct.unpack('>I', d[root + 8:root + 12])[0]
    for i in range(1, count):
        name, at, size = struct.unpack('>III', d[root + 12 * i:root + 12 * i + 12])
        if d[root + 12 * count + (name & 0xffffff):].split(b'\0', 1)[0].decode('latin1') == wanted:
            return d[at:at + size]
    raise SystemExit('%s is not in %s' % (wanted, app))


def faces():
    """{face: file} out of the game's resource files: an index (LZ, at header+0xC) of 24-byte records, and files packed in LZ blocks."""
    found = {}
    for app, name in (('00010001/57463445/content/0000000d.app', 'res.bin'), ('00010005/77463445/content/00000008.app', 'data_gil.bin')):
        d = from_archive(app, name)
        index = lz(d, struct.unpack('>I', d[12:16])[0])
        for i in range(struct.unpack('<I', index[:4])[0]):
            at, length, block, _, start, size = struct.unpack('<6I', index[4 + 24 * i:28 + 24 * i])
            path = index[at:at + length].decode('latin1')
            if path.startswith('fap/FACE_'):
                found[path[9:]] = lz(d, block)[start:start + size]
    return found


def picture(d):
    """A FACE file: offsets, a TPL of 8-bit indices (LZ) and other palettes of 16 RGB colors."""
    count = struct.unpack('>I', d[:4])[0] // 4
    offsets = struct.unpack('>%dI' % count, d[:4 * count])
    tpl = lz(d, offsets[0])
    image, palette = struct.unpack('>II', tpl[12:20])
    h, w, form, at = struct.unpack('>HHII', tpl[image:image + 12])
    assert (w, h, form) == (W, H, 9)
    at_colors = struct.unpack('>I', tpl[palette + 8:palette + 12])[0]
    pixels = bytearray(W * H)
    for y in range(0, H, 4):
        for x in range(0, W, 8):
            for row in range(4):
                pixels[(y + row) * W + x:(y + row) * W + x + 8] = tpl[at:at + 8]
                at += 8
    return pixels, struct.unpack('>256H', tpl[at_colors:at_colors + 512]), [d[a:a + 48] for a in offsets[1:] if a + 48 <= len(d)]


def tint(c, status):
    if not status:
        return c
    gray = min(255, (30 * c[0] + 59 * c[1] + 11 * c[2]) // 100)
    if status == STONE:
        return gray, gray, gray
    return tuple(255 - min(255, (v + gray) * k // 255) for v, k in zip(c, KO_COLOR))


def rgba(face, palette, status):
    """The texture exactly as the engine sees it, whose hash names the replacement."""
    pixels, colors, others = face
    clear = next(i for i, v in enumerate(colors) if not v & 0x8000)
    if palette or status:  # The game takes the palette apart and puts it together again.
        plain = [tuple((v >> s & 31) << 3 for s in (10, 5, 0)) if v & 0x8000 else tuple((v >> s & 15) << 4 for s in (8, 4, 0)) for v in colors]
        if palette:
            plain[:16] = [tuple(others[palette - 1][3 * i:3 * i + 3]) for i in range(16)]
        colors = []
        for i, c in enumerate(plain):
            r, g, b = tint(c, status)
            colors.append((r >> 4) << 8 | (g >> 4) << 4 | b >> 4 if i == clear else 0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | b >> 3)
    table = [bytes([(v >> s & 31) * 255 // 31 for s in (10, 5, 0)] + [255]) if v & 0x8000 else
             bytes([(v >> s & 15) * 17 for s in (8, 4, 0)] + [(v >> 12 & 7) * 255 // 7]) for v in colors]
    return b''.join(table[i] for i in pixels)


def texture_name(pixels):
    key = 14695981039346656037  # As textures.c names it: FNV-1a of the RGBA picture.
    for c in pixels:
        key = ((key ^ c) * 1099511628211) & 0xffffffffffffffff
    return '%dx%d_9_%016x.tga' % (W, H, key)


def write_png(path, w, h, rgb):
    chunk = lambda t, x: struct.pack('>I', len(x)) + t + x + struct.pack('>I', zlib.crc32(t + x))
    raw = b''.join(b'\0' + bytes(rgb[y * w * 3:(y + 1) * w * 3]) for y in range(h))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def read_png(path):
    """(width, height, RGB) of a PNG of 8 or 16 bits, gray or color, not interlaced. The alpha is left out."""
    d = open(path, 'rb').read()
    if d[:8] != b'\x89PNG\r\n\x1a\n':
        raise SystemExit('%s is not a PNG' % path)
    at, packed, table = 8, b'', b''
    while at < len(d):
        size, kind = struct.unpack('>I4s', d[at:at + 8])
        body = d[at + 8:at + 8 + size]
        if kind == b'IHDR':
            w, h, depth, color, _, _, interlaced = struct.unpack('>IIBBBBB', body)
        elif kind == b'PLTE':
            table = body
        elif kind == b'IDAT':
            packed += body
        at += size + 12
    if interlaced or depth not in (8, 16) or (color == 3 and depth != 8):
        raise SystemExit('%s: this kind of PNG is not read; save it as plain 8-bit RGB' % path)
    wide = depth // 8
    step = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color] * wide
    raw, line, last, out = zlib.decompress(packed), w * step, bytearray(w * step), bytearray()
    for y in range(h):
        kind, row = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = row[i - step] if i >= step else 0, last[i], last[i - step] if i >= step else 0
            if kind == 1:
                row[i] = row[i] + a & 255
            elif kind == 2:
                row[i] = row[i] + b & 255
            elif kind == 3:
                row[i] = row[i] + (a + b) // 2 & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c) & 255
        last = row
        for x in range(0, line, step):
            if color == 3:
                out += table[row[x] * 3:row[x] * 3 + 3]
            elif color in (0, 4):
                out += bytes((row[x],)) * 3
            else:
                out += bytes((row[x], row[x + wide], row[x + 2 * wide]))
    return w, h, out


def opaque(pixels):
    """RGB with the empty part filled from its nearest neighbors, ring by ring."""
    color = {i: pixels[4 * i:4 * i + 3] for i in range(W * H) if pixels[4 * i + 3]}
    while len(color) < W * H:
        ring = {}
        for i in range(W * H):
            if i not in color:
                x, y = i % W, i // W
                near = [color[j * W + k] for j in range(max(0, y - 1), min(H, y + 2)) for k in range(max(0, x - 1), min(W, x + 2)) if j * W + k in color]
                if near:
                    ring[i] = bytes(sum(c[n] for c in near) // len(near) for n in range(3))
        color.update(ring)
    return b''.join(color[i] for i in range(W * H))


def outline(pixels, w, h):
    """The alpha of the portrait at another size, with a smooth edge instead of steps."""
    solid = [[1.0 if pixels[4 * (y * W + x) + 3] else 0.0 for x in range(W)] for y in range(H)]

    def blur(rows):
        weights = (1, 4, 6, 4, 1)
        return [[sum(k * row[min(max(x + n - 2, 0), len(row) - 1)] for n, k in enumerate(weights)) / 16 for x in range(len(row))] for row in rows]
    soft = [list(r) for r in zip(*blur([list(r) for r in zip(*blur(solid))]))]
    out, sharp = bytearray(), max(1.0, w / W)
    for y in range(h):
        v = min(max((y + .5) * H / h - .5, 0), H - 1)
        j = min(int(v), H - 2)
        for x in range(w):
            u = min(max((x + .5) * W / w - .5, 0), W - 1)
            i = min(int(u), W - 2)
            a = (soft[j][i] * (1 - u + i) + soft[j][i + 1] * (u - i)) * (1 - v + j) + (soft[j + 1][i] * (1 - u + i) + soft[j + 1][i + 1] * (u - i)) * (v - j)
            out.append(int(min(max((a - .5) * 2.5 * sharp + .5, 0), 1) * 255 + .5))
    return out


def export(folder):
    os.makedirs(folder, exist_ok=True)
    files = {face: picture(d) for face, d in faces().items()}
    for face, palette in NAMES:
        write_png(os.path.join(folder, file_name(face, palette)), W, H, opaque(rgba(files[face], palette, 0)))
    print('%d portraits in %s' % (len(NAMES), folder))


def bring_in(folder, target):
    os.makedirs(target, exist_ok=True)
    files = {face: picture(d) for face, d in faces().items()}
    given = {}
    for path in glob.glob(os.path.join(folder, '*.png')):
        match = re.match(r'face(\w\w)_(\d)_', os.path.basename(path))
        if match:
            given.setdefault((match[1].lstrip('0') or '0', int(match[2])), []).append(path)
    missing, made = [], 0
    for (face, palette), name in NAMES.items():
        paths = given.get((face, palette), [])
        if not paths:
            missing.append(name)
            continue
        if len(paths) > 1:
            raise SystemExit('more than one picture for %s: %s' % (name, ', '.join(paths)))
        w, h, rgb = read_png(paths[0])
        if w * H != h * W:
            raise SystemExit('%s is %dx%d: the shape has to be that of 56x64' % (paths[0], w, h))
        edge = outline(rgba(files[face], palette, 0), w, h)
        for status in (0, STONE, KO):
            out = bytearray()
            for i in range(w * h):
                r, g, b = tint(rgb[3 * i:3 * i + 3], status)
                out += bytes((b, g, r, edge[i]))
            head = struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28)
            with open(os.path.join(target, texture_name(rgba(files[face], palette, status))), 'wb') as f:
                f.write(head + out)
            made += 1
    print('%d textures in %s' % (made, target))
    if missing:
        print('without an enlarged picture (they stay as in the game):', ', '.join(missing))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'export':
        export(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'build', 'portraits', 'original'))
    elif len(sys.argv) > 2 and sys.argv[1] == 'import':
        bring_in(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, 'textures', 'portraits'))
    else:
        raise SystemExit(__doc__)
