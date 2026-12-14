"""List the library functions the game calls directly (the interface a PC runtime has to provide).

Usage:  python -I tools/library_surface.py     (writes config/WF4E/library_surface.txt)
Boundary: .text is taken as game code before PPCMfmsr, the first SDK function, and library code from there on.
Only direct `bl` / `b` are followed; virtual calls (bctrl) and callbacks passed by address are not seen.
"""
import bisect
import collections
import os
import re
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, 'config', 'WF4E')
text = open(os.path.join(CFG, 'symbols.txt'), encoding='utf-8').read()
funcs = {int(a, 16): (n, int(s, 16)) for n, a, s in
         re.findall(r'^(\S+) = \.text:0x([0-9A-F]+); // type:function size:0x([0-9A-F]+)', text, re.M)}
labels = {int(a, 16) for a in re.findall(r'^_(?:save|rest)[fg]pr_\d+ = \.text:0x([0-9A-F]+);', text, re.M)}
limit = min(a for a, f in funcs.items() if f[0] == 'PPCMfmsr')
starts = sorted(funcs)
owner = lambda a: starts[bisect.bisect_right(starts, a) - 1]
dol = open(os.path.join(ROOT, 'orig', 'main.dol'), 'rb').read()
TEXT, END, OFF = 0x8000F880, 0x801B90DC, 0x27A0

out, back = collections.Counter(), collections.Counter()
for a in range(TEXT, END, 4):
    w = struct.unpack('>I', dol[a - TEXT + OFF:a - TEXT + OFF + 4])[0]
    if w >> 26 != 18:
        continue
    t = a + (w & 0x3FFFFFC) - (0x4000000 if w & 0x2000000 else 0)
    if t in labels or t < TEXT:
        continue
    if a < limit <= t:
        out[t] += 1
    elif t < limit <= a:
        back[(owner(a), t)] += 1

name = lambda a: funcs[a][0] if a in funcs else '?'
with open(os.path.join(CFG, 'library_surface.txt'), 'w', newline='\n') as f:
    f.write('# address calls name\n')
    for a, n in sorted(out.items()):
        f.write('%08X %5d %s\n' % (a, n, name(a)))
game = [x for x in funcs if x < limit]
print('game: %d functions, 0x%X bytes; library: %d functions, 0x%X bytes' % (
    len(game), sum(funcs[x][1] for x in game), len(funcs) - len(game), sum(f[1] for a, f in funcs.items() if a >= limit)))
print('library functions called directly by the game: %d (%d named)' % (
    len(out), sum(1 for a in out if not name(a).startswith(('fn_', '?')))))
print('library -> game direct calls: %d' % sum(back.values()))
for (a, t), n in list(back.items())[:15]:
    print('  %s (%08X) -> %s (%08X) x%d' % (name(a), a, name(t), t, n))
