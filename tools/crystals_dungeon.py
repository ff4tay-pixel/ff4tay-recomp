"""The Challenge Dungeon of The Crystals Part 3 (mod_crystals_dungeon), made from eight maps the makers left unused.

Usage:  python -I tools/crystals_dungeon.py ../recomp-tools/wii-recomp/recomp/runtime/crystals_dungeon_maps.h [folder for the new maps]

It reads the maps of the game (data_endC.bin), puts them right and writes what changes in each, never the maps themselves.
runtime/crystals_dungeon.c makes them again from the player's own game. What was wrong with them:
- 9000, 9002, 9003 and 9005 ask for the sheet of tiles 1 (crystal), but their numbers are those of sheet 2 (ruins).
- Their animated tiles (events of kind 2) are numbers of an older sheet, so loose tiles float around. They're taken out.
- 9102 and 9103 are right, but their ways out lead to 9101, which is another map now.
Then the maps are joined: The Depths B29 (9290) -> 9000 -> 9001 -> 9002 (-> 9003, with treasure) -> 9004 -> 9005 -> 9102 -> 9103.
It has three parts: B1, B2, and B3 with B4. Each begins with the party setup, and whoever was in the party of one can't be in those that
follow. A guardian closes the way at the end of B1, B2 and B3. There's no saving inside, so no game is ever saved with characters missing.
"""
import difflib
import itertools
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import bestiary_lists

TILES, EVENT = 0x36, 0x22
PERSON, TOUCHED, ANIMATED, CHEST, RUNS = 0, 1, 2, 3, 5
DOWN, UP = 0, 1
WALL, SAVE_HERE = 1, 0x13  # The second is in the maps as they were.
RUINS, CRYSTAL = 2, 1
PAD_B29 = 0x5b  # The first of three pictures.
NO_ESCAPE = 3  # Of byte 0x33 of a map: 1 lets Warp work, 2 Teleport.
B29 = 9290
# Enemies, each with the size of its picture in mind: (number, x, y).
LICH, MARILITH, KRAKEN, TIAMAT, ASTAROTH, BEELZEBUL, IRON_GIANT, KING_BEHEMOTH, TWINHEAD, CERBERUS, ECHIDNA, AHRIMAN, GILGAMESH = range(500, 513)
ULTROS = 516
CRYSTAL_FIEND = 577  # A new one: crystals_dungeon.c makes it.
FIRST_FORMATION = 910
NEW_FORMATIONS = [
    ((LICH, 0, 52), (MARILITH, 64, 8)),
    ((KRAKEN, 0, 52), (TIAMAT, 72, 4)),
    ((ASTAROTH, 8, 64), (BEELZEBUL, 80, 32)),
    ((ECHIDNA, 8, 0), (CERBERUS, 72, 72)),
    ((TWINHEAD, 0, 80), (AHRIMAN, 84, 12)),
    ((IRON_GIANT, 4, 24), (KING_BEHEMOTH, 84, 60)),
    ((GILGAMESH, 16, 24), (ULTROS, 88, 84)),
    ((CRYSTAL_FIEND, 24, 20),)]
OMEGA, SHINRYU, GHOST_TRAIN, ULTIMA_WEAPON = 543, 544, 547, 548  # Formations of the game.
NORMAL_BATTLE, GUARDIAN_MUSIC, TRIAL_MUSIC = 7, 28, (28, 44)  # Battle 1; The Dreadful Fight; that one and The Final Battle.
# Formation, how it starts (3 for the train, as in its own battle) and the hint. The guardians, in an order drawn each time, and
# for each trial, those it's drawn from.
GUARDS = [
    (910, 0, 'A cold breath from the grave...\nand beside it, the hiss of a burning blade.'),
    (911, 0, 'The sea rises, black and deep...\nto meet the storm above it.'),
    (912, 0, 'The gates of Hell stand open.\nIts lords have come out to greet you.')]
