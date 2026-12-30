// Draws the sheets of Equip and Status (menu_sheet.c), and the party's window in a battle (battle_turn.c), without the game: it does what the game would do with each call. Used by preview.py.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cpu.h"
#include "battle_menu.h"
#include "battle_turn.h"
#include "equip_menu.h"
#include "menu_sheet.h"

enum { MENU = 0x1000, TEXT = 0x100000, NOW = MENU + 0x510, THEN = MENU + 0xbc0, SCALE = 2, HIGH = 480, CELL = 24, SHEET = 512, DETAIL = 4, FIRST = 32 };
Cpu cpu;
static uint8_t memory[1 << 21];
static int wide = 1;
uint32_t rd8(uint32_t a) { return a < sizeof memory ? memory[a] : getenv("FRENCH") ? 3 : 1; }  // Beyond, the language and whether it's 16:9.
uint32_t rd32(uint32_t a) { return a < sizeof memory ? rd8(a) << 24 | rd8(a + 1) << 16 | rd8(a + 2) << 8 | rd8(a + 3) : (uint32_t)wide; }
void wr8(uint32_t a, uint8_t v) { memory[a] = v; }
void wr32(uint32_t a, uint32_t v) { for (int i = 0; i < 4; i++) wr8(a + (uint32_t)i, (uint8_t)(v >> (24 - 8 * i))); }
const char *mods_translation(void) { return getenv("TRANSLATION"); }
void options_keep(const char *key, const char *value) { (void)key, (void)value; }
int mods_battle_portrait(void) { return getenv("FACE") != 0; }

static int screen;
static float (*pixels)[3];
static uint8_t *letters, *sheet;
static uint8_t *tga(const char *name, size_t size) {
  FILE *f = fopen(name, "rb");
  uint8_t *data = malloc(size);
  if (!f || fseek(f, 18, SEEK_SET) || fread(data, 1, size, f) != size) { fprintf(stderr, "can't read %s\n", name); exit(1); }
  fclose(f);
  return data;
}
static void dot(int x, int y, const float color[3], float alpha) {
  if (x >= 0 && y >= 0 && x < screen * SCALE && y < HIGH * SCALE) for (int i = 0; i < 3; i++) pixels[y * screen * SCALE + x][i] += (color[i] - pixels[y * screen * SCALE + x][i]) * alpha;
}
static struct { int x, y, end; char text[64]; } texts[200];
static int text_count, bad;
static void down(int x, int y, int w, int h, uint32_t top, uint32_t bottom, float alpha) {  // Two colors, 0xRRGGBB.
  for (int py = y * SCALE; py < (y + h) * SCALE; py++) for (int px = 0; px < w * SCALE; px++) {
    float t = (float)(py - y * SCALE) / (float)(h * SCALE), color[3];
    for (int i = 0; i < 3; i++) color[i] = (float)(top >> (16 - 8 * i) & 255) * (1 - t) + (float)(bottom >> (16 - 8 * i) & 255) * t;
    dot(x * SCALE + px, py, color, alpha);
  }
}
static int width_of(int letter) {
  int last = -1;
  for (int y = 0; y < CELL; y++) for (int x = 0; x < CELL; x++) if (letters[((letter / 21 * CELL + y) * SHEET + letter % 21 * CELL + x) * 4 + 3] > 64 && x > last) last = x;
  if (last < 0) return 8;
  return letter >= 16 && letter < 26 ? 12 : (last + 3) * 9 / 10 - 1;  // As 0x800140B4: 90 %, less 1, and 12 for the digits. The width of the font is a guess from its picture.
}
static int text_width(const char *text) {
  int width = 0;
  for (; *text; text++) width += width_of((uint8_t)*text - FIRST);
  return width;
}
static void text_at(int x, int y, const char *text, uint32_t color) {
  int end = x + text_width(text);
  for (int i = 0; i < text_count; i++) if (abs(texts[i].y - y) < 20 && x < texts[i].end && end > texts[i].x) printf("OVERLAP: \"%s\" and \"%s\"\n", texts[i].text, text), bad = 1;
  if (text_count < 200) texts[text_count].x = x, texts[text_count].y = y, texts[text_count].end = end, snprintf(texts[text_count++].text, 64, "%s", text);
  float ink[3] = {(float)(color >> 24), (float)(color >> 16 & 255), (float)(color >> 8 & 255)};
  for (; *text; text++) {
    int letter = (uint8_t)*text - FIRST, side = SHEET * DETAIL;
    for (int py = 0; py < CELL * SCALE; py++) for (int px = 0; px < CELL * SCALE * 9 / 10; px++) {
      int sum = 0;
      for (int i = 0; i < 4; i++) sum += sheet[((letter / 21 * CELL * DETAIL) + py * DETAIL / SCALE + i / 2) * side + letter % 21 * CELL * DETAIL + px * 10 / 9 * DETAIL / SCALE + i % 2];
      dot(x * SCALE + px, y * SCALE + py, ink, (float)sum / 1020);
    }
    x += width_of(letter);
  }
}

