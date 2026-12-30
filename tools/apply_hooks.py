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
    0x8003E484: 'mods_spells_loaded',  # Loads the spell records: r3 = context of the game, records at +0x1D5E0, count at +0x1D5E4.
    0x8003DB40: 'mods_monsters_loaded',  # Loads ene/monster.dat and the names: r3 = context of the game, records at +0x1D5D8, count at +0x1D5DC.
    0x80038964: 'skill_tree_new_game',  # Sets all of the game back, for a new one and before one is read: r3 = context of the game.
    # Plays the sounds the game has asked for, from its main loop: r3 = the sounds, with the effect asked for at +4.
    0x80066980: 'mods_sounds_played',
}
PATCHES = {  # Function: the line as translated, the line wanted, what it needs declared (and more lines, in threes).
    0x80093088: ('cpu.r[5] = rd8((cpu.r[3] + 184));', 'cpu.r[5] = mods_spell_flags(rd8((cpu.r[3] + 184)), rd32(cpu.r[28] + 0x374)) | (crystals_dungeon_open_to_spell(cpu.r[29], cpu.r[3]) ? 0x80 : 0);',
                 'uint32_t mods_spell_flags(uint32_t, uint32_t); int crystals_dungeon_open_to_spell(uint32_t, uint32_t);'),  # 0x8009313C: does the spell affect bosses?
    0x800A5DF4: ('cpu.r[0] = rd32((cpu.r[3] + 76));', 'cpu.r[0] = mods_sight_boss(rd32((cpu.r[3] + 76)));',
                 'uint32_t mods_sight_boss(uint32_t);'),  # 0x800A5F34: Piercing Sight, is the target a boss?
    0x80054564: ('cpu.r[4] = (uint32_t)(186);\ncpu.r[5] = (uint32_t)(0);', 'cpu.r[4] = (uint32_t)(186);\ncpu.r[5] = mods_quicksave_left();',
                 'uint32_t mods_quicksave_left(void);'),  # 0x80054918: forget the quicksave, as a game was loaded?
    0x8009CD64: ('cpu.r[0] = rd32((cpu.r[6] + 76));', 'cpu.r[0] = mods_scan_boss(rd32((cpu.r[6] + 76)));',
                 'uint32_t mods_scan_boss(uint32_t);'),  # 0x8009CE70: Libra and Bestiary, show ????/???? instead of the HP?
    0x800959C8: ('cpu.lr = 0x80095a80u; f_8001931c();', 'cpu.lr = 0x80095a80u; f_8001931c(); cpu.r[3] = mods_picture_language(cpu.r[3] & 0xff);',
                 'uint32_t mods_picture_language(uint32_t);'),  # 0x80095A7C: "miss" or "Rate" (French) over who is missed.
}
# The bosses of the Challenge Dungeon of The Crystals: 0x800924B8, does the attack give its statuses (+0x5C) to a boss?
PATCHES[0x8009210C] = ('cpu.r[0] = rd32((cpu.r[29] + 76));', 'cpu.r[0] = crystals_dungeon_open(cpu.r[29], rd32(cpu.r[28] + 0x5c)) ? 0 : rd32((cpu.r[29] + 76));',
                       'int crystals_dungeon_open(uint32_t, uint32_t);')
# 0x80093130, 0x800931E0 and 0x80093F24: a spell on one of them that isn't a boss but is immune to everything. 0x80095430 and 0x8009A058: Hold and KO.
IMMUNE = 'uint32_t crystals_dungeon_immune(uint32_t, uint32_t);'
AS_BOSS = 'uint32_t crystals_dungeon_as_boss(uint32_t, uint32_t);'
PATCHES[0x80093088] += ('cpu.r[5] = rd32((cpu.r[29] + 76));', 'cpu.r[5] = crystals_dungeon_as_boss_to_spell(cpu.r[29], cpu.r[3], rd32((cpu.r[29] + 76)));',
                        'uint32_t crystals_dungeon_as_boss_to_spell(uint32_t, uint32_t, uint32_t);',
                        'cpu.r[5] = rd32((cpu.r[29] + 116));', 'cpu.r[5] = crystals_dungeon_immune(cpu.r[29], rd32((cpu.r[29] + 116)));', IMMUNE)
PATCHES[0x80093ED4] = ('cpu.r[0] = rd32((cpu.r[5] + 116));', 'cpu.r[0] = crystals_dungeon_immune(cpu.r[5], rd32((cpu.r[5] + 116)));', IMMUNE)
PATCHES[0x80095400] = ('cpu.r[0] = rd32((cpu.r[30] + 76));', 'cpu.r[0] = crystals_dungeon_as_boss(cpu.r[30], rd32((cpu.r[30] + 76)));', AS_BOSS)
PATCHES[0x80099A94] = ('L_8009a054:;\ncpu.r[5] = rd32((cpu.r[4] + 16256));\ncpu.r[0] = rd32((cpu.r[5] + 76));',
                       'L_8009a054:;\ncpu.r[5] = rd32((cpu.r[4] + 16256));\ncpu.r[0] = crystals_dungeon_as_boss(cpu.r[5], rd32((cpu.r[5] + 76)));', AS_BOSS)
# 0x8008D0C4: an enemy is made, and it has been said whether it floats.
PATCHES[0x8008CB78] = ('L_8008d0c4:;', 'L_8008d0c4:; crystals_dungeon_floats(cpu.r[26]);', 'void crystals_dungeon_floats(uint32_t);')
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
# 0x80027268: the music a map starts with (byte +0x29 of its header, -1 = none): the mod gives one to those that are silent.
PATCHES[0x80026AD0] += ('wr32((cpu.r[25] + 664), cpu.r[0]);', 'wr32((cpu.r[25] + 664), mods_map_music(cpu.r[25], cpu.r[3], cpu.r[0]));',
                        'uint32_t mods_map_music(uint32_t, uint32_t, uint32_t);')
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
# Auto battle. 0x8007D388: a member's turn has come, and the game sees if it acts by itself (r3), as with Berserk. 0x8007D118: the
# window of commands opens for one who was waiting. 0x8008F548 (context, member, command) gives it one: 0 is Attack.
ATTACK = 'mods_auto_target(cpu.r[%d]); cpu.r[3] = cpu.r[26], cpu.r[4] = cpu.r[%d], cpu.r[5] = 0; cpu.lr = 0x%08xu; f_8008f548();'
DECLARED = 'uint32_t mods_auto(void); void mods_auto_target(uint32_t); void f_8008f548(void);'
CALL, OPENS = 'cpu.lr = 0x8007d38cu; f_8007c488();', 'cpu.lr = 0x8007d11cu; f_8007e2d4();'
# 0x8007CE34: those who were hit are about to react, unless they have some status.
PATCHES[0x8007CD10] += ('cpu.r[3] = rd32((cpu.r[30] + 152));', 'crystals_dungeon_spent(cpu.r[30]); cpu.r[3] = rd32((cpu.r[30] + 152));', 'void crystals_dungeon_spent(uint32_t);')
PATCHES[0x8007CD10] += (CALL, CALL + ' if (!cpu.r[3] && mods_auto()) { ' + ATTACK % (27, 27, 0x8007D38C) + ' cpu.r[3] = 1; }', DECLARED,
                        OPENS, 'if (mods_auto()) { ' + ATTACK % (4, 4, 0x8007D11C) + ' } else { ' + OPENS + ' }', DECLARED)