TRIALS = [
    [(913, 0, 'Three throats growl in the dark...\nSomething that hangs above them licks its lips.'),
     (914, 0, 'A single eye is watching you.\nTwo heads argue over who will eat first.'),
     (915, 0, 'The ground shakes under steel and horn.'),
     (GHOST_TRAIN, 3, 'A whistle, far away... It comes for the dead,\nand it does not stop for the living.'),
     (916, 0, 'Someone is boasting about his swords...\nand someone else smells of seafood.')],
    [(OMEGA, 0, 'Something without a heart begins to move.\nNo one has ever made it stop.'),
     (SHINRYU, 0, 'A roar shakes the light itself.\nThe lord of all dragons is awake.'),
     (ULTIMA_WEAPON, 0, 'A power left over from an ancient war...\nIt was made only to destroy.')]]
GOLDEN_APPLE, SILVER_APPLE, SOMA_DROP, ADAMANTITE = 223, 224, 225, 247
TAILS = {375: 'Red Tail', 343: 'Blue Tail', 364: 'Green Tail', 379: 'Black Tail', 408: 'White Tail', 398: 'Purple Tail', 249: 'Pink Tail',
         425: 'Gold Tail', 426: 'Silver Tail', 431: 'Bronze Tail', 437: 'Gray Tail', 443: 'Ebony Tail', 461: 'Rainbow Tail'}
GEAR = {83: 'Artemis Bow', 72: 'Rune Axe', 39: 'Wyvern Lance', 55: 'Dragon Whisker', 172: 'Crystal Ring', 128: 'Glass Mask', 489: 'Phase Cutter',
        491: 'Phase Helm', 490: 'Phase Body', 493: 'Phase Shield', 492: 'Phase Knuckle', 228: 'Lustful Lali-ho'}
NAMES = {GOLDEN_APPLE: 'Golden Apple', SILVER_APPLE: 'Silver Apple', SOMA_DROP: 'Soma Drop', ADAMANTITE: 'Adamantite', **TAILS, **GEAR}
REWARDS = [GOLDEN_APPLE] * 4 + [SOMA_DROP] * 4 + [None] * 8 + [ADAMANTITE] * 4  # Of 20. None: one of the tails.
# The sellers: one for each pair of floors, in one of these places, with one of the goods. Drawn each time the party comes in.
COMMON = [(SILVER_APPLE, 20000), (GOLDEN_APPLE, 50000), (SOMA_DROP, 50000)]
GOODS = COMMON + [(item, 500000) for item in GEAR]
KINDS = [0] * 3 + [1] * 2  # Of five sellers, how many have something common and how many gear.
GOODS_BITS = 4  # What each has is a number, with a flag for each bit.
SELLERS = [[(9000, 10, 12), (9000, 3, 13), (9001, 21, 9), (9001, 4, 10)],
           [(9002, 7, 11), (9002, 27, 18), (9002, 13, 23), (9003, 10, 6)],
           [(9004, 12, 14), (9005, 17, 32), (9005, 27, 30), (9005, 26, 15)]]
RABBIT = 0x19  # As Namingway and the others of his family.
FIRST_FLAG = 0x1d0  # These, up to 0x1E7, are used by no tale. First where the sellers are, then what they have.
BEATEN, ORDER = 0x1e8, 0x1eb  # Up to 0x1F0: the guardians beaten, and which of the six orders they stand in. Not in the maps of Part 3.
TEST_HERE, TEST_FORMATION, TEST_HIDDEN = (9000, 11, 4), 917, 0x1f3  # Where the new enemy is tried, and a flag that stays clear.
INSIDE, HALFWAY = 0x1f1, 0x1f2  # From the light until the way out, for crystals_dungeon.c too; the first trial is overcome.
ORDERS = list(itertools.permutations(range(3)))
# Where each guardian stands, in front of the way on, with where that is and where one can come in from before.
GUARDIANS = [(9001, 11, 6, (11, 5), (11, 12)), (9002, 14, 31, (14, 32), (14, 6)), (9005, 20, 19, (20, 18), (8, 22))]
GUARDIAN = 0x1c  # As the bosses of the Depths.
FIRST_CHEST = 73  # The flags of chests are the same for Parts 2 and 3, which use up to 72 and from 100 on.
FIRST_TEXT, TEXT_ROOM = 1900, 100
TEXTS = []
RESTING = '*' * 48 + '\n' + '*' * 48  # crystals_dungeon.c writes the names over it.


def text(words):
    """The number of a text, which is added if it's new."""
    if words not in TEXTS:
        TEXTS.append(words)
    assert len(TEXTS) <= TEXT_ROOM and all(len(l) <= 52 for l in words.split('\n')) and words.count('\n') < 2, words
    return FIRST_TEXT + TEXTS.index(words)