static void window(int x, int y, int w, int h) {
  down(x + 1, y + 1, w - 2, h - 2, 0xc8c8c8, 0xc8c8c8, 1), down(x + 2, y + 2, w - 4, h - 4, 0xf8f8f8, 0xf8f8f8, 1), down(x + 4, y + 4, w - 8, h - 8, 0x4141d7, 0x1c1c57, 1);
}
static void centered(int x, int w, int y, const char *text) { text_at(x + (w - text_width(text)) / 2, y, text, 0xffffffff); }
static void right_at(int x, int y, const char *text) { text_at(x - text_width(text), y, text, 0xffffffff); }
static int drawings;
static void sheet_drawn(void) {
  const uint32_t *r = cpu.r;
  for (uint32_t call; (call = menu_sheet_next(0, TEXT)); drawings++) {
    if (call == SHEET_RECTANGLE) down((int32_t)r[4], (int32_t)r[5], (int32_t)r[6], (int32_t)r[7], r[9] >> 8, r[9] >> 8, (float)(r[9] & 255) / 255);
    else text_at((int32_t)r[5] - (call == SHEET_RIGHT ? text_width((char *)memory + r[4]) : 0), (int32_t)r[6], (char *)memory + r[4], r[8]);
  }
}
static void stats(uint32_t to, const int of[11]) {  // Those of the sheet, and the masks of elements, statuses and those of the weapon.
  static const int at[] = {0x7c, 0x44, 0x80, 0x84, 0x88, 0x28, 0x34, 0x40, 0x6c, 0x74, 0x54};
  for (int i = 0; i < 11; i++) wr32(to + (uint32_t)at[i], (uint32_t)of[i]);
}

