"""Apply config/WF4E/known_names.txt (game), known_library_names.txt (libraries, by hand) and the solid names of library_names.txt to symbols.txt, then audit the analysis against the DOL.

Usage:  python -I tools/apply_names.py          (run `dtk dol split` again afterwards)
Only auto-generated names (fn_XXXXXXXX) are replaced. Every address must be the start of a function.
"""
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, 'config', 'WF4E')
SYM = os.path.join(CFG, 'symbols.txt')
LINE = re.compile(r'^(\S+) = (\S+):0x([0-9A-F]{8}); // type:function size:0x([0-9A-F]+)')

lines = open(SYM, encoding='utf-8', newline='').read().splitlines(keepends=True)
funcs = {}
# extra entry points inside a function (_savegpr_NN, _restgpr_NN...)
entries = {int(m[1], 16) for m in re.finditer(r':0x([0-9A-F]{8}); // type:label', ''.join(lines))}
for n, line in enumerate(lines):
    m = LINE.match(line)
    if m:
        funcs[int(m[3], 16)] = [m[1], int(m[4], 16), n, m[2]]

errors = applied = 0
used = {f[0] for f in funcs.values()}
rows = [r.split() for f in ('known_names.txt', 'known_library_names.txt')
        for r in open(os.path.join(CFG, f), encoding='utf-8') if r.strip() and r[0] != '#']
lib = os.path.join(CFG, 'library_names.txt')
if os.path.exists(lib):
    taken = {int(a, 16) for a, _ in rows}
    for r in open(lib, encoding='utf-8'):
        r = r.split()
        if r[0] == '#' or r[2] != 'solid' or int(r[0], 16) in taken:
            continue
        f = funcs[int(r[0], 16)]
        if f[0].startswith('fn_'):  # static functions repeat names: add the address, as dtk does
            rows.append((r[0], r[1] if r[1] not in used and r[1] not in {x[1] for x in rows} else '%s_%s' % (r[1], r[0])))
for addr, name in rows:
    f = funcs.get(int(addr, 16))
    if f is None:
        print('ERROR %s %s: not the start of a function' % (addr, name))
        errors += 1
    elif f[0] == name:
        pass
    elif not f[0].startswith('fn_') or name in used:
        print('ERROR %s %s: symbol is %s or the name is already used' % (addr, name, f[0]))
        errors += 1
    else:
        lines[f[2]] = lines[f[2]].replace(f[0], name, 1)
        f[0] = name
        used.add(name)
        applied += 1
open(SYM, 'w', encoding='utf-8', newline='').write(''.join(lines))
print('names applied: %d, errors: %d' % (applied, errors))

# --- Audit ---
dol = open(os.path.join(ROOT, 'orig', 'main.dol'), 'rb').read()
head = struct.unpack('>54I', dol[:0xD8])
secs = [(head[18 + i], head[i], head[36 + i]) for i in range(7) if head[36 + i]]
covered = total = gap_code = 0
gaps, bad = [], set()
for start, off, size in secs:
    words = struct.unpack('>%dI' % (size // 4), dol[off:off + size])
    total += size
    pos = start
    for a in sorted(x for x in funcs if start <= x < start + size) + [start + size]:
        if a < pos:
            print('OVERLAP at %08X' % a)
            errors += 1
        chunk = words[(pos - start) // 4:(a - start) // 4]
        if any(chunk):
            gaps.append((pos, a - pos))
            gap_code += sum(1 for w in chunk if w) * 4
        if a < start + size:
            covered += funcs[a][1]
            pos = a + funcs[a][1]
    for i, w in enumerate(words):
        if w >> 26 == 18 and w & 1:
            d = (w & 0x3FFFFFC) - (0x4000000 if w & 0x2000000 else 0)
            t = start + i * 4 + d
            if t not in funcs and t not in entries:
                bad.add((start + i * 4, t))
named = [f for f in funcs.values() if not f[0].startswith('fn_')]
print('functions: %d, named: %d (%.1f%% of the code bytes)' % (
    len(funcs), len(named), 100 * sum(f[1] for f in named) / covered))
print('code inside functions: %.2f%% of 0x%X bytes; non-zero bytes outside: %d in %d gaps' % (
    100 * covered / total, total, gap_code, len(gaps)))
for a, n in gaps[:20]:
    print('  gap %08X size 0x%X' % (a, n))
print('bl targets that are not a function start: %d' % len(bad))
for s, t in sorted(bad)[:20]:
    print('  %08X -> %08X' % (s, t))
sys.exit(1 if errors else 0)