def obtained(item): return text('Obtained %s!' % NAMES[item])


MUSIC, FANFARE = 60, 0x3e  # Ending 3, which goes round.
CRYSTAL_PLACE = 0x2a  # The background of the battles.

# map: sheet, palette, background of its battles, chance of one (of 255), formations, items of its chests, floor
MAPS = {
    9000: (RUINS, 4, 0x35, 6, (50, 51, 52, 31), (211, 223), 'Ｂ１Ｆ'),
    9001: (RUINS, 5, 0x35, 0, (), (210, 227), 'Ｂ１Ｆ'),
    9002: (RUINS, 1, 0x32, 6, (50, 51, 52, 53, 54, 55), (211, 225, 247, 322, 212, 224), 'Ｂ２Ｆ'),
    9003: (RUINS, 2, 0x33, 7, (52, 53, 54, 55, 39), (322, 225, 124, 174), 'Ｂ２Ｆ'),
    9004: (RUINS, 3, 0x34, 7, (53, 54, 55, 39, 41), (322, 211), 'Ｂ３Ｆ'),
    9005: (RUINS, 3, 0x34, 8, (71, 72, 73, 39), (225, 322, 223), 'Ｂ３Ｆ'),
    9102: (CRYSTAL, 0, CRYSTAL_PLACE, 0, (), (), 'Ｂ４Ｆ'),
    9103: (CRYSTAL, 0, CRYSTAL_PLACE, 0, (), (), 'Ｂ４Ｆ'),
}


def word(v):
    return [v >> 8, v & 255]


def line(op, *data):
    return bytes([op, len(data), *data])


LABEL, END = line(0x56), line(0x57)
DARK, LIGHT = line(0x2a, 0, 0, 0, 0, 0, 6), line(0x2a, 1, 0, 0, 0, 0, 6)
OPEN_SETUP, STOP_MUSIC = line(0x16), line(0x37)


def say(text): return line(0x00, *word(text), 0, 0, 0, 1)
def ask(yes, no, text): return line(0x3b, *word(yes), *word(no), *word(text))
def go(where, x, y, looking): return line(0x41, *word(where), 0, x, y, looking)
def sound(number): return line(0x36, number)
def music(number): return line(0x35, number)
def wait(tenths): return line(0x32, tenths)
def set_flag(bank, flag, value=1): return line(0x04, bank, *word(flag), value)
def if_set(to, bank, flag): return line(0x3d, bank, *word(to), *word(flag), 0x80 | bank)
def give(item): return line(0x08, *word(item), 1)
def battle(formation, track, start): return line(0x50, CRYSTAL_PLACE, track, 0, 0, 0, 0, 0, 0, *word(formation), start)
def go_to(to): return line(0x3f, *word(to))
def any_of(to): return line(0x40, len(to), *(b for t in to for b in word(t)))
def pay(gil): return line(0x07, *struct.pack('>i', -gil))
def if_poorer(to, gil): return line(0x3d, 0, *word(to), 0, 0, 1, 3, 0, 0, *struct.pack('>I', gil))  # Variable 1 is the Gil.
def hide(person): return line(0x21, person, 0)


# The line that sets the party, with a mark instead of it: crystals_dungeon.c writes there who it is, as the game gets to it.
PARTY_MARK, ENTER, CHOSEN, REST, NEXT, LEAVE = 0x7a, 0, 1, 2, 3, 4
def set_party(step): return line(0x17, PARTY_MARK, step, 0xff, 0xff, 0xff, 0)


def script(parts):
    """The lines of an event. A name is a place to go to; what needs the number of one is a function of the places."""
    places = {part: i for i, part in enumerate(parts) if isinstance(part, str)}
    return [LABEL if isinstance(part, str) else part(places) if callable(part) else part for part in parts]


