"""Draw the high resolution version of the game's letter sheet, as textures/text/512x512_0_442e79d413871d65.tga.

Usage:  python -I tools/hd_font/make.py [mem2.raw] [font name]     (Windows; the font must be installed)
The game draws all its text from one 512x512 I4 texture at 0x90017600: 21 cells of 24x24 a row, in Windows-1252 order
from the space. Each letter is drawn four times as large in Open Sans SemiBold, the closest of the fonts compared
(em 20, baseline 19), moved and widened a little to fit the original best. preview.png shows some of both.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
dump = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), 'ff4tay-disassembly', 'ramdump', 'mem2.raw')
font = sys.argv[2] if len(sys.argv) > 2 else 'Open Sans SemiBold'
with open(dump, 'rb') as f:
    f.seek(0x17600)
    data = f.read(512 * 512 // 2)
sheet, at = bytearray(512 * 512), 0
for block in range(64 * 64):  # I4: blocks of 8x8, two pixels a byte.
    left, top = block % 64 * 8, block // 64 * 8
    for i in range(32):
        to = (top + i // 4) * 512 + left + i % 4 * 2
        sheet[to], sheet[to + 1] = (data[at] >> 4) * 17, (data[at] & 15) * 17
        at += 1
key = 14695981039346656037  # As textures.c names it: FNV-1a of the RGBA picture.
for value in sheet:
    for _ in range(4):
        key = ((key ^ value) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
work = tempfile.mkdtemp()
with open(os.path.join(work, 'sheet.gray'), 'wb') as f:
    f.write(sheet)
target = os.path.join(ROOT, 'textures', 'text', '512x512_0_%016x.tga' % key)
os.makedirs(os.path.dirname(target), exist_ok=True)
script = ("Add-Type -AssemblyName System.Drawing; [Environment]::CurrentDirectory='%s'; Add-Type -Path '%s' -ReferencedAssemblies System.Drawing; "
          "[Fit]::Make('%s','%s','preview.png')" % (work, os.path.join(HERE, 'sheet.cs'), font, target))
subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script], check=True)
print(target, os.path.join(work, 'preview.png'))
