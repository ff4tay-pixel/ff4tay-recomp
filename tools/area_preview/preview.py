"""What surrounds the bosses of the Challenge Dungeon of The Crystals (Atmosphere, in battle) and what is over the world maps, without opening the game.

Usage:  python -I tools/area_preview/preview.py <folder for the pictures>

A picture for each battle, 16:9, in columns: without anything, soft, strong, and strong with the boss about to fall. Below, the same
some seconds later. For each world map, two places: without anything, soft and strong. The shader is the engine's own (add_areas in gx_tev.c), also checked with glslc as the engine compiles it.
The background and the bosses come from the player's own files, so the pictures aren't to be published.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
import bestiary_lists
import portraits

BESIDE = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RUNTIME = os.path.join(BESIDE, 'recomp-tools', 'wii-recomp', 'recomp', 'runtime')
BOSSES = os.path.join(BESIDE, 'FF4-The-After-Years', 'mods', 'bosses')
BACKGROUND, FLOOR = 0x2a, 151  # That of these battles, and the line where the windows begin.
W, H, WIDE, HIGH = 432, 240, 854, 480
AREAS = ('', 'area_cave', 'area_forest', 'area_mountain', 'area_machine', 'area_crystal', 'area_altar',
         'area_chaos', 'area_emperor', 'area_darkness', 'area_void', 'area_statue', 'area_kefka',
         'area_surface', 'area_moon', 'area_underworld')
SCENES = (('chaos', 7, 0, ['chaos']), ('emperor', 8, 0, ['emperor']), ('cloud', 9, 0, ['tentacle_1', 'cloud_of_darkness', 'tentacle_2']),
          ('exdeath', 10, 0, ['neo_exdeath_%d' % i for i in (1, 2, 3, 4)]), ('statue_1', 11, 0, ['long_arm', 'short_arm', 'visage']),
          ('statue_2', 11, 1, ['tiger', 'magic', 'machine', 'power']), ('statue_3', 11, 2, ['rest', 'lady']), ('kefka', 12, 0, ['kefka']))
WORLDS = (('surface', 13, 'earth', ((90, 60), (125, 75))), ('underworld', 15, 'under', ((40, 40), (80, 90))), ('moon', 14, 'luna', ((10, 10), (30, 30))))
LOOKS = ((0, 0), (0, 0.55), (0, 1), (0.9, 1))  # Anger and strength, as in atmosphere.c.


def shader(text):
    body = text[text.index('static void add_areas('):text.index('static void add_pixel_filters(')]
    return ''.join(s.encode().decode('unicode_escape') for line in body.split('\n') if not line.strip().startswith('//')
                   for s in re.findall(r'"((?:[^"\\]|\\.)*)"', line))


def tiles(tpl, w, h, at):
    pixels = bytearray(w * h)
    for y in range(0, h, 4):
        for x in range(0, w, 8):
            for row in range(4):
                if y + row < h:
                    pixels[(y + row) * w + x:(y + row) * w + x + 8] = tpl[at:at + 8]
                at += 8
    return pixels[:w * h]


def indexed(tpl):
    """(width, height, pixels, colors), None where nothing is seen."""
    image, palette = struct.unpack('>II', tpl[12:20])
    h, w, form, at = struct.unpack('>HHII', tpl[image:image + 12])
    assert form == 9
    first = struct.unpack('>I', tpl[palette + 8:palette + 12])[0]
    colors = [tuple((v >> s & 31) * 255 // 31 for s in (10, 5, 0)) if v & 0x8000 else tuple((v >> s & 15) * 17 for s in (8, 4, 0)) if v >> 12 & 7 else None
              for v in struct.unpack('>256H', tpl[first:first + 512])]
    return w, h, tiles(tpl, w, h, at), colors


def in_archive(folder):
    """Name -> bytes, of the files of a folder of res.bin."""
    d, blocks, files = bestiary_lists.archive('res.bin'), {}, {}
    index = portraits.lz(d, struct.unpack('>I', d[12:16])[0])
    for i in range(struct.unpack('<I', index[:4])[0]):
        name, length, block, _, at, size = struct.unpack('<6I', index[4 + 24 * i:28 + 24 * i])
        path = index[name:name + length].decode('latin1')
        if path.startswith(folder):
            if block not in blocks:
                blocks[block] = portraits.lz(d, block)
            files[path[len(folder):]] = blocks[block][at:at + size]
    return files


def world(files, name, left, top):
    """The ground of a world map from a tile, as the game draws it on foot, without who is on it."""
    cells, (w, h, pixels, colors) = files['map/%s.bin' % name], indexed(files['bmp/%s_M.gif' % name])
    wide, high = struct.unpack('<HH', bytes((cells[1], cells[0], cells[3], cells[2])))
    out = bytearray()
    for y in range(H):
        for x in range(W):
            tile = cells[4 + (top + y // 16) % high * wide + (left + x // 16) % wide]
            out += bytes(colors[pixels[(tile // 16 * 18 + 1 + y % 16) * w + tile % 16 * 18 + 1 + x % 16]] or (0, 0, 0))
    return bytes(out)


def background(number):
    files = in_archive('btl/bg/')
    file, palette = files['bgtbl.bin'][2 + 2 * number:4 + 2 * number]
    data = files['bg_%d' % file]
    first = struct.unpack('>I', data[:4])[0]
    offsets = struct.unpack('>%dI' % (first // 4), data[:first])
    w, h, pixels, colors = indexed(portraits.lz(data, first) if data[first] in (0x10, 0x11) else data[first:])
    if palette:
        end = offsets[palette + 1] if palette + 1 < len(offsets) else len(data)
        other = data[offsets[palette]:end]
        colors[:len(other) // 3] = [tuple(other[i:i + 3]) for i in range(0, len(other) // 3 * 3, 3)]
    colors = [(0, 0, 0) if c is None or c == (0, 255, 0) else c for c in colors]  # Its sides are marked in green.
    rows = [[colors[pixels[y * w + x % w]] for x in range(W)] if y < min(h, FLOOR) else [(0, 0, 0)] * W for y in range(H)]
    return rows


def scene(behind, keys):
    rows = [list(r) for r in behind]
    for key in keys:
        d = open(os.path.join(BOSSES, key + '.ene'), 'rb').read()
        px, py = struct.unpack('>hh', d[4:8])
        w, h, pixels, colors = indexed(portraits.lz(d[8:], struct.unpack('>I', d[8:12])[0]))
        for i, p in enumerate(pixels):
            x, y = px + i % w, py + i // w
            if p and 0 <= x < W and 0 <= y < FLOOR and colors[p]:
                rows[y][x] = colors[p]
    return b''.join(bytes(c) for r in rows for c in r)


def main(folder):
    os.makedirs(folder, exist_ok=True)
    work = tempfile.mkdtemp()
    functions = shader(open(os.path.join(RUNTIME, 'gx_tev.c'), encoding='utf8').read())
    calls = ''.join('  if (kind == %d) c = %s(c, p);\n' % (i, name) for i, name in enumerate(AREAS) if name)
    main_text = ('void main() {\n  vec2 at = vec2(gl_FragCoord.x, gl_FragCoord.y) / screen, p = at * vec2(432.0, 240.0);\n'
                 '  vec3 c = texture(map, at).rgb;\n' + calls + '  color = vec4(clamp(c, 0.0, 1.0), 1.0);\n}\n')
    paths = {}
    for name, head in (('gl', '#version 330 core\nuniform sampler2D map; uniform vec4 area; uniform int kind; uniform vec2 screen; out vec4 color;\n'),
                       ('vk', '#version 450\nlayout(binding = 0) uniform sampler2D map; layout(std140, binding = 1) uniform V { vec4 area; vec2 screen; int kind; };\nlayout(location = 0) out vec4 color;\n')):
        paths[name] = os.path.join(work, name + '.frag')
        with open(paths[name], 'w', newline='\n') as f:
            f.write(head + functions + main_text)
    subprocess.run(['glslc', '-Werror', paths['vk'], '-o', os.path.join(work, 'vk.spv')], check=True)
    program = os.path.join(work, 'preview.exe')
    subprocess.run(['clang', '-O1', '-w', os.path.join(HERE, 'preview.c'), '-o', program, '-lglfw3', '-lopengl32', '-lgdi32', '-luser32', '-lshell32'], check=True)
    behind, lines = background(BACKGROUND), []
    for name, area, tier, keys in SCENES:
        picture = os.path.join(work, name + '.in')
        with open(picture, 'wb') as f:
            f.write(scene(behind, keys))
        for t, time in enumerate((7.3, 12.9)):
            for n, (anger, strong) in enumerate(LOOKS):
                lines.append('%s_%d%d %s %d %g %g %g %g' % (name, t, n, picture.replace('\\', '/'), area, anger, tier, strong, time))
    files = in_archive('wld/')
    for name, area, file, places in WORLDS:
        for t, (left, top) in enumerate(places):
            picture = os.path.join(work, '%s_%d.in' % (name, t))
            with open(picture, 'wb') as f:
                f.write(world(files, file, left, top))
            for n, strong in enumerate((0, 0.55, 1)):
                lines.append('%s_%d%d %s %d %d %d %g %g' % (name, t, n, picture.replace('\\', '/'), area, left * 16, top * 16, strong, 7.3 + 5 * t))
    subprocess.run([program, paths['gl'], work, str(WIDE), str(HIGH)], input='\n'.join(lines), text=True, check=True)
    seen = HIGH * FLOOR // H
    for name, looks, seen in [(s[0], len(LOOKS), seen) for s in SCENES] + [(w[0], 3, HIGH) for w in WORLDS]:
        rows = []
        for t in range(2):
            parts = [open(os.path.join(work, '%s_%d%d.rgb' % (name, t, n)), 'rb').read() for n in range(looks)]
            for y in range(seen):
                rows.append(b''.join(p[y * WIDE * 3:(y + 1) * WIDE * 3] for p in parts))
        portraits.write_png(os.path.join(folder, name + '.png'), WIDE * looks, 2 * seen, b''.join(rows))
    print(folder)


if __name__ == '__main__':
    main(sys.argv[1])