class Map:
    def __init__(self, data):
        self.head = bytearray(data[:TILES])
        self.w, self.h = data[0x25], data[0x26]
        flags, n, at = data[0x34], self.w * self.h, TILES
        self.count = (flags & 1) + (flags >> 1 & 1)
        assert data[0x22] == 0xff
        self.layers = [bytearray(data[at + i:at + self.count * n:self.count]) for i in range(self.count)]
        at += self.count * n
        self.walls = [bytearray(data[at + i * n:at + (i + 1) * n]) for i in range(1 + (flags >> 3 & 1))]
        at += n * len(self.walls)
        self.battles = [data[at + 1 + 4 * i:at + 5 + 4 * i] for i in range(data[at])]
        at += 1 + 4 * data[at]
        self.events = []
        for _ in range(data[0x35]):
            head, count, lines = bytearray(data[at:at + EVENT]), struct.unpack('>H', data[at + EVENT:at + EVENT + 2])[0], []
            at += EVENT + 2
            for _ in range(count):
                lines.append(bytes(data[at:at + 2 + data[at + 1]]))
                at += 2 + data[at + 1]
            self.events.append([head, lines])
        assert at == len(data)

    def bytes(self):
        self.head[0x35] = len(self.events)
        out = bytes(self.head) + bytes(v for cell in zip(*self.layers) for v in cell) + b''.join(self.walls)
        out += bytes([len(self.battles)]) + b''.join(self.battles)
        for head, lines in self.events:
            out += bytes(head) + struct.pack('>H', len(lines)) + b''.join(lines)
        return out

    def at(self, x, y): return y * self.w + x

    def event(self, number): return next(e for e in self.events if e[0][0] == number)

    def add(self, like, x, y, lines, **more):
        """An event with the first bytes of another."""
        head, used = bytearray(like), {e[0][0] for e in self.events}
        head[0:5] = next(i for i in range(1, 256) if i not in used), x, y, 1, 1
        for where, value in more.items():
            head[int(where[1:], 16)] = value
        self.events.append([head, list(lines)])

    def tile(self, x, y, tile):
        for i, layer in enumerate(self.layers):
            layer[self.at(x, y)] = 0 if i else tile

    def clear_animated(self):
        for head, _ in [e for e in self.events if e[0][5] == ANIMATED]:
            for y in range(head[2], min(head[2] + head[4], self.h)):
                for x in range(head[1], min(head[1] + head[3], self.w)):
                    self.layers[0][self.at(x, y)] = 0
        self.events = [e for e in self.events if e[0][5] != ANIMATED]

    def reached(self, starts):
        """The cells that can be walked to. Touching one that leads to another place of the map goes there; to another map, ends."""
        leads = {(e[0][1], e[0][2]): l for e in self.events if e[0][5] == TOUCHED for l in e[1] if l[0] in (0x20, 0x41)}
        left = [(x, y, 0) for x, y in starts]
        seen = set(left)

        def see(cell):
            if cell not in seen:
                seen.add(cell)
                left.append(cell)
        while left:
            x, y, level = left.pop()
            for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if not (0 <= a < self.w and 0 <= b < self.h) or self.walls[level][self.at(a, b)] == WALL:
                    continue
                lead = leads.get((a, b))
                if lead:
                    seen.add((a, b, level))
                    if lead[0] == 0x20:
                        see((lead[4], lead[5], level))
                    continue
                # Where there are bridges: on a 2 one goes up to the second level, on a 3 down to the first.
                value = self.walls[level][self.at(a, b)]
                see((a, b, 1 if len(self.walls) > 1 and not level and value == 2 else 0 if level and value == 3 else level))
        return {(x, y) for x, y, _ in seen}


def choose(part, *before):
    """The party setup for a part. Then no one else can join until the next."""
    return [say(text("Part %d of 3: choose your party!\nThey can't be chosen again for the other parts." % part if part < 3 else
                     'Part 3 of 3: choose your party!\nThey must go on to the very end.')),
            DARK, *before, OPEN_SETUP, LIGHT, set_party(CHOSEN)]


def leave():
    """Out of the dungeon, where the light is, with everyone back."""
    return [DARK, set_party(LEAVE), set_flag(1, INSIDE, 0), go(B29, 9, 6, DOWN), END]