# 0x800792A8: a step of the battle, which is drawn later (0x80079388). If a window of commands is open, 0x8007E460 (context, 0) closes it.
CALL = 'cpu.lr = 0x800792acu; f_800794b0();'
PATCHES[0x800791AC] = (CALL, '''uint32_t member = mods_auto_closes(cpu.r[31]);
  if (member) {
    cpu.r[3] = cpu.r[31], cpu.r[4] = 0; cpu.lr = 0x800792acu; f_8007e460();
    mods_auto_target(member);
    cpu.r[3] = cpu.r[31], cpu.r[4] = member, cpu.r[5] = 0; cpu.lr = 0x800792acu; f_8008f548();
    cpu.r[3] = cpu.r[31];
  }
  ''' + CALL + '''
  for (uint32_t steps = 1; mods_auto_again(cpu.r[31], steps); steps++) { cpu.r[3] = cpu.r[31]; ''' + CALL + ''' }''',
                       '''uint32_t mods_auto_closes(uint32_t); void mods_auto_target(uint32_t); uint32_t mods_auto_again(uint32_t, uint32_t);
void f_8007e460(void); void f_8008f548(void);''')
# 0x80079388: the battle is drawn. A window with AUTO goes over it, under the bar of messages (y 10 to 50) and up to its right end: half
# of the screen's width (0x80019794) and of the bar's (0x800197B4). Made as that bar is: 0x80068EAC (how to draw, layer),
# 0x800438AC (a window: x, y, width, height, layer, color) and 0x80067A78 (text in the middle of a width).
CALL = 'cpu.lr = 0x8007938cu; f_80079828();'
PATCHES[0x800791AC] += (CALL, CALL + '''
  uint32_t stack = cpu.r[1], text = stack - 0x40;
  if (mods_auto_shown(cpu.r[31], text)) {
    enum { WIDE = 84, HIGH = 40, TOP = 54, LAYER = 9 };
    uint32_t game = rd32(cpu.r[31]), pictures = game + 0x20000 - 0x2194, left;
    cpu.r[1] = stack - 0x80, cpu.lr = 0x8007938cu;
    f_80019794(); left = cpu.r[3];
    f_800197b4(); left = (left + cpu.r[3]) / 2 - WIDE;
    cpu.r[3] = pictures, cpu.r[4] = 2, cpu.r[5] = LAYER; f_80068eac();
    cpu.r[3] = game, cpu.r[4] = left, cpu.r[5] = TOP, cpu.r[6] = WIDE, cpu.r[7] = HIGH, cpu.r[8] = LAYER, cpu.r[9] = 0xffffffffu; f_800438ac();
    cpu.r[3] = pictures, cpu.r[4] = text, cpu.r[5] = left, cpu.r[6] = TOP + 8, cpu.r[7] = WIDE, cpu.r[8] = LAYER, cpu.r[9] = 0xffffffffu; f_80067a78();
    cpu.r[3] = pictures, cpu.r[4] = 0, cpu.r[5] = LAYER; f_80068eac();
    cpu.r[1] = stack;
  }''', '''uint32_t mods_auto_shown(uint32_t, uint32_t);
void f_80019794(void); void f_800197b4(void); void f_80068eac(void); void f_800438ac(void); void f_80067a78(void);''')
# There too, once the battle is won: a window at the left with the Bands that gained a level, one under another, and in pages if need be. 0x80015660 (the font, text) is
# how wide a text is. It goes after AUTO, which is never there at the same time.
DONE = 'cpu.r[3] = pictures, cpu.r[4] = 0, cpu.r[5] = LAYER; f_80068eac();\n    cpu.r[1] = stack;\n  }'
PATCHES[0x800791AC] += (DONE, DONE + '''
  uint32_t won = stack - 0x60, count = 0, widest = 0;
  while (skill_tree_notice(cpu.r[31], count, won)) {
    cpu.r[1] = stack - 0xa0, cpu.lr = 0x8007938cu;
    cpu.r[3] = rd32(rd32(cpu.r[31]) + 0x20000 - 0x2194), cpu.r[4] = won; f_80015660();
    widest = cpu.r[3] > widest ? cpu.r[3] : widest, count++;
    cpu.r[1] = stack;
  }
  if (count) {
    enum { EDGE = 16, ROW = 24, ROWS = 9, TOP = 54, LAYER = 9 };
    uint32_t game = rd32(cpu.r[31]), pictures = game + 0x20000 - 0x2194, left;
    cpu.r[1] = stack - 0xa0, cpu.lr = 0x8007938cu;
    f_80019794(); left = cpu.r[3];
    f_800197b4(); left = (left - cpu.r[3]) / 2;
    uint32_t first = ROWS * skill_tree_notice_page((count + ROWS - 1) / ROWS), here = count - first < ROWS ? count - first : ROWS;
    uint32_t wide = widest + 2 * EDGE, high = EDGE + ROW * (count < ROWS ? count : ROWS);
    cpu.r[3] = pictures, cpu.r[4] = 2, cpu.r[5] = LAYER; f_80068eac();
    cpu.r[3] = game, cpu.r[4] = left, cpu.r[5] = TOP, cpu.r[6] = wide, cpu.r[7] = high, cpu.r[8] = LAYER, cpu.r[9] = 0xffffffffu; f_800438ac();
    for (uint32_t n = 0; n < here && skill_tree_notice(cpu.r[31], first + n, won); n++) {
      cpu.r[3] = rd32(pictures), cpu.r[4] = won; f_80015660();
      cpu.r[7] = cpu.r[3];  // In the middle of its own width: from the left.
      cpu.r[3] = pictures, cpu.r[4] = won, cpu.r[5] = left + EDGE, cpu.r[6] = TOP + 8 + ROW * n, cpu.r[8] = LAYER, cpu.r[9] = 0xffffffffu; f_80067a78();
    }
    cpu.r[3] = pictures, cpu.r[4] = 0, cpu.r[5] = LAYER; f_80068eac();
    cpu.r[1] = stack;
  }''', 'uint32_t skill_tree_notice(uint32_t, uint32_t, uint32_t); uint32_t skill_tree_notice_page(uint32_t); void f_80015660(void);')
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
# As the party setup closes, the game goes through the people of the map (r30) and shows those whose condition is met, or who
# have none. 0x8001F7F4: leave this one as it is?
PATCHES[0x8001F240] = ('L_8001f7f4:;', 'L_8001f7f4:; if (mods_party_same(cpu.r[28], cpu.r[30])) goto L_8001f9b8;', 'uint32_t mods_party_same(uint32_t, uint32_t);')
# 0x80052750: in the party setup, is the button of the status pressed (0x00200000, only the Wii Remote's B gives it)?
CALL = 'cpu.lr = 0x80052754u; f_80045bb8();'
PATCHES[0x80052340] = (CALL, CALL + ' if (!cpu.r[3]) cpu.r[3] = mods_party_status();', 'uint32_t mods_party_status(void);')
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
# (r3 = where, r4 = bytes). If it has texts and the game is in Spanish or Portuguese, it's made again, as the maps are.
CALL = 'cpu.lr = 0x80033230u; f_80019324();'
PATCHES[0x8003314C] = (CALL, 'cpu.r[3] = mods_language(cpu.r[3]); ' + CALL, 'uint32_t mods_language(uint32_t);',
                       'L_80033418:;', 'L_80033418:; if (mods_translated()) goto L_80033428;', 'int mods_translated(void);')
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
# 0x80020518: a step has ended on a map, and a random battle comes up if the number drawn is lower than this, the map's. 0x80024F4C
# and 0x80027280 set it. It's the same for the dungeons and the world map.
for function in (0x800202C4, 0x80020380):
    PATCHES[function] = ('cpu.r[0] = rd32((cpu.r[24] + 680));', 'cpu.r[0] = mods_encounter_rate(rd32((cpu.r[24] + 680)));', 'uint32_t mods_encounter_rate(uint32_t);')
# 0x800A7598: the game looks for the Band (r10) that the members have put together, leaving out those only learned in the story.
PATCHES[0x800A7534] = ('cpu.r[0] = rd8((cpu.r[31] + 195));', 'cpu.r[0] = mods_band_flags(rd8((cpu.r[31] + 195)), cpu.r[10]);', 'uint32_t mods_band_flags(uint32_t, uint32_t);')
# The shop of the title menu, its option 3. 0x8004149C: its name, as the menu is drawn (r0). 0x80033DE8: it's chosen.
NAME = 'wr32s((cpu.r[1] + 36), cpu.r[0]);'
PATCHES[0x80041294] = (NAME, 'cpu.r[0] = mods_shop_label(cpu.r[0]); ' + NAME, 'uint32_t mods_shop_label(uint32_t);')
# 0x800417C4: the width of the windows of the list of tales (r20), which leave room for the card of the one chosen.
WIDTH = 'cpu.lr = 0x800417c4u; f_800197b4();'
PATCHES[0x80041294] += (WIDTH, WIDTH + ' cpu.r[3] = mods_story_width(cpu.r[3]);', 'uint32_t mods_story_width(uint32_t);')
# The menu of the title screen without its window (runtime/title_menu.c). 0x80042620: the logo is drawn. 0x80042AC0: the widest entry is
# known (r14), and all of the menu is drawn here instead. 0x80042C64: where the copyright ends (r14).
LOGO = 'cpu.lr = 0x80042624u; f_80068360();'
ROWS = 'cpu.r[6] = cpu.r[0] * (uint32_t)(28);\ncpu.r[4] = cpu.r[14] + (uint32_t)(48);'
FOOT = 'cpu.r[14] = cpu.r[19] + cpu.r[16];'
PATCHES[0x80041294] += (LOGO, 'title_menu_logo(cpu.r[15]); ' + LOGO, 'void title_menu_logo(uint32_t);',
                        ROWS, '''for (uint32_t n = 0, call; (call = title_menu_call(cpu.r[15], cpu.r[1], cpu.r[14], n)); n++) {
  cpu.lr = 0x80042af4u;
  if (call == 1) f_80068eac(); else if (call == 2) f_80068860(); else if (call == 3) f_800686e4(); else if (call == 4) f_80067f60(); else if (call == 5) f_80067a78(); else f_80014ad8();
 }
 if (1) { goto L_80042bcc; }
''' + ROWS, 'uint32_t title_menu_call(uint32_t, uint32_t, uint32_t, uint32_t);',
                        FOOT, 'cpu.r[14] = title_menu_foot(cpu.r[19] + cpu.r[16]);', 'uint32_t title_menu_foot(uint32_t);')
# Ceodore's and Kain's tales in Select Story and no New Game. 0x80037838 and 0x80037840: the list of tales leaves out the numbers 0 and 7. 0x80033758: the title menu is made.
# 0x80034338: a tale begins (r28), and the game looks for others to take data from, which New Game didn't do. 0x800347BC: it begins without
# taking them; 0x8002E414 (object of the game, character, spell, 1) teaches a spell.
PATCHES[0x800377F8] = ('cpu.cr[0] = cr_compare((int32_t)cpu.r[25], 0);', 'cpu.cr[0] = cr_compare((int32_t)cpu.r[25], -1);', '',
                       'cpu.cr[0] = cr_compare((int32_t)cpu.r[25], 7);', 'cpu.cr[0] = cr_compare((int32_t)cpu.r[25], -2);', '')
PATCHES[0x8003314C] += ('wr32s((cpu.r[1] + 300), cpu.r[4]);', 'wr32s((cpu.r[1] + 300), cpu.r[4]); mods_title_menu(cpu.r[31]);', 'void mods_title_menu(uint32_t);')
CALL = 'cpu.lr = 0x8003433cu; f_80037d08();'
PATCHES[0x80033A8C] += (CALL, 'if (cpu.r[28]) { ' + CALL + ' } else cpu.r[3] = cpu.r[4] = 0;', '')
CALL = 'cpu.lr = 0x800347c0u; f_80038964();'
PATCHES[0x80033A8C] += (CALL, CALL + ''' for (uint32_t n = 0, spell; (spell = mods_kains_start(cpu.r[29], n)); n++) {
  cpu.r[3] = cpu.r[29] + 0x70000 - 0x366c, cpu.r[4] = 12, cpu.r[5] = spell, cpu.r[6] = 1, cpu.lr = 0x800347c0u; f_8002e414();
 }''', 'uint32_t mods_kains_start(uint32_t, uint32_t); void f_8002e414(void);')
PATCHES[0x80033DE0] = ('cpu.lr = 0x80033decu; f_800466a0();', 'mods_shop();', 'void mods_shop(void);')
# Adjust Screen. 0x80033E3C: in the title menu, its option 7. 0x8004F854: in Settings, the row 4. It went on to its own screen.
PATCHES[0x80033E3C] = ('cpu.lr = 0x80033e4cu; f_8004c2d4(); }\ncpu.r[3] = (uint32_t)(11);\ncpu.r[0] = (uint32_t)(1);\nwr32((cpu.r[29] + 1256), cpu.r[3]);\nwr32((cpu.r[29] + 1372), cpu.r[0]);',
                       'mods_advanced(); }', 'void mods_advanced(void);')
PATCHES[0x8004F7B4] = ('cpu.r[3] = (uint32_t)(100);', 'mods_advanced(); goto L_8004f994;\ncpu.r[3] = (uint32_t)(100);', 'void mods_advanced(void);')
# 0x80022D74: an event sets the party (r24 = the map, r25 = the line, 0x17 and who it is). Those of the dungeon of The Crystals have a mark there.
PATCHES[0x80022D74] = ('L_80022d74:;', 'L_80022d74:; crystals_dungeon_party(rd32(cpu.r[24]), cpu.r[25]);', 'void crystals_dungeon_party(uint32_t, uint32_t);')
# 0x8002A918: the text of a message on a map (r4 = its number; then r3 = where it is). That of the names is written there.
PATCHES[0x8002A8F0] = ('cpu.lr = 0x8002a91cu; f_800677bc();', '{ uint32_t number = cpu.r[4]; cpu.lr = 0x8002a91cu; f_800677bc(); crystals_dungeon_text(number, cpu.r[3]); }',
                       'void crystals_dungeon_text(uint32_t, uint32_t);')
