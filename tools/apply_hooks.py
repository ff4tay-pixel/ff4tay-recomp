"""Make functions of the translated game call the mods (runtime/mods.c) after they run.

Usage:  python -I tools/apply_hooks.py [folder with the generated C]     (after translate/emit.py and before ninja; running it twice changes nothing)
A hooked function keeps its body under the name f_<address>_original, and the one the game calls runs it and then the mod,
with the arguments the function was given.
A patch changes a line (or a few) inside a function, as a Gecko code changes one instruction.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATED = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, '..', 'recomp-tools', 'wii-recomp', 'recomp', 'build', 'generated')
HOOKS = {
    0x8007AE34: 'mods_bands_loaded',  # Loads the Band records: r3 = battle context, records at +0x2C0, count at +0x2BC.
    0x8007A920: 'mods_commands_loaded',  # Loads the command definitions: r3 = battle context, records at +0x2B8, count at +0x2B4.
    0x8003E484: 'mods_spells_loaded',  # Loads the spell records: r3 = context of the game, records at +0x1D5E0, count at +0x1D5E4.
    0x8003DB40: 'mods_monsters_loaded',  # Loads ene/monster.dat and the names: r3 = context of the game, records at +0x1D5D8, count at +0x1D5DC.
    0x8003BEF4: 'mods_characters_loaded',  # Loads start.dat and maginit.dat: r3 = context of the game, records at +0x1844.
    0x80054A74: 'mods_game_loaded',  # Reads a saved game: r3 = what loads it, with the context of the game at +0.
    # Plays the sounds the game has asked for, from its main loop: r3 = the sounds, with the effect asked for at +4.
    0x80066980: 'mods_sounds_played',
}
PATCHES = {  # Function: the line as translated, the line wanted, what it needs declared (and more lines, in threes).
    0x80093088: ('cpu.r[5] = rd8((cpu.r[3] + 184));', 'cpu.r[5] = mods_spell_flags(rd8((cpu.r[3] + 184)), rd32(cpu.r[28] + 0x374));',
                 'uint32_t mods_spell_flags(uint32_t, uint32_t);'),  # 0x8009313C: does the spell affect bosses?
    0x800A5DF4: ('cpu.r[0] = rd32((cpu.r[3] + 76));', 'cpu.r[0] = mods_sight_boss(rd32((cpu.r[3] + 76)));',
                 'uint32_t mods_sight_boss(uint32_t);'),  # 0x800A5F34: Piercing Sight, is the target a boss?
    0x80054564: ('cpu.r[4] = (uint32_t)(186);\ncpu.r[5] = (uint32_t)(0);', 'cpu.r[4] = (uint32_t)(186);\ncpu.r[5] = mods_quicksave_left();',
                 'uint32_t mods_quicksave_left(void);'),  # 0x80054918: forget the quicksave, as a game was loaded?
    0x8009CD64: ('cpu.r[0] = rd32((cpu.r[6] + 76));', 'cpu.r[0] = mods_scan_boss(rd32((cpu.r[6] + 76)));',
                 'uint32_t mods_scan_boss(uint32_t);'),  # 0x8009CE70: Libra and Bestiary, show ????/???? instead of the HP?
}
# 0x80031674: each frame of the main loop (0x80031658) moves the mode the game is in (map, battle, menus) and draws it.
# Not while the options are open; the sounds and the rest of the frame go on.
PATCHES[0x80031658] = ('cpu.lr = 0x80031678u; f_80031944();', 'cpu.lr = 0x80031678u; if (mods_frame_moves()) f_80031944();', 'uint32_t mods_frame_moves(void);')
# 0x80026E30: a map comes out of its file, in memory of its own (the pair at r1+0x50: where, bytes). If the mods change it,
# the game gives memory for the new one, with its own functions, and takes back the old.
CALL = 'cpu.lr = 0x80026e34u; f_80044368();'
PATCHES[0x80026AD0] = (CALL, CALL + ''' {
  uint32_t map = cpu.r[3], bytes = cpu.r[4], wanted = mods_map_bytes(map, bytes);
  if (wanted) {
    cpu.r[3] = cpu.r[1] + 0x78, cpu.r[4] = wanted;
    f_80011770();
    uint32_t to = rd32(cpu.r[1] + 0x78);
    if (to) {
      mods_map_change(to, map, bytes);
      wr32(cpu.r[1] + 0x50, map), wr32(cpu.r[1] + 0x54, bytes);
      cpu.r[3] = cpu.r[1] + 0x50;
      f_800118b0();
      map = to, bytes = wanted;
    }
    cpu.r[3] = map, cpu.r[4] = bytes;
  }
 }''', 'uint32_t mods_map_bytes(uint32_t, uint32_t); void mods_map_change(uint32_t, uint32_t, uint32_t);')
# The title menu also forgets the quicksave, whatever is chosen: it compares the byte with 0 (the calls that return to
# these addresses) and writes it if it's different. With the mod they always look equal.
for function, returns in ((0x80033A8C, (0x80034470, 0x800345E0, 0x800348A4, 0x80034A2C, 0x80034CC0, 0x80034EDC)), (0x80033C08, (0x80033D10,))):
    PATCHES[function] = ()
    for back in returns:
        call = 'cpu.lr = 0x%08xu; f_800d9bd4();' % back
        PATCHES[function] += (call, call + ' if (mods_quicksave_left()) cpu.r[3] = 0;', 'uint32_t mods_quicksave_left(void);')
# Each step of the character the player moves (kind 4, in 0x8001FE18 and its other entries): 0x80020114 and 0x80020128
# set how long it takes, an index of the table 0x801B9B68: 5 running, 4 walking.
for function in (0x8001FE18, 0x8001FEC0, 0x8001FEE8, 0x80020004, 0x80020008, 0x80020014, 0x8002002C, 0x80020030):
    PATCHES[function] = ()
    for register in (22, 23):
        PATCHES[function] += ('wr32((cpu.r[29] + 56), cpu.r[%d]);' % register, 'wr32((cpu.r[29] + 56), mods_step(cpu.r[%d]));' % register,
                              'uint32_t mods_step(uint32_t);')
# The speed that divides the wait for the next turn, once it's at least 1 (r0): what is added to it in each place.
for function, after, more in ((0x8008D9F0, 0x8008DB18, 40),  # The battle starts.
                              (0x800988AC, 0x80098ADC, 40),  # After a command.
                              (0x800A6EFC, 0x800A70A8, 40),  # After Defend.
                              (0x800A718C, 0x800A7430, 40),  # After Swap Rows.
                              (0x80095DF8, 0x800960CC, 40),  # Revived.
                              (0x8008F548, 0x8008FAA8, 60),  # A Band charges.
                              (0x800A7668, 0x800A8308, 60)):  # After a Band.
    label = 'L_%08x:;' % after
    PATCHES[function] = (label, label + ' cpu.r[0] = mods_turn_speed(cpu.r[0], %d);' % more, 'uint32_t mods_turn_speed(uint32_t, uint32_t);')
# The gauges in battle: each step adds command+0xCC to the one that charges (+0x354), to that of the turn (+0x34C) or to
# those of the other members of a Band.
PATCHES[0x8007CD10] = ()
for register, gauge in ((27, 852), (27, 844), (5, 844)):
    first = 'cpu.r[3] = rd32((cpu.r[%d] + %d));\n' % (register, gauge)
    speed = 'rd32((cpu.r[%d] + 204))' % register
    PATCHES[0x8007CD10] += (first + 'cpu.r[0] = %s;' % speed, first + 'cpu.r[0] = mods_gauge(cpu.r[26], %s);' % speed, 'uint32_t mods_gauge(uint32_t, uint32_t);')
# 0x8007D818: the experience, among those who are standing.
PATCHES[0x8007D460] = ('cpu.r[0] = divide_signed(cpu.r[0], cpu.r[5]);', 'cpu.r[0] = divide_signed(cpu.r[0], mods_exp_shares(cpu.r[5]));', 'uint32_t mods_exp_shares(uint32_t);')
# 0x8005EC20: Optimize has taken everything off and worked out the character's numbers again.
CALL = 'cpu.lr = 0x8005ec24u; f_800614c8(); }'
PATCHES[0x8005EA6C] = (CALL, CALL + ' if (mods_optimize_empties()) { cpu.r[3] = 0; goto L_800604d8; }', 'uint32_t mods_optimize_empties(void);')
# Bluff. 0x80094FBC: is the target a boss? 0x800A05D4 and 0x800A0634: the Intellect, at least successes + 2 and at most 6.
PATCHES[0x80094F50] = ('cpu.r[0] = rd32((cpu.r[26] + 76));', 'cpu.r[0] = mods_bluff_boss(rd32((cpu.r[26] + 76)));', 'uint32_t mods_bluff_boss(uint32_t);')
PATCHES[0x800A0340] = (
    'cpu.r[23] = cpu.r[5] + (uint32_t)(2);', 'cpu.r[23] = cpu.r[5] + mods_bluff_intellect(2, 12);', 'uint32_t mods_bluff_intellect(uint32_t, uint32_t);',
    'cpu.cr[0] = cr_compare((int32_t)cpu.r[0], 6);\ncpu.r[23] = (uint32_t)(6);',
    'cpu.r[23] = mods_bluff_intellect(6, 16);\ncpu.cr[0] = cr_compare((int32_t)cpu.r[0], (int32_t)cpu.r[23]);', 'uint32_t mods_bluff_intellect(uint32_t, uint32_t);')
# 0x80087794: can the cursor go from one enemy to all of them?
TARGETS, ALL = 'cpu.r[0] = rd32((cpu.r[30] + 7480));\n', 'cpu.r[0] = rotl(cpu.r[0], 0) & 0x8u;'
PATCHES[0x80086C78] = (TARGETS + ALL, TARGETS + 'cpu.r[0] = mods_targets(cpu.r[0], rd32(cpu.r[30] + 0xb0c));\n' + ALL, 'uint32_t mods_targets(uint32_t, uint32_t);')
# The screens before the title. 0x8001BE28: a step of the warning about the strap. 0x80031DEC: what comes first in the main loop, the logos.
CALL = 'cpu.lr = 0x8001be48u; f_800bcf40();'
PATCHES[0x8001BE28] = (CALL, CALL + ' mods_warning(cpu.r[13]);', 'void mods_warning(uint32_t);')
PATCHES[0x80031DEC] = ('cpu.r[0] = (uint32_t)(1);\nwr32((cpu.r[3] + 1256), cpu.r[0]);', 'cpu.r[0] = mods_first_step(cpu.r[3]);\nwr32((cpu.r[3] + 1256), cpu.r[0]);',
                       'uint32_t mods_first_step(uint32_t);')
# Party setup. 0x8001F50C: on a map, is the button of the menu pressed? If not, Minus opens it too, at the party setup: the game
# lists who can join (0x800397CC), as its events do. 0x8001F550: the menu opens, at a screen.
CALL, MENU = 'cpu.lr = 0x8001f510u; f_80045bb8();', 'cpu.lr = 0x8001f554u; f_8004c2d4();'
PATCHES[0x8001F240] = (
    CALL, CALL + ''' if (!cpu.r[3] && cpu.r[27] && mods_party_asked()) {
  cpu.r[3] = rd32(cpu.r[28]);
  f_800397cc();
  uint32_t opens = mods_party_opens(cpu.r[28], cpu.r[3]);
  for (uint32_t n = 0, person; opens && n < rd32(cpu.r[28] + 0x368); n++) {
    if (!(person = mods_party_condition(cpu.r[28], n))) continue;
    cpu.r[3] = cpu.r[28], cpu.r[4] = (uint32_t)(int8_t)rd8(person + 7), cpu.r[5] = person, cpu.r[6] = 8, cpu.r[7] = (uint32_t)(int8_t)rd8(person);
    f_80030120();
    mods_party_before(n, cpu.r[3]);
  }
  cpu.r[3] = opens;
 }''', '''uint32_t mods_party_asked(void); uint32_t mods_party_opens(uint32_t, uint32_t); void f_80030120(void);
uint32_t mods_party_condition(uint32_t, uint32_t); void mods_party_before(uint32_t, uint32_t);''',
    # As the party setup closes, the game goes through the people of the map (r30) and shows those whose condition is met
    # (r3), or who have none. 0x8001F7F4: leave this one as it is?
    'L_8001f7f4:;', 'L_8001f7f4:; if (mods_party_same(cpu.r[28], cpu.r[30], cpu.r[3])) goto L_8001f9b8;', 'uint32_t mods_party_same(uint32_t, uint32_t, uint32_t);',
    MENU, 'cpu.r[4] = mods_party_screen(); ' + MENU, 'uint32_t mods_party_screen(void);')
# 0x800523C8 and 0x800524B0: in the party setup, does this character have to stay?
PATCHES[0x80052340] = ()
FLAGS = 'rd8((cpu.r[4] + 6784))'
for after in ('800523e8', '800524d0'):
    rest = ';\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x80u;cpu.cr[0] = cr_compare((int32_t)cpu.r[0], 0);\n if (cr_bit(2)) { goto L_%s; }' % after
    PATCHES[0x80052340] += ('cpu.r[0] = ' + FLAGS + rest, 'cpu.r[0] = mods_party_stays(%s, rd32(cpu.r[27]), cpu.r[26])' % FLAGS + rest,
                            'uint32_t mods_party_stays(uint32_t, uint32_t, uint32_t);')
# 0x80030A6C: the end of the function that says if a condition of a map is met (r30): r25 = kind, r29 = value, r31 = what's wanted.
# The translator makes a function of each kind: these are the one of flags (1) and the one of jobs (8).
for function in (0x800302B8, 0x8003079C):
    PATCHES[function] = ('L_80030a6c:;', 'L_80030a6c:; cpu.r[30] = mods_condition(cpu.r[28], cpu.r[25], cpu.r[29], cpu.r[31], cpu.r[30]);',
                         'uint32_t mods_condition(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);')
# 0x8008EFEC: an enemy (r31) has been beaten, and its experience and gil are added.
CALL = 'cpu.lr = 0x8008eff0u; f_8003e3c4();'
PATCHES[0x8008EF1C] = (CALL, CALL + ' mods_monster_beaten(rd32(cpu.r[31] + 8));', 'void mods_monster_beaten(uint32_t);')
# The same place in the main loop, for the bestiary: 0x80045CD4 (context, name, 0) reads a file into memory of its own and returns
# the pair where, bytes; 0x800118B0 (where the pair is) gives it back. The name and the pair go on the stack, below what's used.
CALL = 'cpu.lr = 0x80031678u; if (mods_frame_moves()) f_80031944();'
PATCHES[0x80031658] += (CALL, '''{
  uint32_t kept[32], room = cpu.r[1] - 0x80;
  int picture = mods_picture_wanted(room + 0x40);
  if (picture >= 0) {
    for (int i = 0; i < 32; i++) kept[i] = cpu.r[i];
    cpu.r[1] = room, cpu.r[4] = room + 0x40, cpu.r[5] = 0;
    cpu.lr = 0x80031678u; f_80045cd4();
    wr32(room + 0x20, cpu.r[3]), wr32(room + 0x24, cpu.r[4]);
    mods_picture_read(picture, cpu.r[3], cpu.r[4]);
    if (cpu.r[3]) { cpu.r[3] = room + 0x20; cpu.lr = 0x80031678u; f_800118b0(); }
    for (int i = 0; i < 32; i++) cpu.r[i] = kept[i];
  }
 }
 ''' + CALL, 'int mods_picture_wanted(uint32_t); void mods_picture_read(int, uint32_t, uint32_t); void f_80045cd4(void); void f_800118b0(void);')
# The language (runtime/spanish.c). 0x80033228: the title sets the one kept in system.bin (r3). 0x80033418: its picture in French.
# 0x80046118: a file of the game has been read (r22 = name, r23 = 0, or 1 as it looks in res.bin for itself), in memory of its own
# (r3 = where, r4 = bytes). If it has texts and the game is in Spanish, it's made again, as the maps are.
CALL = 'cpu.lr = 0x80033230u; f_80019324();'
PATCHES[0x8003314C] = (CALL, 'cpu.r[3] = mods_language(cpu.r[3]); ' + CALL, 'uint32_t mods_language(uint32_t);',
                       'L_80033418:;', 'L_80033418:; if (mods_in_spanish()) goto L_80033428;', 'int mods_in_spanish(void);')
PATCHES[0x80045CD4] = ('L_80046118:;', '''L_80046118:; {
  uint32_t from = cpu.r[3], bytes = cpu.r[4], wanted = cpu.r[23] ? 0 : mods_texts_bytes(cpu.r[22], from, bytes);
  if (wanted) {
    cpu.r[3] = cpu.r[1] + 0x28, cpu.r[4] = wanted;
    f_80011770();
    uint32_t to = rd32(cpu.r[1] + 0x28);
    if (to) {
      mods_texts_write(to);
      wr32(cpu.r[1] + 0x38, from), wr32(cpu.r[1] + 0x3c, bytes);
      cpu.r[3] = cpu.r[1] + 0x38;
      f_800118b0();
      from = to, bytes = wanted;
    }
    cpu.r[3] = from, cpu.r[4] = bytes;
  }
 }''', 'uint32_t mods_texts_bytes(uint32_t, uint32_t, uint32_t); void mods_texts_write(uint32_t); void f_80011770(void); void f_800118b0(void);')
# 0x8007AED4: the room for the Band records, with that of the new ones (runtime/new_bands.c).
PATCHES[0x8007AE34] = ('cpu.r[3] = cpu.r[0] * (uint32_t)(628);', 'cpu.r[3] = (cpu.r[0] + mods_new_bands()) * (uint32_t)(628);', 'uint32_t mods_new_bands(void);')
# 0x800949A0: a Band casts a spell on its targets (r3 = battle context, r4 = who casts it), or it's an order of the new ones
# (the numbers are those of mods.h). 0x800974B8 shows who attacks, and 0x80097658 what reaches each target. 0x800905AC chooses the
# targets a spell reaches: 1 = all the allies, 4 = with the fallen.
HEAD = 'f_800949a0(void) { POLL();'
PATCHES[0x800949A0] = (HEAD, HEAD + ''' {
  uint32_t context = cpu.r[3], actor = cpu.r[4], back = cpu.lr;
  int order = new_bands_order(context, actor);
  if (order == 2) {
    f_800974b8();
    cpu.r[3] = context, cpu.r[4] = actor, cpu.lr = back;
    f_80097658();
  } else if (order == 3) {
    cpu.r[4] = 1, cpu.r[5] = 0, cpu.r[6] = 4;
    f_800905ac();
    new_bands_chosen(context);
  } else if (order == 4) {
    f_800949a0();
    new_bands_cast();
  }
  if (order) { cpu.lr = back; return; }
 }''', '''int new_bands_order(uint32_t, uint32_t); void new_bands_chosen(uint32_t); void new_bands_cast(void);
void f_800974b8(void); void f_80097658(void); void f_800905ac(void);''')
# The command Band. 0x800A8020: its script starts. 0x800A83C0: it's over for a member (r26), about to take their usual pose.
CALL = 'cpu.lr = 0x800a8024u; f_800459ec();'
PATCHES[0x800A7668] += (CALL, CALL + ' new_bands_start();', 'void new_bands_start(void);',
                       'L_800a83c0:;', 'L_800a83c0:; new_bands_over(cpu.r[31], cpu.r[26], rd32(cpu.r[13] - 0x7ff0));', 'void new_bands_over(uint32_t, uint32_t, uint32_t);')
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
    for address, parts in PATCHES.items():
        for before, after, declared in zip(parts[0::3], parts[1::3], parts[2::3]):
            start = (re.search(r'^void f_%08x_original\(void\) \{' % address, new, re.M)  # It may be hooked too.
                     or re.search(r'^void f_%08x\(void\) \{' % address, new, re.M))
            if not start:
                continue
            if '\r\n' in new:
                before, after = before.replace('\n', '\r\n'), after.replace('\n', '\r\n')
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