def trials():
    """Two battles for the party of the third part, each drawn from a few, with time to heal between them. Then what's won."""
    parts = ['start', lambda at: if_set(at['ask 1'], 1, HALFWAY),
             say(text('Two trials await here, one after the other.\nThe same party must overcome them both!'))]
    for n, battles in enumerate(TRIALS):
        names = ['%d %d' % (n, i) for i in range(len(battles))]
        question = text(('Face the first trial?', 'Face the last trial?')[n])
        parts += ['ask %d' % n, lambda at, n=n, question=question: ask(at['yes %d' % n], at['no %d' % n], question), 'no %d' % n, END, 'yes %d' % n]
        parts += [lambda at, names=names: any_of([at[name] for name in names])]
        for name, (formation, start, hint) in zip(names, battles):
            parts += [name, say(text(hint)), STOP_MUSIC, battle(formation, TRIAL_MUSIC[n], start), lambda at, n=n: go_to(at['after %d' % n])]
        parts += ['after %d' % n, LIGHT, music(MUSIC), wait(10)]
        if not n:
            parts += [set_flag(1, HALFWAY), say(text('One trial is left. Catch your breath,\nand come back here when you are ready.')), END]
    parts += [music(FANFARE), say(text('The two trials have been overcome!')),
              lambda at: any_of([at['item %s' % item] for item in REWARDS])]
    for item in (GOLDEN_APPLE, SOMA_DROP, ADAMANTITE):
        parts += ['item %d' % item, give(item), say(obtained(item)), lambda at: go_to(at['end'])]
    parts += ['item None', lambda at: any_of([at['item %d' % item] for item in TAILS])]
    for item in TAILS:
        parts += ['item %d' % item, give(item), say(obtained(item)), lambda at: go_to(at['end'])]
    return script(parts + ['end', *leave()])


def seller_flag(group, place): return FIRST_FLAG + sum(map(len, SELLERS[:group])) + place
def goods_flag(group, bit): return seller_flag(len(SELLERS), 0) + group * GOODS_BITS + bit


def guards(number, person):
    """A guardian: the hint, the battle and, but for the last, the party of the next part."""
    parts = ['start', *(lambda at, i=i: if_set(at['pair %d' % ORDERS[i][number]], 1, ORDER + i) for i in range(len(ORDERS))),
             lambda at: go_to(at['pair %d' % number])]
    for n, (formation, start, hint) in enumerate(GUARDS):
        parts += ['pair %d' % n, say(text(hint)), lambda at, n=n: ask(at['fight %d' % n], at['no'], text('Fight the guardian?')),
                  'fight %d' % n, STOP_MUSIC, battle(formation, GUARDIAN_MUSIC, start), lambda at: go_to(at['won'])]
    parts += ['no', END, 'won', set_flag(1, BEATEN + number), hide(person), LIGHT, music(MUSIC), wait(10)]
    if number == len(GUARDIANS) - 1:
        parts += [say(text('The last guardian has fallen.\nThe way to the fourth floor is open!'))]
    else:
        parts += [set_party(REST), say(text('The guardian has fallen, and its seal is broken.\nThese will rest until the end:')), say(text(RESTING)),
                  *choose(number + 2, set_party(NEXT))]
    parts += [END]
    return script(parts)


def tries():
    """The new enemy, as many times as wanted."""
    return script(['start', lambda at: ask(at['yes'], at['no'], text('Fight the Crystal Fiend?')), 'no', END, 'yes', STOP_MUSIC,
                   battle(TEST_FORMATION, GUARDIAN_MUSIC, 0), LIGHT, music(MUSIC), END])


