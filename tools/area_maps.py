"""Which maps are caves, forests, mountains, machines, crystal or the altar of prayers, for the light and the weather over them (atmosphere in settings.ini).

Usage:  python -I tools/area_maps.py ../recomp-tools/wii-recomp/recomp/runtime/area_maps.h [list.txt]

The game has nothing that says so. It's taken from the battle background of each map (fmp/mpk.dat, +0x2B), which has one for each kind
of cave, forest and mountain, and for the maps without battles, from the name the makers gave it. The number of a map can be another place in another
tale, so its tile sheets (+0x21, +0x22) go with it, and its size where that isn't enough. Those that neither says were found by drawing all the maps
and looking for the ones with the same tiles (OTHERS).
"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import bestiary_lists  # noqa: E402

CAVES = {1, 6, 8, 9, 10, 11, 23, 35, 36, 37, 38, 39, 40, 41}  # From 11 on: the Lunar Subterrane, the pits of the meteors (23) and Agart (35).
NAMES = re.compile('洞窟|地下水脈|水路|鉱山|坑道|地下空洞|地下渓谷')
FOREST, MOUNTAIN = 22, 5  # Their backgrounds.
FORESTS, MOUNTAINS = re.compile('森|チョコボの村'), re.compile('試練の山|ホブス山|断崖')
NO_MUSIC = 0xff
MACHINE, CRYSTAL = {19, 3}, {13, 49}  # The Tower of Babil; the crystal floors of the Lunar Subterrane, and the end of the True Moon's depths.
MACHINES = re.compile('バブイルの塔|バブイルの巨人|ゾットの塔|魔導船$')  # And the Tower of Zot, the Giant and the Lunar Whale.
CRYSTALS = re.compile('クリスタル;?ルーム|月の民の館|^鏡')  # The rooms of the crystals, the palace of the Lunarians and the mirrors.
ALTAR = re.compile('祈りの部屋')  # At the top of Mysidia, without a roof.
OTHERS = {  # (tale, map): area.
    **{('endA', n): 2 for n in (50, 51, 52, 53, 54, 55, 59, 60, 70, 71, 72)},  # The forests of the world map, called only "surface".
    ('pal', 5310): 2, ('pol', 7507): 2,
    **{('endB', n): 4 for n in (208, 8964, 8965, 8966)},  # Lunar Subterrane B11F, made of the tower's tiles.
    **{(t, n): 5 for t, n in (('gol', 3604), ('cai', 3610), ('cai', 3611), ('endC', 3610), ('gol', 4622), ('gol', 4623), ('endC', 4623), ('endD', 4623), ('gol', 7800),
                              ('endB', 8008), ('endB', 8976), ('edg', 7404))},
    ('endC', 1105): 6}
NOT = re.compile('入り口|開発室|テスト|制御|切替|洞窟前|滝$|クリスタル|エントランス|フロア|サンプル')  # Outside, tests, and rooms of other kinds.


def area_of(one, tale='', number=0):
    """0 = none, or the number of the area in atmosphere.h, and the name."""
    name = bytes(one[:32]).split(b'\0')[0].decode('shift-jis', 'replace')
    background, silent = one[0x2b], one[0x29] == NO_MUSIC and not one[0x2b]  # Silent: rooms where only a scene is seen.
    if (tale, number) in OTHERS:
        return OTHERS[tale, number], name
    if background in MACHINE or MACHINES.search(name):
        return 4, name
    if background in CRYSTAL or CRYSTALS.search(name):
        return 5, name
    if ALTAR.search(name):
        return 6, name
    if background == FOREST or FORESTS.search(name):
        return 2, name
    if background == MOUNTAIN or (MOUNTAINS.search(name) and not silent):
        return 3, name
    return int((background in CAVES or bool(NAMES.search(name))) and not NOT.search(name)), name


if __name__ == '__main__':
    found = collections.defaultdict(dict)
    for tale in bestiary_lists.TALES:
        files = bestiary_lists.files(bestiary_lists.archive('data_%s.bin' % tale))
        index = files['fmp/mpidx.dat']
        numbers = [int.from_bytes(index[2 + 2 * i:4 + 2 * i], 'little') for i in range(int.from_bytes(index[:2], 'little'))]
        pack = files['fmp/mpk.dat']
        at = [int.from_bytes(pack[4 + 4 * i:8 + 4 * i], 'big') for i in range(len(numbers))] + [len(pack)]
        for i, number in enumerate(numbers):
            one = pack[at[i]:at[i + 1]]
            if one:
                one = bestiary_lists.portraits.lz(one, 0) if one[0] in (0x10, 0x11) else one
                area, name = area_of(one, tale, number)
                found[number, one[0x21], one[0x22]].setdefault((one[0x25], one[0x26]), []).append((area, tale, name))
    rows, listed = [], []
    for (number, first, second), sizes in sorted(found.items()):
        kinds = {area for maps in sizes.values() for area, _, _ in maps}
        if kinds == {0}:
            continue
        for (width, height), maps in sorted(sizes.items()):
            here = {area for area, _, _ in maps}
            if len(here) > 1:
                raise SystemExit('map %d is of two kinds, with the same size: %s' % (number, maps))
            if here != {0}:
                area = here.pop()
                rows.append((number, first, second) + ((width, height) if len(kinds) > 1 else (0, 0)) + (area,))
                listed += ['%d %d %s %s' % (area, number, '/'.join(t for _, t, _ in maps), maps[0][2])]
    rows = sorted(set(rows))
    out = ('// The maps that are caves (1), forests (2), mountains (3), machines (4), crystal (5) and the altar (6): number, tile sheets, width and height (0: any), and which it is.\n'
           '// Made by tools/area_maps.py of ff4tay-recomp.\n'
           'static const struct { uint16_t map; uint8_t sheets[2], width, height, area; } areas[] = {\n')
    for i in range(0, len(rows), 6):
        out += '  ' + ' '.join('{%d, {%d, %d}, %d, %d, %d},' % r for r in rows[i:i + 6]) + '\n'
    open(sys.argv[1], 'w', newline='\r\n').write(out + '};\n')
    if len(sys.argv) > 2:
        open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(listed))
    print(*('%d %s' % (sum(r[-1] == i for r in rows), n) for i, n in ((1, 'caves'), (2, 'forests'), (3, 'mountains'), (4, 'machines'), (5, 'crystal'), (6, 'altars'))))
