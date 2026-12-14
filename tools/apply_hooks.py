"""Make functions of the translated game call the mods (runtime/mods.c) after they run.

Usage:  python -I tools/apply_hooks.py     (after translate/emit.py and before ninja; running it twice changes nothing)
A hooked function keeps its body under the name f_<address>_original, and the one the game calls runs it and then the mod,
with the arguments the function was given.
A patch changes one line inside a function, as a Gecko code changes one instruction.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATED = os.path.join(ROOT, '..', 'recomp-tools', 'wii-recomp', 'recomp', 'build', 'generated')
HOOKS = {
    0x8007AE34: 'mods_bands_loaded',  # Loads the Band records: r3 = battle context, records at +0x2C0, count at +0x2BC.
    0x8007A920: 'mods_commands_loaded',  # Loads the command definitions: r3 = battle context, records at +0x2B8, count at +0x2B4.
}
PATCHES = {  # Function: the line as translated, the line wanted, what it needs declared.
    0x80093088: ('cpu.r[5] = rd8((cpu.r[3] + 184));', 'cpu.r[5] = mods_spell_flags(rd8((cpu.r[3] + 184)), rd32(cpu.r[28] + 0x374));',
                 'uint32_t mods_spell_flags(uint32_t, uint32_t);'),  # 0x8009313C: does the spell affect bosses?
    0x800A5DF4: ('cpu.r[0] = rd32((cpu.r[3] + 76));', 'cpu.r[0] = mods_sight_boss(rd32((cpu.r[3] + 76)));',
                 'uint32_t mods_sight_boss(uint32_t);'),  # 0x800A5F34: Piercing Sight, is the target a boss?
}
missing = dict(HOOKS)
missing.update(PATCHES)
for path in glob.glob(os.path.join(GENERATED, 'part*.c')) + glob.glob(os.path.join(GENERATED, 'cold*.c')):
    text = open(path, encoding='utf-8', newline='').read()
    new = text
    for address, mod in HOOKS.items():
        name = 'f_%08x' % address
        if 'void %s_original(void)' % name in new:
            missing.pop(address, None)
            continue
        head = re.compile(r'^void %s\(void\) \{' % name, re.M)
        if not head.search(new):
            continue
        new = head.sub('void %s(uint32_t);\nvoid %s_original(void);\nvoid %s(void) { uint32_t given = cpu.r[3]; %s_original(); %s(given); }\nvoid %s_original(void) {'
                       % (mod, name, name, name, mod, name), new, count=1)
        missing.pop(address, None)
        print('hooked %s in %s' % (name, os.path.basename(path)))
    for address, (before, after, declared) in PATCHES.items():
        start = re.search(r'^void f_%08x\(void\) \{' % address, new, re.M)
        if not start:
            continue
        end = new.index('\n}', start.end())
        body = new[start.start():end]
        if after not in body:
            if body.count(before) != 1:
                sys.exit('%08X: %d lines like "%s"' % (address, body.count(before), before))
            new = new[:start.start()] + declared + '\n' + body.replace(before, after) + new[end:]
            print('patched %08X in %s' % (address, os.path.basename(path)))
        missing.pop(address, None)
    if new != text:
        open(path, 'w', encoding='utf-8', newline='').write(new)
if missing:
    sys.exit('not found: ' + ', '.join('%08X' % a for a in missing))
