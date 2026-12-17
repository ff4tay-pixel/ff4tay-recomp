"""Draws the Crystal Fiend, the new enemy of the Challenge Dungeon of The Crystals: 16 colors, pixel by pixel, as the enemies of the game.

Usage:  python -I tools/crystal_fiend.py picture.png [times larger] [palette: 0 blue, 1 crimson]
        python -I tools/crystal_fiend.py ../recomp-tools/wii-recomp/recomp/runtime/crystal_fiend.h     as a file of the game (ene/ene_<n>)

Everything here is made from shapes of our own, nothing comes from the game.
The file: offsets (big-endian), a TPL of 8-bit pixels and 256 colors packed with Nintendo's LZ, and other palettes of 16 RGB colors, that
take the place of the first 16 (palette n of the enemy's record is offset n, and 0 that of the TPL). The last offset is the end of the file: the
game takes the size of each part from the next offset (0x80063BEC), and leaves out a palette of more than 0x300 bytes.
"""
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import portraits

WIDTH, HEIGHT = 96, 96
# 0 is empty. Then the outline, six of crystal from dark to light, four of the dark body, three of fire and the shadow.
OUTLINE, ICE, ROCK, FIRE, SHADOW = 1, range(2, 8), range(8, 12), range(12, 15), 15
PALETTES = [
    [(0, 0, 0), (14, 8, 32), (28, 36, 104), (36, 76, 168), (48, 128, 216), (96, 184, 240), (168, 228, 252), (244, 255, 255),
     (36, 20, 60), (64, 36, 96), (100, 60, 140), (148, 100, 188), (200, 32, 24), (255, 136, 24), (255, 240, 136), (32, 20, 24)],
    [(0, 0, 0), (28, 6, 10), (92, 12, 36), (160, 20, 44), (220, 48, 48), (248, 112, 72), (255, 188, 124), (255, 248, 224),
     (32, 24, 36), (60, 48, 64), (100, 84, 100), (148, 132, 140), (24, 96, 72), (64, 208, 120), (216, 255, 200), (32, 20, 24)]]
DATA = 0x260  # Where the pixels are in the TPL.
BAYER = ((0, 2), (3, 1))


