// Draws the menu of the title screen (title_menu.c) without the game: it does what the game would do with each call. Used by preview.py.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cpu.h"
#include "title_menu.h"

enum { CONTEXT = 0x1000, STACK = 0x100000, SCALE = 2, HIGH = 480, CELL = 24, SHEET = 512, DETAIL = 4, HAND = 36, FIRST = 32 };
Cpu cpu;
static uint8_t memory[1 << 21];
static int wide = 1;
uint32_t rd8(uint32_t a) { return a < sizeof memory ? memory[a] : 1; }
uint32_t rd32(uint32_t a) { return a < sizeof memory ? rd8(a) << 24 | rd8(a + 1) << 16 | rd8(a + 2) << 8 | rd8(a + 3) : (uint32_t)wide; }
void wr8(uint32_t a, uint8_t v) { memory[a] = v; }
void wr32(uint32_t a, uint32_t v) { for (int i = 0; i < 4; i++) wr8(a + (uint32_t)i, (uint8_t)(v >> (24 - 8 * i))); }
const char *mods_translation(void) { return getenv("TRANSLATION"); }

static int screen;
static float (*pixels)[3];
static uint8_t *letters, *sheet, *hand, *logo;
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
static void ramp(int x, int y, int w, int h, uint32_t left, uint32_t right) {
  for (int py = y * SCALE; py < (y + h) * SCALE; py++) for (int px = 0; px < w * SCALE; px++) {
    float t = ((float)px + 0.5f) / (float)(w * SCALE), color[3];
    for (int i = 0; i < 3; i++) color[i] = (float)(left >> (24 - 8 * i) & 255) * (1 - t) + (float)(right >> (24 - 8 * i) & 255) * t;
    dot(x * SCALE + px, py, color, 1);
  }
}
static void picture(const uint8_t *from, int across, int down, int x, int y, int w, int h, float alpha) {
  for (int py = 0; py < h * SCALE; py++) for (int px = 0; px < w * SCALE; px++) {
    const uint8_t *at = from + (py * down / (h * SCALE) * across + px * across / (w * SCALE)) * 4;
    dot(x * SCALE + px, y * SCALE + py, (float[]){at[2], at[1], at[0]}, (float)at[3] / 255 * alpha);
  }
}
static int width_of(int letter) {
  int last = -1;
  for (int y = 0; y < CELL; y++) for (int x = 0; x < CELL; x++) if (letters[((letter / 21 * CELL + y) * SHEET + letter % 21 * CELL + x) * 4 + 3] > 64 && x > last) last = x;
  return last < 0 ? 8 : last + 2;
}
static int text_width(const char *text) {
  int width = 0;
  for (; *text; text++) width += width_of((uint8_t)*text - FIRST);
  return width;
}
static void text_at(int x, int y, const char *text, uint32_t color) {
  float ink[3] = {(float)(color >> 24), (float)(color >> 16 & 255), (float)(color >> 8 & 255)};
  for (; *text; text++) {
    int letter = (uint8_t)*text - FIRST, side = SHEET * DETAIL;
    for (int py = 0; py < CELL * SCALE; py++) for (int px = 0; px < CELL * SCALE; px++) {
      int sum = 0;
      for (int i = 0; i < 4; i++) sum += sheet[((letter / 21 * CELL * DETAIL) + py * DETAIL / SCALE + i / 2) * side + letter % 21 * CELL * DETAIL + px * DETAIL / SCALE + i % 2];
      dot(x * SCALE + px, y * SCALE + py, ink, (float)sum / 1020);
    }
    x += width_of(letter);
  }
}

// letters, their large version, hand, logo, picture to write, step, marked, frames since the menu came, names...
int main(int count, char **given) {
  static const uint32_t ids[] = {1, 2, 8, 3, 5, 7};
  letters = tga(given[1], SHEET * SHEET * 4), sheet = tga(given[2], SHEET * SHEET * DETAIL * DETAIL), hand = tga(given[3], HAND * HAND * 4), logo = tga(given[4], 230 * 163 * 4);
  int marked = atoi(given[7]), frames = atoi(given[8]), entries = 0;
  wide = !getenv("NARROW"), screen = wide ? 854 : 640;
  pixels = malloc(sizeof *pixels * (size_t)(screen * SCALE * HIGH * SCALE));
  for (int i = 0; i < screen * SCALE * HIGH * SCALE; i++) for (int j = 0; j < 3; j++) pixels[i][j] = 255;
  for (int i = 9; i < count; i++) {
    if (!*given[i]) continue;
    strcpy((char *)memory + 0x110000 + 0x100 * i, given[i]);
    wr32(STACK + 0x18 + 4 * ids[i - 9], 0x110000 + 0x100 * (uint32_t)i), wr32(CONTEXT + 0x57c + 4 * (uint32_t)entries++, ids[i - 9]);
  }
  wr32(CONTEXT + 0x564, (uint32_t)entries), wr32(CONTEXT + 0x4f0, (uint32_t)marked), wr32(CONTEXT + 0x15c4, 1), wr32(CONTEXT + 0x15c8, getenv("NO_TALES") ? 0 : 10);
  for (int i = 0; i <= frames; i++) {
    wr32(CONTEXT + 0x34, 1000 + (uint32_t)i), wr32(CONTEXT + 0x4e8, i ? (uint32_t)atoi(given[6]) : 0);
    cpu.r[5] = (uint32_t)screen / 2 - 230, cpu.r[6] = 34, cpu.r[7] = 460, cpu.r[8] = 326;
    title_menu_logo(CONTEXT);
  }
  picture(logo, 230, 163, (int32_t)cpu.r[5], (int32_t)cpu.r[6], (int32_t)cpu.r[7], (int32_t)cpu.r[8], 1);
  int widest = 0;
  for (int i = 9; i < count; i++) if (text_width(given[i]) > widest) widest = text_width(given[i]);
  uint32_t call;
  for (uint32_t n = 0; frames && (call = title_menu_call(CONTEXT, STACK, (uint32_t)widest, n)); n++) {
    const uint32_t *r = cpu.r;
    if (call == TITLE_CALL_RAMP) ramp((int32_t)r[4], (int32_t)r[5], (int32_t)r[6], (int32_t)r[7], r[9], r[10]);
    if (call == TITLE_CALL_RECTANGLE) ramp((int32_t)r[4], (int32_t)r[5], (int32_t)r[6], (int32_t)r[7], r[9], r[9]);
    if (call == TITLE_CALL_TEXT) text_at((int32_t)r[5], (int32_t)r[6], (char *)memory + r[4], r[8]);
    if (call == TITLE_CALL_CENTERED) text_at((int32_t)r[5] + ((int32_t)r[7] - text_width((char *)memory + r[4])) / 2, (int32_t)r[6], (char *)memory + r[4], r[9]);
    if (call == TITLE_CALL_HAND) picture(hand, HAND, HAND, (int32_t)r[4], (int32_t)r[5], 32, 32, (float)r[8] / 255);
  }
  const char *foot = "2008, 2009 SQUARE ENIX CO., LTD. All Rights Reserved.";
  text_at((screen - text_width(foot)) / 2, (int)title_menu_foot(422) - 24, foot, 0xff);
  FILE *f = fopen(given[5], "wb");
  fprintf(f, "P6\n%d %d\n255\n", screen * SCALE, HIGH * SCALE);
  for (int i = 0; i < screen * SCALE * HIGH * SCALE; i++) for (int j = 0; j < 3; j++) fputc((int)(pixels[i][j] + 0.5f), f);
  fclose(f);
}
