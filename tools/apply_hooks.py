"""Make functions of the translated game call the mods (runtime/mods.c) after they run.

Usage:  python -I tools/apply_hooks.py     (after translate/emit.py and before ninja; running it twice changes nothing)
A hooked function keeps its body under the name f_<address>_original, and the one the game calls runs it and then the mod,
with the arguments the function was given.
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
missing = dict(HOOKS)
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
    if new != text:
        open(path, 'w', encoding='utf-8', newline='').write(new)
if missing:
    sys.exit('not found: ' + ', '.join('%08X' % a for a in missing))
