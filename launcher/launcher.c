// The launcher: a window with the graphics options and a button to play. It starts bin\wii-recomp.exe from its own
// folder with no console window, keeps its messages in log.txt, and shows an error if it fails. The options are kept in
// settings.ini, which the game's own menu (F1) also writes. One copy at a time, as two would write the same saves.
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <shlobj.h>
#include <urlmon.h>
#include <uxtheme.h>
#include <wininet.h>
#include <ctype.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <wchar.h>

static const wchar_t NAME[] = L"Final Fantasy IV: The After Years";
enum { PLAY = IDOK, FILTER = 100, SCALE, FULL, SAVES, KEYS, TEXT, VOLUME, MODS, MOD_LIST, MOD_EDIT, SATURATION, LANGUAGE, ADD_DLC, BOSS_PICTURES,
       NEW_VERSION, NEW_TRANSLATION };

static HWND chosen_line;

// What is kept in settings.ini, what the game is told, and what the window shows.
typedef struct { const wchar_t *word, *value, *label, *note; } Choice;
static const Choice filters[] = {
  {L"sharp", L"sharp", L"Sharp pixels", L"Crisp, square pixels."},
  {L"soft", L"soft", L"Soft pixels", L"Square pixels with softened edges."},
  {L"light", L"light", L"Light smooth", L"Softer than Smooth: the pixels still show."},
  {L"smooth", L"smooth", L"Smooth", L"Redrawn outlines, no jagged edges."},
  {L"scanlines", L"lines", L"Scanlines", L"Dark lines between the rows."},
  {L"crt", L"crt", L"CRT television", L"An old TV: lines, color stripes and glow."},
  {L"original", L"original", L"Original", L"Enlarged the way the Wii does it."}};
enum { FILTER_COUNT = sizeof filters / sizeof *filters, SCALE_COUNT = 4 };
static const Choice scales[] = {
  {L"1", L"1", L"1x  (640 × 456, Wii)", 0}, {L"2", L"2", L"2x  (1280 × 912)", 0},
  {L"3", L"3", L"3x  (1920 × 1368)", 0}, {L"4", L"4", L"4x  (2560 × 1824)", 0}};

// Spanish and Portuguese go where the game has its French texts (mods\spanish, mods\portuguese).
static const Choice languages[] = {{L"english", 0, L"English", 0}, {L"french", 0, L"Français", 0}, {L"spanish", 0, L"Español", 0},
                                   {L"portuguese", 0, L"Português", 0}};
// How often random battles come up. It's changed in the game's options (F1).
static const Choice encounters[] = {{L"none", 0, 0, 0}, {L"normal", 0, 0, 0}, {L"high", 0, 0, 0}};
enum { ENCOUNTER_COUNT = sizeof encounters / sizeof *encounters, NORMAL_ENCOUNTERS = 1 };
static const Choice atmospheres[] = {{L"off", 0, 0, 0}, {L"soft", 0, 0, 0}, {L"strong", 0, 0, 0}};  // Changed in the game, F1. It was cave_light at first.
enum { ATMOSPHERE_COUNT = sizeof atmospheres / sizeof *atmospheres, ATMOSPHERE_SOFT = 1 };
enum { LANGUAGE_COUNT = sizeof languages / sizeof *languages };

// The mods. A new one is a line here: its key in settings.ini, its name in WII_RECOMP_MODS_ON, and the file it's edited in;
// one of pictures has the folder of its textures instead of those two. Live: it can change while the game runs (mods.c
// looks each time), without a restart. The options in the game (F1) list them from here too, so no | in the texts.
// The mods of a group go together, as each group has its own heading here. In the game (F1) they go in the menu called as the group.
typedef struct { const wchar_t *group, *key, *mod, *file, *label, *note, *textures; int live; } Mod;
static const Mod mods[] = {
  {L"Quality of Life", L"mod_full_exp", L"full_exp", 0, L"Full EXP for everyone",
   L"Each character still standing gets all the experience of the battle, instead of a share. Levels go up faster.", .live = 1},
  {L"Quality of Life", L"mod_battle_portrait", L"battle_portrait", 0, L"Portrait beside the commands",
   L"The window of commands shows the portrait of the one whose turn it is, at the left of the commands.", .live = 1},
  {L"Quality of Life", L"mod_thoughts", L"thoughts", L"mods\\thoughts.txt", L"Thought bubbles",
   L"Stand still for a few seconds and a bubble shows what the leader thinks. Change the leader to see what the others think.", .live = 1},
  {L"Quality of Life", L"mod_bands", L"bands", L"mods\\bands.txt", L"Band descriptions",
   L"The 83 Band descriptions say what each character does: damage, elements, spells and chances. Text only, the game plays the same."},
  {L"Quality of Life", L"mod_spells", L"spells", L"mods\\spells.txt", L"Magic descriptions",
   L"86 spells, summons and Ninjutsu (Magic menu) say their power, targets, chance and casting time. Text only, the game plays the same."},
  {L"Battle", L"mod_atb", L"atb", 0, L"ATB rebalance",
   L"Speed matters less: slow characters and monsters wait less for their turn, and very fast ones wait more. Bands charge by the same rule. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_ctb", L"ctb", 0, L"Time stops while you choose (CTB)",
   L"The gauges of everyone, monsters too, wait while a character's command window is open, so the battle goes by turns. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_piercing_sight", L"piercing_sight", 0, L"Piercing Sight works on bosses",
   L"Both its Dispel and its elemental weakness can work on bosses, with the usual chances. The Dispel spell works on them too. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_analyze", L"analyze", 0, L"Analyze works on bosses",
   L"Analyze, Libra and Bestiary show the HP and the weaknesses of bosses, instead of question marks. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_bluff", L"bluff", 0, L"Stronger Bluff",
   L"It can lower the stats of bosses too, and your Intellect goes up by 12 to 16 instead of 6 at most. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_pressure", L"pressure", 0, L"Pressure on one or all enemies",
   L"Keep moving the cursor past the enemies to choose all of them. Each one has its own chance. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_illusions", L"illusions", 0, L"Illusions on one or all enemies",
   L"Keep moving the cursor past the enemies to choose all of them. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_payback_wave", L"payback_wave", 0, L"Payback Wave works on bosses",
   L"The lower the HP of the caster, the higher its damage. Changes the game's balance.", .live = 1},
  {L"Maps", L"mod_minimap", L"minimap", 0, L"Minimap and chest count",
   L"A small map of the area at the bottom left while you explore towns and dungeons: walls, doors, save points, chests and where you are, with how many chests of the map are open (3/7). Large maps show the part around you.", .live = 1},
  {L"Maps", L"mod_map_music", L"map_music", 0, L"Music in silent maps",
   L"Some 77 maps (Damcyan in Edward's tale, many castles and towns of The Crystals) start with no music, and their events play it only for some story flags. They start with the track their own events use, or one that suits the place.", .live = 1},
};
enum { MOD_COUNT = sizeof mods / sizeof *mods };

static wchar_t options_file[32768];
static HFONT font, big_font, caption_font;
static int dpi = 96;

static int fail(HWND owner, const wchar_t *text) {
  MessageBoxW(owner, text, NAME, MB_ICONERROR);
  return 1;
}

static int read_choice(const wchar_t *key, const Choice *list, int count, int fallback) {
  wchar_t value[64];
  GetPrivateProfileStringW(L"settings", key, L"", value, 64, options_file);
  for (int i = 0; i < count; i++) if (!_wcsicmp(value, list[i].word)) return i;
  return fallback;
}

static int read_yes(const wchar_t *key, const wchar_t *fallback) {
  wchar_t value[64];
  GetPrivateProfileStringW(L"settings", key, fallback, value, 64, options_file);
  return !_wcsicmp(value, L"yes");
}
static int read_full(void) { return read_yes(L"fullscreen", L"no"); }
static int read_language(void) { return read_choice(L"language", languages, LANGUAGE_COUNT, 0); }
static int read_text(void) { return read_yes(L"hd_text", L"yes"); }

static int read_volume(void) {
  int volume = (int)GetPrivateProfileIntW(L"settings", L"volume", 50, options_file);
  return volume < 0 ? 0 : volume > 100 ? 100 : volume;
}

static int read_saturation(void) {
  int percent = (int)GetPrivateProfileIntW(L"settings", L"saturation", 100, options_file);
  return percent < 0 ? 0 : percent > 200 ? 200 : percent;
}

// The translations aren't in the download: they're in their own repository, and are fetched the first time one is chosen.
#define TRANSLATIONS L"https://raw.githubusercontent.com/ff4tay-pixel/ff4tay-translations/main/"
static const wchar_t *const translation_files[] = {L"dialogue", L"menus", L"battle", L"battle_dialogue", L"commands", L"bands", L"characters",
                                                   L"jobs", L"tales", L"places", L"items", L"spells", L"enemies"};
enum { TRANSLATION_FILES = sizeof translation_files / sizeof *translation_files };

// The newest commit of the translations' repository (40 hex digits), or 0 if it can't be read (no Internet, rate limit...).
#define LATEST_COMMIT L"https://api.github.com/repos/ff4tay-pixel/ff4tay-translations/commits/main"
static int latest_version(char *sha) {
  wchar_t file[MAX_PATH];
  swprintf(file, MAX_PATH, L"mods\\latest-%lu.json", GetCurrentThreadId());
  CreateDirectoryW(L"mods", 0);
  DeleteUrlCacheEntryW(LATEST_COMMIT);
  if (URLDownloadToFileW(0, LATEST_COMMIT, file, 0, 0) != S_OK) return 0;
  char text[8192] = "";
  FILE *f = _wfopen(file, L"rb");
  if (f) { fread(text, 1, sizeof text - 1, f); fclose(f); }
  DeleteFileW(file);
  const char *at = strstr(text, "\"sha\"");
  if (!at) return 0;
  at += 5;
  while (*at == ' ' || *at == ':' || *at == '"') at++;
  for (int i = 0; i < 40; i++) if (!isxdigit((unsigned char)at[i])) return 0;
  memcpy(sha, at, 40);
  sha[40] = 0;
  return 1;
}

static void read_stamp(const wchar_t *word, char *sha) {  // The commit the translation here came from; "" if unknown.
  wchar_t path[MAX_PATH];
  swprintf(path, MAX_PATH, L"mods\\%ls\\version.txt", word);
  *sha = 0;
  FILE *f = _wfopen(path, L"rb");
  if (!f) return;
  size_t n = fread(sha, 1, 40, f);
  fclose(f);
  sha[n] = 0;
}

