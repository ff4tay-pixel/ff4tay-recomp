"""Draw the title logo at 4 times the size, as textures/title/230x163_9_795b35cfcdcd780e.tga.

Usage:  python -I tools/title_logo/make.py [enlarged.png]
Without a picture, it enlarges the game's own (build/title_logo/original/title_logo.png) with enlarge.c: no AI, only smoother and sharper edges.
With one (from Upscayl, for example), it uses that. Needs clang in PATH (C:\\msys64\\clang64\\bin) for the first.
"""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from portraits import read_png, write_png

build = os.path.join(ROOT, 'build', 'title_logo')
if len(sys.argv) > 1:
    w, h, rgb = read_png(sys.argv[1])
else:
    w, h, rgb = read_png(os.path.join(build, 'original', 'title_logo.png'))
    program, small, large = (os.path.join(build, n) for n in ('enlarge.exe', 'small.raw', 'large.raw'))
    with open(small, 'wb') as f:
        f.write(rgb)
    subprocess.run(['clang', '-O2', os.path.join(HERE, 'enlarge.c'), '-o', program], check=True)
    subprocess.run([program, small, str(w), str(h), large], check=True)
    w, h, rgb = w * 4, h * 4, open(large, 'rb').read()
    write_png(os.path.join(build, 'no_ai_4x.png'), w, h, rgb)
out = bytearray(rgb)
out[0::3], out[2::3] = rgb[2::3], rgb[0::3]
target = os.path.join(ROOT, 'textures', 'title')
os.makedirs(target, exist_ok=True)
with open(os.path.join(target, '230x163_9_795b35cfcdcd780e.tga'), 'wb') as f:
    f.write(struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, w, h, 24, 0x20) + out)
print('%dx%d' % (w, h))