# 0x800509D8: Quicksave, once the player says yes (r31 = the menu). 0 = it couldn't be saved, with its sound.
PATCHES[0x80050970] = ('cpu.lr = 0x800509dcu; f_80053434();', 'if (crystals_dungeon_no_saving(rd32(cpu.r[31]))) cpu.r[3] = 0; else { cpu.lr = 0x800509dcu; f_80053434(); }',
                       'int crystals_dungeon_no_saving(uint32_t);')
# The skill trees of the Bands (runtime/skill_tree.c). The interpreter of a Band's script (0x800AAECC) has a function for each
# way into it, so these go by the call, wherever it is.
EVERYWHERE = (
    # 0x800AB9C4: a physical hit of the actor (r4) on a target (r5): its multiplier is changed just for the call.
    ('cpu.lr = 0x800ab9c8u; f_8009210c();', '{ uint32_t battle = cpu.r[3], actor = cpu.r[4], target = cpu.r[5], power = rd32(actor + 0x60), pending = rd32(target + 0xb4); '
     'skill_tree_hit(battle, actor, target); cpu.lr = 0x800ab9c8u; f_8009210c(); wr32(actor + 0x60, power); skill_tree_after(battle, actor, target, pending); }',
     'void skill_tree_hit(uint32_t, uint32_t, uint32_t); void skill_tree_after(uint32_t, uint32_t, uint32_t, uint32_t);'),
    # 0x800ABAE8: a spell of the actor (r4), the same way.
    ('cpu.lr = 0x800abaecu; f_800949a0();', '{ uint32_t actor = cpu.r[4], power = rd32(actor + 0x60); skill_tree_cast(cpu.r[3], actor); '
     'cpu.lr = 0x800abaecu; f_800949a0(); wr32(actor + 0x60, power); }', 'void skill_tree_cast(uint32_t, uint32_t);'),
    # A magic hit (Intellect, then Spirit), the same way.
    ('cpu.lr = 0x800aba1cu; f_80092a44();', '{ uint32_t battle = cpu.r[3], actor = cpu.r[4], target = cpu.r[5], power = rd32(actor + 0x60), pending = rd32(target + 0xb4); '
     'skill_tree_hit(battle, actor, target); cpu.lr = 0x800aba1cu; f_80092a44(); wr32(actor + 0x60, power); skill_tree_after(battle, actor, target, pending); }',
     'void skill_tree_hit(uint32_t, uint32_t, uint32_t); void skill_tree_after(uint32_t, uint32_t, uint32_t, uint32_t);'),
    # A magic hit (Intellect, then Spirit), the same way.
    ('cpu.lr = 0x800aba70u; f_80092a44();', '{ uint32_t battle = cpu.r[3], actor = cpu.r[4], target = cpu.r[5], power = rd32(actor + 0x60), pending = rd32(target + 0xb4); '
     'skill_tree_hit(battle, actor, target); cpu.lr = 0x800aba70u; f_80092a44(); wr32(actor + 0x60, power); skill_tree_after(battle, actor, target, pending); }',
     'void skill_tree_hit(uint32_t, uint32_t, uint32_t); void skill_tree_after(uint32_t, uint32_t, uint32_t, uint32_t);'),
    # 0x800ABB80: a spell of the Band's script that is done as an action of the caster.
    ('L_800abb80:;', 'L_800abb80:; skill_tree_queued(cpu.r[15]);', 'void skill_tree_queued(uint32_t);'),
    # An enemy's script puts back the gauge of its turn.
    ('wr32((cpu.r[14] + 844), cpu.r[31]);', 'skill_tree_turn(cpu.r[14]); wr32((cpu.r[14] + 844), cpu.r[31]);', 'void skill_tree_turn(uint32_t);'),
    # 0x800AFA84: a script makes someone get up who isn't in the battle (r15). In the dungeon of The Crystals, it takes the place of
    # one who fell: the game takes back the object of that one (0x80089258) and makes the new one there (0x8008CB78).
    ('cpu.r[14] = (uint32_t)(0);\nL_800afa88:;', '''{
  uint32_t numbers[4], place = crystals_dungeon_place(cpu.r[15], rd32(cpu.r[15] + 0x4884), numbers);
  if (place) {
    cpu.r[3] = cpu.r[15], cpu.r[4] = rd32(place + 0x558);
    if (cpu.r[4]) f_80089258();
    cpu.r[3] = cpu.r[15], cpu.r[4] = place, cpu.r[5] = numbers[0], cpu.r[6] = numbers[1], cpu.r[7] = numbers[2], cpu.r[8] = numbers[3];
    f_8008cb78();
    crystals_dungeon_came(place);
  }
  cpu.r[14] = place;
 }
L_800afa88:;''', 'uint32_t crystals_dungeon_place(uint32_t, uint32_t, uint32_t *); void crystals_dungeon_came(uint32_t);'),
)
# The statue sinks from a tier to the next. 0x80077730 draws a sprite (r3): x and y are at r1+0x30 and r1+0x2C, and r6 is how much it's seen.
PATCHES[0x80077730] = ('L_80077878:;', '''L_80077878:; cpu.r[6] = crystals_dungeon_sprite(cpu.r[3], cpu.r[6]);
wr32(cpu.r[1] + 0x30, rd32(cpu.r[1] + 0x30) + crystals_dungeon_sprite_x()), wr32(cpu.r[1] + 0x2c, rd32(cpu.r[1] + 0x2c) + crystals_dungeon_sprite_y());''',
                       'uint32_t crystals_dungeon_sprite(uint32_t, uint32_t); uint32_t crystals_dungeon_sprite_x(void); uint32_t crystals_dungeon_sprite_y(void);',
                       'L_80077978:;', 'L_80077978:; cpu.r[10] = crystals_dungeon_sprite_height(cpu.r[18], cpu.r[10]);', 'uint32_t crystals_dungeon_sprite_height(uint32_t, uint32_t);')
# The parts of Neo Exdeath and of the statue vanish together (crystals_dungeon_falls). 0x8008EB44: how a fallen enemy vanishes; theirs is always
# action 0x3E, that of the bosses (0x800A98DC). There, whoever isn't the last one gets dark (0x80065DD8, on the colors of its pictures) and the
# action ends; the last one gives the same action to the others. 0x8008E29C: the colors of someone are set again.
EVERYWHERE += (
    ('L_8008eb44:;', '''L_8008eb44:; if (crystals_dungeon_in_parts(cpu.r[31])) {
  cpu.r[3] = cpu.r[30], cpu.r[4] = cpu.r[31], cpu.r[5] = 0x3e, cpu.lr = 0x8008ebb8u; f_80096e54();
  goto L_8008ebb8;
}''', 'int crystals_dungeon_in_parts(uint32_t); void f_80096e54(void);'),
    ('L_8008e29c:;', '''L_8008e29c:; if (crystals_dungeon_darkened(cpu.r[20])) {
  cpu.r[3] = rd32(cpu.r[19]) + 0x65c7c, cpu.r[4] = cpu.r[22], cpu.r[5] = 0, cpu.r[6] = 0x90, cpu.r[7] = 0, cpu.r[8] = 0xffffffffu;
  cpu.lr = 0x8008e29cu; f_80065668();
}''', 'int crystals_dungeon_darkened(uint32_t); void f_80065668(void);'),
    ('L_800a9920:;\ncpu.r[3] = rd32((cpu.r[26] + 72));', '''L_800a9920:; {
  int falls = crystals_dungeon_falls(cpu.r[30], cpu.r[31]);
  for (uint32_t n = 0, who = 1; (falls == 2 || falls == 3) && n < 13 && (who = crystals_dungeon_remains(cpu.r[30], cpu.r[31])); n++) {
    cpu.r[3] = cpu.r[30], cpu.r[4] = who, cpu.r[5] = 0x3e, cpu.lr = 0x800a9920u; f_80096e54();
  }
  for (uint32_t n = 0; (falls == 1 || falls == 3) && n < rd32(cpu.r[26] + 0x14); n++) {
    wr32(cpu.r[1] + 8, 0), wr32(cpu.r[1] + 12, 0);
    cpu.r[3] = rd32(cpu.r[30]) + 0x65c7c, cpu.r[4] = rd32(rd32(cpu.r[26] + 0x10) + 4 * n), cpu.r[5] = 1, cpu.r[6] = 0, cpu.r[7] = 0x90;
    cpu.r[8] = 0, cpu.r[9] = 0xffffffffu, cpu.r[10] = 20, cpu.lr = 0x800a9920u; f_80065dd8();
  }
  if (falls == 1) goto L_800a99f4;
}
cpu.r[3] = crystals_dungeon_fade_time(rd32((cpu.r[26] + 72)));''',
     'int crystals_dungeon_falls(uint32_t, uint32_t); uint32_t crystals_dungeon_remains(uint32_t, uint32_t); uint32_t crystals_dungeon_fade_time(uint32_t); void f_80096e54(void); void f_80065dd8(void);'),
    ('L_800a9980:;\ncpu.r[0] = rd32((cpu.r[26] + 20));', 'L_800a9980:;\ncpu.r[0] = crystals_dungeon_sinks() ? 0 : rd32((cpu.r[26] + 20));', 'int crystals_dungeon_sinks(void);'),  # No red.
    (' if (1) { cpu.lr = 0x800a99acu; f_80077580(); }', ' if (1) { cpu.r[4] = crystals_dungeon_fade_kind(cpu.r[4]); cpu.lr = 0x800a99acu; f_80077580(); }', 'uint32_t crystals_dungeon_fade_kind(uint32_t);'),
    (' if (1) { cpu.lr = 0x800a99f4u; f_80066b88(); }', ' if (1) { cpu.lr = 0x800a99f4u; f_80066b88(); }\nL_800a99f4:;', ''),
)
# 0x800AF5FC: an enemy's script ends the battle (r15), for the bestiary.
EVERYWHERE += (('L_800af5fc:;', 'L_800af5fc:; mods_battle_ended(cpu.r[15]);', 'void mods_battle_ended(uint32_t);'),)
everywhere = {before for before, _, _ in EVERYWHERE}
# The menu of Bands, 0x8004E400 (r30 = the menu): A with one marked (r31 = the character's record), before the two are swapped.
PATCHES[0x8004E400] = ('L_8004e4fc:;', 'L_8004e4fc:; mods_band_picked(cpu.r[30], cpu.r[31]);', 'void mods_band_picked(uint32_t, uint32_t);')
PATCHES[0x800A7668] += ('cpu.r[0] = mods_turn_speed(cpu.r[0], 60);', 'cpu.r[0] = mods_turn_speed(cpu.r[0], 60); cpu.r[0] = skill_tree_momentum(cpu.r[26], cpu.r[0]);', 'uint32_t skill_tree_momentum(uint32_t, uint32_t);')
# 0x800A7BD0: a Band is done, and all its members have the MP: it's taken next, unless MP Gamble says no. 0x800A7B88 goes straight on
# to 0x800A7C10 with a Band that is being learned (r26 = 0), which costs none. 0x800A7F54: its name has been written as the message.
PATCHES[0x800A7668] += ('L_800a7b88:;', 'L_800a7b88:; if (!cpu.r[26]) skill_tree_used(cpu.r[31], cpu.r[3], 0);', 'int skill_tree_used(uint32_t, uint32_t, int);',
                        'L_800a7bd0:;', 'L_800a7bd0:; if (skill_tree_used(cpu.r[31], cpu.r[3], 1)) goto L_800a7c10;', 'int skill_tree_used(uint32_t, uint32_t, int);',
                        'L_800a7f54:;', 'L_800a7f54:; skill_tree_named(cpu.r[31]);', 'void skill_tree_named(uint32_t);')
