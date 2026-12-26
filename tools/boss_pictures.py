"""The pictures of the bosses of the Challenge Dungeon of The Crystals, cut from the player's own sheets.

Usage:  python -I tools/boss_pictures.py [folder of the sheets] [folder for the pictures] [--preview picture.png]
        (default ../ff4tay-disassembly/temp and ../FF4-The-After-Years/mods/bosses)
        python -I tools/boss_pictures.py --install <folder for the pictures> sheet.png...
        (what the launcher's Boss pictures button does, with the sheets the player chose: some of them is fine)
        python -I tools/boss_pictures.py --fetch <folder for the pictures>
        (the same, with those missing taken from the Final Fantasy Wiki)

A sheet is known by its pixels (PRINTS), whatever its name, or else by its name and size.

The sheets are those of The Spriters Resource: Final Fantasy Record Keeper for Chaos, the Emperor,
the Cloud of Darkness, the Statue of the Gods and Kefka, and the bosses of Final Fantasy V for Neo Exdeath. Neither they nor what is made
here goes in the repository: they aren't ours. The moving parts of the first ones aren't used: the whole figure is on each sheet.
Neo Exdeath and the statue are divided, as each part is an enemy, and two tentacles of the Cloud of Darkness are taken from her back.
For each enemy it writes a .ene, which the game reads as it starts: width, height and place in the battle (16 bits each), and then a
file of the game (ene/ene_<n>): offsets, a TPL of 8-bit pixels and 256 colors packed with Nintendo's LZ. The last offset is the end of the file.
"""
import glob
import hashlib
import os
import json
import struct
import sys
import urllib.parse
import urllib.request
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import crystals_bosses
import portraits

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOST_WIDTH, MOST_HEIGHT, COLORS = 232, 168, 255  # As in crystals_dungeon.c; the largest of the game. Color 0 is the empty one.
DATA = 0x260  # Where the pixels are in the TPL.
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def read_png(path):
    """(width, height, [(r, g, b, a)])"""
    d = open(path, 'rb').read()
    if d[:8] != b'\x89PNG\r\n\x1a\n':
        raise SystemExit('%s is not a PNG' % path)
    at, packed, table, clear = 8, b'', b'', None
    while at < len(d):
        size, kind = struct.unpack('>I4s', d[at:at + 8])
        body = d[at + 8:at + 8 + size]
        if kind == b'IHDR':
            w, h, depth, color, _, _, interlaced = struct.unpack('>IIBBBBB', body)
        elif kind == b'PLTE':
            table = body
        elif kind == b'tRNS':
            clear = body
        elif kind == b'IDAT':
            packed += body
        at += size + 12
    if interlaced:
        raise SystemExit('%s is interlaced: save it without that' % path)
    bits = CHANNELS[color] * depth
    line, step = (w * bits + 7) // 8, max(1, bits // 8)
    raw, last, out = zlib.decompress(packed), bytearray(line), []
    for y in range(h):
        kind, row = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = row[i - step] if i >= step else 0, last[i], last[i - step] if i >= step else 0
            p = a + b - c
            paeth = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            row[i] = row[i] + (0, a, b, (a + b) // 2, paeth)[kind] & 255
        last = row
        if depth == 16:
            values = [v[0] for v in struct.iter_unpack('>H', row)]
        elif depth == 8:
            values = row
        else:
            values = [row[i // 8] >> 8 - depth - i % 8 & (1 << depth) - 1 for i in range(0, w * bits, depth)]
        top = (1 << depth) - 1
        for x in range(w):
            v = tuple(values[x * CHANNELS[color]:(x + 1) * CHANNELS[color]])
            if color == 3:
                out.append((*table[3 * v[0]:3 * v[0] + 3], clear[v[0]] if clear and v[0] < len(clear) else 255))
                continue
            alpha = v[-1] * 255 // top if color in (4, 6) else 255
            if clear and color in (0, 2) and v == struct.unpack('>%dH' % len(v), clear[:2 * len(v)]):
                alpha = 0
            rgb = v[:3] if color in (2, 6) else v[:1] * 3
            out.append((*(c * 255 // top for c in rgb), alpha))
    return w, h, out


FIRST_OF = {'cloud': 'cloud_of_darkness', 'ff5': 'neo_exdeath_1', 'statue': 'long_arm'}  # An enemy of the sheets that aren't called as theirs.
SHEETS = {'chaos': 'Final Fantasy - Chaos', 'emperor': 'Final Fantasy II - Emperor', 'cloud': 'Cloud of Darkness', 'kefka': 'Kefka (Final Form)',
          'statue': 'Statue of the Gods', 'ff5': 'Final Fantasy V - Enemies & Bosses'}
# SHA-1 of the size and the pixels of each sheet (sheet_print), its size, and the boss it's for.
PRINTS = {'chaos': ('ca50834098532208b1c0cf56b7ce5de19efc7acc', (256, 256), 'Chaos'), 'emperor': ('5597e7dd30c87460c5f8ae091ecb0a185f793dca', (128, 128), 'The Emperor'),
          'cloud': ('745a39138c641cf5b5976599ed612b8469277607', (256, 256), 'Cloud of Darkness'), 'ff5': ('32986ff230141fd8623707be57ed9b72594b7aed', (1128, 744), 'Neo Exdeath'),
          'statue': ('27d1da1e2e72b7d4244eacf6c99dba8c2acdf9d6', (512, 512), 'Statue of the Gods'), 'kefka': ('4e360ab386e95a67cb4c7af23fbaeaa77bb53870', (256, 256), 'Kefka')}
# The same figures in the Final Fantasy Wiki, whose API is open to programs: the file, its print, how many times larger it is, and where its corner
# goes in the figure as it's cut from the sheet. The statue is that of the PlayStation, with clouds around.
WIKI = 'https://finalfantasy.fandom.com/api.php?'
WIKI_FILES = {'chaos': ('FFRK Chaos FFI.png', '515576a2632595234d2f097793987b485dc84c53', 2, (18, 1)),
              'emperor': ('FFRK Emperor FFII.png', '831d1344246d3f361b2a93e1e33d8fa75a15d969', 1, (0, 0)),
              'cloud': ('Cloud of Darkness from FFIII Pixel Remaster battle sprite.png', 'd101eb6867a22ee2cad7f31c22d7b7fa5b8ec0bf', 2, (7, 17)),
              'ff5': ('Neo Exdeath from FFV SNES sprite.png', '7866df757f881e7b8db243e9cd15fc4d12195334', 1, (3, 0)),
              'statue': ('TowerOfGods-ffvi-ps.png', 'a464da9921a1fadafcfdae2d20dba8373fe06be6', 1, (0, 13)),
              'kefka': ('KefkaGodSprite.PNG', 'fc7cb97f4ff4c155bbeb9fd32e7ce814bb69b60e', 2, (0, 1))}
WIKI_CLOUD = {(24, 24, 24): (16, 16, 24), (87, 3, 3): (73, 0, 0)}  # Two of her colors aren't those of the sheet, and one is OUTLINE.
NEO = 136, 600, 336, 736  # Neo Exdeath in its sheet, on a plain color.
# How it's divided, in pixels from its corner: the first shape a pixel is inside of, and what is in none is the last part.
NEO_SHAPES = {
    'neo_exdeath_1': [(70, -1), (201, -1), (201, 62), (142, 62), (142, 49), (122, 39), (98, 36), (94, 30), (70, 30)],
    'neo_exdeath_4': [(106, 80), (126, 76), (146, 76), (146, 62), (201, 62), (201, 137), (78, 137), (90, 120), (106, 116)],
    'neo_exdeath_3': [(-1, -1), (60, -1), (60, 30), (63, 46), (70, 64), (71, 92), (76, 116), (78, 137), (-1, 137)]}
NEO_LAST = 'neo_exdeath_2'
STATUE = 280, 0, 470, 440
# Its three tiers: where its corner goes in the battle, and the rows of the sheet that are seen. The battle goes from y 0 (measured with ene_60) to the
# windows, at 151, and the statue goes on through both edges, but for the top of the last tier, which is the end of it. Then the enemies of each tier,
# in pixels from the statue's corner.
WINDOWS = 152
STATUE_PLACES = {'foot': ((60, -273), 273, 440), 'middle': ((24, -158), 158, 158 + WINDOWS), 'top': ((33, -10), 0, 176)}
TIERS = {
    'foot': ({'long_arm': [(47, 346), (66, 347), (71, 359), (63, 367), (63, 376), (56, 384), (61, 394), (67, 406), (80, 411), (86, 414), (91, 427), (80, 440),
                           (61, 424), (37, 413), (34, 394), (40, 376), (38, 361)],
              'short_arm': [(108, 350), (119, 356), (122, 370), (113, 380), (114, 390), (124, 388), (134, 401), (120, 413), (108, 404), (103, 396), (103, 387),
                            (94, 386), (83, 380), (80, 373), (87, 368), (98, 363), (108, 358)]}, 'visage'),
    'middle': ({'power': [(33, 194), (76, 194), (77, 222), (79, 232), (84, 245), (72, 250), (70, 262), (64, 262), (60, 245), (50, 238), (33, 230)],
                'magic': [(103, 180), (136, 180), (150, 190), (168, 198), (180, 214), (176, 236), (167, 242), (167, 254), (152, 253), (133, 251), (127, 243), (127, 232),
                          (135, 228), (135, 215), (119, 213), (112, 205), (103, 196)],
                'tiger': [(118, 244), (127, 243), (133, 251), (152, 253), (167, 254), (172, 275), (160, 282), (152, 290), (138, 290), (133, 272), (122, 272), (118, 262)]}, 'machine'),
    'top': ({'rest': [(73, 86), (90, 87), (100, 82), (105, 65), (113, 68), (120, 82), (126, 90), (128, 46), (145, 46), (145, 92), (153, 120), (133, 153), (109, 146),
                      (112, 130), (111, 105), (109, 98), (95, 98), (94, 102), (78, 105)]}, 'lady')}
# Two of the thin tentacles of the Cloud, in pixels from the corner of her figure: around the head, where all is taken, and around the neck, where
# only what is golden is, and its outline. Both are in front of her: the game draws the enemies in the order of the formation.
TENTACLES = {
    'tentacle_1': ([(58, 19), (66, 19), (73, 24), (73, 28), (69, 33), (60, 33), (59, 28), (56, 26)], [(33, 56), (31, 20), (60, 18), (60, 30), (41, 30), (41, 52)]),
    'tentacle_2': ([(37, 77), (43, 77), (47, 82), (47, 91), (35, 91), (33, 84)], [(22, 60), (37, 60), (37, 64), (29, 70), (31, 78), (35, 82), (35, 90), (22, 90)])}
GOLD, OUTLINE, SHINE = {(208, 104, 25), (154, 58, 20), (230, 178, 50), (240, 208, 80), (120, 108, 47)}, (16, 16, 24), (225, 138, 119)
# Where each one stands, in pixels of the screen, of 432 x 240: x 0 is its left edge. Without a place, it's in the middle of the enemies.
MIDDLE, CLOUD_PLACE = (130, 78), (64, 22)
NEO_PLACE = 0, 12  # Its left side is cut in the sheet, so it comes in from the edge.


def inside(points, x, y):
    hit = False
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def box(sheet, left, top, right, bottom):
    """{(x, y): color} of a part of a sheet, from its corner. Empty: what is transparent or, on a plain color, that of the corner."""
    w, _, pixels = sheet
    back = pixels[top * w + left]
    empty = lambda p: p[3] < 128 or (back[3] == 255 and p == back)
    return {(x - left, y - top): pixels[y * w + x][:3] for y in range(top, bottom) for x in range(left, right) if not empty(pixels[y * w + x])}


def largest(cells):
    """The largest piece of what is there: on some sheets, others are close by. What is less than 3 pixels away belongs to it."""
    left, best = set(cells), set()
    while left:
        piece, edge = set(), [left.pop()]
        while edge:
            x, y = edge.pop()
            piece.add((x, y))
            for near in ((x + a, y + b) for a in range(-3, 4) for b in range(-3, 4)):
                if near in left:
                    left.remove(near)
                    edge.append(near)
        best = max(best, piece, key=len)
    return {c: cells[c] for c in best}


def around(p, n):
    return [(p[0] + a, p[1] + b) for a in range(-n, n + 1) for b in range(-n, n + 1)]


def pieces(cells):
    left = set(cells)
    while left:
        piece, edge = set(), [left.pop()]
        while edge:
            p = edge.pop()
            piece.add(p)
            new = [q for q in around(p, 1) if q in left]
            left.difference_update(new)
            edge += new
        yield piece


def divided(cells, shapes, last, least=0):
    """The parts. A piece of one with fewer pixels than the least goes to the part beside it."""
    parts = {key: {} for key in [*shapes, last]}
    for (x, y), color in cells.items():
        parts[next((key for key, shape in shapes.items() if inside(shape, x + 0.5, y + 0.5)), last)][x, y] = color
    for key in parts if least else ():
        for piece in list(pieces(parts[key])):
            beside = [k for p in piece for q in around(p, 1) for k in parts if k != key and q in parts[k]]
            if len(piece) < least and beside:
                parts[max(sorted(set(beside)), key=beside.count)].update({p: parts[key].pop(p) for p in piece})
    return parts


def without_tentacles(cells):
    """(the Cloud, {key: tentacle}). All together they're the figure of the sheet; what was behind a tentacle has the color of what is next to it."""
    owner = {}
    for key, (head, neck) in TENTACLES.items():
        free = {p for p in cells if p not in owner}
        line = {p for p in free if cells[p] in GOLD and inside(neck, p[0] + 0.5, p[1] + 0.5)}
        edge = {q for p in line for q in around(p, 1) if q in free}
        out = {q for p in edge for q in around(p, 1) if q in free and cells[q] == OUTLINE and any(r not in cells for r in around(q, 1))}
        owner.update({p: key for p in line | edge | out | {p for p in free if inside(head, p[0] + 0.5, p[1] + 0.5)}})
    left = {p: c for p, c in cells.items() if p not in owner}
    # What is left loose goes with the tentacle: small pieces, and lines of the outline with nothing beside them.
    loose, seen = [], set()
    for p in left:
        if p not in seen:
            piece, edge = {p}, [p]
            while edge:
                new = [q for q in around(edge.pop(), 1) if q in left and q not in piece]
                piece.update(new)
                edge += new
            seen |= piece
            loose += piece if len(piece) < 20 else []
    loose += [p for p, c in left.items() if c == OUTLINE and any(q in owner for q in around(p, 4)) and all(left.get(q, OUTLINE) == OUTLINE for q in around(p, 1))
              and any(q not in cells or q in owner for q in around(p, 1))]
    taken = list(owner)
    for p in set(loose):
        owner[p] = owner[min(taken, key=lambda q: ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2, q))]
        del left[p]
    parts = {key: {p: cells[p] for p, k in owner.items() if k == key} for key in TENTACLES}
    filled = {}
    for x, y in owner:
        if any(all(any((x + side * n * a, y + side * n * b) in left for n in range(1, 6)) for side in (1, -1)) for a, b in ((1, 0), (0, 1), (1, 1), (1, -1))):
            beside = [q for q in around((x, y), 6) if left.get(q, SHINE) != SHINE and left[q] not in GOLD]
            if beside:
                filled[x, y] = left[min(beside, key=lambda q: ((q[0] - x) ** 2 + (q[1] - y) ** 2, q))]
    body = {**left, **filled}
    for x, y in filled:
        if any(q not in body for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
            body[x, y] = OUTLINE
    whole = dict(body)
    for part in parts.values():
        whole.update(part)
    assert whole == cells
    return body, parts


def sheet_print(sheet):
    w, h, pixels = sheet
    return hashlib.sha1(struct.pack('>II', w, h) + b''.join(bytes(c if c[3] else (0, 0, 0, 0)) for c in pixels)).hexdigest()


def whose(path, sheet):
    """Which sheet it is, or None."""
    seen = sheet_print(sheet)
    named = [key for key, name in SHEETS.items() if name in os.path.basename(path) and sheet[:2] == PRINTS[key][1]]
    return next((key for key, one in PRINTS.items() if one[0] == seen), named[0] if named else None)


def figure(key, sheet):
    """The cells of the whole figure of a sheet."""
    if key == 'ff5':
        return box(sheet, *NEO)
    return largest(box(sheet, *{'chaos': (126, 0, 256, 130), 'emperor': (60, 0, 128, 90), 'cloud': (118, 140, 256, 256), 'statue': STATUE, 'kefka': (128, 0, 256, 160)}[key]))


def wiki_figure(key, picture):
    """The same, of a picture of the wiki."""
    (w, h, pixels), (_, _, times, (left, top)) = picture, WIKI_FILES[key]
    cells = {(x // times + left, y // times + top): pixels[y * w + x][:3] for y in range(0, h, times) for x in range(0, w, times) if pixels[y * w + x][3] > 127}
    cells = {p: WIKI_CLOUD.get(c, c) for p, c in cells.items()} if key == 'cloud' else cells
    return cells if key == 'ff5' else largest(cells)


def figures(key, cells):
    """{enemy: (cells, where they are in the battle or None)} of a figure."""
    if key == 'cloud':
        body, tentacles = without_tentacles(cells)
        return {enemy: (cells, CLOUD_PLACE) for enemy, cells in [('cloud_of_darkness', body), *tentacles.items()]}
    if key == 'ff5':
        return {enemy: (cells, NEO_PLACE) for enemy, cells in divided(cells, NEO_SHAPES, NEO_LAST).items()}
    if key != 'statue':
        return {key: (cells, None)}
    statue, out = cells, {}
    for tier, (place, first, end) in STATUE_PLACES.items():
        cells = largest({(x, y): color for (x, y), color in statue.items() if first <= y < end and not (tier == 'foot' and inside(TIERS['middle'][0]['tiger'], x + 0.5, y + 0.5))})
        out.update({enemy: (part, place) for enemy, part in divided(cells, *TIERS[tier], least=40).items()})
    return out


def pictures(folder):
    """{enemy: (cells, where they are in the battle or None)}, from a folder with all the sheets."""
    out = {}
    for key, name in SHEETS.items():
        found = [p for p in glob.glob(os.path.join(glob.escape(folder), '*.png')) if name in os.path.basename(p)]
        if len(found) != 1:
            raise SystemExit('%s: %d pictures with "%s" in their names' % (folder, len(found), name))
        out.update(figures(key, figure(key, read_png(found[0]))))
    return out


def is_here(folder, key):
    return os.path.exists(os.path.join(folder, FIRST_OF.get(key, key) + '.ene'))


def write(folder, key, cells):
    """The files of the enemies of a figure: all of them, or none if something goes wrong."""
    made = {enemy: convert(enemy, *cut(*found), quiet=True) for enemy, found in figures(key, cells).items()}
    for enemy, one in made.items():
        target = os.path.join(folder, enemy + '.ene')
        with open(target + '.new', 'wb') as f:
            f.write(one)
        os.replace(target + '.new', target)


def tell(folder, done, problems):
    """Says, in lines for the player, what was done. Returns what the program ends with: 0 if something was installed or nothing is missing."""
    names = lambda keys: ', '.join(PRINTS[key][2] for key in PRINTS if key in keys)
    missing = [key for key in PRINTS if not is_here(folder, key)]
    print('\n'.join((['Ready: %s.' % names(done)] if done else []) + problems +
                    ['Still missing: %s.' % names(missing) if missing else 'All the bosses have their pictures.']))
    return 0 if done or not (missing or problems) else 1


def install(folder, paths):
    os.makedirs(folder, exist_ok=True)
    done, problems = [], []
    for path in paths:
        name = os.path.basename(path)
        try:
            sheet = read_png(path)
        except SystemExit:
            problems.append('%s is not a PNG that can be read.' % name)
            continue
        except (OSError, ValueError, KeyError, IndexError, struct.error, zlib.error):
            problems.append('%s cannot be read. Download it again.' % name)
            continue
        key = whose(path, sheet)
        if not key:
            problems.append('%s is not one of the six pictures.' % name)
            continue
        try:
            write(folder, key, figure(key, sheet))
        except (Exception, SystemExit):  # Its name was right, but not what's in it.
            problems.append('%s is not as expected: it may be another version.' % name)
            continue
        done.append(key)
    return tell(folder, done, problems)


def ask(address):
    request = urllib.request.Request(address, headers={'User-Agent': 'FF4TAY-launcher'})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return answer.read(1 << 22)


def fetch(folder):
    """Those missing, from the wiki. A file that isn't the one known is left."""
    os.makedirs(folder, exist_ok=True)
    wanted, done, problems = [key for key in WIKI_FILES if not is_here(folder, key)], [], []
    try:
        pages = json.loads(ask(WIKI + urllib.parse.urlencode({
            'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'iiprop': 'url',
            'titles': '|'.join('File:' + WIKI_FILES[key][0] for key in wanted)})))['query']['pages'].values() if wanted else []
        places = {page['title']: page['imageinfo'][0]['url'] for page in pages if 'imageinfo' in page}
    except (OSError, ValueError, KeyError):
        print("The Final Fantasy Wiki doesn't answer. Is there an Internet connection? The pictures can also be added by hand.")
        return 1
    for key in wanted:
        path = os.path.join(folder, key + '.download')
        try:
            place = places['File:' + WIKI_FILES[key][0]]
            with open(path, 'wb') as f:
                f.write(ask(place + ('&' if '?' in place else '?') + 'format=original'))
            picture = read_png(path)
            if sheet_print(picture) != WIKI_FILES[key][1]:
                raise ValueError
            write(folder, key, wiki_figure(key, picture))
            done.append(key)
        except (Exception, SystemExit):
            problems.append("%s: its picture couldn't be downloaded, or it has changed. It can be added by hand." % PRINTS[key][2])
        finally:
            if os.path.exists(path):
                os.remove(path)
    return tell(folder, done, problems)


def cut(cells, place):
    """(width, height, colors, x, y) without the empty edges. A place is that of the corner before they're cut.
    The sizes are even: the game puts the middle of a picture at the place plus half its size, without the fraction."""
    left, right = min(x for x, _ in cells), max(x for x, _ in cells) + 1
    top, bottom = min(y for _, y in cells), max(y for _, y in cells) + 1
    right, bottom = right + (right - left) % 2, bottom + (bottom - top) % 2
    w, h = right - left, bottom - top
    if w > MOST_WIDTH or h > MOST_HEIGHT:
        raise SystemExit('%d x %d is too large' % (w, h))
    x, y = (place[0] + left, place[1] + top) if place else (max(0, MIDDLE[0] - w // 2), max(4, MIDDLE[1] - h // 2))
    return w, h, [cells.get((a, b)) for b in range(top, bottom) for a in range(left, right)], x, y


def fewer(cells):
    """At most 255 colors: the groups are divided where they are widest, and each gives its average."""
    counts = {}
    cells = [c and tuple(v >> 3 << 3 | v >> 5 for v in c) for c in cells]  # The game has 5 bits of each.
    for c in cells:
        if c:
            counts[c] = counts.get(c, 0) + 1
    groups = [list(counts)]
    if len(counts) <= COLORS:
        groups = [[c] for c in counts]
    while len(groups) < min(COLORS, len(counts)):
        wide = [(max(max(c[i] for c in g) - min(c[i] for c in g) for i in range(3)), n) for n, g in enumerate(groups)]
        group = groups.pop(max(wide)[1])
        channel = max(range(3), key=lambda i: max(c[i] for c in group) - min(c[i] for c in group))
        group.sort(key=lambda c: c[channel])
        groups += [group[:len(group) // 2], group[len(group) // 2:]]
    palette, number = [], {}
    for g in groups:
        total = sum(counts[c] for c in g)
        palette.append(tuple(sum(c[i] * counts[c] for c in g) // total for i in range(3)))
        number.update({c: len(palette) for c in g})
    return palette, [number[c] if c else 0 for c in cells]


def tpl(w, h, palette, numbers):
    colors = [0] + [0x8000 | r >> 3 << 10 | g >> 3 << 5 | b >> 3 for r, g, b in palette]
    colors += [0x8000] * (256 - len(colors))
    out = struct.pack('>5I', 0x20af30, 1, 0xc, 0x220, 0x14) + struct.pack('>HHII', 256, 0, 2, 0x20) + struct.pack('>256H', *colors)
    out += struct.pack('>HHII', h, w, 9, DATA) + struct.pack('>6I', 0, 0, 1, 1, 0, 0)
    out += bytes(DATA - len(out))
    for top in range(0, h, 4):  # Blocks of 8 x 4.
        for left in range(0, w, 8):
            out += bytes(numbers[y * w + x] if x < w and y < h else 0 for y in range(top, top + 4) for x in range(left, left + 8))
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


def convert(key, w, h, cells, x, y, quiet=False):
    palette, numbers = fewer(cells)
    plain = tpl(w, h, palette, numbers)
    packed = pack(plain)
    assert portraits.lz(packed, 0) == plain
    made = struct.pack('>HHhh', w, h, x, y) + struct.pack('>2I', 8, 8 + len(packed)) + packed
    if not quiet:
        print('%s: %d x %d at %d, %d, %d colors, %d bytes' % (key, w, h, x, y, len(palette), len(made)))
    return made


def preview(path, made, times=1):
    """The battles, as they should be seen: each in a frame of 432 x 180, two to a row."""
    *battles, statue = crystals_bosses.BATTLES
    battles = [*battles, [k for k in statue if k not in crystals_bosses.WAITING], crystals_bosses.WAITING, ['rest', 'lady'], ['kefka']]
    w, h = 432, 180
    rows = (len(battles) + 1) // 2
    canvas = [[(70, 74, 96) if (x // w + y // h) % 2 else (58, 62, 82) for x in range(2 * w)] for y in range(rows * h)]
    for n, keys in enumerate(battles):
        for key in keys:
            pw, ph, cells, px, py = made[key]
            for i, color in enumerate(cells):
                x, y = px + i % pw, py + i // pw
                if color and 0 <= x < w and 0 <= y < h:
                    canvas[n // 2 * h + y][n % 2 * w + x] = color
    rgb = b''.join(b''.join(bytes(c) * times for c in row) * times for row in canvas)
    portraits.write_png(path, 2 * w * times, rows * h * times, rgb)


if __name__ == '__main__':
    arguments, seen = sys.argv[1:], None
    if arguments[:1] == ['--install']:
        sys.exit(install(arguments[1], arguments[2:]))
    if arguments[:1] == ['--fetch']:
        sys.exit(fetch(arguments[1]))
    if '--preview' in arguments:
        at = arguments.index('--preview')
        seen = arguments[at + 1]
        del arguments[at:at + 2]
    beside = os.path.dirname(ROOT)
    source = arguments[0] if arguments else os.path.join(beside, 'ff4tay-disassembly', 'temp')
    folder = arguments[1] if len(arguments) > 1 else os.path.join(beside, 'FF4-The-After-Years', 'mods', 'bosses')
    made = {key: cut(*found) for key, found in pictures(source).items()}
    assert set(made) == {b['key'] for b in crystals_bosses.BOSSES}
    if seen:
        preview(seen, made)
        sys.exit()
    os.makedirs(folder, exist_ok=True)
    for key, one in made.items():
        with open(os.path.join(folder, key + '.ene'), 'wb') as f:
            f.write(convert(key, *one))
