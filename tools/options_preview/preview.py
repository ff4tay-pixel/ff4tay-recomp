"""Draw the F1 options without starting the game, after pressing some buttons.

Usage:  python -I tools/options_preview/preview.py ddddda options.png
First E = the question that erases a saved game; K = the effects of a Band (Cross Slash, or the one with the number in BAND), as the game's menu of Bands opens it, with 12 points or those of POINTS; T = the catalogs, as the title menu opens them; G = the options, as the menus of the game do.
C = the card of a tale in the title menu: the game's number of it in TALE, what it says in TEXT (Windows-1252), and NARROW for a 4:3 screen.
Buttons: u d l r = directions, a = accept, b = back, L R = the menu beside this one, W = the key W, 1 = F1, S = the controller's R (those three only
count while a control waits for its new key or button). The bestiary has some of Ceodore's and Edward's enemies beaten, from ramdump/mem2.raw of ff4tay-disassembly.
TRANSLATION=french, spanish or portuguese in the environment: the options in it, with the French names of the game, as ramdump has no
translated ones. The page of the effects has no French.
COLOR=822 in the environment: the Window Color of the game (red, green, blue, 0 to 8; 228 if not given).
It prints what would be saved, the sounds and the state.
Needs clang (MSYS2) and the letters and the hand dumped in build/textures_dump (WII_RECOMP_TEXTURES_DUMP).
"""
import os
import re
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
LETTERS, HAND = '512x512_0_442e79d413871d65.tga', '36x36_9_fd027a8cc61e0d77.tga'
keys, out = sys.argv[1], os.path.abspath(sys.argv[2])
env = dict(os.environ, PATH=CLANG + os.pathsep + os.environ['PATH'])
text = open(os.path.join(ROOT, 'launcher', 'launcher.c'), encoding='utf-8').read()
text = text[text.index('static const Mod mods[]'):text.index('enum { MOD_COUNT')]
env['WII_RECOMP_MODS_LIST'] = '\n'.join('|'.join((m[2], m[3], '1', '1' if m[6] else '0', m[1], m[4], m[5])) for m in re.finditer(
    r'\{L"([^"]+)", L"(\w+)", L"(\w+)", (?:0|L"[^"]*"), L"([^"]*)",\s*L"([^"]*)"(, .live = 1)?\}', text))
work = tempfile.mkdtemp()
program, picture = os.path.join(work, 'preview.exe'), os.path.join(work, 'menu.ppm')
# The skill trees read the game's memory: built from a copy, beside a cpu.h that reads the stand-in of preview.c.
open(os.path.join(work, 'cpu.h'), 'w').write('#pragma once\n#include <stdint.h>\nuint32_t rd8(uint32_t), rd32(uint32_t); void wr8(uint32_t, uint8_t), wr32(uint32_t, uint32_t);\n')
shutil.copy(os.path.join(RUNTIME, 'skill_tree.c'), work)
shutil.copy(os.path.join(RUNTIME, 'skill_tree_texts.h'), work)
subprocess.run([os.path.join(CLANG, 'clang.exe'), '-O2', '-Dsetenv(a,b,c)=((void)0)', '-I' + RUNTIME, os.path.join(HERE, 'preview.c')]
               + [os.path.join(RUNTIME, n) for n in ('options_screen.c', 'controllers.c', 'settings_file.c', 'bestiary.c', 'band_list.c', 'stat_icons.c', 'story_card.c')] + [os.path.join(work, 'skill_tree.c')] + ['-o', program, '-lpthread'], check=True, env=env)
dump = os.path.join(ROOT, 'build', 'textures_dump')
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
import portraits  # noqa: E402  It knows the game's files.
res = portraits.from_archive('00010001/57463445/content/0000000d.app', 'res.bin')
index = portraits.lz(res, struct.unpack('>I', res[12:16])[0])
blocks = {}
for i in range(int.from_bytes(index[:4], 'little') if 'a' in keys or keys == 'C' else 0):  # The pictures of the bestiary.
    at, length, block, _, start, size = struct.unpack('<6I', index[4 + 24 * i:28 + 24 * i])
    name = index[at:at + length].decode('latin1')
    if name.startswith(('ene/ene_', 'ply/btlply_', 'scenario/')):
        blocks[block] = blocks.get(block) or portraits.lz(res, block)
        open(os.path.join(work, name.replace('/', '_')), 'wb').write(blocks[block][start:start + size])
catalog = os.path.join(work, 'catalog.txt')  # In the letters of the game, as mods.c makes them.
open(catalog, 'w', encoding='cp1252', newline='\n').write(open(os.path.join(ROOT, 'mods', 'bands_catalog%s.txt' % ('.' + env['TRANSLATION'] if env.get('TRANSLATION') else '')), encoding='utf-8-sig').read())
subprocess.run([program, os.path.join(dump, LETTERS), os.path.join(ROOT, 'textures', 'text', LETTERS), os.path.join(dump, HAND), keys, picture,
                os.path.join(os.path.dirname(ROOT), 'ff4tay-disassembly', 'ramdump', 'mem2.raw'), work, catalog], check=True, env=env)
data = open(picture, 'rb').read()
w, h = (int(x) for x in data.split(None, 4)[1:3])
pixels = data[-w * h * 3:]


def chunk(kind, body):
    return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))


with open(out, 'wb') as f:
    f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + pixels[y * w * 3:(y + 1) * w * 3] for y in range(h)))) + chunk(b'IEND', b''))
print(out)