# The ends of a turn, for the stats changed for some turns: each command has its own copy of the code that puts the gauge
# (combatant+0x34C) back to 0. The interpreter of the enemies' scripts (0x800AD390) has four, and is in EVERYWHERE.
for function, who, zero in ((0x8008F1C0, 4, 5),  # The null action.
                            (0x800988AC, 31, 3),  # Action 0x36, that ends Attack and most commands.
                            (0x8009FB88, 4, 5),  # Escape.
                            (0x800A6EFC, 4, 5),  # Defend.
                            (0x800A718C, 4, 5),  # Swap Rows.
                            (0x800A7668, 26, 29),  # A Band, for each member; before skill_tree_momentum.
                            (0x800A9E80, 26, 29)):  # Action 0x42.
    reset = 'wr32((cpu.r[%d] + 844), cpu.r[%d]);' % (who, zero)
    PATCHES[function] = PATCHES.get(function, ()) + (reset, 'skill_tree_turn(cpu.r[%d]); ' % who + reset, 'void skill_tree_turn(uint32_t);')
# 0x800AA0B4: action 0x42 puts the enemies in reserve in the place of those who are up (r26 = each of these), for the bestiary.
PATCHES[0x800A9E80] += ('L_800aa0b4:;', 'L_800aa0b4:; mods_monster_replaced(cpu.r[26]);', 'void mods_monster_replaced(uint32_t);')
# 0x8008F638 and 0x8008F9E4: those who join a Band (r16 or r23) stop covering, in the two ways to start one; the leader doesn't.
PATCHES[0x8008F548] = PATCHES.get(0x8008F548, ())
for who, zero, mask in (16, 24, 29), (23, 25, 26):
    forget, keep = 'wr32((cpu.r[%d] + 1000), cpu.r[%d]);' % (who, zero), 'cpu.r[0] = cpu.r[%d] + (uint32_t)(-1);' % mask
    PATCHES[0x8008F548] += (forget, 'if (!mods_cover_stays()) ' + forget, 'uint32_t mods_cover_stays(void);',
                            keep, keep + ' cpu.r[0] |= mods_cover_stays();', 'uint32_t mods_cover_stays(void);')
# 0x8008F874 and 0x8008FBB8: the charge in the Band's record, in the same two ways, for Adrenaline.
for charge, record in (16, 3), (5, 22):
    line = 'cpu.r[%d] = rd8((cpu.r[%d] + 194));' % (charge, record)
    PATCHES[0x8008F548] += (line, 'cpu.r[%d] = skill_tree_charge(cpu.r[%d], rd8((cpu.r[%d] + 194)));' % (charge, record, record), 'uint32_t skill_tree_charge(uint32_t, uint32_t);')
# 0x80095724: the first step of showing the damage of all the combatants (r28 = the battle), once each time, for Brace.
PATCHES[0x800956DC] = ('L_80095724:;', 'L_80095724:; skill_tree_damage(cpu.r[28]);', 'void skill_tree_damage(uint32_t);')
# 0x800917F0: the roll for a critical (r4 = the combatant, r31 = the chance, in 99ths), for Critical Up.
PATCHES[0x80091780] = ('L_800917f0:;', 'L_800917f0:; cpu.r[31] += skill_tree_critical(cpu.r[4]);', 'uint32_t skill_tree_critical(uint32_t);')
# 0x8008EF1C: the drop of an enemy (r31 = the combatant at first), and the percentages of the accessories: more drops and rarer ones.
PATCHES[0x8008EF1C] += ('cpu.r[4] = rd32((cpu.r[31] + 8));', 'cpu.r[4] = rd32((cpu.r[31] + 8)); skill_tree_beaten(cpu.r[31]);', 'void skill_tree_beaten(uint32_t);',
                        'cpu.r[0] = rd32((cpu.r[27] + 16104));', 'cpu.r[0] = rd32((cpu.r[27] + 16104)) + skill_tree_drops(0);', 'uint32_t skill_tree_drops(int);',
                        'cpu.r[4] = rd32((cpu.r[27] + 16108));', 'cpu.r[4] = rd32((cpu.r[27] + 16108)) + skill_tree_drops(1);', 'uint32_t skill_tree_drops(int);')
# Where the elements of an attack multiply its damage, in sixteenths, for Enfire and the like: physical (r8 the mask, r7 the multiplier),
# magic (r9, r0) and spells (r5, r30).
PATCHES[0x80091D94] = ('L_80091e8c:;', 'L_80091e8c:; skill_tree_elements(cpu.r[8]);', 'void skill_tree_elements(uint32_t);',
                       'L_80091ecc:;', 'L_80091ecc:; cpu.r[7] = skill_tree_element(cpu.r[7]);', 'uint32_t skill_tree_element(uint32_t);')
PATCHES[0x80092750] = ('L_80092854:;', 'L_80092854:; skill_tree_elements(cpu.r[9]);', 'void skill_tree_elements(uint32_t);',
                       'L_80092894:;', 'L_80092894:; cpu.r[0] = skill_tree_element(cpu.r[0]);', 'uint32_t skill_tree_element(uint32_t);')
PATCHES[0x80093318] = ('cpu.r[5] = rotl(cpu.r[0], 0) & 0x3fu;', 'cpu.r[5] = rotl(cpu.r[0], 0) & 0x3fu; skill_tree_elements(cpu.r[5]);', 'void skill_tree_elements(uint32_t);',
                       'L_800933e0:;', 'L_800933e0:; cpu.r[30] = skill_tree_element(cpu.r[30]);', 'uint32_t skill_tree_element(uint32_t);')
# The phase of the moon (0x800394CC), for Moon Shift and Eclipse. Scripts ask for it at 0x800ACE10: with Eclipse too, they need a real one.
PATCHES[0x800394CC] = ('cpu.r[3] = rd32((cpu.r[3] + 6188));', 'cpu.r[3] = skill_tree_moon(rd32((cpu.r[3] + 6188)));', 'uint32_t skill_tree_moon(uint32_t);')
PATCHES[0x800ACDE4] = (' if (1) { __attribute__((musttail)) return f_800394cc(); }', ' if (1) { cpu.r[3] = skill_tree_true_moon(rd32((cpu.r[3] + 6188))); return; }',
                       'uint32_t skill_tree_true_moon(uint32_t);')
# Then who gets it, for Elemental Ward.
for function, mask, target in ((0x80091D94, 8, 29), (0x80092750, 9, 28), (0x80093318, 5, 24)):
    line = 'skill_tree_elements(cpu.r[%d]);' % mask
    PATCHES[function] += (line, line + ' skill_tree_target(cpu.r[%d]);' % target, 'void skill_tree_target(uint32_t);')
# Astra. 0x80095F38: the statuses that wait for a combatant (r30) are given to it.
PATCHES[0x80095DF8] = PATCHES.get(0x80095DF8, ()) + ('L_80095f38:;\ncpu.r[0] = rd32((cpu.r[30] + 200));', 'L_80095f38:;\ncpu.r[0] = skill_tree_status(cpu.r[30]);', 'uint32_t skill_tree_status(uint32_t);')
# And what a spell does (r31 = its record, r30 = the target) that isn't a status: Doom, Stop, Sap and Slow.
PATCHES[0x80093F58] = (('cpu.r[0] = (uint32_t)(int16_t)rd16((cpu.r[31] + 200));\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x1u;', 'cpu.r[0] = (uint32_t)(int16_t)rd16((cpu.r[31] + 200)); if (cpu.r[0] & 0x1u && skill_tree_astra(cpu.r[30])) cpu.r[0] = 0;\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x1u;', 'int skill_tree_astra(uint32_t);')
                       + ('cpu.r[0] = (uint32_t)(int16_t)rd16((cpu.r[31] + 200));\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x2u;', 'cpu.r[0] = (uint32_t)(int16_t)rd16((cpu.r[31] + 200)); if (cpu.r[0] & 0x2u && skill_tree_astra(cpu.r[30])) cpu.r[0] = 0;\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x2u;', 'int skill_tree_astra(uint32_t);')
                       + ('cpu.r[0] = (uint32_t)(int16_t)rd16((cpu.r[31] + 200));\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x20u;', 'cpu.r[0] = (uint32_t)(int16_t)rd16((cpu.r[31] + 200)); if (cpu.r[0] & 0x20u && skill_tree_astra(cpu.r[30])) cpu.r[0] = 0;\ncpu.r[0] = rotl(cpu.r[0], 0) & 0x20u;', 'int skill_tree_astra(uint32_t);')
                       + ('cpu.r[0] = rd32((cpu.r[30] + 204));\ncpu.r[0] = cpu.r[0] - cpu.r[3];', 'cpu.r[0] = rd32((cpu.r[30] + 204));\nif (!skill_tree_astra(cpu.r[30])) cpu.r[0] = cpu.r[0] - cpu.r[3];', 'int skill_tree_astra(uint32_t);'))
# What the windows of a battle cover, for the badges of the skill trees: 0x80079828 draws the battle, 0x80090DD8 the window of
# the party, and 0x800438AC any window (r4 = x, r5 = y, r6 = width, r7 = height).
PATCHES[0x80079828] = ('cpu.lr = 0x80079854u;', 'skill_tree_drawing(0); cpu.lr = 0x80079854u;', 'void skill_tree_drawing(int);')
PATCHES[0x80090D20] = ('cpu.lr = 0x80090ddcu; f_800438ac();', 'cpu.lr = 0x80090ddcu; f_800438ac(); skill_tree_drawing(1);', 'void skill_tree_drawing(int);')
# 0x80090E24: the row of a member (r15 = the battle, r16 = the member, r18 and r14 = the left and the right of the window, r21 = the y of its texts).
# That of the one who is choosing gets a band behind (runtime/battle_turn.c).
ROW = 'cpu.r[21] = cpu.r[3] + (uint32_t)(10);'
PATCHES[0x80090D20] += (ROW, ROW + '''
 for (uint32_t n = 0, call; (call = battle_turn_call(cpu.r[15], cpu.r[16], cpu.r[18], cpu.r[14], cpu.r[21], n)); n++) { if (call == 1) f_80068860(); else f_800686e4(); }''',
                        'uint32_t battle_turn_call(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t); void f_80068860(void); void f_800686e4(void);')