static void remove_folder(const wchar_t *folder) {  // A translation's folder holds only files.
  wchar_t pattern[MAX_PATH], file[MAX_PATH];
  WIN32_FIND_DATAW found;
  swprintf(pattern, MAX_PATH, L"%ls\\*", folder);
  HANDLE find = FindFirstFileW(pattern, &found);
  if (find != INVALID_HANDLE_VALUE) {
    do {
      if (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
      swprintf(file, MAX_PATH, L"%ls\\%ls", folder, found.cFileName);
      DeleteFileW(file);
    } while (FindNextFileW(find, &found));
    FindClose(find);
  }
  RemoveDirectoryW(folder);
}

static int translatable(const wchar_t *word) { return wcscmp(word, L"english") && wcscmp(word, L"french"); }

static int translation_here(const wchar_t *word) {
  wchar_t path[MAX_PATH];
  swprintf(path, MAX_PATH, L"mods\\%ls\\dialogue.txt", word);
  return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

// Downloads a translation to mods\<language>.part. With a window, it's told of each file (TRANSLATION_STEP).
enum { UPDATE_FOUND = WM_APP + 16, TRANSLATION_FOUND, TRANSLATION_STEP, TRANSLATION_END };
static int download_translation(const wchar_t *word, const char *version, HWND window) {
  wchar_t path[MAX_PATH], url[512];
  swprintf(path, MAX_PATH, L"mods\\%ls.part", word);
  CreateDirectoryW(L"mods", 0);
  CreateDirectoryW(path, 0);
  for (int i = 0; i < TRANSLATION_FILES; i++) {
    if (window) PostMessageW(window, TRANSLATION_STEP, i + 1, 0);
    swprintf(url, 512, TRANSLATIONS L"%ls/%ls.txt", word, translation_files[i]);
    swprintf(path, MAX_PATH, L"mods\\%ls.part\\%ls.txt", word, translation_files[i]);
    DeleteUrlCacheEntryW(url);
    if (URLDownloadToFileW(0, url, path, 0, 0) != S_OK) return 0;
  }
  swprintf(path, MAX_PATH, L"mods\\%ls.part\\version.txt", word);
  DeleteFileW(path);
  if (*version) {
    FILE *f = _wfopen(path, L"wb");
    if (f) { fwrite(version, 1, strlen(version), f); fclose(f); }
  }
  return 1;
}

// Only whole: the folder takes its name when every file is here. The one there was stays in mods\<language>.old.
static int place_translation(HWND owner, const wchar_t *word) {
  wchar_t from[MAX_PATH], to[MAX_PATH], old[MAX_PATH];
  int here = translation_here(word);
  swprintf(from, MAX_PATH, L"mods\\%ls.part", word);
  swprintf(to, MAX_PATH, L"mods\\%ls", word);
  swprintf(old, MAX_PATH, L"mods\\%ls.old", word);
  if (here) {
    remove_folder(old);
    if (!MoveFileW(to, old)) return !fail(owner, L"The translation was downloaded but the old one couldn't be put aside. The old one is still used.");
  }
  if (!MoveFileW(from, to)) {
    if (here) MoveFileW(old, to);
    return !fail(owner, L"The translation was downloaded but couldn't be put in the mods folder.");
  }
  return 1;
}

// Whether the language chosen can be used: English and French always; a translation once it's here, or downloaded now.
// A newer version of one that is here isn't asked about: the main window has a line for it (show_notices).
static int has_translation(HWND owner, const wchar_t *word) {
  if (!translatable(word) || translation_here(word)) return 1;
  wchar_t text[512];
  char latest[64] = "";
  swprintf(text, 512, L"The %ls translation isn't here yet. Download it now? It's about 5 MB, from github.com/ff4tay-pixel/ff4tay-translations.\n\n"
           L"No: play in English this time.", word);
  if (MessageBoxW(owner, text, NAME, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
  if (!latest_version(latest)) *latest = 0;
  if (!download_translation(word, latest, 0))
    return !fail(owner, L"The translation couldn't be downloaded. Is there an Internet connection? The game starts in English this time.");
  return place_translation(owner, word);
}

enum { RESTART_CODE = 77 };  // The game ends with it to be started again: OPTIONS_RESTART_CODE in the runtime's options.h.

static int play_once(HWND owner, int again) {
  wchar_t volume[8], saturation[8];
  swprintf(saturation, 8, L"%d", read_saturation());
  SetEnvironmentVariableW(L"WII_RECOMP_SATURATION", saturation);
  swprintf(volume, 8, L"%d", read_volume());
  SetEnvironmentVariableW(L"WII_RECOMP_VOLUME", volume);
  wchar_t on[1024] = L"", textures[1024] = L"data/textures/windows";  // The corners of the windows: always.
  static wchar_t list[16384];
  *list = 0;
  if (read_text()) wcscat(textures, L";data/textures/text");
  for (int i = 0; i < MOD_COUNT; i++) {
    int wanted = read_yes(mods[i].key, L"yes");
    size_t used = wcslen(list);
    swprintf(list + used, sizeof list / sizeof *list - used, L"%ls|%ls|%d|%d|%ls|%ls|%ls\n", mods[i].key, mods[i].mod ? mods[i].mod : L"", wanted, mods[i].live, mods[i].group, mods[i].label, mods[i].note);
    if (!wanted) continue;
    if (mods[i].textures) {
      wcscat(textures, L";");
      wcscat(textures, mods[i].textures);
      continue;
    }
    if (*on) wcscat(on, L",");
    wcscat(on, mods[i].mod);
  }
  SetEnvironmentVariableW(L"WII_RECOMP_MODS", L"mods");
  SetEnvironmentVariableW(L"WII_RECOMP_MODS_ON", *on ? on : L"none");  // Without it, all of them would be on.
  SetEnvironmentVariableW(L"WII_RECOMP_MODS_LIST", list);
  SetEnvironmentVariableW(L"WII_RECOMP_FRONT", again ? L"1" : 0);
  const wchar_t *language = languages[read_language()].word;
  SetEnvironmentVariableW(L"WII_RECOMP_LANGUAGE", has_translation(owner, language) ? language : L"english");
  SetEnvironmentVariableW(L"WII_RECOMP_ENCOUNTERS", encounters[read_choice(L"encounters", encounters, ENCOUNTER_COUNT, NORMAL_ENCOUNTERS)].word);
  SetEnvironmentVariableW(L"WII_RECOMP_ATMOSPHERE", atmospheres[read_choice(L"atmosphere", atmospheres, ATMOSPHERE_COUNT, read_choice(L"cave_light", atmospheres, ATMOSPHERE_COUNT, ATMOSPHERE_SOFT))].word);
  SetEnvironmentVariableW(L"WII_RECOMP_SAVES", L"saves");
  SetEnvironmentVariableW(L"WII_RECOMP_CONTROLLERS", L"controllers.ini");
  SetEnvironmentVariableW(L"WII_RECOMP_OPTIONS", L"settings.ini");
  SetEnvironmentVariableW(L"WII_RECOMP_TITLE_NAME", L"Final Fantasy IV: The After Years   (F1: options)");
  SetEnvironmentVariableW(L"WII_RECOMP_FILTER", filters[read_choice(L"filter", filters, FILTER_COUNT, 0)].value);
  SetEnvironmentVariableW(L"WII_RECOMP_SCALE", scales[read_choice(L"resolution", scales, SCALE_COUNT, 3)].value);
  SetEnvironmentVariableW(L"WII_RECOMP_FULLSCREEN", read_full() ? L"1" : 0);
  SetEnvironmentVariableW(L"WII_RECOMP_TEXTURES", *textures ? textures : 0);
  SECURITY_ATTRIBUTES inherit = {sizeof inherit, 0, TRUE};
  HANDLE log = CreateFileW(L"log.txt", GENERIC_WRITE, FILE_SHARE_READ, &inherit, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (log == INVALID_HANDLE_VALUE) return fail(owner, L"Can't write in the game's folder. Move it somewhere else, such as Documents.");
  STARTUPINFOW start = {.cb = sizeof start, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = log, .hStdError = log};
  PROCESS_INFORMATION game;
  wchar_t command[] = L"bin/wii-recomp.exe data/disc/sys data/nand";
  if (!CreateProcessW(L"bin\\wii-recomp.exe", command, 0, 0, TRUE, CREATE_NO_WINDOW, 0, 0, &start, &game)) {
    CloseHandle(log);
    return fail(owner, L"Can't start bin\\wii-recomp.exe. Is the folder complete?");
  }
  if (owner) ShowWindow(owner, SW_HIDE);
  WaitForSingleObject(game.hProcess, INFINITE);
  DWORD code = 0;
  GetExitCodeProcess(game.hProcess, &code);
  CloseHandle(game.hThread), CloseHandle(game.hProcess), CloseHandle(log);
  if (!code || code == RESTART_CODE) return (int)code;
  wchar_t text[256];
  swprintf(text, 256, L"The game stopped with error 0x%08lX.\nThe details are in log.txt, in the game's folder.", code);
  if (owner) ShowWindow(owner, SW_SHOW);
  return fail(owner, text);
}

static int play(HWND owner) {
  int result = play_once(owner, 0);
  while (result == RESTART_CODE) result = play_once(0, 1);  // It reads settings.ini again.
  return result;
}

static int at(int size) { return MulDiv(size, dpi, 96); }

static HWND add(HWND parent, const wchar_t *kind, const wchar_t *text, DWORD style, int x, int y, int width, int height, int id) {
  HWND made = CreateWindowExW(0, kind, text, WS_CHILD | WS_VISIBLE | style, at(x), at(y), at(width), at(height), parent, (HMENU)(INT_PTR)id, 0, 0);
  SendMessageW(made, WM_SETFONT, (WPARAM)font, TRUE);
  return made;
}

static void keep(HWND window, const wchar_t *key, const wchar_t *word) {
  if (!WritePrivateProfileStringW(L"settings", key, word, options_file)) fail(window, L"Can't save settings.ini.");
}

// The look of the game's own menus: blue windows with a white edge on black, white text with a shadow, and the line
// chosen in gray with a pointer. Everything is drawn here; the values change with Left and Right, or a click on the arrows.
static const COLORREF WHITE = RGB(240, 240, 248), SOFT = RGB(176, 184, 236), DIM = RGB(112, 118, 176);

static void gradient(HDC dc, RECT box, int top, int height, int gray) {
  for (int y = box.top; y < box.bottom; y++) {
    int k = height > 0 ? (y - top) * 256 / height : 0;
    k = k < 0 ? 0 : k > 256 ? 256 : k;
    HBRUSH brush = CreateSolidBrush(gray ? RGB(150 - 104 * k / 256, 156 - 104 * k / 256, 180 - 116 * k / 256)
                                         : RGB(82 - 46 * k / 256, 82 - 46 * k / 256, 216 - 80 * k / 256));
    RECT line = {box.left, y, box.right, y + 1};
    FillRect(dc, &line, brush);
    DeleteObject(brush);
  }
}

// A window of the game: the gradient inside, a thin dark edge and a white one.
static void draw_window(HDC dc, RECT box, int gray) {
  int round = at(12), edge = at(2) > 2 ? at(2) : 2;
  HRGN inside = CreateRoundRectRgn(box.left + 2, box.top + 2, box.right - 1, box.bottom - 1, round, round);
  SelectClipRgn(dc, inside);
  gradient(dc, box, box.top, box.bottom - box.top, gray);
  SelectClipRgn(dc, 0);
  DeleteObject(inside);
  HPEN dark = CreatePen(PS_SOLID, 1, RGB(96, 96, 120)), light = CreatePen(PS_SOLID, edge, RGB(232, 232, 242));
  HGDIOBJ old_brush = SelectObject(dc, GetStockObject(NULL_BRUSH)), old_pen = SelectObject(dc, dark);
  RoundRect(dc, box.left, box.top, box.right, box.bottom, round, round);
  SelectObject(dc, light);
  RoundRect(dc, box.left + 1 + edge / 2, box.top + 1 + edge / 2, box.right - edge / 2, box.bottom - edge / 2, round, round);
  SelectObject(dc, old_brush), SelectObject(dc, old_pen);
  DeleteObject(dark), DeleteObject(light);
}

static void shadow_text(HDC dc, const wchar_t *text, RECT box, UINT flags, COLORREF color) {
  RECT shadow = box;
  int step = at(1) > 1 ? at(1) : 1;
  OffsetRect(&shadow, step, step);
  SetBkMode(dc, TRANSPARENT);
  SetTextColor(dc, RGB(14, 14, 44));
  DrawTextW(dc, text, -1, &shadow, flags | DT_NOPREFIX);
  SetTextColor(dc, color);
  DrawTextW(dc, text, -1, &box, flags | DT_NOPREFIX);
}

// The windows of the main page (in 96 dpi units) and the lines inside them.
enum { WIDTH = 480, HEIGHT = 544, LINE = 32, VALUE_X = 196, NOTICE = 36 };  // Each notice of a new version makes the window longer.
typedef struct { int top, height; const wchar_t *caption; } Panel;
static const Panel panels[] = {{12, 44, 0}, {64, 236, L"Display"}, {308, 110, L"Sound and language"}, {426, 50, 0}};
enum { LIST, PERCENT, TOGGLE, ACTION };
typedef struct { int id, kind, panel, y; const wchar_t *label; } Row;
static const Row rows[] = {{FILTER, LIST, 1, 94, L"Filter"}, {SCALE, LIST, 1, 150, L"Resolution"}, {SATURATION, PERCENT, 1, 184, L"Saturation"},
                           {FULL, TOGGLE, 1, 218, L"Full screen"}, {TEXT, TOGGLE, 1, 252, L"High resolution text"},
                           {VOLUME, PERCENT, 2, 338, L"Volume"}, {LANGUAGE, LIST, 2, 372, L"Language"}, {MODS, ACTION, 3, 435, L"Mods"}};
enum { ROW_COUNT = sizeof rows / sizeof *rows, NOTE_Y = 126 };

static const Row *find_row(int id) {
  for (int i = 0; i < ROW_COUNT; i++) if (rows[i].id == id) return &rows[i];
  return 0;
}

static int mods_on(void) {
  int on = 0;
  for (int i = 0; i < MOD_COUNT; i++) on += read_yes(mods[i].key, L"yes");
  return on;
}

static int row_value(int id) {
  switch (id) {
  case FILTER: return read_choice(L"filter", filters, FILTER_COUNT, 0);
  case SCALE: return read_choice(L"resolution", scales, SCALE_COUNT, 3);
  case LANGUAGE: return read_language();
  case SATURATION: return (read_saturation() + 5) / 10 * 10;
  case VOLUME: return read_volume();
  case FULL: return read_full();
  case TEXT: return read_text();
  }
  return mods_on();
}

static void open_mods(HWND owner);
static void look_for_translation(HWND window);
static void show_notices(HWND window);

static void step(HWND window, int id, int way) {
  int value = row_value(id);
  wchar_t text[16];
  switch (id) {
  case FILTER: {
    value = (value + way + FILTER_COUNT) % FILTER_COUNT;
    keep(window, L"filter", filters[value].word);
    RECT note = {at(24), at(NOTE_Y), at(WIDTH - 24), at(NOTE_Y + 24)};
    InvalidateRect(window, &note, TRUE);
    break;
  }
  case SCALE: keep(window, L"resolution", scales[(value + way + SCALE_COUNT) % SCALE_COUNT].word); break;
  case LANGUAGE: keep(window, L"language", languages[(value + way + LANGUAGE_COUNT) % LANGUAGE_COUNT].word), look_for_translation(window), show_notices(window); break;
  case SATURATION:  // In tens, as the game makes its shaders again for each value.
    value += 10 * way, value = value < 0 ? 0 : value > 200 ? 200 : value;
    swprintf(text, 16, L"%d", value);
    keep(window, L"saturation", text);
    break;
  case VOLUME:
    value += 5 * way, value = value < 0 ? 0 : value > 100 ? 100 : value;
    swprintf(text, 16, L"%d", value);
    keep(window, L"volume", text);
    break;
  case FULL: keep(window, L"fullscreen", value ? L"no" : L"yes"); break;
  case TEXT: keep(window, L"hd_text", value ? L"no" : L"yes"); break;
  case MODS: open_mods(window); return;
  }
  InvalidateRect(GetDlgItem(window, id), 0, FALSE);
}

static void draw_row(const DRAWITEMSTRUCT *item) {
  const Row *row = find_row((int)item->CtlID);
  const Panel *panel = &panels[row->panel];
  HDC dc = item->hDC;
  RECT box = item->rcItem;
  int width = box.right, middle = box.bottom / 2;
  gradient(dc, box, at(panel->top) - at(row->y), at(panel->height), 0);
  if (item->itemState & ODS_FOCUS) {
    RECT lit = box;
    InflateRect(&lit, 0, -1);
    HRGN shape = CreateRoundRectRgn(lit.left, lit.top, lit.right + 1, lit.bottom + 1, at(10), at(10));
    SelectClipRgn(dc, shape);
    gradient(dc, lit, lit.top, lit.bottom - lit.top, 1);
    SelectClipRgn(dc, 0);
    DeleteObject(shape);
  }
  HGDIOBJ old_font = SelectObject(dc, font);
  UINT line = DT_SINGLELINE | DT_VCENTER;
  if (item->itemState & ODS_FOCUS) shadow_text(dc, L"\x25B6", (RECT){at(6), 0, at(22), box.bottom}, line, WHITE);
  shadow_text(dc, row->label, (RECT){at(26), 0, at(VALUE_X - 4), box.bottom}, line, WHITE);
  RECT value = {at(VALUE_X - 12), 0, width - at(10), box.bottom};
  int chosen = row_value(row->id);
  wchar_t text[64];
  if (row->kind == LIST || row->kind == PERCENT) {
    shadow_text(dc, L"\x25C0", value, line | DT_LEFT, SOFT);
    shadow_text(dc, L"\x25B6", value, line | DT_RIGHT, SOFT);
  }
  if (row->kind == LIST) {
    const Choice *list = row->id == FILTER ? filters : row->id == SCALE ? scales : languages;
    shadow_text(dc, list[chosen].label, value, line | DT_CENTER, WHITE);
  } else if (row->kind == PERCENT) {
    int most = row->id == SATURATION ? 200 : 100;
    RECT bar = {value.left + at(24), middle - at(4), value.right - at(72), middle + at(4)};
    HBRUSH back = CreateSolidBrush(RGB(20, 20, 70)), full = CreateSolidBrush(WHITE), edge = CreateSolidBrush(SOFT);
    FillRect(dc, &bar, back);
    RECT part = bar;
    part.right = part.left + (bar.right - bar.left) * chosen / most;
    FillRect(dc, &part, full);
    FrameRect(dc, &bar, edge);
    DeleteObject(back), DeleteObject(full), DeleteObject(edge);
    swprintf(text, 64, L"%d%%", chosen);
    shadow_text(dc, text, (RECT){value.right - at(68), 0, value.right - at(20), box.bottom}, line | DT_RIGHT, WHITE);
  } else if (row->kind == TOGGLE) {
    int half = (value.left + value.right) / 2;
    shadow_text(dc, L"On", (RECT){value.left, 0, half, box.bottom}, line | DT_CENTER, chosen ? WHITE : DIM);
    shadow_text(dc, L"Off", (RECT){half, 0, value.right, box.bottom}, line | DT_CENTER, chosen ? DIM : WHITE);
  } else {
    swprintf(text, 64, L"%d of %d active", chosen, MOD_COUNT);
    shadow_text(dc, text, (RECT){value.left, 0, value.right - at(24), box.bottom}, line | DT_RIGHT, WHITE);
    shadow_text(dc, L"\x25B6", value, line | DT_RIGHT, SOFT);
  }
  SelectObject(dc, old_font);
}

// A button is a small window of its own, gray while chosen.
static void draw_button(const DRAWITEMSTRUCT *item) {
  HDC dc = item->hDC;
  RECT box = item->rcItem;
  FillRect(dc, &box, GetStockObject(BLACK_BRUSH));
  int down = (item->itemState & ODS_SELECTED) != 0, off = (item->itemState & ODS_DISABLED) != 0;
  draw_window(dc, box, !off && (down || (item->itemState & ODS_FOCUS)));
  wchar_t label[64];
  GetWindowTextW(item->hwndItem, label, 64);
  HGDIOBJ old_font = SelectObject(dc, item->CtlID == PLAY ? big_font : font);
  if (down) OffsetRect(&box, 0, 1);
  shadow_text(dc, label, box, DT_SINGLELINE | DT_VCENTER | DT_CENTER, off ? DIM : WHITE);
  SelectObject(dc, old_font);
}

// What is new at the left, and what a click does at the right.
static void draw_notice(const DRAWITEMSTRUCT *item) {
  HDC dc = item->hDC;
  RECT box = item->rcItem;
  int off = (item->itemState & ODS_DISABLED) != 0;
  FillRect(dc, &box, GetStockObject(BLACK_BRUSH));
  draw_window(dc, box, !off && (item->itemState & (ODS_SELECTED | ODS_FOCUS)));
  wchar_t text[96];
  GetWindowTextW(item->hwndItem, text, 96);
  HGDIOBJ old_font = SelectObject(dc, font);
  InflateRect(&box, -at(16), 0);
  shadow_text(dc, text, box, DT_SINGLELINE | DT_VCENTER | DT_LEFT, off ? SOFT : WHITE);
  if (!off) shadow_text(dc, L"Update now  \x25B6", box, DT_SINGLELINE | DT_VCENTER | DT_RIGHT, RGB(255, 224, 120));
  SelectObject(dc, old_font);
}

static LRESULT draw_item(const DRAWITEMSTRUCT *item) { draw_button(item); return TRUE; }

// Where the last click was, to tell the left arrow from the rest; a key or a double click counts as one more click.
static int click_x = -1;

static LRESULT CALLBACK on_row_message(HWND control, UINT message, WPARAM first, LPARAM second, UINT_PTR id, DWORD_PTR data) {
  (void)id, (void)data;
  if (message == WM_LBUTTONDBLCLK) message = WM_LBUTTONDOWN;
  if (message == WM_LBUTTONDOWN) click_x = (short)LOWORD(second);
  if (message == WM_KEYDOWN) click_x = -1;
  if (message == WM_GETDLGCODE && second && ((MSG *)second)->message == WM_KEYDOWN && (first == VK_LEFT || first == VK_RIGHT || first == VK_RETURN))
    return first == VK_RETURN ? DLGC_WANTALLKEYS : DLGC_WANTARROWS;  // Enter acts on the line, and doesn't start the game.
  if (message == WM_KEYDOWN && !find_row(GetDlgCtrlID(control))) {  // The line of a new version.
    if (first == VK_RETURN) { SendMessageW(GetParent(control), WM_COMMAND, GetDlgCtrlID(control), (LPARAM)control); return 0; }
    return DefSubclassProc(control, message, first, second);
  }
  if (message == WM_KEYDOWN && first == VK_RETURN) { step(GetParent(control), GetDlgCtrlID(control), 1); return 0; }
  if (message == WM_KEYDOWN && (first == VK_LEFT || first == VK_RIGHT)) {
    int row = GetDlgCtrlID(control);
    if (find_row(row)->kind != ACTION) step(GetParent(control), row, first == VK_LEFT ? -1 : 1);
    return 0;
  }
  return DefSubclassProc(control, message, first, second);
}

static HWND add_button(HWND parent, const wchar_t *label, int x, int y, int width, int height, int id) {
  return add(parent, L"BUTTON", label, BS_OWNERDRAW | WS_TABSTOP, x, y, width, height, id);
}

// The DLC's stories: made with the game, or added later with Add DLC (from_wad.py with the DLC's WAD alone).
static int has_dlc(void) { return GetFileAttributesW(L"data\\nand\\title\\00010005\\77463445\\content\\title.tmd") != INVALID_FILE_ATTRIBUTES; }

static void fill(HWND window) {
  for (int i = 0; i < ROW_COUNT; i++) SetWindowSubclass(add_button(window, rows[i].label, 24, rows[i].y, WIDTH - 48, LINE, rows[i].id), on_row_message, 0, 0);
  if (has_dlc()) {
    add_button(window, L"Saves", 12, 484, 132, 48, SAVES);
    add_button(window, L"Controls", 152, 484, 132, 48, KEYS);
    add_button(window, L"\x25B6  Play", 292, 484, 176, 48, PLAY);
  } else {  // Without the DLC, a fourth button to add it.
    add_button(window, L"Saves", 12, 484, 100, 48, SAVES);
    add_button(window, L"Controls", 120, 484, 100, 48, KEYS);
    add_button(window, L"Add DLC...", 228, 484, 108, 48, ADD_DLC);
    add_button(window, L"\x25B6  Play", 344, 484, 124, 48, PLAY);
  }
  for (int id = NEW_VERSION; id <= NEW_TRANSLATION; id++) {
    HWND line = add_button(window, L"", 12, HEIGHT - 4, WIDTH - 24, NOTICE, id);
    ShowWindow(line, SW_HIDE);
    SetWindowSubclass(line, on_row_message, 0, 0);
  }
  SetFocus(GetDlgItem(window, PLAY));
}

static void paint_main(HWND window) {
  PAINTSTRUCT paint;
  HDC dc = BeginPaint(window, &paint);
  for (int i = 0; i < (int)(sizeof panels / sizeof *panels); i++) {
    RECT box = {at(12), at(panels[i].top), at(WIDTH - 12), at(panels[i].top + panels[i].height)};
    draw_window(dc, box, 0);
    if (panels[i].caption) {
      HGDIOBJ old = SelectObject(dc, caption_font);
      shadow_text(dc, panels[i].caption, (RECT){at(30), at(panels[i].top + 8), at(WIDTH - 30), at(panels[i].top + 28)}, DT_SINGLELINE, SOFT);
      SelectObject(dc, old);
    }
  }
  HGDIOBJ old = SelectObject(dc, font);
  shadow_text(dc, NAME, (RECT){at(12), at(12), at(WIDTH - 12), at(56)}, DT_SINGLELINE | DT_VCENTER | DT_CENTER, WHITE);
  SelectObject(dc, caption_font);
  shadow_text(dc, filters[row_value(FILTER)].note, (RECT){at(50), at(NOTE_Y), at(WIDTH - 34), at(NOTE_Y + 24)},
              DT_SINGLELINE | DT_VCENTER | DT_CENTER, SOFT);
  shadow_text(dc, L"F1 in the game: more options", (RECT){at(30), at(panels[2].top + 8), at(WIDTH - 30), at(panels[2].top + 28)},
              DT_SINGLELINE | DT_RIGHT, DIM);
  SelectObject(dc, old);
  EndPaint(window, &paint);
}

// The mods' own window: a list with a box for each, and below it what the chosen one does.
// Up and Down go from mod to mod: with the groups on, the list would stop on each group's name first.
static LRESULT CALLBACK on_list_message(HWND list, UINT message, WPARAM first, LPARAM second, UINT_PTR id, DWORD_PTR data) {
  (void)id, (void)data;
  if (message == WM_KEYDOWN && (first == VK_UP || first == VK_DOWN)) {
    int now = ListView_GetNextItem(list, -1, LVNI_FOCUSED), next = now + (first == VK_DOWN ? 1 : -1);
    if (now >= 0 && next >= 0 && next < MOD_COUNT) {
      ListView_SetItemState(list, -1, 0, LVIS_SELECTED | LVIS_FOCUSED);
      ListView_SetItemState(list, next, LVIS_SELECTED | LVIS_FOCUSED, LVIS_SELECTED | LVIS_FOCUSED);
      ListView_EnsureVisible(list, next, FALSE);
    }
    return 0;
  }
  return DefSubclassProc(list, message, first, second);
}

// The pictures of the bosses of the Challenge Dungeon of The Crystals aren't ours, so they don't come with the program, and setup\\tools\\boss_pictures.py
// takes them from the Final Fantasy Wiki and cuts them into mods\\bosses, with the Python of setup\\. The game reads them as it starts.
// By hand, with those of The Spriters Resource: the site only lets a browser download them, so the player presses Download in each page and meanwhile
// this window looks for them in the Downloads folder.
static int choose_files(HWND window, const wchar_t *kinds, const wchar_t *title);
static wchar_t *chosen_files(void);
#define RECORD_KEEPER L"https://www.spriters-resource.com/mobile/finalfantasyrecordkeeper/"
static const struct { const wchar_t *file, *name, *page; unsigned width, height; } boss_sheets[] = {
  {L"chaos", L"Chaos", RECORD_KEEPER L"asset/82675/", 256, 256},
  {L"emperor", L"The Emperor", RECORD_KEEPER L"asset/70556/", 128, 128},
  {L"cloud_of_darkness", L"Cloud of Darkness", RECORD_KEEPER L"asset/96737/", 256, 256},
  {L"neo_exdeath_1", L"Neo Exdeath", L"https://www.spriters-resource.com/snes/ff5/asset/5181/", 1128, 744},
  {L"long_arm", L"Statue of the Gods", RECORD_KEEPER L"asset/109463/", 512, 512},
  {L"kefka", L"Kefka", RECORD_KEEPER L"asset/109464/", 256, 256}};
enum { FETCH_PICTURES = 1000, OPEN_PAGES, CHOOSE_PICTURES, SHEETS = sizeof boss_sheets / sizeof *boss_sheets, MOST_TRIED = 64 };
static struct {
  wchar_t folder[MAX_PATH];
  ULONGLONG since, looked, tried[MOST_TRIED];  // Only what is downloaded after the window was first opened is looked at, and once.
  int count, page;  // The sheet whose page is open, or -1.
  HANDLE working;
} downloads = {.page = -1};

static int sheet_here(int i) {
  wchar_t path[MAX_PATH];
  swprintf(path, MAX_PATH, L"mods\\bosses\\%ls.ene", boss_sheets[i].file);
  return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

static void sheets_state(wchar_t *text, size_t size, const wchar_t *more) {
  int here = 0;
  wchar_t missing[256] = L"";
  for (int i = 0; i < SHEETS; i++) {
    if (sheet_here(i)) { here++; continue; }
    if (*missing) wcscat(missing, L", ");
    wcscat(missing, boss_sheets[i].name);
  }
  if (here == SHEETS) swprintf(text, size, L"All six pictures are installed.%ls", more);
  else if (downloads.page >= 0 && !sheet_here(downloads.page))
    swprintf(text, size, L"Now: %ls. Press Download in its page.\nInstalled: %d of %d. Missing: %ls.%ls", boss_sheets[downloads.page].name, here, SHEETS, missing, more);
  else swprintf(text, size, L"Installed: %d of %d. Missing: %ls.%ls", here, SHEETS, missing, more);
}

// The next missing sheet after the one whose page is open, going round, or -1.
static int next_sheet(void) {
  for (int i = 1; i <= SHEETS; i++) {
    int one = (downloads.page + i) % SHEETS;
    if (!sheet_here(one)) return one;
  }
  return -1;
}

static void open_next_page(HWND dialog) {
  downloads.page = next_sheet();
  if (downloads.page >= 0) ShellExecuteW(dialog, L"open", boss_sheets[downloads.page].page, 0, 0, SW_SHOWNORMAL);
}

// Whether it's a whole PNG with the size of one of the sheets. Which one it is, boss_pictures.py knows by its pixels.
static int may_be_sheet(const wchar_t *path) {
  HANDLE file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0);  // Not while the browser writes it.
  if (file == INVALID_HANDLE_VALUE) return 0;
  unsigned char head[24], end[8];
  DWORD got = 0, last = 0;
  int whole = ReadFile(file, head, sizeof head, &got, 0) && got == sizeof head && !memcmp(head, "\x89PNG\r\n\x1a\n", 8) &&
              SetFilePointer(file, -8, 0, FILE_END) != INVALID_SET_FILE_POINTER && ReadFile(file, end, sizeof end, &last, 0) && last == sizeof end &&
              !memcmp(end, "IEND", 4);
  CloseHandle(file);
  if (!whole) return 0;
  unsigned width = (unsigned)head[16] << 24 | head[17] << 16 | head[18] << 8 | head[19], height = (unsigned)head[20] << 24 | head[21] << 16 | head[22] << 8 | head[23];
  for (int i = 0; i < SHEETS; i++) if (width == boss_sheets[i].width && height == boss_sheets[i].height) return 1;
  return 0;
}

static ULONGLONG file_time(FILETIME t) { return (ULONGLONG)t.dwHighDateTime << 32 | t.dwLowDateTime; }

// Starts installing the first new picture there is, if any.
static void look_in_downloads(void) {
  wchar_t path[MAX_PATH * 2], command[MAX_PATH * 3];
  WIN32_FIND_DATAW one;
  swprintf(path, MAX_PATH * 2, L"%ls\\*.png", downloads.folder);
  HANDLE find = FindFirstFileW(path, &one);
  if (find == INVALID_HANDLE_VALUE) return;
  do {
    ULONGLONG made = file_time(one.ftCreationTime), written = file_time(one.ftLastWriteTime), mark = made ^ written * 31;
    if ((made > written ? made : written) < downloads.since) continue;
    for (const wchar_t *c = one.cFileName; *c; c++) mark = mark * 31 + *c;
    int seen = downloads.count == MOST_TRIED;
    for (int i = 0; i < downloads.count; i++) seen |= downloads.tried[i] == mark;
    swprintf(path, MAX_PATH * 2, L"%ls\\%ls", downloads.folder, one.cFileName);
    if (seen || !may_be_sheet(path)) continue;
    downloads.tried[downloads.count++] = mark;
    swprintf(command, MAX_PATH * 3, L"\"setup\\python\\python.exe\" -X utf8 setup\\tools\\boss_pictures.py --install mods\\bosses \"%ls\"", path);
    STARTUPINFOW start = {.cb = sizeof start};
    PROCESS_INFORMATION run;
    if (CreateProcessW(L"setup\\python\\python.exe", command, 0, 0, FALSE, CREATE_NO_WINDOW, 0, 0, &start, &run)) CloseHandle(run.hThread), downloads.working = run.hProcess;
    break;
  } while (FindNextFileW(find, &one));
  FindClose(find);
}

static HRESULT CALLBACK on_pictures_dialog(HWND dialog, UINT message, WPARAM first, LPARAM second, LONG_PTR data) {
  (void)second, (void)data;
  wchar_t text[512];
  if (message == TDN_TIMER && GetTickCount64() - downloads.looked >= 1000) {
    downloads.looked = GetTickCount64();
    if (downloads.working) {
      DWORD code = 1;
      if (WaitForSingleObject(downloads.working, 0) != WAIT_OBJECT_0) return S_OK;
      GetExitCodeProcess(downloads.working, &code);
      CloseHandle(downloads.working), downloads.working = 0;
      if (!code && downloads.page >= 0 && sheet_here(downloads.page)) open_next_page(dialog);
      sheets_state(text, 512, code ? L"\nThe last picture downloaded isn't one of the six." : L"");
      SendMessageW(dialog, TDM_SET_ELEMENT_TEXT, TDE_FOOTER, (LPARAM)text);
    }
    look_in_downloads();
    if (downloads.working) {
      sheets_state(text, 512, L"\nInstalling a picture...");
      SendMessageW(dialog, TDM_SET_ELEMENT_TEXT, TDE_FOOTER, (LPARAM)text);
    }
  }
  if (message != TDN_BUTTON_CLICKED || first != OPEN_PAGES) return S_OK;
  open_next_page(dialog);
  sheets_state(text, 512, L"");
  SendMessageW(dialog, TDM_SET_ELEMENT_TEXT, TDE_FOOTER, (LPARAM)text);
  return S_FALSE;  // The dialog stays.
}

static void add_pictures(HWND window) {
  int pressed = 0;
  downloads.page = -1;
  if (!downloads.since) {
    static const GUID known = {0x374DE290, 0x123F, 0x4565, {0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B}};  // FOLDERID_Downloads
    wchar_t *folder = 0;  // Not freed: it's asked once.
    FILETIME now;
    if (SHGetKnownFolderPath(&known, 0, 0, &folder) == S_OK && wcslen(folder) < MAX_PATH) wcscpy(downloads.folder, folder);
    GetSystemTimeAsFileTime(&now);
    downloads.since = file_time(now);
  }
  wchar_t state[512];
  sheets_state(state, 512, L"");
  const TASKDIALOG_BUTTON buttons[] = {
    {FETCH_PICTURES, L"Download the pictures\nThose missing, from the Final Fantasy Wiki. It takes a few seconds."},
    {OPEN_PAGES, L"By hand: open the next page\nOf The Spriters Resource. Press Download in it and keep this window open: once the picture is installed, the next page opens by itself. Press this again to skip one."},
    {CHOOSE_PICTURES, L"By hand: choose the pictures...\nThose of The Spriters Resource, if they were downloaded before, or to another folder."}};
  TASKDIALOGCONFIG ask = {.cbSize = sizeof ask, .hwndParent = window,
    .dwFlags = TDF_USE_COMMAND_LINKS | TDF_ALLOW_DIALOG_CANCELLATION | TDF_POSITION_RELATIVE_TO_WINDOW | (*downloads.folder ? TDF_CALLBACK_TIMER : 0),
    .dwCommonButtons = TDCBF_CLOSE_BUTTON, .pszWindowTitle = L"Boss pictures", .pszMainInstruction = L"Pictures for the five bosses",
    .pszContent = L"The bosses of the new Challenge Dungeon of The Crystals Part 3 have pictures of the game's own enemies. Theirs can't come with this "
                  L"program, but they can be downloaded. They belong to Square Enix.",
    .cButtons = 3, .pButtons = buttons, .nDefaultButton = FETCH_PICTURES, .pszFooter = state, .pfCallback = on_pictures_dialog, .cxWidth = 260};
  HRESULT shown = TaskDialogIndirect(&ask, &pressed, 0, 0);
  if (downloads.working) WaitForSingleObject(downloads.working, 30000), CloseHandle(downloads.working), downloads.working = 0;
  if (FAILED(shown) || (pressed != CHOOSE_PICTURES && pressed != FETCH_PICTURES)) return;
  if (pressed == CHOOSE_PICTURES && !choose_files(window, L"Pictures (*.png)\0*.png\0", L"Choose the pictures (several with Ctrl)")) return;

  static wchar_t command[34000];
  swprintf(command, sizeof command / sizeof *command, L"\"setup\\python\\python.exe\" -X utf8 setup\\tools\\boss_pictures.py %ls mods\\bosses%ls",
           pressed == FETCH_PICTURES ? L"--fetch" : L"--install", pressed == FETCH_PICTURES ? L"" : chosen_files());
  *chosen_files() = 0;
  SECURITY_ATTRIBUTES inherit = {sizeof inherit, 0, TRUE};
  HANDLE from = 0, to = 0;
  if (!CreatePipe(&from, &to, &inherit, 1 << 16)) { fail(window, L"The pictures couldn't be read."); return; }
  SetHandleInformation(from, HANDLE_FLAG_INHERIT, 0);
  STARTUPINFOW start = {.cb = sizeof start, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = to, .hStdError = to};
  PROCESS_INFORMATION made;
  int started = CreateProcessW(L"setup\\python\\python.exe", command, 0, 0, TRUE, CREATE_NO_WINDOW, 0, 0, &start, &made);
  CloseHandle(to);
  if (!started) { CloseHandle(from); fail(window, L"Can't start setup\\python\\python.exe. Was the whole folder extracted?"); return; }
  // A few seconds: the window goes on being drawn, but nothing in it can be pressed.
  HWND button = GetDlgItem(window, BOSS_PICTURES);
  char said[8192];
  DWORD length = 0, got, waiting, code = 1;
  EnableWindow(window, FALSE);
  SetWindowTextW(button, L"Working...");
  for (int over = 0;;) {
    while (PeekNamedPipe(from, 0, 0, 0, &waiting, 0) && waiting) {
      char some[512];
      if (!ReadFile(from, some, sizeof some, &got, 0)) break;
      if (got > sizeof said - 1 - length) got = (DWORD)sizeof said - 1 - length;
      memcpy(said + length, some, got), length += got;
    }
    if (over) break;
    MSG one;
    over = MsgWaitForMultipleObjects(1, &made.hProcess, FALSE, 100, QS_ALLINPUT) == WAIT_OBJECT_0;
    while (PeekMessageW(&one, 0, 0, 0, PM_REMOVE)) {
      if (one.message == WM_QUIT) { PostQuitMessage((int)one.wParam); break; }
      TranslateMessage(&one), DispatchMessageW(&one);
    }
  }
  GetExitCodeProcess(made.hProcess, &code);
  CloseHandle(made.hThread), CloseHandle(made.hProcess), CloseHandle(from);
  EnableWindow(window, TRUE);
  SetWindowTextW(button, L"Boss pictures...");
  SetFocus(button);
  static wchar_t text[sizeof said];
  said[length] = 0;
  MultiByteToWideChar(CP_UTF8, 0, said, -1, text, sizeof said);
  MessageBoxW(window, *text ? text : L"The pictures couldn't be read.", L"Boss pictures", MB_OK | (code ? MB_ICONWARNING : MB_ICONINFORMATION));
}

static const wchar_t *mod_note = L"";

static LRESULT CALLBACK on_mods_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  static int filling;
  HWND list = GetDlgItem(window, MOD_LIST);
  switch (message) {
  case WM_CREATE: {
    filling = 1;
    list = add(window, WC_LISTVIEWW, 0, LVS_REPORT | LVS_SINGLESEL | LVS_SHOWSELALWAYS | LVS_NOCOLUMNHEADER | WS_TABSTOP, 26, 26, 428, 340, MOD_LIST);
    SetWindowSubclass(list, on_list_message, 0, 0);
    ListView_SetExtendedListViewStyle(list, LVS_EX_CHECKBOXES | LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);
    ListView_SetBkColor(list, RGB(46, 46, 150));
    ListView_SetTextBkColor(list, RGB(46, 46, 150));
    ListView_SetTextColor(list, WHITE);
    LVCOLUMNW column = {.mask = LVCF_WIDTH, .cx = at(400)};
    SendMessageW(list, LVM_INSERTCOLUMNW, 0, (LPARAM)&column);
    ListView_EnableGroupView(list, TRUE);
    for (int i = 0, group = -1; i < MOD_COUNT; i++) {
      if (!i || wcscmp(mods[i].group, mods[i - 1].group)) {
        LVGROUP heading = {.cbSize = sizeof heading, .mask = LVGF_HEADER | LVGF_GROUPID, .pszHeader = (wchar_t *)mods[i].group, .iGroupId = ++group};
        ListView_InsertGroup(list, -1, &heading);
      }
      LVITEMW item = {.mask = LVIF_TEXT | LVIF_GROUPID, .iItem = i, .iGroupId = group, .pszText = (wchar_t *)mods[i].label};
      SendMessageW(list, LVM_INSERTITEMW, 0, (LPARAM)&item);
      ListView_SetCheckState(list, i, read_yes(mods[i].key, L"yes"));
    }
    add_button(window, L"Edit texts...", 12, 452, 140, 44, MOD_EDIT);
    add_button(window, L"Boss pictures...", 160, 452, 168, 44, BOSS_PICTURES);
    add_button(window, L"Close", 336, 452, 132, 44, IDCANCEL);
    filling = 0;
    ListView_SetItemState(list, 0, LVIS_SELECTED | LVIS_FOCUSED, LVIS_SELECTED | LVIS_FOCUSED);
    SetFocus(list);
    return 0;
  }
  case WM_PAINT: {
    PAINTSTRUCT paint;
    HDC dc = BeginPaint(window, &paint);
    draw_window(dc, (RECT){at(12), at(12), at(WIDTH - 12), at(440)}, 0);
    HGDIOBJ old = SelectObject(dc, caption_font);
    shadow_text(dc, mod_note, (RECT){at(28), at(374), at(WIDTH - 28), at(432)}, DT_WORDBREAK, WHITE);
    SelectObject(dc, old);
    EndPaint(window, &paint);
    return 0;
  }
  case WM_DRAWITEM: return draw_item((const DRAWITEMSTRUCT *)second);
  case WM_NOTIFY: {
    NMLVCUSTOMDRAW *draw = (NMLVCUSTOMDRAW *)second;
    if (draw->nmcd.hdr.idFrom == MOD_LIST && draw->nmcd.hdr.code == NM_CUSTOMDRAW) {  // The group names and the chosen line, in the game's colors.
      if (draw->nmcd.dwDrawStage == CDDS_PREPAINT && draw->dwItemType == LVCDI_GROUP) {
        RECT box = draw->rcText;
        HBRUSH back = CreateSolidBrush(RGB(46, 46, 150));
        FillRect(draw->nmcd.hdc, &box, back);
        DeleteObject(back);
        wchar_t name[64] = L"";
        LVGROUP group = {.cbSize = sizeof group, .mask = LVGF_HEADER, .pszHeader = name, .cchHeader = 64};
        ListView_GetGroupInfo(list, (int)draw->nmcd.dwItemSpec, &group);
        HGDIOBJ old = SelectObject(draw->nmcd.hdc, caption_font);
        box.left += at(6);
        shadow_text(draw->nmcd.hdc, name, box, DT_SINGLELINE | DT_VCENTER, SOFT);
        SelectObject(draw->nmcd.hdc, old);
        return CDRF_SKIPDEFAULT;
      }
      if (draw->nmcd.dwDrawStage == CDDS_PREPAINT) return CDRF_NOTIFYITEMDRAW;
      if (draw->nmcd.dwDrawStage == CDDS_ITEMPREPAINT) {
        int lit = ListView_GetItemState(list, (int)draw->nmcd.dwItemSpec, LVIS_SELECTED) != 0;
        draw->nmcd.uItemState &= ~(UINT)(CDIS_SELECTED | CDIS_FOCUS | CDIS_HOT);
        draw->clrText = WHITE;
        draw->clrTextBk = lit ? RGB(104, 108, 140) : RGB(46, 46, 150);
        return CDRF_NEWFONT;
      }
      return CDRF_DODEFAULT;
    }
    const NMLISTVIEW *change = (const NMLISTVIEW *)second;
    if (filling || change->hdr.idFrom != MOD_LIST || change->hdr.code != LVN_ITEMCHANGED || change->iItem < 0 || change->iItem >= MOD_COUNT) return 0;
    const Mod *mod = &mods[change->iItem];
    if (change->uNewState & LVIS_SELECTED) {
      mod_note = mod->note;
      RECT note = {at(24), at(370), at(WIDTH - 24), at(436)};
      InvalidateRect(window, &note, TRUE);
      EnableWindow(GetDlgItem(window, MOD_EDIT), mod->file != 0);
    }
    if ((change->uNewState ^ change->uOldState) & LVIS_STATEIMAGEMASK) keep(window, mod->key, ListView_GetCheckState(list, change->iItem) ? L"yes" : L"no");
    return 0;
  }
  case WM_COMMAND:
    if (LOWORD(first) == IDCANCEL) SendMessageW(window, WM_CLOSE, 0, 0);
    if (LOWORD(first) == BOSS_PICTURES) add_pictures(window);
    if (LOWORD(first) == MOD_EDIT) {
      int chosen = ListView_GetNextItem(list, -1, LVNI_SELECTED);
      if (chosen >= 0 && mods[chosen].file) {  // The one of the language in use, such as spells.french.txt, if there is one.
        wchar_t own[MAX_PATH];
        swprintf(own, MAX_PATH, L"%.*ls.%ls.txt", (int)wcslen(mods[chosen].file) - 4, mods[chosen].file, languages[read_language()].word);
        ShellExecuteW(window, L"open", L"notepad.exe", GetFileAttributesW(own) != INVALID_FILE_ATTRIBUTES ? own : mods[chosen].file, 0, SW_SHOWNORMAL);
      }
    }
    return 0;
  case WM_CLOSE: {  // The main window comes back first, so another program's doesn't get in front.
    HWND owner = GetWindow(window, GW_OWNER);
    EnableWindow(owner, TRUE);
    InvalidateRect(GetDlgItem(owner, MODS), 0, FALSE);
    DestroyWindow(window);
    SetFocus(GetDlgItem(owner, MODS));
    return 0;
  }
  }
  return DefWindowProcW(window, message, first, second);
}

static HWND mods_window;

static void open_mods(HWND owner) {
  WNDCLASSW kind = {.lpfnWndProc = on_mods_message, .hInstance = GetModuleHandleW(0), .hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW),
                    .hbrBackground = GetStockObject(BLACK_BRUSH), .lpszClassName = L"ff4tay-mods"};
  RegisterClassW(&kind);  // Fails harmlessly the second time.
  DWORD style = WS_POPUP | WS_CAPTION | WS_SYSMENU | WS_CLIPCHILDREN;
  RECT size = {0, 0, at(WIDTH), at(508)}, over;
  AdjustWindowRect(&size, style, FALSE);
  GetWindowRect(owner, &over);
  EnableWindow(owner, FALSE);
  mods_window = CreateWindowExW(WS_EX_DLGMODALFRAME, kind.lpszClassName, L"Mods", style, over.left + at(24), over.top + at(40),
                                size.right - size.left, size.bottom - size.top, owner, 0, kind.hInstance, 0);
  if (!mods_window) { EnableWindow(owner, TRUE); return; }
  ShowWindow(mods_window, SW_SHOW);
}

// New versions: setup\tools\update.py looks at the GitHub releases while the window is open, and if there is one a line at the bottom of the
// window says so; nothing is asked until it's clicked. It's downloaded and made in the update folder, in the setup window; then the launcher closes, update.py puts it in place and opens the launcher again.
// Only what public_kit.py makes has a version.
enum { UPDATE_NOW = 1000, UPDATE_NEWS };
#define RELEASE L"https://github.com/ff4tay-pixel/ff4tay-recomp/releases/tag/"
static wchar_t update_version[32];
static volatile LONG update_known, translation_known;  // Set by the threads that look, once the rest is written.
static int update_size, updating;  // The main window closes to update, and comes back if it couldn't be done.

static DWORD WINAPI look_for_update(void *window) {
  wchar_t command[] = L"\"setup\\python\\python.exe\" -X utf8 setup\\tools\\update.py check --game .";
  SECURITY_ATTRIBUTES inherit = {sizeof inherit, 0, TRUE};
  HANDLE from, to;
  if (!CreatePipe(&from, &to, &inherit, 0)) return 0;
  SetHandleInformation(from, HANDLE_FLAG_INHERIT, 0);
  STARTUPINFOW start = {.cb = sizeof start, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = to, .hStdError = to};
  PROCESS_INFORMATION run;
  int started = CreateProcessW(L"setup\\python\\python.exe", command, 0, 0, TRUE, CREATE_NO_WINDOW, 0, 0, &start, &run);
  CloseHandle(to);
  if (started) {
    char said[512], version[32];
    DWORD length = 0, got;
    while (length < sizeof said - 1 && ReadFile(from, said + length, sizeof said - 1 - length, &got, 0) && got) length += got;
    said[length] = 0;
    CloseHandle(run.hThread), CloseHandle(run.hProcess);
    if (sscanf(said, "new %31s %d", version, &update_size) == 2) {
      MultiByteToWideChar(CP_UTF8, 0, version, -1, update_version, 32);
      InterlockedExchange(&update_known, 1);
      PostMessageW(window, UPDATE_FOUND, 0, 0);
    }
  }
  CloseHandle(from);
  return 0;
}

static void start_thread(LPTHREAD_START_ROUTINE work, HWND window) {
  HANDLE thread = CreateThread(0, 0, work, window, 0, 0);
  if (thread) CloseHandle(thread);
}

static void start_looking(HWND window) {
  static int looked;
  look_for_translation(window);
  if (looked || !read_yes(L"check_updates", L"yes") || GetFileAttributesW(L"setup\\version.json") == INVALID_FILE_ATTRIBUTES) return;
  looked = 1;
  start_thread(look_for_update, window);
}

// The same for the translation in use: the newest commit of its repository is read once, and compared with the version.txt of the one here.
static char translation_latest[64];
static int translating = -1;  // The language being downloaded, or -1.

static DWORD WINAPI read_latest(void *window) {
  if (latest_version(translation_latest)) {
    InterlockedExchange(&translation_known, 1);
    PostMessageW(window, TRANSLATION_FOUND, 0, 0);
  }
  return 0;
}

static void look_for_translation(HWND window) {
  static int looked;
  const wchar_t *word = languages[read_language()].word;
  if (looked || !translatable(word) || !translation_here(word) || !read_yes(L"check_updates", L"yes")) return;
  looked = 1;
  start_thread(read_latest, window);
}

static DWORD WINAPI fetch_translation(void *window) {
  PostMessageW(window, TRANSLATION_END, download_translation(languages[translating].word, translation_latest, window), 0);
  return 0;
}

static int translation_is_old(void) {
  const wchar_t *word = languages[read_language()].word;
  char mine[64];
  if (!translation_known || !translatable(word) || !translation_here(word)) return 0;
  read_stamp(word, mine);
  return strcmp(mine, translation_latest) != 0;
}

static int update_offered(void) {
  wchar_t skipped[32];
  if (!update_known) return 0;
  GetPrivateProfileStringW(L"settings", L"skip_update", L"", skipped, 32, options_file);
  return wcscmp(skipped, update_version) != 0;
}

// Shows the lines there is something to say in, below the buttons, and makes the window as long as they need.
static void show_notices(HWND window) {
  static const wchar_t *const names[] = {L"English", L"French", L"Spanish", L"Portuguese"};
  wchar_t text[96];
  int shown[2] = {update_offered(), translating >= 0 || translation_is_old()}, height = HEIGHT;
  if (IsIconic(window)) return;  // WM_SIZE calls again.
  if (shown[0]) {
    swprintf(text, 96, L"Version %ls available", update_version + (*update_version == L'v'));
    SetDlgItemTextW(window, NEW_VERSION, text);
  }
  if (shown[1] && translating < 0) {
    swprintf(text, 96, L"New %ls translation available", names[read_language()]);
    SetDlgItemTextW(window, NEW_TRANSLATION, text);
  }
  for (int i = 0; i < 2; i++) {
    HWND line = GetDlgItem(window, NEW_VERSION + i);
    if (!shown[i] && GetFocus() == line) SetFocus(GetDlgItem(window, PLAY));
    if (!shown[i] && chosen_line == line) chosen_line = 0;
    if (shown[i]) SetWindowPos(line, 0, at(12), at(height - 4), 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE), height += NOTICE + 8;
    ShowWindow(line, shown[i] ? SW_SHOWNA : SW_HIDE);
    InvalidateRect(line, 0, FALSE);
  }
  RECT inside, all;
  GetClientRect(window, &inside), GetWindowRect(window, &all);
  if (inside.bottom == at(height)) return;
  all.bottom += at(height) - inside.bottom;
  MONITORINFO screen = {.cbSize = sizeof screen};
  if (GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &screen) && all.bottom > screen.rcWork.bottom && inside.bottom < at(height)) {
    int up = all.bottom - screen.rcWork.bottom, most = all.top - screen.rcWork.top;
    OffsetRect(&all, 0, -(up < most ? up : most > 0 ? most : 0));
  }
  SetWindowPos(window, 0, all.left, all.top, all.right - all.left, all.bottom - all.top, SWP_NOZORDER | SWP_NOACTIVATE);
}

static void update_translation(HWND window) {
  if (translating >= 0 || !translation_is_old()) return;
  translating = read_language();
  SetDlgItemTextW(window, NEW_TRANSLATION, L"Downloading the translation...");
  SetFocus(GetDlgItem(window, LANGUAGE));
  EnableWindow(GetDlgItem(window, NEW_TRANSLATION), FALSE);
  EnableWindow(GetDlgItem(window, PLAY), FALSE);  // Only some seconds, and the game starts with the new one.
  HANDLE thread = CreateThread(0, 0, fetch_translation, window, 0, 0);
  if (thread) CloseHandle(thread);
  else PostMessageW(window, TRANSLATION_END, 0, 0);
}

static void end_translation(HWND window, int worked) {
  const wchar_t *word = languages[translating].word;
  if (!worked) fail(window, L"The translation couldn't be downloaded. Is there an Internet connection? The one you have is as it was.");
  else place_translation(window, word);
  translating = -1;
  EnableWindow(GetDlgItem(window, NEW_TRANSLATION), TRUE);
  EnableWindow(GetDlgItem(window, PLAY), TRUE);
  SetFocus(GetDlgItem(window, PLAY));
  show_notices(window);
}

static HRESULT CALLBACK on_update_dialog(HWND dialog, UINT message, WPARAM first, LPARAM second, LONG_PTR data) {
  (void)second, (void)data;
  if (message != TDN_BUTTON_CLICKED || first != UPDATE_NEWS) return S_OK;
  wchar_t page[256];
  swprintf(page, 256, RELEASE L"%ls", update_version);
  ShellExecuteW(dialog, L"open", page, 0, 0, SW_SHOWNORMAL);
  return S_FALSE;  // It stays open.
}

static int offer_update(HWND window) {
  wchar_t title[64], now[256];
  swprintf(title, 64, L"There is a new version: %ls", update_version);
  swprintf(now, 256, L"Update now\nDownloads %d MB from GitHub and makes the game again, without the WAD. It takes a few minutes.", update_size);
  const TASKDIALOG_BUTTON buttons[] = {{UPDATE_NOW, now}, {UPDATE_NEWS, L"See what's new\nOpens its page on GitHub."}, {IDCANCEL, L"Not now"}};
  TASKDIALOGCONFIG ask = {.cbSize = sizeof ask, .hwndParent = window, .pszWindowTitle = NAME, .pszMainInstruction = title,
    .dwFlags = TDF_USE_COMMAND_LINKS | TDF_ALLOW_DIALOG_CANCELLATION | TDF_POSITION_RELATIVE_TO_WINDOW,
    .pszContent = L"Your saves, settings and edited texts are kept. The version you have now stays in update\\old.",
    .pButtons = buttons, .cButtons = 3, .nDefaultButton = UPDATE_NOW, .pszVerificationText = L"Don't show this version again", .pfCallback = on_update_dialog};
  int pressed = 0;
  BOOL never = FALSE;
  if (TaskDialogIndirect(&ask, &pressed, 0, &never) != S_OK) return 0;
  if (pressed == UPDATE_NOW) return 1;
  if (never) keep(window, L"skip_update", update_version);
  return 0;
}

// What the last update said, once.
static void show_update_result(void) {
  char said[1024] = "";
  wchar_t text[1024];
  FILE *file = _wfopen(L"update\\result.txt", L"r");
  if (!file) return;
  said[fread(said, 1, sizeof said - 1, file)] = 0;
  fclose(file);
  DeleteFileW(L"update\\result.txt");
  char *rest = strchr(said, '\n');
  if (!rest) return;
  MultiByteToWideChar(CP_UTF8, 0, rest + 1, -1, text, 1024);
  MessageBoxW(0, text, NAME, MB_SETFOREGROUND | (strncmp(said, "ok", 2) ? MB_ICONWARNING : MB_ICONINFORMATION));
}

// update\run holds the new version's update.py and a Python of its own, as the folders of the program are moved.
static int run_updater(const wchar_t *action, int wait) {
  wchar_t command[256];
  swprintf(command, 256, L"\"update\\run\\python\\python.exe\" -X utf8 update\\run\\update.py %ls --game . --wait %lu", action, GetCurrentProcessId());
  STARTUPINFOW start = {.cb = sizeof start};
  PROCESS_INFORMATION run;
  if (!CreateProcessW(L"update\\run\\python\\python.exe", command, 0, 0, FALSE, CREATE_NO_WINDOW, 0, 0, &start, &run)) return 0;
  if (wait) WaitForSingleObject(run.hProcess, INFINITE);
  CloseHandle(run.hThread), CloseHandle(run.hProcess);
  return 1;
}

static int adding_dlc;  // The main window closes, the DLC is added in the setup window, and the main window comes back.
static int choose_dlc(HWND window);

static LRESULT CALLBACK on_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  int id = LOWORD(first);
  switch (message) {
  case WM_CREATE: fill(window), start_looking(window); return 0;
  case UPDATE_FOUND:
  case TRANSLATION_FOUND: show_notices(window); return 0;
  case TRANSLATION_STEP: {
    wchar_t text[96];
    swprintf(text, 96, L"Downloading the translation...  %d of %d", (int)first, TRANSLATION_FILES);
    SetDlgItemTextW(window, NEW_TRANSLATION, text);
    InvalidateRect(GetDlgItem(window, NEW_TRANSLATION), 0, FALSE);
    return 0;
  }
  case TRANSLATION_END: end_translation(window, (int)first); return 0;
  case WM_SIZE:
    if (first == SIZE_RESTORED && GetDlgItem(window, NEW_TRANSLATION)) show_notices(window);
    return 0;
  case WM_PAINT: paint_main(window); return 0;
  case WM_ACTIVATE:  // The chosen line is kept while another window is in front.
    if (LOWORD(first) == WA_INACTIVE) { HWND had = GetFocus(); if (had && IsChild(window, had)) chosen_line = had; }
    else SetFocus(chosen_line && IsWindow(chosen_line) ? chosen_line : GetDlgItem(window, PLAY));
    return 0;
  case WM_SETFOCUS: SetFocus(chosen_line && IsWindow(chosen_line) ? chosen_line : GetDlgItem(window, PLAY)); return 0;
  case WM_DRAWITEM: {
    const DRAWITEMSTRUCT *item = (const DRAWITEMSTRUCT *)second;
    if (find_row((int)item->CtlID)) draw_row(item);
    else if (item->CtlID == NEW_VERSION || item->CtlID == NEW_TRANSLATION) draw_notice(item);
    else draw_button(item);
    return TRUE;
  }
  case WM_DESTROY: PostQuitMessage(0); return 0;
  case WM_COMMAND: {
    const Row *row = find_row(id);
    if (row && HIWORD(first) == BN_CLICKED) {  // The left arrow goes back; the rest of the line, Enter and Space go on.
      step(window, id, row->kind != ACTION && click_x >= 0 && click_x < at(VALUE_X + 20) && click_x > at(VALUE_X - 20) ? -1 : 1);
      click_x = -1;
    } else if (id == SAVES) ShellExecuteW(window, L"open", L"saves", 0, 0, SW_SHOWNORMAL);
    else if (id == KEYS) ShellExecuteW(window, L"open", L"notepad.exe", L"controllers.ini", 0, SW_SHOWNORMAL);
    else if (id == NEW_TRANSLATION) update_translation(window);
    else if (translating >= 0 && (id == PLAY || id == NEW_VERSION || id == ADD_DLC)) return 0;  // Until it's here.
    else if (id == NEW_VERSION) {
      if (offer_update(window)) updating = 1, DestroyWindow(window);
      else show_notices(window);
    } else if (id == PLAY) { if (!play(window)) DestroyWindow(window); }
    else if (id == ADD_DLC && choose_dlc(window)) adding_dlc = 1, DestroyWindow(window);
    else if (id == IDCANCEL) DestroyWindow(window);
    return 0;
  }
  }
  return DefWindowProcW(window, message, first, second);
}

// The first start: the folder comes without the game, and the player's own WAD makes it (setup\tools\from_wad.py, with the
// Python and the compiler in setup\). Its messages go to setup-log.txt. Also with --setup, or with WADs dropped on the program.
enum { SETUP_TEXT = 200, SETUP_BAR, SETUP_CHOOSE, SETUP_LINE = WM_APP, SETUP_END, SETUP_BEGIN, NEEDS_KEY = 3, SETUP_LIMIT = 32000 };
static wchar_t setup_wads[SETUP_LIMIT], setup_key[MAX_PATH * 2], setup_problem[1024];
static HANDLE setup_job;
static int setup_worked, update_made;

static int present(const wchar_t *path) { return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES; }
static int ready(void) { return present(L"bin\\title.dll") && present(L"data\\nand") && present(L"data\\disc\\sys\\main.dol"); }

static void add_wad(const wchar_t *folder, const wchar_t *name) {
  size_t used = wcslen(setup_wads), length = wcslen(folder);
  const wchar_t *between = length && folder[length - 1] != L'\\' ? L"\\" : L"";
  if (used + length + wcslen(name) + 8 < SETUP_LIMIT) swprintf(setup_wads + used, SETUP_LIMIT - used, L" \"%ls%ls%ls\"", folder, between, name);
}

static wchar_t *chosen_files(void) { return setup_wads; }

static int choose_files(HWND window, const wchar_t *kinds, const wchar_t *title) {
  static wchar_t chosen[SETUP_LIMIT];
  *chosen = 0;
  OPENFILENAMEW ask = {.lStructSize = sizeof ask, .hwndOwner = window, .lpstrFilter = kinds, .lpstrFile = chosen, .nMaxFile = SETUP_LIMIT,
                       .lpstrTitle = title, .Flags = OFN_ALLOWMULTISELECT | OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_FILEMUSTEXIST | OFN_HIDEREADONLY};
  if (!GetOpenFileNameW(&ask)) return 0;
  *setup_wads = 0;
  const wchar_t *name = chosen + wcslen(chosen) + 1;
  if (!*name) add_wad(L"", chosen);  // Only one: its whole path. Otherwise the folder and then each name.
  for (; *name; name += wcslen(name) + 1) add_wad(chosen, name);
  return 1;
}

static int choose_wads(HWND window) { return choose_files(window, L"Wii titles (*.wad)\0*.wad\0", L"Choose the game's WAD (and the DLC's, with Ctrl)"); }

static int choose_dlc(HWND window) {
  static wchar_t chosen[MAX_PATH * 4];
  *chosen = 0;
  OPENFILENAMEW ask = {.lStructSize = sizeof ask, .hwndOwner = window, .lpstrFilter = L"Wii titles (*.wad)\0*.wad\0", .lpstrFile = chosen, .nMaxFile = MAX_PATH * 4,
                       .lpstrTitle = L"Choose the DLC's WAD", .Flags = OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_FILEMUSTEXIST | OFN_HIDEREADONLY};
  if (!GetOpenFileNameW(&ask)) return 0;
  *setup_wads = 0;
  add_wad(L"", chosen);
  return 1;
}

static int choose_key(HWND window) {
  int answer = MessageBoxW(window, L"The WAD is encrypted, and the Wii's common key wasn't found on this computer.\n\n"
                           L"Yes: read it from Dolphin's source on GitHub (needs the Internet; it isn't saved).\n"
                           L"No: choose your own common-key.bin (16 bytes) or the keys.bin that BootMii makes. Next time, if it's beside the WAD it's found by itself.",
                           NAME, MB_YESNOCANCEL | MB_ICONQUESTION);
  if (answer == IDCANCEL) return 0;
  if (answer == IDYES) { wcscpy(setup_key, L"dolphin"); return 1; }
  OPENFILENAMEW ask = {.lStructSize = sizeof ask, .hwndOwner = window, .lpstrFilter = L"Keys (*.bin)\0*.bin\0", .lpstrFile = setup_key, .nMaxFile = MAX_PATH * 2,
                       .lpstrTitle = L"Choose the common key", .Flags = OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_FILEMUSTEXIST | OFN_HIDEREADONLY};
  *setup_key = 0;
  return GetOpenFileNameW(&ask);
}

static DWORD WINAPI run_setup(void *given) {
  HWND window = given;
  static wchar_t command[SETUP_LIMIT + 2048];
  swprintf(command, sizeof command / sizeof *command, L"\"setup\\python\\python.exe\" -X utf8 -u setup\\tools\\from_wad.py --replace --game .%ls%ls%ls%ls",
           *setup_key ? L" --key \"" : L"", setup_key, *setup_key ? L"\"" : L"", setup_wads);
  if (updating) wcscpy(command, L"\"setup\\python\\python.exe\" -X utf8 -u setup\\tools\\update.py prepare --game .");
  SECURITY_ATTRIBUTES inherit = {sizeof inherit, 0, TRUE};
  HANDLE from = 0, to = 0;
  DWORD code = 1;
  wcscpy(setup_problem, L"Can't start setup\\python\\python.exe. Was the whole folder extracted?");
  if (!CreatePipe(&from, &to, &inherit, 0)) goto end;
  SetHandleInformation(from, HANDLE_FLAG_INHERIT, 0);
  STARTUPINFOW start = {.cb = sizeof start, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = to, .hStdError = to};
  PROCESS_INFORMATION made;
  int started = CreateProcessW(L"setup\\python\\python.exe", command, 0, 0, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED, 0, 0, &start, &made);
  CloseHandle(to);
  if (!started) { CloseHandle(from); goto end; }
  AssignProcessToJobObject(setup_job, made.hProcess);  // So the compilers end with the window.
  ResumeThread(made.hThread);
  FILE *log = _wfopen(L"setup-log.txt", L"wb");
  char line[1000], byte;
  int length = 0;
  DWORD got;
  *setup_problem = 0;
  while (ReadFile(from, &byte, 1, &got, 0) && got) {
    if (log) fputc(byte, log);
    if (byte != '\r' && byte != '\n') { if (length < (int)sizeof line - 1) line[length++] = byte; continue; }
    line[length] = 0;
    if (length) {
      wchar_t *text = calloc(sizeof line, sizeof *text);
      if (text) {
        MultiByteToWideChar(CP_UTF8, 0, line, -1, text, sizeof line);
        if (!wcsncmp(text, L"stop: ", 6)) swprintf(setup_problem, 1024, L"%ls", text + 6);
        if (!PostMessageW(window, SETUP_LINE, 0, (LPARAM)text)) free(text);
      }
    }
    length = 0;
  }
  if (log) fclose(log);
  WaitForSingleObject(made.hProcess, INFINITE);
  GetExitCodeProcess(made.hProcess, &code);
  CloseHandle(made.hThread), CloseHandle(made.hProcess), CloseHandle(from);
end:
  PostMessageW(window, SETUP_END, code, 0);
  return 0;
}

// A transparent text has to have what's behind it drawn again when it changes.
static void set_setup_text(HWND window, const wchar_t *text) {
  HWND label = GetDlgItem(window, SETUP_TEXT);
  RECT place;
  SetWindowTextW(label, text);
  GetWindowRect(label, &place);
  MapWindowPoints(0, window, (POINT *)&place, 2);
  RedrawWindow(window, &place, 0, RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW);
}

static LRESULT CALLBACK on_setup_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  static int working;
  static const wchar_t first_welcome[] = L"To play you need your own copy of the game: its WAD, American version (WF4E).\n\n"
                                         L"If you also have the DLC's WAD, choose both at once, holding Ctrl.\n\nThe game is made from it here, only this time. It takes a few minutes.";
  const wchar_t *welcome = updating ? L"Getting the new version..." : adding_dlc ? L"Adding the DLC's stories from its WAD (American version, wF4E). Your saves and settings stay as they are." : first_welcome;
  switch (message) {
  case WM_CREATE:
    working = 0;
    add(window, L"STATIC", welcome, SS_NOPREFIX, 30, 74, 400, 156, SETUP_TEXT);
    HWND bar = add(window, PROGRESS_CLASSW, 0, 0, 30, 238, 400, 14, SETUP_BAR);
    SetWindowTheme(bar, L"", L"");  // Without the theme it takes the colors of the game's windows.
    SendMessageW(bar, PBM_SETBARCOLOR, 0, WHITE);
    SendMessageW(bar, PBM_SETBKCOLOR, 0, RGB(20, 20, 70));
    add_button(window, updating ? L"Updating..." : L"Choose the WAD...", 12, 284, WIDTH - 44, 48, SETUP_CHOOSE);
    SetFocus(GetDlgItem(window, SETUP_CHOOSE));
    if (*setup_wads || updating) PostMessageW(window, SETUP_BEGIN, 0, 0);
    return 0;
  case WM_PAINT: {
    PAINTSTRUCT paint;
    RECT all;
    HDC dc = BeginPaint(window, &paint);
    GetClientRect(window, &all);
    draw_window(dc, (RECT){at(12), at(12), all.right - at(12), at(56)}, 0);
    draw_window(dc, (RECT){at(12), at(64), all.right - at(12), at(272)}, 0);
    HGDIOBJ old = SelectObject(dc, font);
    shadow_text(dc, NAME, (RECT){at(12), at(12), all.right - at(12), at(56)}, DT_SINGLELINE | DT_VCENTER | DT_CENTER, WHITE);
    SelectObject(dc, old);
    EndPaint(window, &paint);
    return 0;
  }
  case SETUP_BEGIN: {
    working = 1;
    EnableWindow(GetDlgItem(window, SETUP_CHOOSE), FALSE);
    set_setup_text(window, updating ? welcome : L"Reading the WAD...");
    SendDlgItemMessageW(window, SETUP_BAR, PBM_SETPOS, 0, 0);
    HANDLE thread = CreateThread(0, 0, run_setup, window, 0, 0);
    if (thread) CloseHandle(thread);
    else PostMessageW(window, SETUP_END, 1, 0);
    return 0;
  }
  case SETUP_LINE: {
    wchar_t *text = (wchar_t *)second;
    int done, all;
    if (swscanf(text, L" compiled %d of %d", &done, &all) == 2 || swscanf(text, L"downloaded %d of %d", &done, &all) == 2) {
      SendDlgItemMessageW(window, SETUP_BAR, PBM_SETRANGE32, 0, all);
      SendDlgItemMessageW(window, SETUP_BAR, PBM_SETPOS, (WPARAM)done, 0);
    } else if (wcsncmp(text, L"stop: ", 6)) set_setup_text(window, text);
    free(text);
    return 0;
  }
  case SETUP_END:
    working = 0;
    if (updating) {
      wchar_t why[1200];
      swprintf(why, 1200, L"The update couldn't be made. The version you have is as it was.\n\n%ls\n\nThe details are in setup-log.txt.",
               *setup_problem ? setup_problem : L"It stopped without saying why.");
      if (first) fail(window, why);
      else update_made = 1;
      DestroyWindow(window);
      return 0;
    }
    if (!first && ready()) { setup_worked = 1, DestroyWindow(window); return 0; }
    EnableWindow(GetDlgItem(window, SETUP_CHOOSE), TRUE);
    set_setup_text(window, welcome);
    SendDlgItemMessageW(window, SETUP_BAR, PBM_SETPOS, 0, 0);
    if (first == NEEDS_KEY) { if (choose_key(window)) PostMessageW(window, SETUP_BEGIN, 0, 0); return 0; }
    *setup_key = 0;
    wchar_t text[1200];
    swprintf(text, 1200, L"The game couldn't be made.\n\n%ls\n\nThe details are in setup-log.txt.", *setup_problem ? setup_problem : L"It stopped without saying why.");
    fail(window, text);
    return 0;
  case WM_CTLCOLORSTATIC:  // The text is drawn over the window's gradient.
    SetBkMode((HDC)first, TRANSPARENT);
    SetTextColor((HDC)first, WHITE);
    return (LRESULT)GetStockObject(NULL_BRUSH);
  case WM_DRAWITEM: return draw_item((const DRAWITEMSTRUCT *)second);
  case WM_COMMAND:
    if (LOWORD(first) == SETUP_CHOOSE && !working && choose_wads(window)) PostMessageW(window, SETUP_BEGIN, 0, 0);
    if (LOWORD(first) == IDCANCEL) SendMessageW(window, WM_CLOSE, 0, 0);
    return 0;
  case WM_CLOSE:
    if (working && MessageBoxW(window, updating ? L"Stop the update? The version you have stays as it is." : L"Stop making the game?", NAME, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
    DestroyWindow(window);
    return 0;
  }
  return DefWindowProcW(window, message, first, second);
}

// Returns 1 if the game can be played.
static int setup(HINSTANCE instance) {
  if (!present(L"setup\\tools\\from_wad.py")) return !fail(0, L"The game isn't here, nor what makes it (the setup folder). Extract the whole download again.");
  JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits = {.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE};
  setup_job = CreateJobObjectW(0, 0);
  SetInformationJobObject(setup_job, JobObjectExtendedLimitInformation, &limits, sizeof limits);
  WNDCLASSW kind = {.lpfnWndProc = on_setup_message, .hInstance = instance, .hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW),
                    .hbrBackground = GetStockObject(BLACK_BRUSH), .lpszClassName = L"ff4tay-setup", .hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION)};
  RegisterClassW(&kind);
  DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
  RECT size = {0, 0, at(WIDTH - 20), at(344)};
  AdjustWindowRect(&size, style, FALSE);
  int width = size.right - size.left, height = size.bottom - size.top;
  HWND window = CreateWindowExW(0, kind.lpszClassName, NAME, style, (GetSystemMetrics(SM_CXSCREEN) - width) / 2,
                                (GetSystemMetrics(SM_CYSCREEN) - height) / 2, width, height, 0, 0, instance, 0);
  if (!window) return !fail(0, L"Can't create the window.");
  ShowWindow(window, SW_SHOWNORMAL);
  MSG message;
  while (IsWindow(window) && GetMessageW(&message, 0, 0, 0) > 0) {
    if (IsDialogMessageW(window, &message)) continue;
    TranslateMessage(&message);
    DispatchMessageW(&message);
  }
  CloseHandle(setup_job);
  return setup_worked || ready();
}