class Drawing:
    def __init__(self):
        self.pixels = [[0] * WIDTH for _ in range(HEIGHT)]

    def put(self, x, y, color):
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            self.pixels[y][x] = color

    def shape(self, facets, ramp, outline=True):
        """Facets: (points, light where it starts, light where it ends), from 0 to 1, along the way from the first point to the last one."""
        cells = {}
        for points, first, last in facets:
            (ax, ay), (bx, by) = points[0], points[len(points) // 2]
            long = (bx - ax) ** 2 + (by - ay) ** 2 or 1
            for y in range(math.floor(min(p[1] for p in points)), math.ceil(max(p[1] for p in points)) + 1):
                for x in range(math.floor(min(p[0] for p in points)), math.ceil(max(p[0] for p in points)) + 1):
                    if inside(points, x + 0.5, y + 0.5):
                        t = min(1, max(0, ((x + 0.5 - ax) * (bx - ax) + (y + 0.5 - ay) * (by - ay)) / long))
                        light = (first + (last - first) * t) * (len(ramp) - 1)
                        step = int(light + (BAYER[y & 1][x & 1] + 0.5) / 4 * 0.5 + 0.25)
                        cells[x, y] = ramp[min(len(ramp) - 1, max(0, step))]
        if outline:
            for x, y in cells:
                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if (x + a, y + b) not in cells:
                        self.put(x + a, y + b, OUTLINE)
        for (x, y), color in cells.items():
            self.put(x, y, color)

    def shard(self, root, tip, width, ramp=ICE, waist=0.35, light=1.0):
        """A crystal: two long facets and a thin bright edge between them. The light comes from the upper left."""
        (x, y), (u, v) = root, tip
        long = math.hypot(u - x, v - y)
        nx, ny = -(v - y) / long * width / 2, (u - x) / long * width / 2
        if nx + ny > 0:
            nx, ny = -nx, -ny  # This side looks at the light.
        wx, wy = x + (u - x) * waist, y + (v - y) * waist
        bright, dark = (wx + nx, wy + ny), (wx - nx, wy - ny)
        ridge = (wx + nx * 0.15, wy + ny * 0.15)
        self.shape([((root, bright, tip, ridge), 0.45 * light, 0.95 * light), ((root, ridge, tip, dark), 0.1 * light, 0.5 * light)], ramp)
        for i in range(int(long)):  # The edge.
            t = i / long
            if 0.18 < t < 0.8:
                if t < waist:
                    px, py = x + (ridge[0] - x) * t / waist, y + (ridge[1] - y) * t / waist
                else:
                    px, py = ridge[0] + (u - ridge[0]) * (t - waist) / (1 - waist), ridge[1] + (v - ridge[1]) * (t - waist) / (1 - waist)
                self.put(int(px), int(py), ramp[min(len(ramp) - 1, int((0.75 + 0.35 * (1 - abs(t - waist))) * light * (len(ramp) - 1)))])


def inside(points, x, y):
    hit = False
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def draw():
    d = Drawing()
    for y in range(89, 96):  # The shadow: it floats.
        for x in range(WIDTH):
            if ((x - 46) / 33) ** 2 + ((y - 92) / 3.4) ** 2 < 1:
                d.put(x, y, SHADOW)
    # Behind: the crystals of its back, as wings.
    for root, tip, width in (((36, 46), (3, 20), 9), ((34, 42), (13, 5), 10), ((37, 40), (27, 1), 9), ((34, 52), (1, 40), 8), ((35, 56), (6, 58), 7)):
        d.shard(root, tip, width, light=0.78)
    # The far arm.
    d.shard((58, 43), (76, 47), 9, ROCK, 0.5, 0.75)
    d.shard((75, 48), (86, 34), 8, ROCK, 0.35, 0.8)
    for tip in ((82, 19), (89, 19), (94, 25)):
        d.shard((85, 35), tip, 4.5, light=0.85)
    # The tail it floats on.
    d.shard((39, 60), (24, 80), 8, waist=0.25, light=0.75)
    d.shard((54, 60), (70, 84), 8, waist=0.25, light=0.7)
    d.shard((41, 60), (33, 87), 9, waist=0.25, light=0.9)
    d.shard((52, 60), (57, 88), 9, waist=0.25, light=0.85)
    d.shard((46, 57), (45, 91), 12, waist=0.22)
    # The body: plates of rock, around a heart of fire.
    d.shape([([(34, 38), (46, 33), (46, 52), (38, 50)], 0.8, 0.45), ([(46, 33), (60, 37), (56, 50), (46, 52)], 0.55, 0.15),
             ([(38, 50), (46, 52), (46, 66), (41, 62)], 0.55, 0.2), ([(46, 52), (56, 50), (52, 62), (46, 66)], 0.3, 0.0)], ROCK)
    d.shape([([(47, 41), (53, 46), (47, 55), (41, 46)], 0.2, 0.5)], FIRE)
    d.shape([([(47, 43), (50, 46), (47, 51), (44, 46)], 0.9, 1.0)], FIRE, outline=False)
    # Shoulders.
    for root, tip, width in (((37, 43), (22, 30), 11), ((35, 45), (20, 40), 8), ((57, 42), (68, 28), 10), ((58, 44), (71, 36), 7)):
        d.shard(root, tip, width)
    # The near arm, with its claws ahead.
    d.shard((33, 45), (27, 64), 11, ROCK, 0.4)
    d.shard((27, 62), (44, 74), 9, ROCK, 0.35)
    d.shard((29, 65), (20, 60), 6)
    for tip in ((59, 66), (63, 72), (60, 79), (52, 83)):
        d.shard((43, 73), tip, 5.5)
    # The head: horns, a mask of crystal and a jaw.
    d.shard((43, 24), (27, 10), 7)
    d.shard((55, 22), (66, 5), 7, light=0.9)
    d.shard((49, 20), (45, 3), 7)
    d.shape([([(44, 31), (59, 30), (60, 37), (56, 44), (48, 40)], 0.45, 0.1)], ROCK)
    d.shape([([(50, 14), (40, 21), (42, 31), (52, 33)], 1.0, 0.6), ([(50, 14), (61, 20), (63, 28), (52, 33)], 0.7, 0.3),
             ([(42, 31), (52, 33), (53, 39), (47, 37)], 0.75, 0.35), ([(52, 33), (63, 28), (59, 35), (53, 39)], 0.4, 0.1)], ICE)
    for y in range(15, 38):  # The ridge of the mask, down to its beak.
        d.put(50 + y // 18 + (y > 33), y, ICE[5 if y < 26 else 4])
    for x, y in ((43, 30), (44, 31), (45, 32), (46, 32), (47, 33), (61, 29), (60, 30), (59, 31), (58, 31), (57, 32)):
        d.put(x, y, ICE[0])  # Under the cheeks.
    for x, y, color in ((45, 25, 0), (46, 26, 0), (47, 26, 1), (48, 27, 1), (49, 27, 2), (47, 27, 0), (48, 28, 0), (49, 28, 1),
                        (60, 24, 0), (59, 25, 0), (58, 25, 1), (57, 26, 1), (56, 26, 2), (58, 26, 0), (57, 27, 0), (56, 27, 1)):
        d.put(x, y, FIRE[color])
    for x, y in ((44, 24), (45, 24), (46, 25), (47, 25), (48, 26), (49, 26), (50, 27), (50, 28), (61, 23), (60, 23), (59, 24), (58, 24), (57, 25), (56, 25), (55, 26), (55, 27)):
        d.put(x, y, OUTLINE)
    for x, y in ((48, 38), (50, 39), (56, 38), (58, 36)):  # Teeth, at both sides of the beak.
        d.put(x, y, ICE[5])
        d.put(x, y + 1, ICE[4])
    # Splinters in the air.
    for root, tip, width in (((8, 72), (12, 80), 4), ((16, 78), (14, 86), 4), ((74, 62), (79, 70), 4), ((80, 78), (81, 85), 3), ((88, 52), (91, 59), 4), ((76, 8), (78, 15), 3)):
        d.shard(root, tip, width)
    return d.pixels


def tpl(pixels):
    colors = [0x0000] + [0x8000 | r >> 3 << 10 | g >> 3 << 5 | b >> 3 for r, g, b in PALETTES[0][1:]]
    colors += [0x8000] * (256 - len(colors))
    out = struct.pack('>5I', 0x20af30, 1, 0xc, 0x220, 0x14) + struct.pack('>HHII', 256, 0, 2, 0x20) + struct.pack('>256H', *colors)
    out += struct.pack('>HHII', HEIGHT, WIDTH, 9, DATA) + struct.pack('>6I', 0, 0, 1, 1, 0, 0)
    out += bytes(DATA - len(out))
    for top in range(0, HEIGHT, 4):  # Blocks of 8 x 4.
        for left in range(0, WIDTH, 8):
            for y in range(4):
                out += bytes(pixels[top + y][left:left + 8])
    return out


def pack(data):
    """Nintendo's LZ, type 0x11, only with copies of up to 16 bytes."""
    out, at, places = bytearray([0x11]) + len(data).to_bytes(3, 'little'), 0, {}
    while at < len(data):
        flags, some = 0, bytearray()
        for bit in range(8):
            if at >= len(data):
                break
            best, back = 0, 0
            for start in places.get(data[at:at + 3], [])[-64:]:
                if not 1 < at - start <= 4096:
                    continue
                n = 3
                while n < 16 and at + n < len(data) and data[start + n] == data[at + n]:
                    n += 1
                if n > best:
                    best, back = n, at - start
            if best:
                flags |= 0x80 >> bit
                some += bytes([(best - 1) << 4 | (back - 1) >> 8, (back - 1) & 255])
            else:
                some.append(data[at])
            for i in range(at, at + max(best, 1)):
                places.setdefault(data[i:i + 3], []).append(i)
            at += max(best, 1)
        out += bytes([flags]) + some
    return bytes(out) + bytes(-len(out) % 4)


def file_of_game(pixels):
    packed = pack(tpl(pixels))
    assert portraits.lz(packed, 0) == tpl(pixels)
    first = 4 * (2 + len(PALETTES))
    spares = [first + len(packed) + 48 * i for i in range(len(PALETTES) + 1)]
    return struct.pack('>%dI' % (1 + len(spares)), first, *spares) + packed + b''.join(bytes(v for color in p for v in color) for p in PALETTES)


if __name__ == '__main__' and sys.argv[1].endswith('.h'):
    made = file_of_game(draw())
    text = '// The picture of the Crystal Fiend, as a file of the game (ene/ene_<n>). Made by tools/crystal_fiend.py of ff4tay-recomp, with nothing of the game.\n'
    text += 'static const uint8_t crystal_fiend[] = {\n' + ',\n'.join('  ' + ', '.join(map(str, made[i:i + 32])) for i in range(0, len(made), 32)) + '};\n'
    open(sys.argv[1], 'w', newline='\n').write(text)
    print('%d x %d, %d bytes' % (WIDTH, HEIGHT, len(made)))
elif __name__ == '__main__':
    pixels, times, palette = draw(), int(sys.argv[2]) if len(sys.argv) > 2 else 1, PALETTES[int(sys.argv[3]) if len(sys.argv) > 3 else 0]
    empty = (60, 60, 80)
    rgb = b''.join(bytes(palette[c] if c else empty) * times for row in pixels for _ in range(times) for c in row)
    portraits.write_png(sys.argv[1], WIDTH * times, HEIGHT * times, rgb)