# The windows of commands. 0x80082780: which one is drawn. 0x800799D4: are the lists of enemies and of the party? 0x80082A44: the
# width.
PATCHES[0x800824A8] = PATCHES.get(0x800824A8, ()) + ('L_80082780:;\ncpu.r[3] = rd32((cpu.r[28] + 2820));', 'L_80082780:;\ncpu.r[3] = battle_menu_window(cpu.r[28]);', 'uint32_t battle_menu_window(uint32_t);')
PATCHES[0x80079828] = PATCHES.get(0x80079828, ()) + ('L_800799d4:;\ncpu.r[0] = rd32((cpu.r[31] + 16064));', 'L_800799d4:;\ncpu.r[0] = battle_menu_flags(cpu.r[31]);', 'uint32_t battle_menu_flags(uint32_t);')
HAND, SIDE_HAND, NINE = 'cpu.r[4] = cpu.r[17] + (uint32_t)(-18);', 'cpu.r[4] = cpu.r[17] + (uint32_t)(-20);', '\ncpu.r[6] = (uint32_t)(9);'
PATCHES[0x8008291C] = (
    'cpu.r[16] = cpu.r[21] + (uint32_t)(58);', 'cpu.r[16] = battle_menu_width(); cpu.r[17] = battle_menu_left(cpu.r[17]);', 'uint32_t battle_menu_width(void); uint32_t battle_menu_left(uint32_t);',
    # The light behind the one chosen.
    'cpu.lr = 0x80082a7cu; f_800438ac(); }', 'cpu.lr = 0x80082a7cu; f_800438ac(); for (uint32_t n = 0; battle_menu_light(cpu.r[15], cpu.r[17], cpu.r[18], n); n++) f_800686e4(); }', 'uint32_t battle_menu_light(uint32_t, uint32_t, uint32_t, uint32_t); void f_800686e4(void);',
    # The names, the arrow of a command that the moon changes and the hands (each has another for members with their own controller).
    'cpu.r[19] = cpu.r[17] + (uint32_t)(16);', 'cpu.r[19] = battle_menu_text(cpu.r[17]);', 'uint32_t battle_menu_text(uint32_t); uint32_t battle_menu_sign(uint32_t); uint32_t battle_menu_hand(uint32_t);',
    'cpu.r[24] = cpu.r[14] + (uint32_t)(-32);', 'cpu.r[24] = battle_menu_sign(cpu.r[17]);', '',
    HAND + NINE + '\ncpu.r[8]', 'cpu.r[4] = battle_menu_hand(cpu.r[17]);' + NINE + '\ncpu.r[8]', '',
    HAND + NINE + '\ncpu.r[7]', 'cpu.r[4] = battle_menu_hand(cpu.r[17]);' + NINE + '\ncpu.r[7]', '',
    # With Band, Defend and Swap Rows (0xB04 = 2), the others are not drawn, nor their window. From there r17 is 16 before the names.
    'cpu.r[23] = cpu.r[22] + (uint32_t)(3);', 'cpu.r[23] = cpu.r[22] + (uint32_t)(3); if (rd32(cpu.r[15] + 0xb04) == 2) goto L_80082c44;', '',
    'cpu.r[17] = cpu.r[4] + (uint32_t)(-48);', 'uint32_t left = cpu.r[17]; cpu.r[17] = battle_menu_text(left) - 16;', '',
    'if (1) { cpu.lr = 0x80082f2cu;', 'if (0) { cpu.lr = 0x80082f2cu;', '',
    SIDE_HAND + NINE + '\ncpu.r[5] = cpu.r[18] + cpu.r[0];\ncpu.r[5]', 'cpu.r[4] = battle_menu_hand(left);' + NINE + '\ncpu.r[5] = cpu.r[18] + cpu.r[0];\ncpu.r[5]', '',
    SIDE_HAND + NINE + '\ncpu.r[5] = cpu.r[18] + cpu.r[0];\ncpu.r[7]', 'cpu.r[4] = battle_menu_hand(left);' + NINE + '\ncpu.r[5] = cpu.r[18] + cpu.r[0];\ncpu.r[7]', '',
    # The arrow back, at the left of the window and as low as the other.
    'cpu.r[6] = cpu.r[17] + (uint32_t)(-4);\ncpu.r[7] = cpu.r[18] + (uint32_t)(82);', 'cpu.r[6] = left - 4;\ncpu.r[7] = cpu.r[18] + (uint32_t)(136);', '')
# The portrait of the one who is choosing, after the light. r0 to r12 are free there.
BEFORE_NAMES = 'cpu.r[4] = rd32((cpu.r[15] + 16016));\ncpu.r[3] = 0x801c0000u;\ncpu.r[0] = rd32((cpu.r[13] + -32752));\ncpu.r[14] = cpu.r[17] + cpu.r[16];'
PATCHES[0x8008291C] += (BEFORE_NAMES, '''cpu.r[1] -= 0x100, wr32(cpu.r[1], cpu.r[1] + 0x100);
 for (uint32_t n = 0, call; (call = battle_menu_face(cpu.r[15], cpu.r[17], cpu.r[18], n)); n++) { if (call == 1) f_8007a05c(); else if (call == 2) f_800639b8(); else if (call == 3) f_800118b0(); else f_80068360(); }
 cpu.r[1] += 0x100;
''' + BEFORE_NAMES, 'uint32_t battle_menu_face(uint32_t, uint32_t, uint32_t, uint32_t); void f_8007a05c(void); void f_800639b8(void); void f_800118b0(void); void f_80068360(void);')
# The weapons that cast a spell, after Swap Rows (runtime/battle_menu.c). 0x80080E74 reads the buttons there, and 0x800814CC uses the item
# under the cursor of Items. The sounds are those of the other rows: 0 for one that can be used, 0x7D for one that can't.
FIRST_ROWS = ' if (cr_bit(0)) { POLL(); goto L_80082f48; }\n'
PATCHES[0x8008291C] += (FIRST_ROWS, FIRST_ROWS + ''' for (uint32_t n = 0, call; (call = battle_menu_weapon_call(cpu.r[15], cpu.r[17] + 16, cpu.r[18], n)); n++) {
  if (call == 1) { uint32_t x = cpu.r[5], y = cpu.r[6], color = cpu.r[8], queue = cpu.r[3]; f_8003d94c(); cpu.r[4] = cpu.r[3], cpu.r[3] = queue, cpu.r[5] = x, cpu.r[6] = y, cpu.r[7] = 9, cpu.r[8] = color; f_80067f60(); }
  else if (call == 2) f_80014c5c();
 }
''', 'uint32_t battle_menu_weapon_call(uint32_t, uint32_t, uint32_t, uint32_t); void f_8003d94c(void); void f_80067f60(void); void f_80014c5c(void);')
SIDE = 'cpu.r[30] = cpu.r[3] | cpu.r[3];\n'
PRESSED = 'cpu.r[0] = rotl(cpu.r[31], 2) & 0xfffffffcu;\ncpu.r[3] = cpu.r[30] + cpu.r[0];\ncpu.r[0] = rd32((cpu.r[3] + 3072));'
PATCHES[0x80080E74] = (
    SIDE, SIDE + 'battle_menu_side(cpu.r[3]);\n', 'void battle_menu_side(uint32_t); uint32_t battle_menu_side_rows(uint32_t); int battle_menu_weapon(uint32_t); void f_800814cc(void); void f_80066b74(void);',
    PRESSED, '''{ int weapon = battle_menu_weapon(cpu.r[30]);
 if (weapon) {
  cpu.r[3] = rd32(cpu.r[30]) + 0x1de08, cpu.r[4] = weapon == 2 ? 0 : 0x7d; cpu.lr = 0x80080f1cu; f_80066b74();
  if (weapon == 2) { cpu.r[3] = cpu.r[30], cpu.r[4] = rd32(cpu.r[30] + 0xb08); cpu.lr = 0x80081844u; f_800814cc(); }
  goto L_80081280;
 } }
''' + PRESSED, '',
    'cpu.r[0] = (uint32_t)(2);\nwr32((cpu.r[30] + 3304), cpu.r[0]);', 'cpu.r[0] = battle_menu_side_rows(cpu.r[30]) - 1;\nwr32((cpu.r[30] + 3304), cpu.r[0]);', '',
    'cpu.cr[0] = cr_compare((int32_t)cpu.r[0], 3);', 'cpu.cr[0] = cr_compare((int32_t)cpu.r[0], (int32_t)battle_menu_side_rows(cpu.r[30]));', '')
UNDER = 'cpu.r[0] = rd32((cpu.r[30] + 3296));\ncpu.r[0] = rotl(cpu.r[0], 2) & 0xfffffffcu;\ncpu.r[3] = cpu.r[30] + cpu.r[0];\n'
PATCHES[0x8007FAFC] = PATCHES.get(0x8007FAFC, ()) + (UNDER + 'cpu.r[0] = rd32((cpu.r[3] + 3072));', UNDER + 'cpu.r[0] = battle_menu_command_on(cpu.r[30]);', 'uint32_t battle_menu_command_on(uint32_t);')
SAVED = 'uint32_t battle_menu_saved(void);'
PATCHES[0x80091328] = PATCHES.get(0x80091328, ()) + ('cpu.r[27] = rd32s((cpu.r[1] + 116));', 'cpu.r[27] = rd32s((cpu.r[1] + 116)) - battle_menu_saved();', SAVED)
PATCHES[0x80090D20] += ('cpu.r[18] = cpu.r[3] + cpu.r[0];', 'cpu.r[18] = cpu.r[3] + cpu.r[0] - battle_menu_saved();', SAVED,  # The HP and the rest stay where they were.
                        'cpu.r[0] = rd32s((cpu.r[1] + 132));\ncpu.r[22] = cpu.r[22] + cpu.r[0];', 'cpu.r[0] = rd32s((cpu.r[1] + 132)) + battle_menu_saved();\ncpu.r[22] = cpu.r[22] + cpu.r[0];', '')