def enter():
    """The light on B29: draws the sellers, the order of the guardians and has the first party chosen."""
    parts = ['start', say(text('A strange light leads to a place no map shows.\nIt has three parts, each for a different party.')), lambda at: ask(at['yes'], at['no'], text('No way out until the fourth floor, and no saving\nuntil you leave. Step into the light?')),
             'no', END, 'yes', sound(0x0c), DARK]
    parts += [set_flag(1, flag, 0) for flag in range(FIRST_FLAG, goods_flag(len(SELLERS), 0))]
    parts += [set_flag(1, flag, 0) for flag in range(BEATEN, TEST_HIDDEN + 1)]
    parts += [lambda at: any_of([at['order %d' % i] for i in range(len(ORDERS))])]
    for i in range(len(ORDERS)):
        parts += ['order %d' % i, set_flag(1, ORDER + i), lambda at: go_to(at['ordered'])]
    parts += ['ordered']
    for group, places in enumerate(SELLERS):
        def draw(what, flags):
            """One of some lists of flags is set."""
            names, after = ['%s %d %d' % (what, group, i) for i in range(len(flags))], 'after %s %d' % (what, group)
            lines = [lambda at: any_of([at[name] for name in names])]
            for name, some in zip(names, flags):
                lines += [name, *(set_flag(1, flag) for flag in some), lambda at: go_to(at[after])]
            return lines + [after]
        number = [[goods_flag(group, bit) for bit in range(GOODS_BITS) if goods >> bit & 1] for goods in range(len(GOODS))]
        parts += draw('place', [[seller_flag(group, i)] for i in range(len(places))])
        parts += [lambda at, group=group: any_of([at['%s %d' % (('common', 'gear')[kind], group)] for kind in KINDS]), 'common %d' % group]
        parts += draw('common goods', number[:len(COMMON)])
        parts += [lambda at, group=group: go_to(at['drawn %d' % group]), 'gear %d' % group]
        parts += draw('gear goods', number[len(COMMON):]) + ['drawn %d' % group]
    return script(parts + [LIGHT, set_flag(1, INSIDE), *choose(1, set_party(ENTER)), DARK, go(9000, 10, 4, DOWN), END])


def sells(group, place, person):
    parts = ['start', say(text('Psst! I hop all over, even down here.\nI carry only one thing, but a rare one!'))]

    def find(bit, low):  # Which number it is, from its highest bit.
        if bit < 0:
            return [lambda at: go_to(at['offer %d' % low])] if low < len(GOODS) else [END]
        high = 'bit %d %d' % (bit, low)
        return [lambda at: if_set(at[high], 1, goods_flag(group, bit)), *find(bit - 1, low), high, *find(bit - 1, low | 1 << bit)]
    parts += find(GOODS_BITS - 1, 0) + ['no', END]
    for i, (item, gil) in enumerate(GOODS):
        offer = text('%s for %s Gil.\nWill you buy it?' % (NAMES[item], format(gil, ',')))
        parts += ['offer %d' % i, lambda at, i=i, offer=offer: ask(at['yes %d' % i], at['no'], offer),
                  'yes %d' % i, lambda at, gil=gil: if_poorer(at['poor'], gil), sound(0x2a), pay(gil), give(item), say(obtained(item)),
                  set_flag(1, seller_flag(group, place), 0), DARK, hide(person), LIGHT, END]
    return script(parts + ['poor', say(text("You don't have enough Gil! I'll wait here.")), END])


