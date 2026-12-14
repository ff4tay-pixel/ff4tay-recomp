"""Name library functions by aligning runs of consecutive function sizes with symbol lists of other Wii games.

Usage:  python -I tools/match_libraries.py [--min-bits N]
refs/*_symbols.txt / *_splits.txt come from public decompilation projects (names, addresses and sizes only).
The SDK ships as precompiled objects, so the same library version gives the same sequence of function sizes.
A run is scored in bits (-log2 of the frequency of each size in the reference). An accidental run of B bits is expected
about len(ours) * len(ref) / 2^B times, so ~26 bits is noise and the default threshold of 45 leaves a wide margin.
Weak spot: a block of neighbours with the same size (one-line getters) can slide by one position when a version adds or
removes a function. So a name is only 'solid' if no other accepted run gives the address another name, no project
disagrees, dtk did not find from the code another name here or this name elsewhere, and the function is not at the loose edge of
its runs (inside a block of equal sizes that touches the end of the run).
Writes config/WF4E/library_names.txt:  address name solid|doubtful bits agreeing_refs disagreeing_refs source_file
"""
import argparse
import collections
import glob
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, 'config', 'WF4E')
FUNC = re.compile(r'^(\S+) = \.text:0x([0-9A-Fa-f]+); // type:function size:0x([0-9A-Fa-f]+)', re.M)
AUTO = re.compile(r'(fn|sub|lbl|func|FUN|zz|loc|unk|nullsub|auto|text)_?[0-9A-Fa-f_]{6,}|.*_80[0-9A-Fa-f]{6}')
BOUNDARY = 0x800B1C90
# dtk gives this name (cbForPrepareStatusRegister) to 0x800C6078 when it splits, after this script has run
EXCLUDE = {0x800C5FE8}


def load(path):
    text = open(path, encoding='utf-8', errors='replace').read()
    return sorted((int(a, 16), int(s, 16), n) for n, a, s in FUNC.findall(text))


def load_units(path):
    units, cur = [], None
    if os.path.exists(path):
        for line in open(path, encoding='utf-8', errors='replace'):
            if line.strip() and not line[0].isspace():
                cur = line.split(':')[0].strip()
            m = re.match(r'\s+\.text\s+start:0x([0-9A-Fa-f]+) end:0x([0-9A-Fa-f]+)', line)
            if m and cur != 'Sections':
                units.append((int(m[1], 16), int(m[2], 16), cur))
    return units


def runs(ours, ref, min_bits):
    """Yield (i, j, length, bits) for the maximal runs with equal sizes."""
    freq = collections.Counter(s for _, s, _ in ref)
    cost = {s: -math.log2(n / len(ref)) for s, n in freq.items()}
    where = collections.defaultdict(list)
    for j, (_, s, _) in enumerate(ref):
        where[s].append(j)
    for i, (_, s, _) in enumerate(ours):
        for j in where.get(s, ()):
            if i and j and ours[i - 1][1] == ref[j - 1][1]:
                continue
            n, bits = 0, 0.0
            while i + n < len(ours) and j + n < len(ref) and ours[i + n][1] == ref[j + n][1]:
                bits += cost[ours[i + n][1]]
                n += 1
            if bits >= min_bits:
                yield i, j, n, bits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--min-bits', type=float, default=45)
    args = ap.parse_args()
    ours = [f for f in load(os.path.join(CFG, 'symbols.txt')) if f[0] >= BOUNDARY]
    votes = collections.defaultdict(dict)  # address -> {project: (bits, name, unit)}
    matched = set()
    rivals = collections.defaultdict(set)  # address -> every name proposed by any accepted run
    firm = set()  # addresses that are not at a loose edge in at least one run
    norm = lambda n: n.replace('_', '').lower()
    dtk = {a: n for a, _, n in ours if not AUTO.fullmatch(n) and not n.startswith('dtor_')}
    for path in sorted(glob.glob(os.path.join(ROOT, 'refs', '*_symbols.txt'))):
        ref = load(path)
        if len(ref) < 500:
            continue
        units = load_units(path.replace('_symbols.txt', '_splits.txt'))
        project = os.path.basename(path).split('__')[0]
        seen, named = set(), 0
        for i, j, n, bits in runs(ours, ref, args.min_bits):
            lo, hi = 0, n - 1
            while lo < n - 1 and ours[i + lo][1] == ours[i + lo + 1][1]:
                lo += 1
            while hi > 0 and ours[i + hi][1] == ours[i + hi - 1][1]:
                hi -= 1
            lo = lo + 1 if lo else 0
            hi = hi - 1 if hi < n - 1 else n - 1
            for k in range(n):
                if lo <= k <= hi:
                    firm.add(ours[i + k][0])
                addr, (raddr, _, name) = ours[i + k][0], ref[j + k]
                seen.add(addr)
                if AUTO.fullmatch(name):
                    continue
                rivals[addr].add(norm(name))
                if bits > votes[addr].get(project, (0,))[0]:
                    unit = next((u for s, e, u in units if s <= raddr < e), '-')
                    votes[addr][project] = (bits, name, unit)
        matched |= seen
        print('%-62s %6d functions, %4d aligned' % (os.path.basename(path)[:62], len(ref), len(seen)))

    result = {}
    dtk_at = {n: a for a, n in dtk.items()}  # dtk put this name somewhere else: they contradict each other
    for addr, by in votes.items():
        if not by:
            continue
        score = collections.defaultdict(float)
        for bits, name, _ in by.values():
            score[name] += bits
        best = max(score, key=score.get)
        good = [v for v in by.values() if v[1] == best]
        unit = next((v[2] for v in sorted(good, reverse=True) if v[2] != '-' and not v[2].startswith('auto')), '-')
        solid = len(rivals[addr]) == 1 and len(good) == len(by) and addr in firm and (
            addr not in dtk or norm(dtk[addr]) == norm(best)) and dtk_at.get(best, addr) == addr and addr not in EXCLUDE
        result[addr] = (best, 'solid' if solid else 'doubtful', max(v[0] for v in good), len(good), len(by) - len(good), unit)
    with open(os.path.join(CFG, 'library_names.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# address name status bits agreeing_refs disagreeing_refs source_file\n')
        for a, r in sorted(result.items()):
            f.write('%08X %s %s %.0f %d %d %s\n' % ((a,) + r))

    print('\nlibrary functions: %d, aligned: %d, with a name: %d' % (len(ours), len(matched), len(result)))
    solid = {a: r for a, r in result.items() if r[1] == 'solid'}
    print('solid: %d (%d from several projects), doubtful: %d' % (
        len(solid), sum(1 for r in solid.values() if r[3] > 1), len(result) - len(solid)))
    # Honest check: judge solidity without looking at the dtk name.
    blind = [a for a in dtk if a in result and len(rivals[a]) == 1 and a in firm and not result[a][4]]
    wrong = [a for a in blind if norm(dtk[a]) != norm(result[a][0])]
    print('blind check against the names dtk found from the code: %d of %d equal' % (len(blind) - len(wrong), len(blind)))
    for a in wrong:
        print('  %08X dtk=%s here=%s' % (a, dtk[a], result[a][0]))
    surface = [l.split()[0] for l in open(os.path.join(CFG, 'library_surface.txt')) if l[0] != '#']
    names = set(dtk) | set(solid)
    print('functions called by the game with a name: %d of %d' % (sum(int(a, 16) in names for a in surface), len(surface)))


if __name__ == '__main__':
    main()