PATCHES[0x800438AC] = ('cpu.r[16] = cpu.r[4] | cpu.r[4];', 'cpu.r[16] = cpu.r[4] | cpu.r[4]; skill_tree_window(cpu.r[4], cpu.r[5], cpu.r[6], cpu.r[7]);', 'void skill_tree_window(uint32_t, uint32_t, uint32_t, uint32_t);')
# 0x8001FDA4: the end of the field's frame, with the map and its windows in the queue of drawings: the minimap goes over them (runtime/minimap.c).
WINDOWS = 'cpu.lr = 0x8001fda8u; f_8002c074(); }'
PATCHES[0x8001F240] += (WINDOWS, WINDOWS + ''' {
  uint32_t stack = cpu.r[1], game = rd32(cpu.r[28]);
  cpu.r[1] = stack - 0x80, cpu.lr = 0x8001fda8u;
  for (uint32_t n = 0, call; (call = minimap_call(game, stack - 0x40, n)); n++) {
    if (call == 1) f_80068eac(); else if (call == 2) f_800438ac(); else if (call == 3) f_800686e4(); else f_80067a78();
  }
  cpu.r[1] = stack;
 }''', '''uint32_t minimap_call(uint32_t, uint32_t, uint32_t);
void f_80068eac(void); void f_800438ac(void); void f_800686e4(void); void f_80067a78(void);''')
# After the minimap, what the leader thinks (runtime/thoughts.c). It goes from the end of the minimap's loop, so that its patch is still found.
MINIMAP_ENDS = '''else if (call == 3) f_800686e4(); else f_80067a78();
  }
  cpu.r[1] = stack;
 }'''
PATCHES[0x8001F240] += (MINIMAP_ENDS, MINIMAP_ENDS + ''' {
  uint32_t stack = cpu.r[1], game = rd32(cpu.r[28]);
  cpu.r[1] = stack - 0x100, cpu.lr = 0x8001fda8u;
  for (uint32_t n = 0, call; (call = thoughts_call(game, stack - 0xc0, n)); n++) {
    if (call == 1) f_80068eac(); else if (call == 2) f_80015660(); else if (call == 3) f_800686e4(); else f_80067a78();
  }
  cpu.r[1] = stack;
 }''', 'uint32_t thoughts_call(uint32_t, uint32_t, uint32_t); void f_80015660(void);')
# The same on the world map, once it's drawn. r31 is its context.
WORLD_DRAWN = 'cpu.lr = 0x80069324u; f_80073a00();'
PATCHES[0x800692EC] = PATCHES.get(0x800692EC, ()) + (WORLD_DRAWN, WORLD_DRAWN + ''' {
  uint32_t stack = cpu.r[1], game = rd32(cpu.r[31]);
  cpu.r[1] = stack - 0x100, cpu.lr = 0x80069324u;
  for (uint32_t n = 0, call; (call = thoughts_call(game, stack - 0xc0, n)); n++) {
    if (call == 1) f_80068eac(); else if (call == 2) f_80015660(); else if (call == 3) f_800686e4(); else f_80067a78();
  }
  cpu.r[1] = stack;
 }''', '''uint32_t thoughts_call(uint32_t, uint32_t, uint32_t);
void f_80068eac(void); void f_80015660(void); void f_800686e4(void); void f_80067a78(void);''')
# What a window is filled with, plain or from one color to another: that of the minimap lets the map be seen through.
PLAIN, RAMP = 'cpu.lr = 0x80043b38u; f_800686e4();', 'cpu.lr = 0x80043b98u; f_80068798();'
PATCHES[0x800438AC] += (PLAIN, 'cpu.r[9] = minimap_fill(cpu.r[9]); ' + PLAIN, 'uint32_t minimap_fill(uint32_t);',
                       RAMP, 'cpu.r[9] = minimap_fill(cpu.r[9]), cpu.r[10] = minimap_fill(cpu.r[10]); ' + RAMP, 'uint32_t minimap_fill(uint32_t);')
# The nodes of the skill trees go in each saved game. 0x80053AC0 fills a slot (r30), also for the quicksave, and 0x80054A74 reads it
# (r4, once its sum is right). 0x80038014 (r5) and 0x8003845C (one for each tale) start a tale with the characters of other saved games.
PATCHES[0x80053AC0] = ('wr8((cpu.r[30] + 14335), cpu.r[31]);', 'wr8((cpu.r[30] + 14335), cpu.r[31]); skill_tree_save(cpu.r[30]);', 'void skill_tree_save(uint32_t);')
PATCHES[0x80054A74] = ('L_80054b58:;', 'L_80054b58:; skill_tree_load(cpu.r[4]);', 'void skill_tree_load(uint32_t);')
PATCHES[0x80038014] = ('cpu.r[28] = cpu.r[3] | cpu.r[3];', 'cpu.r[28] = cpu.r[3] | cpu.r[3]; skill_tree_join(cpu.r[5]);', 'void skill_tree_join(uint32_t);')
PATCHES[0x8003845C] = ('cpu.lr = 0x800388b0u; f_8003757c();', 'cpu.lr = 0x800388b0u; f_8003757c(); skill_tree_join(cpu.r[3]);', 'void skill_tree_join(uint32_t);')
# As an ally is chosen, 0x800855B8 draws the names and the HP and MP, and beside them a box (r4 = x, r5 = y) with one status in words or
# the small pictures of some. The badges take their place, but for KO (r4 = the statuses, at 0x80085948).
PATCHES[0x800855B8] = ('cpu.lr = 0x800858fcu; f_800438ac();', 'skill_tree_targets(cpu.r[4], cpu.r[5]); cpu.lr = 0x800858fcu; f_800438ac();', 'void skill_tree_targets(uint32_t, uint32_t);',
                       'cpu.r[4] = rd32((cpu.r[18] + 152));', 'cpu.r[4] = rd32((cpu.r[18] + 152)); if (!(cpu.r[4] & 0x80u)) { goto L_80085b28; }', 'void skill_tree_targets(uint32_t, uint32_t);')
# The lists of saved games, to save (0x80050B54) and to load (0x800512D8); r30 = the menu. Minus erases the one marked: its file is
# written without it, as the game does when it saves (0x8005395C), and the list is read again.
LIST = 'cpu.r[31] = (uint32_t)(0);\ncpu.r[0] = rd32((cpu.r[3] + 28));'
for function in 0x80050B54, 0x800512D8:
    PATCHES[function] = PATCHES.get(function, ()) + (LIST, '''cpu.r[31] = (uint32_t)(0);
 if (mods_save_erasing(cpu.r[30])) {
  uint32_t game = rd32(cpu.r[30]), file = game + 0x86598;
  if (!rd32(file)) { cpu.r[3] = file, cpu.r[4] = 0x7000; f_80011908(); }
  wr32(cpu.r[1] - 0x40, cpu.r[1]), cpu.r[1] -= 0x40;
  if (mods_save_blank(cpu.r[30], cpu.r[1] + 0x10)) {
    cpu.r[3] = game, cpu.r[4] = cpu.r[1] + 0x20, cpu.r[5] = cpu.r[1] + 0x10;
    f_80016e10();
    if (cpu.r[3]) { mods_save_erased(cpu.r[30]); cpu.r[3] = cpu.r[30]; f_800553c4(); }
  }
  cpu.r[1] += 0x40, cpu.r[3] = cpu.r[30];
 }
cpu.r[0] = rd32((cpu.r[3] + 28));''', 'uint32_t mods_save_erasing(uint32_t); uint32_t mods_save_blank(uint32_t, uint32_t); void mods_save_erased(uint32_t);')
# 0x8005BD40: the title over the list (r3). It goes in the memory the function keeps for its texts.
PATCHES[0x8005BC10] = ('L_8005bd40:;', 'L_8005bd40:; cpu.r[3] = mods_save_title(cpu.r[3], cpu.r[1] + 0x28);', 'uint32_t mods_save_title(uint32_t, uint32_t);')
# Save Game only lists the saved games of the tale being played (runtime/save_list.c). Before the buttons (0x80050B54) and the drawing
# (0x8005BC10), r30 = the menu: the rows are found and the faces that come into sight are loaded, as 0x80050D54 does.
MENU = 'cpu.r[30] = cpu.r[3] | cpu.r[3];'
READY = MENU + '''
{ uint32_t texture, face;
  save_list_ready(cpu.r[30]);
  while (save_list_face(cpu.r[30], &texture, &face)) {
    cpu.r[3] = rd32(cpu.r[30]) + 0x65c7c, cpu.r[4] = texture; f_80065454();
    if (rd32(face + 0x14) != 0xffffffffu) { cpu.r[3] = rd32(cpu.r[30]) + 0x7dc48, cpu.r[4] = rd32(face + 0x1c) - 2, cpu.r[5] = rd32(face + 0x20), cpu.r[6] = texture; f_8008bae0(); }
  }
  cpu.r[3] = cpu.r[30]; }'''
LISTS = '#include "../../runtime/save_list.h"\nvoid f_80065454(void); void f_8008bae0(void);'
UP, DOWN = 'cpu.lr = 0x80050cfcu; f_80066b74(); }', 'cpu.lr = 0x80050dd8u; f_80066b74(); }'
PATCHES[0x80050B54] += (MENU, READY, LISTS,
                        UP, UP + ' if (save_list_moved(cpu.r[30], -1)) { goto L_800512b8; }', '',
                        DOWN, DOWN + ' if (save_list_moved(cpu.r[30], 1)) { goto L_800512b8; }', '')
# In the drawing: the slot of each row, the textures of its faces, whether the hand is there, the arrow below and the question.
MARK = 'cpu.r[0] = cpu.r[0] + cpu.r[21];\ncpu.cr[0] = cr_compare((int32_t)cpu.r[3], (int32_t)cpu.r[0]);'
QUESTION = 'cpu.lr = 0x8005c698u; f_8004074c(); }'
PATCHES[0x8005BC10] += (
    MENU, READY, LISTS,
    'cpu.r[18] = cpu.r[0] + cpu.r[21];', 'cpu.r[18] = save_list_slot(cpu.r[30], cpu.r[0] + cpu.r[21]); if (cpu.r[18] == SAVE_LIST_NOTHING) { goto L_8005c104; }', '',
    'cpu.r[16] = cpu.r[3] + (uint32_t)(216);', 'cpu.r[16] = save_list_faces(cpu.r[30], cpu.r[18], cpu.r[3]) + (uint32_t)(216);', '',
    MARK, MARK.replace('cpu.r[0] + cpu.r[21]', 'save_list_slot(cpu.r[30], cpu.r[0] + cpu.r[21])'), '',
    'cr_compare((int32_t)cpu.r[0], 30);', 'cr_compare((int32_t)cpu.r[0], (int32_t)save_list_count(cpu.r[30]));', '',
    QUESTION, QUESTION + ' cpu.r[3] = save_list_question(cpu.r[30], cpu.r[3], cpu.r[1] + 0x28);', '')