def rebuild(originals):
    """{number: (the original as it's compared, whether its first layer is dropped, the new map)}"""
    parts = {n: Map(originals[n]) for n in list(MAPS) + [B29, 9011, 9051]}
    pad = parts[B29].event(0x02)[0]  # The one that leads down from B29.
    glow = next(e[0] for e in parts[B29].events if e[0][5] == ANIMATED and e[0][0x16:0x19] == b'\3\3\2')
    merchant = parts[9011].event(0x06)[0]
    boss = parts[9051].event(0x02)[0]
    flat, opened = {}, 0
    for number, (sheet, palette, place, chance, formations, items, floor) in MAPS.items():
        m = parts[number]
        name = 'チャレンジダン;ジョン'.encode('cp932') + floor.encode('cp932')
        m.head[:0x20] = name.ljust(0x20, b'\0')
        m.head[0x21], m.head[0x23] = sheet, palette
        m.head[0x29], m.head[0x2a], m.head[0x2b], m.head[0x2d], m.head[0x33] = MUSIC, NORMAL_BATTLE, place, chance, 7
        m.clear_animated()
        if number == 9000:  # All its drawing is in the second layer, over the characters in other maps. It has no first one now.
            assert not any(m.layers[0])
            del m.layers[0]
            m.head[0x34] = 0x11
        flat[number] = number == 9000
        m.battles = [bytes([10, 0, *word(f)]) for f in formations]
        chests = {}
        for head, _ in m.events:
            if head[5] == CHEST:  # Those of 9005 are there twice, as the map goes round: the same flag.
                if head[0x16] not in chests:
                    chests[head[0x16]] = items[len(chests)], FIRST_CHEST + opened
                    opened += 1
                item, head[0x16] = chests[head[0x16]]
                head[0x18], head[0x19], head[0x1a] = *word(item), 0
        assert len(chests) == len(items)

    for number in MAPS:  # Neither Warp nor Teleport, nor what does the same.
        parts[number].head[0x33] &= ~NO_ESCAPE
    m = parts[9001]  # The crest in the middle was a place to save. Two floors ended as if cut: they get the usual edge.
    for x, y in ((0x1c, 9), (0x19, 0)):
        m.tile(x, y, 0x06)
        m.tile(x, y + 1, 0x16)
    m.walls[0] = bytearray(0 if wall == SAVE_HERE else wall for wall in m.walls[0])
    parts[9005].event(0x18)[1] = [DARK, go(9102, 6, 16, UP)]
    m = parts[9102]
    m.event(0x01)[1] = [DARK, go(9103, 17, 32, UP)]
    m.event(0x02)[1] = [DARK, go(9005, 20, 19, DOWN)]
    m.event(0x03)[1] = script(['start', lambda at: ask(at['yes'], at['no'], text('Return to the Depths?')), 'no', END, 'yes', *leave()])
    m = parts[9103]
    m.event(0x01)[1] = [DARK, go(9102, 10, 6, DOWN)]
    m.add(pad, 17, 10, trials())
    m = parts[B29]
    m.tile(9, 7, PAD_B29)
    m.add(glow, 9, 7, [])
    m.add(pad, 9, 7, enter())
    for group, places in enumerate(SELLERS):
        for place, (number, x, y) in enumerate(places):
            m, flag = parts[number], seller_flag(group, place)
            m.add(merchant, x, y, [], _13=RABBIT, _6=1, _7=1, _8=flag >> 8, _9=flag & 255, _a=0x81)
            m.events[-1][1] = sells(group, place, m.events[-1][0][0])
    for n, (number, x, y, _, _) in enumerate(GUARDIANS):
        m, flag = parts[number], BEATEN + n
        m.add(boss, x, y, [], _13=GUARDIAN, _6=1, _7=1, _8=flag >> 8, _9=flag & 255, _a=1)
        m.events[-1][1] = guards(n, m.events[-1][0][0])
    number, x, y = TEST_HERE
    parts[number].add(boss, x, y, tries(), _13=GUARDIAN, _6=1, _7=1, _8=TEST_HIDDEN >> 8, _9=TEST_HIDDEN & 255, _a=1)
    flat[B29] = False
    return {n: (flat[n], parts[n]) for n in flat}


def check(maps):
    """Everything can be walked to, and every way leads to a place where one can stand."""
    arrivals = {n: set() for n in maps}
    for number, (_, m) in maps.items():
        for head, lines in m.events:
            for l in lines:
                if l[0] == 0x41 and l[2] << 8 | l[3] in maps:
                    arrivals[l[2] << 8 | l[3]].add((l[5], l[6]))
    arrivals[B29].add((7, 2))
    for number, (_, m) in maps.items():
        voids = [(x, y) for x, y in m.reached(arrivals[number]) if not any(layer[m.at(x, y)] for layer in m.layers)]
        if number in (9000, 9005):  # Their walls were left open in places.
            for x, y in voids:
                m.walls[0][m.at(x, y)] = WALL
            voids = []
        seen = m.reached(arrivals[number])
        for head, _ in m.events:  # Wherever they are, the sellers don't close the way.
            if head[5] == PERSON and (head[0x13] == RABBIT or (number, head[1], head[2]) == TEST_HERE):
                cell = m.at(head[1], head[2])
                assert (head[1], head[2]) in seen and not m.walls[0][cell], (number, head[1], head[2])
                m.walls[0][cell] = WALL
                assert len(m.reached(arrivals[number])) == len(seen) - 1, (number, head[1], head[2])
                m.walls[0][cell] = 0
        for where, x, y, way, start in GUARDIANS:
            if where == number:
                cell = m.at(x, y)
                assert start in seen and (x, y) in seen and way in seen and not m.walls[0][cell], (number, x, y)
                m.walls[0][cell] = WALL
                assert way not in m.reached([start]), (number, 'there is a way round the guardian')
                m.walls[0][cell] = 0
        wanted = {(h[1], h[2]) for h, _ in m.events if h[5] in (TOUCHED, CHEST)} | arrivals[number]
        if number == 9005:  # The other half of its chests is seen past where the map goes round.
            wanted -= {(h[1], h[2]) for h, _ in m.events if h[5] == CHEST and (h[2] > 36 or h[2] < 8)}
        lost = {(x, y) for x, y in wanted if not {(x, y), (x, y + 1), (x, y - 1), (x + 1, y), (x - 1, y)} & seen}
        for x, y in arrivals[number]:
            if m.walls[0][m.at(x, y)] == WALL:
                lost.add((x, y))
        print(number, '%dx%d' % (m.w, m.h), 'cells to walk', len(seen), 'of them empty', sorted(voids), 'not reached', sorted(lost))
        yield number, not lost


