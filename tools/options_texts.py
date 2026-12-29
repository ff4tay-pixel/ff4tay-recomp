"""Check the words of the options (F1) in French, Spanish and Portuguese: what is missing, too wide or not in the game's letters.

Usage:  python -I tools/options_texts.py
It reads runtime/options_texts.h of the engine, the texts of options_screen.c and bestiary.c, the mods of the launcher and the
three bands_catalog.<language>.txt. The widths come from the letters of the game (build/textures_dump, WII_RECOMP_TEXTURES_DUMP).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME = os.path.join(os.path.dirname(ROOT), 'recomp-tools', 'wii-recomp', 'recomp', 'runtime')
CELL, CELLS, SHEET, LETTERS, LINE = 24, 21, 512, 224, 11
sys.stdout.reconfigure(encoding='utf-8')


def read(*path):
    with open(os.path.join(*path), encoding='utf-8-sig') as f:
        return f.read()


screen = read(RUNTIME, 'options_screen.c')
texel = re.search(r'TEXEL\s*(?:=)?\s*\(?([\d.]+)f?(?:\s*/\s*([\d.]+)f?)?', screen)
TEXEL = float(texel[1]) / float(texel[2] or 1)
with open(os.path.join(ROOT, 'build', 'textures_dump', '512x512_0_442e79d413871d65.tga'), 'rb') as f:
    sheet = f.read()[18:]
advances = []
for letter in range(LETTERS):  # As options_screen_see does.
    left, top = letter % CELLS * CELL, letter // CELLS * CELL
    last = max((x for y in range(CELL) for x in range(CELL) if sheet[((top + y) * SHEET + left + x) * 4 + 3] > 64), default=-1)
    advances.append(8 if last < 0 else last + 2)


def width(text):
    return sum(advances[b - 32] for b in text.encode('cp1252')) * TEXEL


def lines(text, room):
    count, used = 1, 0
    for word in text.split(' '):
        more = width(word)
        if used and used + width(' ') + more > room:
            count, used = count + 1, more
        else:
            used += more + (width(' ') if used else 0)
    return count


problems, known, room, most = 0, {}, 0, 1


def problem(*what):
    global problems
    problems += 1
    print(*what)


STRING = r'"((?:[^"\\]|\\.)*)"'
for line in re.split(r'\n(?=  (?:// ---|\{))', read(RUNTIME, 'options_texts.h')):
    title = re.match(r'\s*// --- .*: (\d+)( x3)?\s*$', line)
    if title:
        room, most = int(title[1]), 3 if title[2] else 1
    if not line.startswith('  {'):
        continue
    four = re.findall(STRING, line)
    if len(four) != 4:
        problem('not four:', line)
        continue
    if four[0] in known:
        problem('twice:', four[0])
    known[four[0]] = four
    for text in four[1:]:
        if re.findall(r'%\S', four[0]) != re.findall(r'%\S', text):
            problem('other formats:', text)
        if any(ord(c) > 0xff for c in text):
            problem('a letter that is not in the table:', text)
            continue
        shown = text.replace('%d %%', '88 %').replace('%d', '88').replace('%c', 'A')
        shown = shown + ' ' + 'Il faut relancer le jeu.' if 'anglais' in text and most == 3 else shown
        if lines(shown, room) > most:
            problem('too wide (%d of %d): %s' % (width(shown), room, text))
for four in known.values():
    for n in (1, 2, 3):
        if four[n] in known and known[four[n]][n] != four[n]:
            problem('would be translated twice:', four[n])

wanted = set()
body = re.sub(r'//.*', '', screen)
for part in (body, re.search(r'names\[TALES\].*?;', read(RUNTIME, 'bestiary.c'), re.S)[0]):
    wanted |= set(re.findall(STRING, part))
launcher = read(ROOT, 'launcher', 'launcher.c')
mods = launcher[launcher.index('static const Mod mods[]'):launcher.index('enum { MOD_COUNT')]
for m in re.finditer(r'\{L"([^"]+)", L"\w+", L"\w+", (?:0|L"[^"]*"), L"([^"]*)",\s*L"([^"]*)"', mods):
    for text in m.groups():
        if text not in known:
            problem('a mod without translation:', text)
missing = sorted(t for t in wanted if t not in known and re.search('[A-Za-z]{2}', t) and not re.match(r'[a-z_.%/\\]+$', t))
print('In the code and not in the table (some are not words of the options):', missing)

english = re.findall(r'^\[(.*)\]', read(ROOT, 'mods', 'bands_catalog.txt'), re.M)
for language in ('french', 'spanish', 'portuguese'):
    entries = re.findall(r'^\[(.*)\]\n((?:[^\[\n].*\n?)+)', read(ROOT, 'mods', 'bands_catalog.%s.txt' % language), re.M)
    if [e[0] for e in entries] != english:
        problem(language, 'has other Bands than the English one')
    for name, text in entries:
        if any(ord(c) > 0xff for c in text) or len(text) > 500:
            problem(language, name, 'has a letter that does not work or is too long')
            continue
        count = sum(lines(l, 292) for l in text.strip().split('\n'))
        if count > 5:
            print('%s [%s]: %d lines; with a command of two lines only 5 are seen' % (language, name, count))
english = re.findall(r'^\[(.*)\]', read(ROOT, 'mods', 'spells.txt'), re.M)
for language in ('french', 'spanish', 'portuguese'):  # The first line, and the second beside the MP cost.
    entries = re.findall(r'^\[(.*)\]\n(.+)\n(?:(.+)\n)?', read(ROOT, 'mods', 'spells.%s.txt' % language), re.M)
    if [e[0] for e in entries] != english:
        problem(language, 'has other spells than the English one')
    for name, first, second in entries:
        if any(ord(c) > 0xff for c in first + second) or width(first) > 210 or width(second) > 180 or len(first + second) > 126:
            problem(language, name, 'has a letter that does not work or is too long')
print('%d texts, %d problems' % (len(known), problems))
sys.exit(problems > 0)