# The two places that open it: at the end of a tale (0x8004C2D4) and from the menu (0x8004CD44).
PATCHES[0x8004C2D4] = PATCHES.get(0x8004C2D4, ()) + ('L_8004c3cc:;', 'L_8004c3cc:; save_list_opened();', 'void save_list_opened(void);')
PATCHES[0x8004CD44] = PATCHES.get(0x8004CD44, ()) + ('L_8004cd78:;', 'L_8004cd78:; save_list_opened();', 'void save_list_opened(void);')
# From Part 2 of The Crystals to the Blue Planet and back (runtime/crystals_return.c). 0x800468D0 changes the tale (r26, from r25):
# r7 = 1 takes the whole game along, in the slot that 0x80053434 fills.
PATCHES[0x800468D0] = ('L_800469a4:;', 'L_800469a4:; cpu.r[7] = crystals_return_mode(cpu.r[26], cpu.r[25], cpu.r[7]);', 'uint32_t crystals_return_mode(uint32_t, uint32_t, uint32_t);',
                       'cpu.lr = 0x80046cd8u; f_80053434();', 'cpu.lr = 0x80046cd8u; f_80053434(); crystals_return_slot(cpu.r[19]);', 'void crystals_return_slot(uint32_t);')
PATCHES[0x80054A74] += ('skill_tree_load(cpu.r[4]);', 'skill_tree_load(cpu.r[4]); crystals_return_load(rd32(cpu.r[3]), cpu.r[4]);', 'void crystals_return_load(uint32_t, uint32_t);')
# 0x8006BA94: the map that each ship of the world map leads to, as they are read (r28 + 0x1648 = which one).
PATCHES[0x8006B940] = ('wr32((cpu.r[28] + 5724), cpu.r[0]);', 'wr32((cpu.r[28] + 5724), crystals_return_ship(rd32(cpu.r[28] + 5704), cpu.r[0]));', 'uint32_t crystals_return_ship(uint32_t, uint32_t);')
# The sheet of a character in Equip and Status (runtime/menu_sheet.c). Its drawings are made one by one, with their texts under the stack.
SHEET = '''{
  cpu.r[1] -= 0x100, wr32(cpu.r[1], cpu.r[1] + 0x100);
  for (uint32_t call; (call = menu_sheet_next(rd32(cpu.r[%d]) + 0x1de6c, cpu.r[1] + 0x20));) { if (call == 1) f_800686e4(); else if (call == 2) f_80067f60(); else f_80067934(); }
  cpu.r[1] += 0x100;
 }'''
NEXT = 'uint32_t menu_sheet_next(uint32_t, uint32_t); '
# The Equip screen (runtime/equip_menu.c). 0x8004E7A8 moves it: r29 = the menu, r30 = the character. Three options instead of two, and Optimize
# asks what to look for (runtime/equip_menu.c has the list) before it goes on at optimize_now.
PATCHES[0x8004E7A8] = (
    'L_8004e888:;', '''L_8004e888:; {
  EquipAnswer answer = equip_answer(cpu.r[29]);
  if (answer >= ANSWER_MOVED) { cpu.r[3] = rd32(cpu.r[29]) + 0x1de08, cpu.r[4] = 0; f_80066b74(); }
  if (answer == ANSWER_CHOSEN) goto optimize_now;
  if (answer != ANSWER_CLOSED) goto L_8004f0c4;
 }''', '#include "../../runtime/equip_menu.h"',
    'L_8004e8e4:;', 'L_8004e8e4:; if (equip_asks(cpu.r[29])) goto L_8004f0c4;\noptimize_now:;', '',
    'cpu.r[0] = cpu.r[0] ^ 0x1u;', 'cpu.r[0] = equip_cursor(rd32(cpu.r[29]), cpu.r[0]);', 'uint32_t equip_cursor(uint32_t, uint32_t);',
    'cpu.lr = 0x8004e8ecu; f_8005ea6c();', 'equip_accepted(cpu.r[29]); cpu.lr = 0x8004e8ecu; f_8005ea6c(); if (!cpu.r[3] && equip_wanted()) equip_better(cpu.r[29], cpu.r[30]);',
    '''void equip_accepted(uint32_t); int equip_wanted(void); void equip_look(uint32_t, uint32_t); void equip_offer(uint32_t); uint32_t equip_choice(void);
void equip_look_hands(uint32_t, uint32_t, uint32_t); void equip_offer_hands(uint32_t, uint32_t); uint32_t equip_choice_hands(int);
// 0x80060BC4: can this character wear it there, with what the other hand has? 0x80060EA8: the same, whatever the other has. 0x80060A04 puts
// it on, 0x80060B24 takes off what is there, 0x800614C8 works out the stats.
static uint32_t equip_can(void (*asks)(void), uint32_t menu, uint32_t item, uint32_t slot, uint32_t who) {
  cpu.r[3] = menu, cpu.r[4] = item, cpu.r[5] = slot, cpu.r[6] = who;
  asks();
  return cpu.r[3];
}
static void equip_bare(uint32_t menu, uint32_t slot, uint32_t who) { cpu.r[3] = menu, cpu.r[4] = slot, cpu.r[5] = who; f_80060b24(); }
static void equip_better(uint32_t menu, uint32_t who) {
  uint32_t game = rd32(menu), record = game + 0x1844 + who * 0x26c, worn = record + 0x34, bag = game + 0x1b3d0;
  uint32_t handed = rd32(record + 0x28), first = handed == 1 || handed == 3 ? 0 : 1, other = 1 - first, item, slot;  // As Optimize takes them.
  uint32_t firsts[0x200], others[0x200], first_count = 0, other_count = 0;
  equip_look_hands(game, rd32(worn + 4 * first), rd32(worn + 4 * other));
  equip_bare(menu, first, who), equip_bare(menu, other, who);
  for (item = 1; item < 0x200; item++) {
    if ((int32_t)rd32(bag + 4 * item) <= 0) continue;
    if (equip_can(f_80060ea8, menu, item, first, who)) firsts[first_count++] = item;
    if (equip_can(f_80060ea8, menu, item, other, who)) others[other_count++] = item;
  }
  for (uint32_t i = 0; i < first_count; i++) {
    if (!equip_can(f_80060bc4, menu, firsts[i], first, who)) continue;
    equip_offer_hands(firsts[i], 0);
    wr32(worn + 4 * first, firsts[i]);  // Only to ask: the bag doesn't change.
    for (uint32_t n = 0; n < other_count; n++) {
      if (others[n] == firsts[i] && (int32_t)rd32(bag + 4 * others[n]) < 2) continue;
      if (equip_can(f_80060bc4, menu, others[n], other, who)) equip_offer_hands(firsts[i], others[n]);
    }
    wr32(worn + 4 * first, 0);
  }
  if ((item = equip_choice_hands(0))) equip_can(f_80060a04, menu, item, first, who);
  if ((item = equip_choice_hands(1))) equip_can(f_80060a04, menu, item, other, who);
  for (slot = 2; slot < 5; slot++) {
    equip_look(game, rd32(worn + 4 * slot));
    for (item = 1; item < 0x200; item++) if ((int32_t)rd32(bag + 4 * item) > 0 && equip_can(f_80060ea8, menu, item, slot, who)) equip_offer(item);
    if ((item = equip_choice())) equip_can(f_80060a04, menu, item, slot, who);
  }
  cpu.r[3] = menu, cpu.r[4] = who, cpu.r[5] = menu + 0x510;
  f_800614c8();
  cpu.r[3] = 0;
}''')
# 0x80058EE4 draws it: r28 = the menu, r24 = the list of names at r1+0x18, r23 = which one, r22 = the width of the window (a third of it, from 0x80059040 on).
# What the option does goes in the window at the bottom, empty until a slot is chosen.
PATCHES[0x80058EE4] = (
    'cpu.r[22] = cpu.r[3] + cpu.r[0];\nL_80059044:;', '''{
  uint32_t window = cpu.r[22];
  wr32(cpu.r[1] + 0x20, cpu.r[1] + 0x58);
  equip_option_text(cpu.r[1] + 0x58);
  for (uint32_t i = 0; i < 3; i++) { cpu.r[3] = rd32(cpu.r[28]) + 0x1de6c, cpu.r[4] = rd32(cpu.r[1] + 0x18 + 4 * i); f_800677b4(); equip_option_width(i, cpu.r[3]); }
  cpu.r[22] = window;
 }
 if (rd32(cpu.r[28] + 0x1c) == 3) {
  uint32_t slot = 4 * rd32(cpu.r[28] + 0x14), item = cpu.r[21] ? rd32(cpu.r[21] + 0x34 + slot) : 0, name = rd32(cpu.r[1] + 0x44 + slot), room;
  cpu.r[3] = rd32(cpu.r[28]) + 0x1de6c, cpu.r[4] = name;
  f_800677b4();
  room = cpu.r[3];
  if (item) { cpu.r[3] = rd32(cpu.r[28]), cpu.r[4] = item; f_8003d8ac(); item = cpu.r[3]; }
  menu_sheet_bar(name, room, item, cpu.r[30], cpu.r[31]);
  ''' + SHEET % 28 + '''
  goto after_options;
 }
L_80059044:;''', 'void equip_option_text(uint32_t); void equip_option_width(uint32_t, uint32_t);',
    'cpu.r[18] = cpu.r[0] - cpu.r[4];\ncpu.r[3] = cpu.r[3] + 0x20000u;\ncpu.r[4] = rd32((cpu.r[24] + 0));',
    'cpu.r[18] = equip_option_x(cpu.r[23], cpu.r[30], cpu.r[22]);\ncpu.r[3] = cpu.r[3] + 0x20000u;\ncpu.r[4] = rd32((cpu.r[24] + 0));', 'uint32_t equip_option_x(uint32_t, uint32_t, uint32_t);',
    'cpu.cr[0] = cr_compare((int32_t)cpu.r[3], 1);\n if (!cr_bit(2)) { goto L_800590d4; }', ' if (!cpu.r[3]) { goto L_800590d4; }', '',
    # The hand on Optimize only blinks while its list is open.
    'cpu.cr[0] = cr_compare((int32_t)cpu.r[0], 1);\n if (cr_bit(2)) { goto L_800590b4; }', 'if (equip_asking(cpu.r[28])) { goto L_800590d4; }\ncpu.cr[0] = cr_compare((int32_t)cpu.r[0], 1);\n if (cr_bit(2)) { goto L_800590b4; }', 'int equip_asking(uint32_t);',
    'cpu.cr[0] = cr_compare((int32_t)cpu.r[23], 2);', 'cpu.cr[0] = cr_compare((int32_t)cpu.r[23], 3);', '',
    'L_80059868:;', '''L_80059868:;
  cpu.r[1] -= 0x100, wr32(cpu.r[1], cpu.r[1] + 0x100);
  if (equip_note(cpu.r[28], cpu.r[1] + 0x10)) {
    f_8001932c();
    cpu.r[5] = cpu.r[30] + (cpu.r[3] ? 21 : 16), cpu.r[6] = cpu.r[31] + 0x186, cpu.r[7] = 8, cpu.r[8] = 0xffffffffu;
    cpu.r[3] = rd32(cpu.r[28]) + 0x1de6c, cpu.r[4] = cpu.r[1] + 0x10;
    f_80067bd0();
  }
  cpu.r[1] += 0x100;''', 'int equip_note(uint32_t, uint32_t);')