def print_of(data):
    h = 2166136261
    for b in data:
        h = (h ^ b) * 16777619 & 0xffffffff
    return h


def seen_flat(data):
    """The original without the first of its two layers, as crystals_dungeon.c reads it."""
    n = data[0x25] * data[0x26]
    return data[:TILES] + data[TILES + 1:TILES + 2 * n:2] + data[TILES + 2 * n:]


def changes(old, new):
    """Pairs of how many bytes to copy and how many to leave out, then what's new: 16 bits, 16 bits, 16 bits and the bytes."""
    out, copied, at = [], 0, 0
    for kind, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if kind == 'equal':
            copied = b - a
        else:
            out += [*word(copied), *word(b - a), *word(d - c), *new[c:d]]
            copied = 0
    out += [*word(copied), 0, 0, 0, 0]
    made = b''
    i = at = 0
    while i < len(out):
        copy, skip, fresh = (out[i + k] << 8 | out[i + k + 1] for k in (0, 2, 4))
        made += old[at:at + copy] + bytes(out[i + 6:i + 6 + fresh])
        at += copy + skip
        i += 6 + fresh
    assert made == new
    return out


if __name__ == '__main__':
    found = bestiary_lists.files(bestiary_lists.archive('data_endC.bin'))
    index, pack = found['fmp/mpidx.dat'], found['fmp/mpk.dat']
    count = struct.unpack('<H', index[:2])[0]
    starts = struct.unpack('>%dI' % count, pack[4:4 + 4 * count]) + (len(pack),)
    originals = {}
    for i, number in enumerate(struct.unpack('<%dH' % count, index[2:2 + 2 * count])):
        one = pack[starts[i]:starts[i + 1]]
        if one:
            originals[number] = bytes(bestiary_lists.portraits.lz(one, 0) if one[0] in (0x10, 0x11) else one)
    assert all(Map(originals[n]).bytes() == originals[n] for n in list(MAPS) + [B29])
    maps = rebuild(originals)
    if not all([good for _, good in check(maps)]):
        raise SystemExit('something can\'t be reached')
    out = '// What changes in the maps of the Challenge Dungeon of The Crystals Part 3. Made by tools/crystals_dungeon.py of ff4tay-recomp.\n'
    table = []
    for number, (flat, m) in maps.items():
        old, new = originals[number], m.bytes()
        data = changes(seen_flat(old) if flat else old, new)
        out += 'static const uint8_t map_%d[] = {\n' % number
        out += ',\n'.join('  ' + ', '.join(map(str, data[i:i + 32])) for i in range(0, len(data), 32)) + '};\n'
        table.append('  {%d, 0x%08xu, %d, %d, %d, sizeof map_%d, map_%d}' % (len(old), print_of(old), len(new), flat, number, number, number))
        print(number, len(old), '->', len(new), 'in', len(data))
        if len(sys.argv) > 2:
            open(os.path.join(sys.argv[2], '%d.map' % number), 'wb').write(new)
    out += 'static const NewMap new_maps[] = {  // Bytes and print of the original, bytes of the new one, whether its first layer is left out.\n' + ',\n'.join(table) + '};\n'
    out += 'static const char *const texts[] = {\n' + ''.join('  "%s",\n' % t.replace('\n', '\\n') for t in TEXTS) + '};\n'
    out += 'static const struct { int count; uint16_t enemies[MOST_ENEMIES][3]; } formations[] = {  // Number, x, y.\n'
    out += ''.join('  {%d, {%s}},\n' % (len(f), ', '.join('{%d, %d, %d}' % e for e in f)) for f in NEW_FORMATIONS) + '};\n'
    open(sys.argv[1], 'w', newline='\n').write(out)
