"""Draw the menu of the title screen (runtime/title_menu.c) without starting the game.

Usage:  python -I tools/title_preview/preview.py title.png [marked] [frames since the menu came]
In the environment: TRANSLATION=spanish or portuguese (only the line at the foot and the entries of the test), NARROW=1 for 4:3,
NO_TALES=1, QUICKLOAD=1 for the menu with a quicksave. Where the logo and the copyright begin, and the text of the latter, are approximate.
Needs clang (MSYS2) and the textures dumped in build/textures_dump (WII_RECOMP_TEXTURES_DUMP).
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
LETTERS, HAND, LOGO = '512x512_0_442e79d413871d65.tga', '36x36_9_fd027a8cc61e0d77.tga', '230x163_9_795b35cfcdcd780e.tga'
NAMES = {None: ['Load Game', 'Quickload', 'Select Story', 'Bestiary, Bands & Music', 'How to Play', 'Advanced Options'],
         'spanish': ['Cargar partida', 'Carga r\xe1pida', 'Elegir historia', 'Bestiario, Combos y M\xfasica', 'C\xf3mo jugar', 'Opciones avanzadas']}
out = os.path.abspath(sys.argv[1])
marked, frames = (sys.argv[2:] + ['0', '60'][len(sys.argv) - 2:])[:2]
env = dict(os.environ, PATH=CLANG + os.pathsep + os.environ['PATH'])
names = list(NAMES.get(env.get('TRANSLATION'), NAMES[None]))
if not env.get('QUICKLOAD'):
    names[1] = ''
work = tempfile.mkdtemp()
try:
    # Built from a copy, beside a cpu.h with the stand-in of preview.c.
    with open(os.path.join(work, 'cpu.h'), 'w') as f:
        f.write('#pragma once\n#include <stdint.h>\ntypedef struct { uint32_t r[32]; } Cpu; extern Cpu cpu;\n'
                'uint32_t rd8(uint32_t), rd32(uint32_t); void wr8(uint32_t, uint8_t), wr32(uint32_t, uint32_t);\n')
    for name in (os.path.join(RUNTIME, 'title_menu.c'), os.path.join(RUNTIME, 'title_menu.h'), os.path.join(HERE, 'preview.c')):
        shutil.copy(name, work)
    program, picture = os.path.join(work, 'preview.exe'), os.path.join(work, 'title.ppm')
    subprocess.run([os.path.join(CLANG, 'clang.exe'), '-O2', '-Wall', '-I' + work, '-I' + RUNTIME, os.path.join(work, 'preview.c'), os.path.join(work, 'title_menu.c'), '-o', program], check=True, env=env)
    dump = os.path.join(ROOT, 'build', 'textures_dump')
    # The names go in Windows-1252, as Windows gives them to a program that isn't Unicode.
    subprocess.run([program, os.path.join(dump, LETTERS), os.path.join(ROOT, 'textures', 'text', LETTERS), os.path.join(dump, HAND), os.path.join(dump, LOGO), picture, '1', marked, frames] + names, check=True, env=env)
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