# 0x8004EC8C: with a slot marked, the items for it were shown where the sheet is now. They come when it is chosen.
CALL = 'if (1) { cpu.lr = 0x8004ec90u; f_80039e70(); }'
PATCHES[0x8004E7A8] += (CALL, 'if (rd32(cpu.r[29] + 0x1c) != 2) { cpu.lr = 0x8004ec90u; f_80039e70(); }', '')
# 0x80058EE4, as an item is chosen (r28+0x1c = 3): the slot and what is in it go in place of the options (r21 = the character's record,
# r1+0x44 = the names of the slots), and the sheet in place of the slots. 0x8003ADBC tells whether the one marked can be put on.
AFTER_BAR = 'cpu.r[23] = cpu.r[30] + cpu.r[29];'
FACE = 'cpu.r[18] = cpu.r[30] + cpu.r[0];\ncpu.r[4] = cpu.r[4] + (uint32_t)(33);'
SLOTS = 'L_800592d8:;'
AFTER_SLOTS = 'cpu.r[3] = 0x801c0000u;\n{ uint32_t e = (cpu.r[3] + -22304);'
MIDDLE = 'L_80059710:;'
PATCHES[0x80058EE4] += (
    AFTER_BAR, 'after_options:;\n' + AFTER_BAR, NEXT + 'void menu_sheet_bar(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);',
    FACE, 'cpu.r[18] = menu_sheet_face(cpu.r[28], cpu.r[30] + cpu.r[0]);\ncpu.r[4] = cpu.r[4] + (uint32_t)(33);', 'uint32_t menu_sheet_face(uint32_t, uint32_t);',
    SLOTS, ''' if (rd32(cpu.r[28] + 0x1c) == 3) {
  cpu.r[3] = rd32(cpu.r[28]), cpu.r[4] = rd32(cpu.r[28] + 0x18);
  f_8003adbc();
  menu_sheet_try(cpu.r[28], cpu.r[30], cpu.r[31], cpu.r[3]);
  ''' + SHEET % 28 + '''
  goto after_slots;
 }
 if (equip_asking(cpu.r[28])) {
  uint32_t x, y;
  cpu.r[1] -= 0x100, wr32(cpu.r[1], cpu.r[1] + 0x100);
  for (uint32_t n = 0, what; (what = (uint32_t)equip_answer_text(n, cpu.r[30], cpu.r[31], cpu.r[29], cpu.r[1] + 0x20, &x, &y)); n++) {
    cpu.r[3] = rd32(cpu.r[28]) + 0x1de6c, cpu.r[4] = cpu.r[1] + 0x20, cpu.r[5] = x, cpu.r[6] = y, cpu.r[7] = 8, cpu.r[8] = 0xffffffffu;
    f_80067f60();
    if (what == 2) { cpu.r[3] = rd32(cpu.r[28]), cpu.r[4] = x - 32, cpu.r[5] = y + 3, cpu.r[6] = 8, cpu.r[7] = 0, cpu.r[8] = 255; f_80014ad8(); }
  }
  cpu.r[1] += 0x100;
  goto after_slots;
 }
L_800592d8:;''', 'int equip_answer_text(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t *, uint32_t *); void menu_sheet_try(uint32_t, uint32_t, uint32_t, uint32_t); void f_8003adbc(void);',
    AFTER_SLOTS, 'after_slots:;\n' + AFTER_SLOTS, '',
    # 0x80059710: the window in the middle is empty, but for a message (4).
    MIDDLE, '''L_80059710:;
 if (rd32(cpu.r[28] + 0x1c) == 1 || rd32(cpu.r[28] + 0x1c) == 2) {
  menu_sheet_equip(cpu.r[28], cpu.r[30], cpu.r[31]);
  ''' + SHEET % 28 + '''
 }''', 'void menu_sheet_equip(uint32_t, uint32_t, uint32_t);')
# 0x80059960 draws Status: r30 = the menu, r21 and r28 = the left and the top of its window. In the first page the second column goes
# to the left, to leave room for the elements. 0x8005A23C, 0x8005A33C, 0x8005A390, 0x8005A3C8: the columns; r23 and r25 = the second, r26 = the right of the window.
FIRST_PAGE = 'if (1) { cpu.lr = 0x8005a1a4u; f_8001932c(); }'
STATS = 'cpu.r[24] = cpu.r[24] + cpu.r[0];\nL_8005a240:;'
NAMES = 'cpu.r[23] = cpu.r[25] - cpu.r[0];\nL_8005a340:;'
VALUES = 'cpu.r[25] = cpu.r[26] - cpu.r[0];\n if (cr_bit(0)) { goto L_8005a3e0; }'
TIMES = 'cpu.r[5] = cpu.r[25] + (uint32_t)(-60);'
PATCHES[0x80059960] = (
    FIRST_PAGE, '''menu_sheet_status(cpu.r[30], cpu.r[21], cpu.r[28]);
 ''' + SHEET % 30 + '''
 ''' + FIRST_PAGE, NEXT + 'void menu_sheet_status(uint32_t, uint32_t, uint32_t); void f_800686e4(void); void f_80067f60(void); void f_80067934(void);',
    STATS, 'cpu.r[24] = menu_sheet_column(0, 0, cpu.r[24] + cpu.r[0]);\nL_8005a240:;', 'uint32_t menu_sheet_column(uint32_t, uint32_t, uint32_t);',
    NAMES, 'cpu.r[23] = menu_sheet_column(1, cpu.r[26], 0);\nL_8005a340:;', '',
    VALUES, 'cpu.r[25] = menu_sheet_column(2, cpu.r[26], 0);\n if (cr_bit(0)) { goto L_8005a3e0; }', '',
    TIMES, 'cpu.r[5] = cpu.r[25] + (uint32_t)(-44);', '')
# 0x80058794 draws the Bands of a character: r23 = the menu, r22 and r29 = the x and the width of the window with the title, r26 = the y above it.
# A "!" after the title if there is one to discover.
PATCHES[0x80058794] = (
    'cpu.lr = 0x8005893cu; f_80067a78(); }', '''cpu.lr = 0x8005893cu; f_80067a78(); }
  if (mods_band_hint_menu(rd32(cpu.r[23]), rd32(cpu.r[23] + 0xc))) {
    cpu.r[3] = rd32(cpu.r[23]), cpu.r[4] = 5;
    f_8004074c();
    cpu.r[4] = cpu.r[3], cpu.r[3] = rd32(cpu.r[23]) + 0x1de6c;
    f_800677b4();
    cpu.r[1] -= 0x20, wr32(cpu.r[1], cpu.r[1] + 0x20), wr32(cpu.r[1] + 0x10, 0x21000000u);
    cpu.r[5] = cpu.r[22] + (cpu.r[29] + cpu.r[3]) / 2 + 8, cpu.r[6] = cpu.r[26] + 8, cpu.r[7] = 8, cpu.r[8] = 0xffff00ffu;
    cpu.r[3] = rd32(cpu.r[23]) + 0x1de6c, cpu.r[4] = cpu.r[1] + 0x10;
    f_80067f60();
    cpu.r[1] += 0x20;
  }''', 'uint32_t mods_band_hint_menu(uint32_t, uint32_t);',
    # The name of each one: r20 = its record, r8 = the color. Yellow if it has reached a level with nothing learned yet.
    'cpu.lr = 0x80058a08u; f_80067f60();', 'if (skill_tree_to_learn(cpu.r[20])) { cpu.r[8] = 0xffff00ffu; } cpu.lr = 0x80058a08u; f_80067f60();', 'int skill_tree_to_learn(uint32_t);')
# 0x80084800 draws the list of Bands in battle: r30 = the battle, r31 and r21 = the x and the y of the window (rows of 29 from 10
# on). At 0x80084A74 the names are drawn. The "!" goes after the name of the row where a Band is put together; if it's further down, at the foot.
EVERYWHERE += ((
    'L_80084a74:;\ncpu.r[4] = rd32((cpu.r[30] + 16016));', 'L_80084a74:;\nband_hint(cpu.r[30], cpu.r[31], cpu.r[21]);\ncpu.r[4] = rd32((cpu.r[30] + 16016));',
    '''int mods_band_hint_battle(uint32_t);
void f_80067f60(void);
void f_800677b4(void);
void f_8001931c(void);
void f_8001932c(void);
static void band_hint(uint32_t battle, uint32_t x, uint32_t y) {
  int row = mods_band_hint_battle(battle);
  if (row < 0) return;
  uint32_t at = x + 16;
  if (row < 5) {  // After the name of the row, text 46 of the language: where the game starts it, and how wide it is.
    f_8001931c();
    uint32_t language = cpu.r[3] & 0xff, name = rd32(rd32(battle + (!language ? 0xc : language == 3 ? 0x14 : 0x10)) + 0xb8);
    f_8001932c();
    at = x + (cpu.r[3] ? 67 : 48) + 10;
    cpu.r[3] = rd32(battle) + 0x1de6c, cpu.r[4] = name;
    if (name) f_800677b4(), at += cpu.r[3];
  }
  cpu.r[1] -= 0x20, wr32(cpu.r[1], cpu.r[1] + 0x20), wr32(cpu.r[1] + 0x10, 0x21000000u);
  cpu.r[3] = rd32(battle) + 0x1de6c, cpu.r[4] = cpu.r[1] + 0x10, cpu.r[5] = at, cpu.r[6] = y + 10 + (row < 5 ? 29 * (uint32_t)row : 118), cpu.r[7] = 9, cpu.r[8] = 0xffff00ffu;
  f_80067f60();
  cpu.r[1] += 0x20;
}'''),)
everywhere.add(EVERYWHERE[-1][0])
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
            start = re.search(r'^void f_%08x\(void\) \{' % address, new, re.M)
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
    for before, after, declared in EVERYWHERE:
        found = before
        if '\r\n' in new:
            before, after = before.replace('\n', '\r\n'), after.replace('\n', '\r\n')
        if after in new:
            everywhere.discard(found)
        elif before in new:
            print('patched %d of "%s" in %s' % (new.count(before), before, os.path.basename(path)))
            new = new.replace(before, after)
            first = re.search(r'^void ', new, re.M).start()  # After the includes.
            new = new[:first] + declared + '\n' + new[first:]
            everywhere.discard(found)
    if new != text:
        open(path, 'w', encoding='utf-8', newline='').write(new)
if everywhere:
    sys.exit('not found: ' + ', '.join(everywhere))
if missing:
    sys.exit('not found: ' + ', '.join('%08X' % a for a in missing))
