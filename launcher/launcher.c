// The launcher: a window with the graphics options and a button to play. It starts bin\wii-recomp.exe from its own
// folder with no console window, keeps its messages in log.txt, and shows an error if it fails. The options are kept in
// settings.ini, which the game's own menu (F1) also writes. One copy at a time, as two would write the same saves.
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <urlmon.h>
#include <wininet.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

static const wchar_t NAME[] = L"Final Fantasy IV: The After Years";
enum { PLAY = IDOK, FILTER = 100, SCALE, FULL, NOTE, SAVES, KEYS, TEXT, VOLUME, PERCENT, MODS, MODS_STATE, MOD_LIST, MOD_NOTE, MOD_EDIT, SATURATION, SATURATION_PERCENT, LANGUAGE };

// What is kept in settings.ini, what the game is told, and what the window shows.
typedef struct { const wchar_t *word, *value, *label, *note; } Choice;
static const Choice filters[] = {
  {L"sharp", L"sharp", L"Sharp pixels", L"Crisp, square pixels."},
  {L"soft", L"soft", L"Soft pixels", L"Square pixels with softened edges."},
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
enum { LANGUAGE_COUNT = sizeof languages / sizeof *languages };

// The mods. A new one is a line here: its key in settings.ini, its name in WII_RECOMP_MODS_ON, and the file it's edited in;
// one of pictures has the folder of its textures instead of those two. Live: it can change while the game runs (mods.c
// looks each time), without a restart. The options in the game (F1) list them from here too, so no | in the texts.
// The mods of a group go together, as each group has its own page in the game and its own heading here.
typedef struct { const wchar_t *group, *key, *mod, *file, *label, *note, *textures; int live; } Mod;
static const Mod mods[] = {
  {L"Battle", L"mod_atb", L"atb", 0, L"ATB rebalance",
   L"Speed matters less: slow characters and monsters wait less for their turn, and very fast ones wait more. Bands charge by the same rule. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_ctb", L"ctb", 0, L"Time stops while you choose (CTB)",
   L"The gauges of everyone, monsters too, wait while a character's command window is open, so the battle goes by turns. Changes the game's balance.", .live = 1},
  {L"Battle", L"mod_full_exp", L"full_exp", 0, L"Full EXP for everyone",
   L"Each character still standing gets all the experience of the battle, instead of a share. Levels go up faster.", .live = 1},
  {L"Commands", L"mod_piercing_sight", L"piercing_sight", 0, L"Piercing Sight works on bosses",
   L"Both its Dispel and its elemental weakness can work on bosses, with the usual chances. The Dispel spell works on them too. Changes the game's balance.", .live = 1},
  {L"Commands", L"mod_analyze", L"analyze", 0, L"Analyze works on bosses",
   L"Analyze, Libra and Bestiary show the HP and the weaknesses of bosses, instead of question marks. Changes the game's balance.", .live = 1},
  {L"Commands", L"mod_bluff", L"bluff", 0, L"Stronger Bluff",
   L"It can lower the stats of bosses too, and your Intellect goes up by 12 to 16 instead of 6 at most. Changes the game's balance.", .live = 1},
  {L"Commands", L"mod_pressure", L"pressure", 0, L"Pressure on one or all enemies",
   L"Keep moving the cursor past the enemies to choose all of them. Each one has its own chance. Changes the game's balance.", .live = 1},
  {L"Commands", L"mod_illusions", L"illusions", 0, L"Illusions on one or all enemies",
   L"Keep moving the cursor past the enemies to choose all of them. Changes the game's balance.", .live = 1},
  {L"Commands", L"mod_payback_wave", L"payback_wave", 0, L"Payback Wave works on bosses",
   L"The lower the HP of the caster, the higher its damage. Changes the game's balance.", .live = 1},
  {L"Menus and exploration", L"mod_remove_all", L"remove_all", 0, L"Optimize takes everything off",
   L"Optimize, in the Equip menu, puts all the character's equipment back in the bag, and doesn't put on the best.", .live = 1},
  {L"Menus and exploration", L"mod_party_setup", L"party_setup", 0, L"Party setup with Minus",
   L"Minus opens the party setup in towns and dungeons, but not on the world map, if someone else can join. Some scenes may expect a certain party.", .live = 1},
  {L"Menus and exploration", L"mod_challenge_party", L"challenge_party", 0, L"Change the party for Challenge Dungeons",
   L"In each tale, Challengingway lets you choose the party before you go in, from those who play a part in it.", .live = 1},
  {L"Menus and exploration", L"mod_crystals_dungeon", L"crystals_dungeon", 0, L"Challenge Dungeon in The Crystals Part 3",
   L"A light on Depths B29 leads to a new dungeon, made from maps left unused. It has three parts, and each needs a different party. Three guardians close the way, and two trials await at its end."},
  {L"Descriptions", L"mod_bands", L"bands", L"mods\\bands.txt", L"Band descriptions",
   L"The 83 Band descriptions say what each character does: damage, elements, spells and chances. Text only, the game plays the same."},
  {L"Descriptions", L"mod_commands", L"commands", L"mods\\commands.txt", L"Command descriptions",
   L"43 command descriptions (Status menu, Abilities page) say what they really do. Text only, the game plays the same."},
  {L"Descriptions", L"mod_spells", L"spells", L"mods\\spells.txt", L"Magic descriptions",
   L"86 spells, summons and Ninjutsu (Magic menu) say their power, targets, chance and casting time. Text only, the game plays the same."},
};
enum { MOD_COUNT = sizeof mods / sizeof *mods };

static wchar_t options_file[32768];
static HFONT font;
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

// Whether the language chosen can be used: English and French always; a translation once it's here, or downloaded now.
static int has_translation(HWND owner, const wchar_t *word) {
  if (!wcscmp(word, L"english") || !wcscmp(word, L"french")) return 1;
  wchar_t path[MAX_PATH], url[512], text[512];
  swprintf(path, MAX_PATH, L"mods\\%ls\\dialogue.txt", word);
  if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) return 1;
  swprintf(text, 512, L"The %ls translation isn't here yet. Download it now? It's about 5 MB, from github.com/ff4tay-pixel/ff4tay-translations.\n\n"
           L"No: play in English this time.", word);
  if (MessageBoxW(owner, text, NAME, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
  swprintf(path, MAX_PATH, L"mods\\%ls.part", word);
  CreateDirectoryW(L"mods", 0);
  CreateDirectoryW(path, 0);
  for (int i = 0; i < TRANSLATION_FILES; i++) {
    swprintf(url, 512, TRANSLATIONS L"%ls/%ls.txt", word, translation_files[i]);
    swprintf(path, MAX_PATH, L"mods\\%ls.part\\%ls.txt", word, translation_files[i]);
    DeleteUrlCacheEntryW(url);
    if (URLDownloadToFileW(0, url, path, 0, 0) != S_OK) {
      fail(owner, L"The translation couldn't be downloaded. Is there an Internet connection? The game starts in English this time.");
      return 0;
    }
  }
  wchar_t from[MAX_PATH], to[MAX_PATH];  // Only whole: the folder takes its name when every file is here.
  swprintf(from, MAX_PATH, L"mods\\%ls.part", word);
  swprintf(to, MAX_PATH, L"mods\\%ls", word);
  if (!MoveFileW(from, to)) return fail(owner, L"The translation was downloaded but couldn't be put in the mods folder."), 0;
  return 1;
}

enum { RESTART_CODE = 77 };  // The game ends with it to be started again: OPTIONS_RESTART_CODE in the runtime's options.h.

static int play_once(HWND owner, int again) {
  wchar_t volume[8], saturation[8];
  swprintf(saturation, 8, L"%d", read_saturation());
  SetEnvironmentVariableW(L"WII_RECOMP_SATURATION", saturation);
  swprintf(volume, 8, L"%d", read_volume());
  SetEnvironmentVariableW(L"WII_RECOMP_VOLUME", volume);
  wchar_t on[1024] = L"", textures[1024] = L"";
  static wchar_t list[16384];
  *list = 0;
  if (read_text()) wcscat(textures, L"data/textures/text");
  for (int i = 0; i < MOD_COUNT; i++) {
    int wanted = read_yes(mods[i].key, L"yes");
    size_t used = wcslen(list);
    swprintf(list + used, sizeof list / sizeof *list - used, L"%ls|%ls|%d|%d|%ls|%ls|%ls\n", mods[i].key, mods[i].mod ? mods[i].mod : L"", wanted, mods[i].live, mods[i].group, mods[i].label, mods[i].note);
    if (!wanted) continue;
    if (mods[i].textures) {
      if (*textures) wcscat(textures, L";");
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

static void add_list(HWND window, int id, const Choice *list, int count, int chosen, int y) {
  HWND box = add(window, L"COMBOBOX", 0, CBS_DROPDOWNLIST | WS_VSCROLL | WS_TABSTOP, 130, y, 270, 200, id);
  for (int i = 0; i < count; i++) SendMessageW(box, CB_ADDSTRING, 0, (LPARAM)list[i].label);
  SendMessageW(box, CB_SETCURSEL, (WPARAM)chosen, 0);
}

static void show_mod_count(HWND window) {
  wchar_t text[32];
  int on = 0;
  for (int i = 0; i < MOD_COUNT; i++) on += read_yes(mods[i].key, L"yes");
  swprintf(text, 32, L"%d of %d active", on, MOD_COUNT);
  SetDlgItemTextW(window, MODS_STATE, text);
}

static void fill(HWND window) {
  int filter = read_choice(L"filter", filters, FILTER_COUNT, 0);
  add(window, L"STATIC", L"&Filter:", 0, 24, 27, 100, 22, -1);
  add_list(window, FILTER, filters, FILTER_COUNT, filter, 24);
  add(window, L"STATIC", filters[filter].note, SS_NOPREFIX, 132, 54, 280, 20, NOTE);
  add(window, L"STATIC", L"S&aturation:", 0, 24, 87, 100, 22, -1);
  HWND saturation = add(window, TRACKBAR_CLASSW, 0, TBS_HORZ | TBS_AUTOTICKS | WS_TABSTOP, 122, 82, 230, 32, SATURATION);
  SendMessageW(saturation, TBM_SETRANGE, FALSE, MAKELPARAM(0, 20));
  SendMessageW(saturation, TBM_SETPAGESIZE, 0, 2);
  SendMessageW(saturation, TBM_SETPOS, TRUE, (read_saturation() + 5) / 10);
  add(window, L"STATIC", 0, SS_RIGHT, 354, 87, 46, 22, SATURATION_PERCENT);
  SetDlgItemInt(window, SATURATION_PERCENT, (UINT)read_saturation(), FALSE);
  add(window, L"STATIC", L"&Resolution:", 0, 24, 129, 100, 22, -1);
  add_list(window, SCALE, scales, SCALE_COUNT, read_choice(L"resolution", scales, SCALE_COUNT, 3), 126);
  HWND full = add(window, L"BUTTON", L"F&ull screen", BS_AUTOCHECKBOX | WS_TABSTOP, 130, 164, 270, 24, FULL);
  SendMessageW(full, BM_SETCHECK, read_full() ? BST_CHECKED : BST_UNCHECKED, 0);
  HWND text = add(window, L"BUTTON", L"&High resolution text", BS_AUTOCHECKBOX | WS_TABSTOP, 130, 190, 270, 24, TEXT);
  SendMessageW(text, BM_SETCHECK, read_text() ? BST_CHECKED : BST_UNCHECKED, 0);
  add(window, L"STATIC", L"&Volume:", 0, 24, 227, 100, 22, -1);
  HWND volume = add(window, TRACKBAR_CLASSW, 0, TBS_HORZ | TBS_AUTOTICKS | WS_TABSTOP, 122, 222, 230, 32, VOLUME);
  SendMessageW(volume, TBM_SETRANGE, FALSE, MAKELPARAM(0, 100));
  SendMessageW(volume, TBM_SETTICFREQ, 10, 0);
  SendMessageW(volume, TBM_SETPAGESIZE, 0, 10);
  SendMessageW(volume, TBM_SETLINESIZE, 0, 5);
  SendMessageW(volume, TBM_SETPOS, TRUE, read_volume());
  add(window, L"STATIC", 0, SS_RIGHT, 354, 227, 46, 22, PERCENT);
  SetDlgItemInt(window, PERCENT, (UINT)read_volume(), FALSE);
  add(window, L"STATIC", L"&Language:", 0, 24, 269, 100, 22, -1);
  add_list(window, LANGUAGE, languages, LANGUAGE_COUNT, read_language(), 266);
  add(window, L"STATIC", L"Mods:", 0, 24, 307, 100, 22, -1);
  add(window, L"STATIC", 0, 0, 132, 307, 160, 22, MODS_STATE);
  show_mod_count(window);
  add(window, L"BUTTON", L"&Mods...", BS_PUSHBUTTON | WS_TABSTOP, 300, 302, 100, 28, MODS);
  add(window, L"BUTTON", L"&Play", BS_DEFPUSHBUTTON | WS_TABSTOP, 24, 346, 376, 44, PLAY);
  add(window, L"BUTTON", L"&Saves", BS_PUSHBUTTON | WS_TABSTOP, 24, 400, 183, 28, SAVES);
  add(window, L"BUTTON", L"&Controls", BS_PUSHBUTTON | WS_TABSTOP, 217, 400, 183, 28, KEYS);
  SetFocus(GetDlgItem(window, PLAY));
}

static void keep(HWND window, const wchar_t *key, const wchar_t *word) {
  if (!WritePrivateProfileStringW(L"settings", key, word, options_file)) fail(window, L"Can't save settings.ini.");
}

// The mods' own window: a list with a box for each, and below it what the chosen one does.
static LRESULT CALLBACK on_mods_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  static int filling;
  HWND list = GetDlgItem(window, MOD_LIST);
  switch (message) {
  case WM_CREATE: {
    filling = 1;
    list = add(window, WC_LISTVIEWW, 0, LVS_REPORT | LVS_SINGLESEL | LVS_SHOWSELALWAYS | LVS_NOCOLUMNHEADER | WS_BORDER | WS_TABSTOP, 16, 16, 448, 360, MOD_LIST);
    ListView_SetExtendedListViewStyle(list, LVS_EX_CHECKBOXES | LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);
    LVCOLUMNW column = {.mask = LVCF_WIDTH, .cx = at(420)};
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
    add(window, L"STATIC", 0, SS_NOPREFIX, 18, 386, 446, 66, MOD_NOTE);
    add(window, L"BUTTON", L"&Edit texts...", BS_PUSHBUTTON | WS_TABSTOP, 16, 458, 150, 30, MOD_EDIT);
    add(window, L"BUTTON", L"Close", BS_DEFPUSHBUTTON | WS_TABSTOP, 364, 458, 100, 30, IDCANCEL);
    filling = 0;
    ListView_SetItemState(list, 0, LVIS_SELECTED | LVIS_FOCUSED, LVIS_SELECTED | LVIS_FOCUSED);
    SetFocus(list);
    return 0;
  }
  case WM_NOTIFY: {
    const NMLISTVIEW *change = (const NMLISTVIEW *)second;
    if (filling || change->hdr.idFrom != MOD_LIST || change->hdr.code != LVN_ITEMCHANGED || change->iItem < 0 || change->iItem >= MOD_COUNT) return 0;
    const Mod *mod = &mods[change->iItem];
    if (change->uNewState & LVIS_SELECTED) SetDlgItemTextW(window, MOD_NOTE, mod->note), EnableWindow(GetDlgItem(window, MOD_EDIT), mod->file != 0);
    if ((change->uNewState ^ change->uOldState) & LVIS_STATEIMAGEMASK) keep(window, mod->key, ListView_GetCheckState(list, change->iItem) ? L"yes" : L"no");
    return 0;
  }
  case WM_CTLCOLORSTATIC: SetBkMode((HDC)first, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_BTNFACE);
  case WM_COMMAND:
    if (LOWORD(first) == IDCANCEL) SendMessageW(window, WM_CLOSE, 0, 0);
    if (LOWORD(first) == MOD_EDIT) {
      int chosen = ListView_GetNextItem(list, -1, LVNI_SELECTED);
      if (chosen >= 0 && mods[chosen].file) ShellExecuteW(window, L"open", L"notepad.exe", mods[chosen].file, 0, SW_SHOWNORMAL);
    }
    return 0;
  case WM_CLOSE: {  // The main window comes back first, so another program's doesn't get in front.
    HWND owner = GetWindow(window, GW_OWNER);
    EnableWindow(owner, TRUE);
    show_mod_count(owner);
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
                    .hbrBackground = GetSysColorBrush(COLOR_BTNFACE), .lpszClassName = L"ff4tay-mods"};
  RegisterClassW(&kind);  // Fails harmlessly the second time.
  DWORD style = WS_POPUP | WS_CAPTION | WS_SYSMENU;
  RECT size = {0, 0, at(480), at(504)}, over;
  AdjustWindowRect(&size, style, FALSE);
  GetWindowRect(owner, &over);
  EnableWindow(owner, FALSE);
  mods_window = CreateWindowExW(WS_EX_DLGMODALFRAME, kind.lpszClassName, L"Mods", style, over.left + at(24), over.top + at(40),
                                size.right - size.left, size.bottom - size.top, owner, 0, kind.hInstance, 0);
  if (!mods_window) { EnableWindow(owner, TRUE); return; }
  ShowWindow(mods_window, SW_SHOW);
}

static LRESULT CALLBACK on_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  int id = LOWORD(first), event = HIWORD(first);
  switch (message) {
  case WM_CREATE: fill(window); return 0;
  case WM_CTLCOLORSTATIC: SetBkMode((HDC)first, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_BTNFACE);
  case WM_HSCROLL: {
    wchar_t text[8];
    if ((HWND)second == GetDlgItem(window, SATURATION)) {  // In tens, as the game makes its shaders again for each value.
      int percent = (int)SendDlgItemMessageW(window, SATURATION, TBM_GETPOS, 0, 0) * 10;
      swprintf(text, 8, L"%d", percent);
      SetDlgItemTextW(window, SATURATION_PERCENT, text);
      if (id != TB_THUMBTRACK) keep(window, L"saturation", text);
      return 0;
    }
    int volume = (int)SendDlgItemMessageW(window, VOLUME, TBM_GETPOS, 0, 0);
    swprintf(text, 8, L"%d", volume);
    SetDlgItemTextW(window, PERCENT, text);
    if (id != TB_THUMBTRACK) keep(window, L"volume", text);
    return 0;
  }
  case WM_DESTROY: PostQuitMessage(0); return 0;
  case WM_COMMAND: {
    int chosen = id == FILTER || id == SCALE || id == LANGUAGE ? (int)SendDlgItemMessageW(window, id, CB_GETCURSEL, 0, 0) : 0;
    if (id == FILTER && event == CBN_SELCHANGE && chosen >= 0) {
      keep(window, L"filter", filters[chosen].word);
      SetDlgItemTextW(window, NOTE, filters[chosen].note);
      InvalidateRect(window, 0, TRUE);
    } else if (id == SCALE && event == CBN_SELCHANGE && chosen >= 0) keep(window, L"resolution", scales[chosen].word);
    else if (id == LANGUAGE && event == CBN_SELCHANGE && chosen >= 0) keep(window, L"language", languages[chosen].word);
    else if (id == FULL) keep(window, L"fullscreen", IsDlgButtonChecked(window, FULL) ? L"yes" : L"no");
    else if (id == TEXT) keep(window, L"hd_text", IsDlgButtonChecked(window, TEXT) ? L"yes" : L"no");
    else if (id == MODS) open_mods(window);
    else if (id == SAVES) ShellExecuteW(window, L"open", L"saves", 0, 0, SW_SHOWNORMAL);
    else if (id == KEYS) ShellExecuteW(window, L"open", L"notepad.exe", L"controllers.ini", 0, SW_SHOWNORMAL);
    else if (id == PLAY) { if (!play(window)) DestroyWindow(window); }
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
static int setup_worked;

static int present(const wchar_t *path) { return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES; }
static int ready(void) { return present(L"bin\\title.dll") && present(L"data\\nand") && present(L"data\\disc\\sys\\main.dol"); }

static void add_wad(const wchar_t *folder, const wchar_t *name) {
  size_t used = wcslen(setup_wads), length = wcslen(folder);
  const wchar_t *between = length && folder[length - 1] != L'\\' ? L"\\" : L"";
  if (used + length + wcslen(name) + 8 < SETUP_LIMIT) swprintf(setup_wads + used, SETUP_LIMIT - used, L" \"%ls%ls%ls\"", folder, between, name);
}

static int choose_wads(HWND window) {
  static wchar_t chosen[SETUP_LIMIT];
  *chosen = 0;
  OPENFILENAMEW ask = {.lStructSize = sizeof ask, .hwndOwner = window, .lpstrFilter = L"Wii titles (*.wad)\0*.wad\0", .lpstrFile = chosen, .nMaxFile = SETUP_LIMIT,
                       .lpstrTitle = L"Choose the game's WAD (and the DLC's, with Ctrl)", .Flags = OFN_ALLOWMULTISELECT | OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_FILEMUSTEXIST | OFN_HIDEREADONLY};
  if (!GetOpenFileNameW(&ask)) return 0;
  *setup_wads = 0;
  const wchar_t *name = chosen + wcslen(chosen) + 1;
  if (!*name) add_wad(L"", chosen);  // Only one: its whole path. Otherwise the folder and then each name.
  for (; *name; name += wcslen(name) + 1) add_wad(chosen, name);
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

static LRESULT CALLBACK on_setup_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  static int working;
  static const wchar_t welcome[] = L"To play you need your own copy of the game: its WAD, American version (WF4E).\n\n"
                                   L"If you also have the DLC's WAD, choose both at once, holding Ctrl.\n\nThe game is made from it here, only this time. It takes a few minutes.";
  switch (message) {
  case WM_CREATE:
    working = 0;
    add(window, L"STATIC", welcome, SS_NOPREFIX, 24, 20, 412, 130, SETUP_TEXT);
    add(window, PROGRESS_CLASSW, 0, 0, 24, 158, 412, 18, SETUP_BAR);
    add(window, L"BUTTON", L"&Choose the WAD...", BS_DEFPUSHBUTTON | WS_TABSTOP, 24, 192, 412, 40, SETUP_CHOOSE);
    SetFocus(GetDlgItem(window, SETUP_CHOOSE));
    if (*setup_wads) PostMessageW(window, SETUP_BEGIN, 0, 0);
    return 0;
  case SETUP_BEGIN: {
    working = 1;
    EnableWindow(GetDlgItem(window, SETUP_CHOOSE), FALSE);
    SetDlgItemTextW(window, SETUP_TEXT, L"Reading the WAD...");
    SendDlgItemMessageW(window, SETUP_BAR, PBM_SETPOS, 0, 0);
    HANDLE thread = CreateThread(0, 0, run_setup, window, 0, 0);
    if (thread) CloseHandle(thread);
    else PostMessageW(window, SETUP_END, 1, 0);
    return 0;
  }
  case SETUP_LINE: {
    wchar_t *text = (wchar_t *)second;
    int done, all;
    if (swscanf(text, L" compiled %d of %d", &done, &all) == 2) {
      SendDlgItemMessageW(window, SETUP_BAR, PBM_SETRANGE32, 0, all);
      SendDlgItemMessageW(window, SETUP_BAR, PBM_SETPOS, (WPARAM)done, 0);
    } else if (wcsncmp(text, L"stop: ", 6)) SetDlgItemTextW(window, SETUP_TEXT, text);
    free(text);
    return 0;
  }
  case SETUP_END:
    working = 0;
    if (!first && ready()) { setup_worked = 1, DestroyWindow(window); return 0; }
    EnableWindow(GetDlgItem(window, SETUP_CHOOSE), TRUE);
    SetDlgItemTextW(window, SETUP_TEXT, welcome);
    SendDlgItemMessageW(window, SETUP_BAR, PBM_SETPOS, 0, 0);
    if (first == NEEDS_KEY) { if (choose_key(window)) PostMessageW(window, SETUP_BEGIN, 0, 0); return 0; }
    *setup_key = 0;
    wchar_t text[1200];
    swprintf(text, 1200, L"The game couldn't be made.\n\n%ls\n\nThe details are in setup-log.txt.", *setup_problem ? setup_problem : L"It stopped without saying why.");
    fail(window, text);
    return 0;
  case WM_CTLCOLORSTATIC: SetBkMode((HDC)first, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_BTNFACE);
  case WM_COMMAND:
    if (LOWORD(first) == SETUP_CHOOSE && !working && choose_wads(window)) PostMessageW(window, SETUP_BEGIN, 0, 0);
    if (LOWORD(first) == IDCANCEL) SendMessageW(window, WM_CLOSE, 0, 0);
    return 0;
  case WM_CLOSE:
    if (working && MessageBoxW(window, L"Stop making the game?", NAME, MB_YESNO | MB_ICONQUESTION) != IDYES) return 0;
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
                    .hbrBackground = GetSysColorBrush(COLOR_BTNFACE), .lpszClassName = L"ff4tay-setup", .hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION)};
  RegisterClassW(&kind);
  DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
  RECT size = {0, 0, at(460), at(252)};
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

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show) {
  (void)previous;
  static wchar_t folder[32768];
  DWORD length = GetModuleFileNameW(0, folder, 32768);
  while (length && folder[length - 1] != L'\\') length--;
  folder[length] = 0;
  if (!SetCurrentDirectoryW(folder)) return fail(0, L"Can't open the game's folder.");
  if (!GetFullPathNameW(L"settings.ini", 32768, options_file, 0)) return fail(0, L"Can't open the game's folder.");
  CreateMutexW(0, FALSE, L"Local\\ff4tay-recomp");
  if (GetLastError() == ERROR_ALREADY_EXISTS) return fail(0, L"The game is already running.");

  INITCOMMONCONTROLSEX controls = {sizeof controls, ICC_STANDARD_CLASSES | ICC_BAR_CLASSES | ICC_LISTVIEW_CLASSES};
  InitCommonControlsEx(&controls);
  HDC screen = GetDC(0);
  dpi = GetDeviceCaps(screen, LOGPIXELSY);
  ReleaseDC(0, screen);
  font = CreateFontW(-at(15), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
  int count = 0, again = wcsstr(arguments, L"--setup") != 0;
  wchar_t **words = CommandLineToArgvW(GetCommandLineW(), &count);
  for (int i = 1; words && i < count; i++) {
    size_t length = wcslen(words[i]);
    if (length > 4 && !_wcsicmp(words[i] + length - 4, L".wad")) add_wad(L"", words[i]), again = 1;
  }
  if ((again || !ready()) && !setup(instance)) return 0;
  if (wcsstr(arguments, L"--play") || wcsstr(arguments, L"--jugar")) return play(0);  // For a shortcut that skips the window.
  WNDCLASSW kind = {.lpfnWndProc = on_message, .hInstance = instance, .hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW),
                    .hbrBackground = GetSysColorBrush(COLOR_BTNFACE), .lpszClassName = L"ff4tay-launcher", .hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION)};
  RegisterClassW(&kind);
  DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
  RECT size = {0, 0, at(424), at(446)};
  AdjustWindowRect(&size, style, FALSE);
  int width = size.right - size.left, height = size.bottom - size.top;
  HWND window = CreateWindowExW(0, kind.lpszClassName, NAME, style, (GetSystemMetrics(SM_CXSCREEN) - width) / 2,
                                (GetSystemMetrics(SM_CYSCREEN) - height) / 2, width, height, 0, 0, instance, 0);
  if (!window) return fail(0, L"Can't create the window.");
  ShowWindow(window, show);
  MSG message;
  while (GetMessageW(&message, 0, 0, 0) > 0) {
    if (IsWindow(mods_window) && IsDialogMessageW(mods_window, &message)) continue;
    if (IsDialogMessageW(window, &message)) continue;  // Tab, Enter, Escape and the underlined letters.
    TranslateMessage(&message);
    DispatchMessageW(&message);
  }
  return 0;
}
