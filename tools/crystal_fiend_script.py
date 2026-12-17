"""What the Crystal Fiend does in battle, for btl/eth.bin. The format is in docs/enemy_scripts.md of ff4tay-disassembly.

Usage:  python -I tools/crystal_fiend_script.py ../recomp-tools/wii-recomp/recomp/runtime/crystal_fiend_script.h

A script is a list. An instruction is bytes; a string is a place to jump to; when(condition, ...) does what follows only if it's true.
First it's blue: ice, and it answers magic with ice. Under half of its HP it breaks, turns crimson and quicker, and all of it is fire:
then ice hurts it and fire heals it.
"""
import struct
import sys

PICTURE, CRIMSON = 184, 2
TURN, STAGE, SPEED, MAGIC, HP, HP_PERCENT, CHANCE = 0, 1, 0xc, 0xe, 0x10, 0x13, 0x21
SLOW, FIRA, FIRAGA, BLIZZARA, BLIZZAGA, FLARE, FALL, HELLFIRE, DIAMOND_DUST = 7, 30, 31, 33, 34, 48, 123, 242, 248
ATTACK = 0x800
ONE, PARTY, SELF, CHOSEN = 0, 0x10, 0x20, 0x22
FIRE, ICE = 0, 1  # Bits of the elements.
RESISTS, WEAK = 0x80, 0x90
PHYSICAL, MAGICAL, ANY_HIT, FALLS, KEEPS_TURN = 0x40, 0x41, 0x60, 0x66, 0x69


def word(v): return struct.pack('<H', v & 0xffff)
def do(action): return b'\x10' + word(action)
def put(variable, value): return bytes([0x20, variable]) + word(value)
def clear(flag): return bytes([0x22, flag])
def on(flag): return bytes([0x23, flag])
def target(mode): return bytes([0x26, mode])
def wait(n): return bytes([0x80, n])
def sound(n): return bytes([0x71, n])
def flash(): return bytes([0xe0, 0x10, 12, 1, 3, 0])  # As in a battle of the game.
def change(picture, palette): return bytes([0xa0, picture, palette])
def says(text): return bytes([0x61, len(text)]) + text.encode('ascii') + b'\x90\x05'  # The banner, and it goes.
WHO_DID_IT = b'\x27' + word(0x800)
END, AGAIN = b'\x41', b'\x42'  # AGAIN: the turns start from 1.


class Jump:
    def __init__(self, to): self.to = to


class When:
    def __init__(self, opcode, rest, inside): self.opcode, self.rest, self.inside = opcode, rest, inside


def is_at(variable, value, *inside): return When(0x33, bytes([variable]) + word(value), inside)
def under(variable, value, *inside): return When(0x34, bytes([variable]) + word(value), inside)
def hit(flag, *inside): return When(0x31, bytes([flag]), inside)  # And it's forgotten.


def strong(magic, *lines): return (put(MAGIC, magic), *lines, put(MAGIC, USUAL_MAGIC))


USUAL_MAGIC = 45  # As the record says.
MAIN = [
    is_at(STAGE, 0, put(STAGE, 1), clear(FALLS), says('Crystal Fiend: You woke me from the light...')),
    under(HP, 1, Jump('falls')),
    is_at(STAGE, 1,
          under(HP_PERCENT, 50, Jump('breaks')),
          is_at(TURN, 1, target(PARTY), do(DIAMOND_DUST), END),
          is_at(TURN, 2, do(ATTACK), under(CHANCE, 40, target(ONE), do(ATTACK)), END),
          under(CHANCE, 50, target(ONE), *strong(60, do(BLIZZAGA)), AGAIN),
          target(PARTY), do(SLOW), AGAIN),
    is_at(TURN, 1, target(PARTY), do(HELLFIRE), END),
    is_at(TURN, 2, do(ATTACK), target(ONE), do(ATTACK), END),
    is_at(TURN, 3, under(CHANCE, 50, target(PARTY), do(FIRAGA), END), target(ONE), *strong(60, do(FIRAGA)), END),
    target(ONE), do(FLARE), AGAIN]
REACTION = [
    on(KEEPS_TURN),
    is_at(STAGE, 0, clear(FALLS)),  # Hit before its first turn.
    under(HP, 1, 'falls', says('Crystal Fiend: The light... is going out...'), on(FALLS), target(SELF), do(FALL), END),
    under(STAGE, 2,
          under(HP_PERCENT, 50,
                'breaks', put(STAGE, 2), put(TURN, 0), clear(ANY_HIT),
                says('Crystal Fiend: My ice... You have broken my ice!'),
                flash(), change(PICTURE, CRIMSON), wait(10),
                says('Crystal Fiend: Now burn in what it held back!'),
                clear(RESISTS + ICE), on(RESISTS + FIRE), clear(WEAK + FIRE), on(WEAK + ICE),
                put(SPEED, 62), END),
          hit(MAGICAL, under(CHANCE, 40, WHO_DID_IT, target(CHOSEN), do(BLIZZARA), END)),
          END),
    hit(PHYSICAL, under(CHANCE, 35, do(ATTACK), END)),
    hit(MAGICAL, under(CHANCE, 35, WHO_DID_IT, target(CHOSEN), do(FIRA), END)),
    END]


def assemble(main, reaction):
    out, places, jumps = bytearray(2), {}, []

    def add(lines):
        for line in lines:
            if isinstance(line, str):
                assert line not in places
                places[line] = len(out)
            elif isinstance(line, Jump):
                out.append(0x40)
                jumps.append((len(out), line.to))
                out.extend(b'\0\0')
            elif isinstance(line, When):
                out.append(line.opcode)
                at = len(out)
                out.extend(b'\0\0' + line.rest)
                add(line.inside)
                out[at:at + 2] = word(len(out) - at)
            else:
                out.extend(line)
    add(main)
    out[0:2] = word(len(out))
    add(reaction)
    for at, to in jumps:
        out[at:at + 2] = struct.pack('<h', places[to] - at)
    return bytes(out)


if __name__ == '__main__':
    made = assemble(MAIN, REACTION)
    text = '// The battle script of the Crystal Fiend. Made by tools/crystal_fiend_script.py of ff4tay-recomp.\n'
    text += 'static const uint8_t crystal_fiend_script[] = {\n' + ',\n'.join('  ' + ', '.join(map(str, made[i:i + 32])) for i in range(0, len(made), 32)) + '};\n'
    open(sys.argv[1], 'w', newline='\n').write(text)
    print(len(made), 'bytes')