// The portrait, a picture of 56x64 dumped from the game: FACE.
static void portrait(uint32_t battle, uint32_t left) {
  enum { STACK = 0x1c0000 };
  static uint8_t *face;
  uint32_t loads = 0;
  if (!face && getenv("FACE")) face = tga(getenv("FACE"), 56 * 64 * 4);
  cpu.r[1] = STACK;
  for (uint32_t n = 0, call; (call = battle_menu_face(battle, left, 302, n)); n++) {
    if (call == FACE_FIND) printf("portrait: %s\n", (char *)memory + cpu.r[4]), cpu.r[3] = 0x123000;
    if (call == FACE_LOAD) loads++, wr32(cpu.r[3] - 0x65c7c + 0x20000 - 0x29f8 + 4 * cpu.r[6], 1);
    if (call != FACE_DRAW) continue;
    for (int y = 0; y < 64 * SCALE; y++) for (int x = 0; x < 56 * SCALE; x++) {
      const uint8_t *at = face + (y / SCALE * 56 + x / SCALE) * 4;
      dot((int)cpu.r[5] * SCALE + x, (int)cpu.r[6] * SCALE + y, (float[3]){at[2], at[1], at[0]}, (float)at[3] / 255);
    }
  }
  printf("portrait: loaded %u times\n", loads);
}
// The window of commands: PHASE=command, side or target, ROWS of them and HAND, the one chosen, from 0.
static int party_texts;
static void arrow(int x, int y, int to) {  // To the left (-1) or to the right.
  for (int k = 0; k < 10; k++) { int half = (to < 0 ? k : 9 - k) * 7 / 10; down(x + k, y + 8 - half, 1, 2 * half + 1, 0xffffff, 0xffffff, 1); }
}
static void hand(int x, int y) { down(x + 4, y + 2, 14, 12, 0xf0f0f0, 0xc0c0c0, 1), down(x + 18, y + 3, 12, 5, 0xf8f8f8, 0xe0e0e0, 1); }  // Only its place.
static void commands(uint32_t battle) {
  const char *names[] = {"Attack", "White Magic", getenv("LONG") ? "Attaque pickpocket" : "Smash and Grab", "Throw", "Items"}, *others[] = {"Band", "Defend", "Swap Rows"}, *phase = getenv("PHASE");
  int rows = getenv("ROWS") ? atoi(getenv("ROWS")) : 5, at = getenv("HAND") ? atoi(getenv("HAND")) : 0;
  if (!phase) return;
  wr32(battle + 0xb04, strcmp(phase, "side") ? 1 : 2), wr32(battle + 0x1d34, !strcmp(phase, "target")), wr32(battle + 0xce0, (uint32_t)at), wr32(battle + 0xce8, (uint32_t)at);
  uint32_t open = battle_menu_window(battle);
  if (!open) return;
  uint32_t left = battle_menu_left(wide ? 56 + 313 - 152 : 16 + 224 - 152);
  int width = (int)battle_menu_width();
  window((int)left, 302, width, 160), text_count = party_texts;  // The enemies under it don't count as an overlap, and the party does.
  for (uint32_t n = 0; battle_menu_light(battle, left, 302, n); n++) down((int)cpu.r[4], (int)cpu.r[5], (int)cpu.r[6], (int)cpu.r[7], cpu.r[9] >> 8, cpu.r[9] >> 8, (float)(cpu.r[9] & 255) / 255);
  portrait(battle, left);
  int text = (int)battle_menu_text(left);
  for (int i = 0; i < (open == 2 ? 3 : rows); i++) {
    text_at(text, 312 + 29 * i, open == 2 ? others[i] : names[i], 0xffffffff);
    if (open == 1 && i < 2) down((int)battle_menu_sign(left), 313 + 29 * i, 16, 16, 0xf0e060, 0xf0e060, 1);  // The arrow of the moon.
  }
  if (open == 2 && getenv("WEAPON")) {  // The one in the right hand, and the one in the left: their names, with a comma between.
    enum { RECORDS = 0x130000, HANDS = 0xf0, NAME = 0xf0 };
    uint32_t who = rd32(battle + 0xb08);
    char given[128], *second;
    snprintf(given, sizeof given, "%s", getenv("WEAPON"));
    if ((second = strchr(given, ','))) *second++ = 0;
    wr32(rd32(battle) + 0x20000 - 0x2a2c, RECORDS), wr32(who + 0x504, 2);
    for (uint32_t i = 1; i <= (second ? 2u : 1u); i++) {
      const char *name = i == 1 ? given : second;
      wr32(who + HANDS + 4 * (i - 1), i), wr8(RECORDS + 0x350 * i + 0xb0, 2), wr8(RECORDS + 0x350 * i + 0xbd, 29);
      for (uint32_t k = 0; k <= strlen(name); k++) wr8(RECORDS + 0x350 * i + NAME + k, (uint8_t)name[k]);
    }
    for (uint32_t n = 0, call; (call = battle_menu_weapon_call(battle, (uint32_t)text, 302, n)); n++) {
      if (call == WEAPON_NAME) text_at((int)cpu.r[5], (int)cpu.r[6], (char *)memory + cpu.r[4] + NAME, cpu.r[8]);
      else down((int)cpu.r[6], (int)cpu.r[7], 16, 16, 0xe08050, 0xe08050, 1);  // Its picture.
    }
  }
  hand((int)battle_menu_hand(left), 315 + 29 * at);
  if (open == 2) arrow((int)left - 4, 302 + 0x88, -1); else arrow((int)left + width - 10, 302 + 0x88, 1);
}
// The party's window in a battle, with the third one choosing.
static void battle(void) {
  static const char *names[] = {"Ceodore", "Rosa", "Edge", "Rydia", "Kain"};
  enum { BATTLE = 0x8000, WHO = 0x9000, GAME = 0xa000 };
  int left = (wide ? 56 + 322 : 16 + 230) - (int)battle_menu_saved(), right = wide ? 798 : 624, hp = left + (wide ? 145 : 138) + (int)battle_menu_saved();
  window(wide ? 56 : 16, 302, left - (wide ? 56 : 16), 160), window(left, 302, right - left, 160);
  cpu.r[13] = 0x1d0000, wr32(cpu.r[13] - 0x76d4, (uint32_t)wide), wr32(BATTLE + 0x358, WHO), wr32(GAME + 0x1844 + 0x24c, 5);
  wr32(BATTLE, GAME), wr32(BATTLE + 0xaf8, 1), wr32(BATTLE + 0xb08, WHO + 2), wr32(GAME + 0x34, (uint32_t)atoi(getenv("FRAME") ? getenv("FRAME") : "0"));
  for (int i = 0; i < 5; i++) {
    int y = 312 + 29 * i;
    const uint32_t *r = cpu.r;
    for (uint32_t n = 0, call; (call = battle_turn_call(BATTLE, WHO + (uint32_t)i, (uint32_t)left, (uint32_t)right, (uint32_t)y, n)); n++)
      for (int k = 0; k < (int)r[6]; k++) {
        uint32_t to = call == TURN_RAMP ? r[10] : r[9];
        float t = (float)k / (float)r[6], alpha = ((float)(r[9] & 255) * (1 - t) + (float)(to & 255) * t) / 255;
        down((int)r[4] + k, (int)r[5], 1, (int)r[7], r[9] >> 8, r[9] >> 8, alpha);
      }
    text_at(left + 14, y, names[i], 0xffffffff), right_at(hp + 48, y, "2431"), text_at(hp + 50, y, "/", 0xffffffff), right_at(hp + 112, y, "2810"), right_at(hp + 158, y, "96");
    down(hp + 172, y + 6, right - hp - 190, 14, 0xf0f0f0, 0xb0b0b0, 1), down(hp + 175, y + 8, right - hp - 196, 10, 0x202040, 0x202040, 1), down(hp + 175, y + 8, (right - hp - 196) * (i + 1) / 5, 10, 0xf8f0a0, 0xe0a030, 1);
  }
  party_texts = text_count;
  for (int i = 0; i < 4 && getenv("PHASE"); i++) down(hp - 5 - 82 + 21 * i, 317, 18, 18, 0x60d0a0, 0x60d0a0, 1);  // The place of four badges.
  const char *enemies[] = {"Goblin", "Archidemonio elemental", "Leshy"};
  for (int i = 0; i < 3; i++) if (getenv("PHASE")) text_at((wide ? 56 : 16) + 14, 312 + 29 * i, enemies[i], 0xffffffff);
  commands(BATTLE);
}