static void run_main(HINSTANCE instance, int show);

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show) {
  (void)previous;
  static wchar_t folder[32768];
  DWORD length = GetModuleFileNameW(0, folder, 32768);
  while (length && folder[length - 1] != L'\\') length--;
  folder[length] = 0;
  if (!SetCurrentDirectoryW(folder)) return fail(0, L"Can't open the game's folder.");
  if (!GetFullPathNameW(L"settings.ini", 32768, options_file, 0)) return fail(0, L"Can't open the game's folder.");
  CreateMutexW(0, FALSE, L"Local\\ff4tay-recomp");
  if (GetLastError() == ERROR_ALREADY_EXISTS) return fail(0, L"The game is already running, or being updated.");
  if (present(L"update\\installing.json")) {  // The power went out while a new version was put in place.
    run_updater(L"recover", 1);
    if (present(L"update\\installing.json")) return fail(0, L"The last update was cut off and couldn't be undone. Close the windows that show the game's folder and open this again. "
                                                          L"The details are in update\\install-log.txt, and the version from before in update\\old.");
  }
  show_update_result();

  INITCOMMONCONTROLSEX controls = {sizeof controls, ICC_STANDARD_CLASSES | ICC_BAR_CLASSES | ICC_LISTVIEW_CLASSES};
  InitCommonControlsEx(&controls);
  HDC screen = GetDC(0);
  dpi = GetDeviceCaps(screen, LOGPIXELSY);
  ReleaseDC(0, screen);
  font = CreateFontW(-at(15), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
  big_font = CreateFontW(-at(19), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
  caption_font = CreateFontW(-at(13), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
  int count = 0, again = wcsstr(arguments, L"--setup") != 0;
  wchar_t **words = CommandLineToArgvW(GetCommandLineW(), &count);
  for (int i = 1; words && i < count; i++) {
    size_t length = wcslen(words[i]);
    if (length > 4 && !_wcsicmp(words[i] + length - 4, L".wad")) add_wad(L"", words[i]), again = 1;
  }
  if ((again || !ready()) && !setup(instance)) return 0;
  if (wcsstr(arguments, L"--play") || wcsstr(arguments, L"--jugar")) return play(0);  // For a shortcut that skips the window.
  for (;;) {
    run_main(instance, show);
    if (!adding_dlc && !updating) return 0;
    setup_worked = 0;
    setup(instance);  // If it fails, the game is as it was (nothing is put in the folder until it has worked).
    if (update_made) return run_updater(L"install", 0) ? 0 : fail(0, L"The new version is ready but couldn't be installed. The version you have is as it was.");
    adding_dlc = updating = 0;
  }
}

static void run_main(HINSTANCE instance, int show) {
  WNDCLASSW kind = {.lpfnWndProc = on_message, .hInstance = instance, .hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW),
                    .hbrBackground = GetStockObject(BLACK_BRUSH), .lpszClassName = L"ff4tay-launcher", .hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION)};
  RegisterClassW(&kind);
  DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN;
  RECT size = {0, 0, at(WIDTH), at(HEIGHT)};
  AdjustWindowRect(&size, style, FALSE);
  int width = size.right - size.left, height = size.bottom - size.top;
  HWND window = CreateWindowExW(0, kind.lpszClassName, NAME, style, (GetSystemMetrics(SM_CXSCREEN) - width) / 2,
                                (GetSystemMetrics(SM_CYSCREEN) - height) / 2, width, height, 0, 0, instance, 0);
  if (!window) { fail(0, L"Can't create the window."); return; }
  ShowWindow(window, show);
  MSG message;
  while (GetMessageW(&message, 0, 0, 0) > 0) {
    if (IsWindow(mods_window) && IsDialogMessageW(mods_window, &message)) continue;
    if (IsDialogMessageW(window, &message)) continue;  // Tab, Enter, Escape and the underlined letters.
    TranslateMessage(&message);
    DispatchMessageW(&message);
  }
}
