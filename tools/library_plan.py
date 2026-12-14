"""Group the library part of .text by library, with how much of it the game calls directly and the plan for the PC port.

Usage:  python -I tools/library_plan.py     (run library_surface.py first; writes config/WF4E/library_plan.txt)
Range limits come from the named functions and strings on both sides; a limit can be off by a few unnamed functions.
"""
import collections
import os
import re
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, 'config', 'WF4E')
# start, library, plan
RANGES = [
    (0x800B1C90, 'OS', 'replace'), (0x800BFFA4, 'MTX (matrices)', 'recompile'), (0x800C0768, 'DVD', 'replace'),
    (0x800C8DB4, 'VI (video)', 'replace'), (0x800CD5C8, 'PAD (GC pad)', 'replace'), (0x800CEE10, 'AI / AX / DSP (audio)', 'replace'),
    (0x800D40D0, 'C / C++ runtime, math', 'recompile'), (0x800E64A4, 'EXI / SI', 'drop'), (0x800E9868, 'debugger (TRK)', 'drop'),
    (0x800EF3D0, 'MEM (heaps)', 'recompile'), (0x800F0B0C, 'FS / IPC', 'drop'), (0x800F3FCC, 'NAND (saves)', 'replace'),
    (0x800F6BF4, 'SC (console settings)', 'replace'), (0x800F8F70, 'ARC (U8 archives)', 'recompile'),
    (0x800FA274, 'CX (decompression)', 'recompile'), (0x800FA940, 'ENC (text encodings)', 'recompile'),
    (0x800FE3F8, 'WPAD / WUD', 'replace'), (0x8010F7F8, 'Bluetooth / USB', 'drop'), (0x8013F274, 'KPAD (Wiimote)', 'replace'),
    (0x801422A4, 'ES (titles)', 'replace'), (0x801437C4, 'CNT (contents)', 'replace'), (0x80144734, 'NW4R UT (archive fonts)', 'recompile'),
    (0x80146858, 'TPL (textures)', 'recompile'), (0x80146BDC, 'HOME menu (HBM)', 'stub'), (0x801682FC, 'GX (graphics)', 'replace'),
    (0x8016E900, 'network (NHTTP, NWC24, SO, SSL)', 'stub'), (0x8017A4DC, 'shop (ECDK)', 'stub'), (0x8019AF00, 'NCD (network)', 'stub'),
    (0x8019B684, 'NW4R SND / UT', 'recompile'), (0x801B90DC, None, None)]

text = open(os.path.join(CFG, 'symbols.txt'), encoding='utf-8').read()
funcs = {int(a, 16): (n, int(s, 16)) for n, a, s in
         re.findall(r'^(\S+) = \.text:0x([0-9A-F]+); // type:function size:0x([0-9A-F]+)', text, re.M)}
surface = {int(r.split()[0], 16): int(r.split()[1]) for r in open(os.path.join(CFG, 'library_surface.txt')) if r[0] != '#'}
total = collections.Counter()
out = open(os.path.join(CFG, 'library_plan.txt'), 'w', encoding='utf-8', newline='\n')
out.write('# address calls plan library name\n')
print('%-10s %-34s %-10s %9s %8s %7s' % ('Start', 'Library', 'Plan', 'Functions', 'Named', 'Called'))
for (lo, lib, plan), (hi, _, _) in zip(RANGES, RANGES[1:]):
    inside = [a for a in funcs if lo <= a < hi]
    called = sorted(a for a in inside if a in surface)
    print('0x%08X %-34s %-10s %9d %8d %7d' % (lo, lib, plan, len(inside), sum(not funcs[a][0].startswith('fn_') for a in inside), len(called)))
    total[plan, 'f'] += len(inside)
    total[plan, 'c'] += len(called)
    for a in called:
        out.write('%08X %5d %-9s [%s] %s\n' % (a, surface[a], plan, lib, funcs[a][0]))
out.close()
for plan in ('replace', 'recompile', 'stub', 'drop'):
    print('%-10s functions: %4d   called by the game: %3d' % (plan, total[plan, 'f'], total[plan, 'c']))

# Direct hardware access from game code: addresses built from `lis rX, 0xCCxx / 0xCDxx`
dol = open(os.path.join(ROOT, 'orig', 'main.dol'), 'rb').read()
hw = collections.defaultdict(set)
for a, (n, size) in funcs.items():
    if a >= RANGES[0][0]:
        continue
    for x in range(a, a + size, 4):
        w = struct.unpack('>I', dol[x - 0x8000F880 + 0x27A0:x - 0x8000F880 + 0x27A4])[0]
        if w >> 26 == 15 and (w >> 16 & 31) == 0 and 0xCC00 <= (w & 0xFFFF) <= 0xCDFF:
            hw[w & 0xFFFF].add(n)
print('\ngame functions that use hardware addresses directly:')
for k, v in sorted(hw.items()):
    print('  0x%04X0000: %d functions: %s' % (k, len(v), ' '.join(sorted(v)[:12])))