// letters, their large version, picture to write, screen (slots, item or status), the texts of the game...
int main(int count, char **given) {
  static const int now[] = {14, 12, 11, 7, 10, 82, 18, 6, 0x1, 0x6, 0x21}, then[] = {14, 12, 13, 7, 8, 82, 18, 11, 0x3, 0x3c, 0x24};
  static const int full[] = {99, 99, 99, 99, 99, 99, 99, 99, 0x5f, 0xffff, 0x7f}, less[] = {88, 88, 88, 88, 88, 88, 88, 88, 0x1f, 0x301, 0x1};
  letters = tga(given[1], SHEET * SHEET * 4), sheet = tga(given[2], SHEET * SHEET * DETAIL * DETAIL);
  char **name = given + 5;  // Handedness, slot, item, three stats of Equip, five and six of Status, "Status".
  if (count < 23) return 1;
  int most = getenv("MOST") != 0, item = !strcmp(given[4], "item"), status = !strcmp(given[4], "status");
  wide = !getenv("NARROW"), screen = wide ? 854 : 640;
  int left = wide ? 56 : 16, width = wide ? 742 : 608, title = wide ? 245 : 184, top = 10;
  pixels = calloc((size_t)(screen * SCALE * HIGH * SCALE), sizeof *pixels);
  stats(NOW, most ? less : now), stats(THEN, most ? full : then), wr32(MENU + 0x1c, item ? 3 : 2);
  if (getenv("SAME")) stats(THEN, now);
  if (!strcmp(given[4], "battle")) battle();
  else if (status) {
    window(left, 10, width, 230), window(left, 240, width, 230);
    menu_sheet_status(MENU, (uint32_t)left, (uint32_t)top), sheet_drawn();
    int x = left + (wide ? 48 : 36), names = (int)menu_sheet_column(SHEET_NAMES, (uint32_t)(left + width), 0), values = (int)menu_sheet_column(SHEET_VALUES, (uint32_t)(left + width), 0);
    text_at(x, 256, name[17], 0xffffffff);
    x = (int)menu_sheet_column(SHEET_STATS, 0, (uint32_t)(x + (wide ? 16 : 12)));
    for (int i = 0; i < 5; i++) text_at(x, 284 + 28 * i, name[6 + i], 0xffffffff), right_at(x + 172, 284 + 28 * i, "14");
    for (int i = 0; i < 6; i++) {
      text_at(names, 284 + 28 * i, name[11 + i], 0xffffffff), right_at(values, 284 + 28 * i, i % 2 ? "82%" : most ? "255" : "24");
      if (i % 2 == 0) right_at(values - 44, 284 + 28 * i, most ? "12 x" : "2 x");
    }
  } else {
    int face = (int)menu_sheet_face(MENU, (uint32_t)(left + width / 5));
    window(left, 10, width - title, 44), window(left + width - title, 10, title, 44), window(left, 54, width, 184), window(left, 238, width, 152), window(left, 390, width, 80);
    down(face - 28, 74, 56, 64, 0x8890c0, 0x585c90, 1), centered(face - 60, 120, 142, "Ceodore"), centered(face - 60, 120, 170, name[0]);
    for (int i = 0; i < 3; i++) text_at(left + width / 4 * i + (wide ? 128 : 104), 204, name[3 + i], 0xffffffff);
    for (int i = 0; i < 3; i++) right_at(left + width / 4 * i + (wide ? 290 : 238), 204, "24");
    centered(left + width - title, title, 20, "Equip");
    if (!strcmp(given[4], "optimize")) {
      enum { GAME = 0x18000 };
      wr32(MENU, GAME), wr32(MENU + 0x1c, 1), wr32(MENU + 0x10, 1), equip_asks(MENU), wr32(GAME + 0x68, 0x80000);
      for (int i = getenv("MARKED") ? atoi(getenv("MARKED")) : 0; i > 0; i--) equip_answer(MENU);
      uint32_t x, y;
      for (uint32_t n = 0, what; (what = (uint32_t)equip_answer_text(n, (uint32_t)left, (uint32_t)top, (uint32_t)width, TEXT, &x, &y)); n++) { text_at((int)x, (int)y, (char *)memory + TEXT, 0xffffffff); if (what == 2) hand((int)x - 32, (int)y + 3); }
      menu_sheet_equip(MENU, (uint32_t)left, (uint32_t)top), sheet_drawn(), equip_note(MENU, TEXT);
      char *second = strchr((char *)memory + TEXT, 10);
      *second++ = 0, text_at(left + 21, 400, (char *)memory + TEXT, 0xffffffff), text_at(left + 21, 428, second, 0xffffffff);
    }
    else text_at(left + 16, 402, "Defense: 7, Magic Defense: 7, Resist: Cold", 0xffffffff);
    if (item) {
      for (int i = 0; i < 5; i++) text_at(left + 60 + width / 2 * (i % 2), 248 + 28 * (i / 2), name[2], 0xffffffff), right_at(left + width / 2 * (i % 2 + 1) - 21, 248 + 28 * (i / 2), "1");
      strcpy((char *)memory + 0x110000, name[1]), strcpy((char *)memory + 0x110100, name[2]);
      menu_sheet_bar(0x110000, (uint32_t)text_width(name[1]), 0x110100, (uint32_t)left, (uint32_t)top), sheet_drawn();
      menu_sheet_try(MENU, (uint32_t)left, (uint32_t)top, 1), sheet_drawn();
    } else if (strcmp(given[4], "optimize")) {
      for (int i = 0; i < 5; i++) centered(left + width / 2 - 80, 80, 64 + 28 * i, name[1]), text_at(left + width / 2 + 56, 64 + 28 * i, name[2], 0xffffffff);
      menu_sheet_equip(MENU, (uint32_t)left, (uint32_t)top), sheet_drawn();
    }
  }
  for (int i = 0; i < text_count; i++) if (texts[i].x < left + 4 || texts[i].end > left + width - 4) printf("OUT: \"%s\"\n", texts[i].text), bad = 1;
  printf("%d drawings%s\n", drawings, bad ? "" : ", no texts overlap");
  FILE *f = fopen(given[3], "wb");
  fprintf(f, "P6\n%d %d\n255\n", screen * SCALE, HIGH * SCALE);
  for (int i = 0; i < screen * SCALE * HIGH * SCALE; i++) for (int j = 0; j < 3; j++) fputc((int)(pixels[i][j] + 0.5f), f);
  fclose(f);
}
