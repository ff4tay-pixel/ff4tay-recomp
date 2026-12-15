"""Which enemies can be met in each tale, for the bestiary of the options (F1).

Usage:  python -I tools/bestiary_lists.py ../recomp-tools/wii-recomp/recomp/runtime/bestiary_lists.h

It reads the game's files and writes the numbers of the enemies (their place in ene/monster.dat), in the order of the
formations: first those met at random, on the maps and on the world map, and then those of events. The formations no one uses are
left out, as each tale keeps many of the one before it.
btl/form.bin: 1024 offsets (little-endian), then for each formation a count and 7 bytes per enemy, its number first.
A map (fmp/mpk.dat) has its encounters after the walls: a count and 4 bytes each, the formation last. 0x50 in an event is a battle.
wld/data/W_Encount.ewb ends with a count of groups: number (2), count, and 6 bytes per formation, the formation last.
Edward's Tale has an ene/monster.dat of its own: what changes there in its enemies is written too.
"""
import glob
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import portraits

TALES = ('pro', 'ryd', 'yan', 'pal', 'edg', 'pol', 'gil', 'cai', 'gol', 'endA', 'endB', 'endC', 'endD')
TESTS = 9999  # The map the makers tried things on.


def archive(name):
    for path in glob.glob(os.path.join(portraits.TITLES, '**', '*.app'), recursive=True):
        data = open(path, 'rb').read()
        if data[:4] != b'\x55\xaa\x38\x2d':
            continue
        root = struct.unpack('>I', data[4:8])[0]
        count = struct.unpack('>I', data[root + 8:root + 12])[0]
        for i in range(1, count):
            at_name, at, size = struct.unpack('>III', data[root + 12 * i:root + 12 * i + 12])
            if not at_name >> 24 and data[root + 12 * count + at_name:].split(b'\0', 1)[0] == name.encode():
                return data[at:at + size]
    raise SystemExit('%s not found: is the DLC there?' % name)


def files(data):
    index = portraits.lz(data, struct.unpack('>I', data[12:16])[0])
    found = {}
    for k in range(int.from_bytes(index[:4], 'little')):
        name, length, block, _, at, size = struct.unpack('<6I', index[4 + 24 * k:28 + 24 * k])
        name = index[name:name + length].decode('latin1')
        if name in ('btl/form.bin', 'fmp/mpidx.dat', 'fmp/mpk.dat', 'wld/data/W_Encount.ewb', 'ene/monster.dat'):
            found[name] = portraits.lz(data, block)[at:at + size]
    return found


def maps(found):
    index, pack = found['fmp/mpidx.dat'], found['fmp/mpk.dat']
    count = struct.unpack('<H', index[:2])[0]
    at = struct.unpack('>%dI' % count, pack[4:4 + 4 * count]) + (len(pack),)
    for i, number in enumerate(struct.unpack('<%dH' % count, index[2:2 + 2 * count])):
        one = pack[at[i]:at[i + 1]]
        if one and number != TESTS:
            yield portraits.lz(one, 0) if one[0] in (0x10, 0x11) else one


def battles(one):
    """The formations of a map: at random, and in its events."""
    flags, tiles = one[0x34], one[0x25] * one[0x26]
    layers = (3 if flags & 3 == 3 else 2) if one[0x22] != 0xff else (flags & 1) + (flags >> 1 & 1)
    at = 0x36 + tiles * (layers + 1 + (flags >> 3 & 1))
    chance = [struct.unpack('>H', one[at + 3 + 4 * i:at + 5 + 4 * i])[0] for i in range(one[at])]
    at += 1 + 4 * one[at]
    event = []
    for _ in range(one[0x35]):
        lines = struct.unpack('>H', one[at + 0x22:at + 0x24])[0]
        at += 0x24
        for _ in range(lines):
            if one[at] == 0x50:
                event.append(struct.unpack('>H', one[at + 10:at + 12])[0])
            at += 2 + one[at + 1]
    return chance, event


def world(data):
    for start in range(len(data)):
        at, found = start + 1, []
        for _ in range(data[start]):
            if at + 3 > len(data) or not 0 < data[at + 2] <= 16 or at + 3 + 6 * data[at + 2] > len(data):
                break
            found += [struct.unpack('<H', data[at + 7 + 6 * i:at + 9 + 6 * i])[0] for i in range(data[at + 2])]
            at += 3 + 6 * data[at + 2]
        else:
            if data[start] and at == len(data):
                return found
    return []


def enemies(tale):
    found = files(archive('data_%s.bin' % tale))
    form = found['btl/form.bin']
    offsets = struct.unpack('<1024H', form[:2048])
    chance, event = set(world(found.get('wld/data/W_Encount.ewb', b''))), set()
    for one in maps(found):
        a, b = battles(one)
        chance.update(a)
        event.update(b)
    out = []
    for number in sorted(chance) + sorted(event - chance):
        at = offsets[number] if number < 1024 else 0
        for i in range(form[at] if at else 0):
            enemy = struct.unpack('<H', form[at + 1 + 7 * i:at + 3 + 7 * i])[0]
            if enemy not in out:
                out.append(enemy)
    return out


def records(data):
    """ene/monster.dat: a count, and for each enemy its Japanese name (length first) and 45 bytes."""
    at, out = 2, []
    for _ in range(struct.unpack('<H', data[:2])[0]):
        at += 1 + data[at]
        out.append(data[at:at + 45])
        at += 45
    return out


def changes_of_edward():
    """(enemy, gil, the four drops) of those that aren't as in the other tales. Nothing else may change."""
    everyone, his = records(files(archive('res.bin'))['ene/monster.dat']), records(files(archive('data_gil.bin'))['ene/monster.dat'])
    for e in enemies('gil'):
        if his[e] != everyone[e]:
            if his[e][:9] + his[e][13:30] + his[e][38:] != everyone[e][:9] + everyone[e][13:30] + everyone[e][38:]:
                raise SystemExit('enemy %d of Edward changes in something else' % e)
            yield (e,) + struct.unpack('<I', his[e][9:13]) + struct.unpack('<4h', his[e][30:38])


if __name__ == '__main__':
    text = '// The enemies of each tale, by the number of the tale and theirs. Made by tools/bestiary_lists.py of ff4tay-recomp.\n'
    for tale in TALES:
        numbers, lines = [str(e) for e in enemies(tale)] + ['-1'], []
        for i in range(0, len(numbers), 24):
            lines.append('  ' + ', '.join(numbers[i:i + 24]))
        text += 'static const int16_t of_%s[] = {\n%s};\n' % (tale, ',\n'.join(lines))
        print(tale, len(numbers) - 1)
    text += 'static const int16_t *const of_tale[] = {%s};\n' % ', '.join('of_' + t for t in TALES)
    text += '// What changes in Edward\'s Tale, which has its own table: the gil and the items left.\n'
    text += 'static const struct { int16_t enemy; int32_t gil; int16_t drops[4]; } of_edward[] = {\n%s};\n' % ',\n'.join('  {%d, %d, {%d, %d, %d, %d}}' % c for c in changes_of_edward())
    open(sys.argv[1], 'w', newline='\n').write(text)
