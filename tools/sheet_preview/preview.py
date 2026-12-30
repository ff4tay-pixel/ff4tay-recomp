"""Draw Equip or Status with the sheet of runtime/menu_sheet.c, without starting the game, and tell which texts overlap.

Usage:  python -I tools/sheet_preview/preview.py picture.png [slots, item, optimize, status or battle]
optimize is the list of what to look for, with the hand on MARKED (0 to 6). In the environment: TRANSLATION=spanish or portuguese, FRENCH=1, NARROW=1 for 4:3, MOST=1 for the widest numbers and all the changes,
SAME=1 for an item that changes nothing, FRAME=0 to 79 for the light of battle, and PHASE=command, side or target for its windows of commands (HAND, ROWS, LONG=1, and WEAPON=name,name for those that cast a spell),
with the portrait of FACE, a TGA of 56x64 from build/textures_dump.
What the game draws itself is approximate, and the numbers are made up. Needs clang (MSYS2) and the letters dumped in build/textures_dump.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RUNTIME = os.path.join(os.path.dirname(ROOT), 'recomp-tools', 'wii-recomp', 'recomp', 'runtime')
CLANG = r'C:\msys64\clang64\bin'
LETTERS = '512x512_0_442e79d413871d65.tga'
NAMES = {  # Handedness, a slot, an item, Attack, Defense and Magic Defense in Equip, the stats of Status, and its title.
    'english': ['Right-handed', 'Right', 'Crystal Sword', 'Attack', 'Defense', 'Mag. Def.', 'Strength', 'Speed', 'Stamina', 'Intellect', 'Spirit', 'Attack', 'Accuracy', 'Defense', 'Evasion', 'Magic Defense', 'Magic Evasion', 'Status'],
    'french': ['Droitier', 'Droite', 'Ep\xe9e de cristal', 'Attaque', 'D\xe9fense', 'D\xe9f. mag.', 'Force', 'Vitesse', 'Endurance', 'Intellect', 'Esprit', 'Attaque', 'Pr\xe9cision', 'D\xe9fense', 'Esquive', 'D\xe9fense mag.', 'Esquive mag.', 'Statut'],
    'spanish': ['Diestro', 'Derecha', 'Espada de cristal', 'Ataque', 'Defensa', 'Def. m\xe1g.', 'Fuerza', 'Velocidad', 'Vigor', 'Intelecto', 'Esp\xedritu', 'Ataque', 'Precisi\xf3n', 'Defensa', 'Evasi\xf3n', 'Def. m\xe1gica', 'Evas. m\xe1gica', 'Estado'],
    'portuguese': ['Destro', 'Direita', 'Espada de cristal', 'Ataque', 'Defesa', 'Def. m\xe1g.', 'For\xe7a', 'Velocidade', 'Vigor', 'Intelecto', 'Esp\xedrito', 'Ataque', 'Precis\xe3o', 'Defesa', 'Evas\xe3o', 'Def. m\xe1gica', 'Evas. m\xe1gica', 'Estado']}
out = os.path.abspath(sys.argv[1])
screen = sys.argv[2] if len(sys.argv) > 2 else 'slots'
env = dict(os.environ, PATH=CLANG + os.pathsep + os.environ['PATH'])
if env.get('FRENCH'):
    env['WII_RECOMP_LANGUAGE'] = 'french'  # For equip_menu.c.
names = NAMES[env.get('TRANSLATION') or ('french' if env.get('FRENCH') else 'english')]
work = tempfile.mkdtemp()
try:
    # Built from a copy, beside a cpu.h with the stand-in of preview.c.
    with open(os.path.join(work, 'cpu.h'), 'w') as f:
        f.write('#pragma once\n#include <stdint.h>\ntypedef struct { uint32_t r[32]; } Cpu; extern Cpu cpu;\n'
                'uint32_t rd8(uint32_t), rd32(uint32_t); void wr8(uint32_t, uint8_t), wr32(uint32_t, uint32_t);\n')
    with open(os.path.join(work, 'mods.h'), 'w') as f:
        f.write('#pragma once\nconst char *mods_translation(void);\nint mods_battle_portrait(void);\n')
    for name in (os.path.join(RUNTIME, 'menu_sheet.c'), os.path.join(RUNTIME, 'menu_sheet.h'), os.path.join(RUNTIME, 'equip_menu.c'), os.path.join(RUNTIME, 'equip_menu.h'), os.path.join(RUNTIME, 'stat_icons.c'), os.path.join(RUNTIME, 'battle_turn.c'), os.path.join(RUNTIME, 'battle_turn.h'), os.path.join(RUNTIME, 'battle_menu.c'), os.path.join(RUNTIME, 'battle_menu.h'), os.path.join(HERE, 'preview.c')):
        shutil.copy(name, work)
    program, picture = os.path.join(work, 'preview.exe'), os.path.join(work, 'sheet.ppm')
    subprocess.run([os.path.join(CLANG, 'clang.exe'), '-O2', '-Wall', '-I' + work, '-I' + RUNTIME, os.path.join(work, 'preview.c'), os.path.join(work, 'menu_sheet.c'), os.path.join(work, 'equip_menu.c'), os.path.join(work, 'stat_icons.c'), os.path.join(work, 'battle_turn.c'), os.path.join(work, 'battle_menu.c'), '-lpthread', '-o', program], check=True, env=env)
    dump = os.path.join(ROOT, 'build', 'textures_dump')
    # The names go in Windows-1252, as Windows gives them to a program that isn't Unicode.
    subprocess.run([program, os.path.join(dump, LETTERS), os.path.join(ROOT, 'textures', 'text', LETTERS), picture, screen] + names, check=True, env=env)
    data = open(picture, 'rb').read()
finally:
    shutil.rmtree(work, ignore_errors=True)
w, h = (int(x) for x in data.split(None, 4)[1:3])
pixels = data[-w * h * 3:]


def chunk(kind, body):
    return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))


with open(out, 'wb') as f:
    f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + pixels[y * w * 3:(y + 1) * w * 3] for y in range(h)))) + chunk(b'IEND', b''))
print(out)
