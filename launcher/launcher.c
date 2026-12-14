// The launcher: a window with the graphics options and a button to play. It starts bin\wii-recomp.exe from its own
// folder with no console window, keeps its messages in log.txt, and shows an error if it fails. The options are kept in
// graficos.ini, which the game's own menu (F1) also writes. One copy at a time, as two would write the same saves.
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <stdio.h>
#include <wchar.h>

static const wchar_t NAME[] = L"Final Fantasy IV: The After Years";
enum { PLAY = IDOK, FILTER = 100, SCALE, FULL, NOTE, SAVES, KEYS, TEXT, VOLUME, PERCENT, BANDS, EDIT_BANDS };

// What is kept in graficos.ini, what the game is told, and what the window shows.
typedef struct { const wchar_t *word, *value, *label, *note; } Choice;
static const Choice filters[] = {
  {L"nitido", L"sharp", L"Píxeles nítidos", L"Definidos, fieles al original."},
  {L"suavizado", L"smooth", L"Suavizado", L"Contornos redibujados, sin escalones."},
  {L"tele", L"lines", L"Líneas de tele", L"Como en un televisor antiguo."},
  {L"original", L"original", L"Original", L"Tal como lo amplía la Wii."}};
static const Choice scales[] = {
  {L"1", L"1", L"1x  (640 × 456, Wii)", 0}, {L"2", L"2", L"2x  (1280 × 912)", 0},
  {L"3", L"3", L"3x  (1920 × 1368)", 0}, {L"4", L"4", L"4x  (2560 × 1824)", 0}};

static wchar_t options_file[32768];
static HFONT font;
static int dpi = 96;

static int fail(HWND owner, const wchar_t *text) {
  MessageBoxW(owner, text, NAME, MB_ICONERROR);
  return 1;
}

static int read_choice(const wchar_t *key, const Choice *list, int fallback) {
  wchar_t value[64];
  GetPrivateProfileStringW(L"graficos", key, L"", value, 64, options_file);
  for (int i = 0; i < 4; i++) if (!_wcsicmp(value, list[i].word)) return i;
  return fallback;
}

static int read_yes(const wchar_t *key, const wchar_t *fallback) {
  wchar_t value[64];
  GetPrivateProfileStringW(L"graficos", key, fallback, value, 64, options_file);
  return !_wcsicmp(value, L"si");
}
static int read_full(void) { return read_yes(L"pantalla_completa", L"no"); }
static int read_bands(void) { return read_yes(L"mod_bandas", L"si"); }
static int read_text(void) { return read_yes(L"texto_hd", L"si"); }

static int read_volume(void) {
  int volume = (int)GetPrivateProfileIntW(L"graficos", L"volumen", 50, options_file);
  return volume < 0 ? 0 : volume > 100 ? 100 : volume;
}

static int play(HWND owner) {
  wchar_t volume[8];
  swprintf(volume, 8, L"%d", read_volume());
  SetEnvironmentVariableW(L"WII_RECOMP_VOLUME", volume);
  SetEnvironmentVariableW(L"WII_RECOMP_MODS", read_bands() ? L"mods" : 0);
  SetEnvironmentVariableW(L"WII_RECOMP_SAVES", L"saves");
  SetEnvironmentVariableW(L"WII_RECOMP_CONTROLLERS", L"controllers.ini");
  SetEnvironmentVariableW(L"WII_RECOMP_OPTIONS", L"graficos.ini");
  SetEnvironmentVariableW(L"WII_RECOMP_TITLE_NAME", L"Final Fantasy IV: The After Years   (F1: opciones)");
  SetEnvironmentVariableW(L"WII_RECOMP_FILTER", filters[read_choice(L"filtro", filters, 0)].value);
  SetEnvironmentVariableW(L"WII_RECOMP_SCALE", scales[read_choice(L"resolucion", scales, 3)].value);
  SetEnvironmentVariableW(L"WII_RECOMP_FULLSCREEN", read_full() ? L"1" : 0);
  SetEnvironmentVariableW(L"WII_RECOMP_TEXTURES", read_text() ? L"data/textures" : 0);
  SECURITY_ATTRIBUTES inherit = {sizeof inherit, 0, TRUE};
  HANDLE log = CreateFileW(L"log.txt", GENERIC_WRITE, FILE_SHARE_READ, &inherit, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (log == INVALID_HANDLE_VALUE) return fail(owner, L"No se puede escribir en la carpeta del juego. Muévela a otra, como Documentos.");
  STARTUPINFOW start = {.cb = sizeof start, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = log, .hStdError = log};
  PROCESS_INFORMATION game;
  wchar_t command[] = L"bin/wii-recomp.exe data/disc/sys data/nand";
  if (!CreateProcessW(L"bin\\wii-recomp.exe", command, 0, 0, TRUE, CREATE_NO_WINDOW, 0, 0, &start, &game)) {
    CloseHandle(log);
    return fail(owner, L"No se puede iniciar bin\\wii-recomp.exe. ¿Está completa la carpeta?");
  }
  if (owner) ShowWindow(owner, SW_HIDE);
  WaitForSingleObject(game.hProcess, INFINITE);
  DWORD code = 0;
  GetExitCodeProcess(game.hProcess, &code);
  CloseHandle(game.hThread), CloseHandle(game.hProcess), CloseHandle(log);
  if (!code) return 0;
  wchar_t text[256];
  swprintf(text, 256, L"El juego se cerró con el error 0x%08lX.\nLos detalles están en log.txt, en la carpeta del juego.", code);
  if (owner) ShowWindow(owner, SW_SHOW);
  return fail(owner, text);
}

static int at(int size) { return MulDiv(size, dpi, 96); }

static HWND add(HWND parent, const wchar_t *kind, const wchar_t *text, DWORD style, int x, int y, int width, int height, int id) {
  HWND made = CreateWindowExW(0, kind, text, WS_CHILD | WS_VISIBLE | style, at(x), at(y), at(width), at(height), parent, (HMENU)(INT_PTR)id, 0, 0);
  SendMessageW(made, WM_SETFONT, (WPARAM)font, TRUE);
  return made;
}

static void add_list(HWND window, int id, const Choice *list, int chosen, int y) {
  HWND box = add(window, L"COMBOBOX", 0, CBS_DROPDOWNLIST | WS_VSCROLL | WS_TABSTOP, 130, y, 270, 200, id);
  for (int i = 0; i < 4; i++) SendMessageW(box, CB_ADDSTRING, 0, (LPARAM)list[i].label);
  SendMessageW(box, CB_SETCURSEL, (WPARAM)chosen, 0);
}

static void fill(HWND window) {
  int filter = read_choice(L"filtro", filters, 0);
  add(window, L"STATIC", L"&Filtro:", 0, 24, 27, 100, 22, -1);
  add_list(window, FILTER, filters, filter, 24);
  add(window, L"STATIC", filters[filter].note, SS_NOPREFIX, 132, 54, 280, 20, NOTE);
  add(window, L"STATIC", L"&Resolución:", 0, 24, 89, 100, 22, -1);
  add_list(window, SCALE, scales, read_choice(L"resolucion", scales, 3), 86);
  HWND full = add(window, L"BUTTON", L"&Pantalla completa", BS_AUTOCHECKBOX | WS_TABSTOP, 130, 124, 270, 24, FULL);
  SendMessageW(full, BM_SETCHECK, read_full() ? BST_CHECKED : BST_UNCHECKED, 0);
  HWND text = add(window, L"BUTTON", L"&Texto en alta resoluci\u00f3n", BS_AUTOCHECKBOX | WS_TABSTOP, 130, 150, 270, 24, TEXT);
  SendMessageW(text, BM_SETCHECK, read_text() ? BST_CHECKED : BST_UNCHECKED, 0);
  add(window, L"STATIC", L"&Volumen:", 0, 24, 187, 100, 22, -1);
  HWND volume = add(window, TRACKBAR_CLASSW, 0, TBS_HORZ | TBS_AUTOTICKS | WS_TABSTOP, 122, 182, 230, 32, VOLUME);
  SendMessageW(volume, TBM_SETRANGE, FALSE, MAKELPARAM(0, 100));
  SendMessageW(volume, TBM_SETTICFREQ, 10, 0);
  SendMessageW(volume, TBM_SETPAGESIZE, 0, 10);
  SendMessageW(volume, TBM_SETLINESIZE, 0, 5);
  SendMessageW(volume, TBM_SETPOS, TRUE, read_volume());
  add(window, L"STATIC", 0, SS_RIGHT, 354, 187, 46, 22, PERCENT);
  SetDlgItemInt(window, PERCENT, (UINT)read_volume(), FALSE);
  add(window, L"STATIC", L"Mods:", 0, 24, 227, 100, 22, -1);
  HWND bands = add(window, L"BUTTON", L"&Bands explicadas", BS_AUTOCHECKBOX | WS_TABSTOP, 130, 225, 180, 24, BANDS);
  SendMessageW(bands, BM_SETCHECK, read_bands() ? BST_CHECKED : BST_UNCHECKED, 0);
  add(window, L"BUTTON", L"&Editar...", BS_PUSHBUTTON | WS_TABSTOP, 316, 222, 84, 28, EDIT_BANDS);
  add(window, L"BUTTON", L"&Jugar", BS_DEFPUSHBUTTON | WS_TABSTOP, 24, 266, 376, 44, PLAY);
  add(window, L"BUTTON", L"P&artidas", BS_PUSHBUTTON | WS_TABSTOP, 24, 320, 183, 28, SAVES);
  add(window, L"BUTTON", L"&Controles", BS_PUSHBUTTON | WS_TABSTOP, 217, 320, 183, 28, KEYS);
  SetFocus(GetDlgItem(window, PLAY));
}

static void keep(HWND window, const wchar_t *key, const wchar_t *word) {
  if (!WritePrivateProfileStringW(L"graficos", key, word, options_file)) fail(window, L"No se pudo guardar graficos.ini.");
}

static LRESULT CALLBACK on_message(HWND window, UINT message, WPARAM first, LPARAM second) {
  int id = LOWORD(first), event = HIWORD(first);
  switch (message) {
  case WM_CREATE: fill(window); return 0;
  case WM_CTLCOLORSTATIC: SetBkMode((HDC)first, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_BTNFACE);
  case WM_HSCROLL: {
    wchar_t text[8];
    int volume = (int)SendDlgItemMessageW(window, VOLUME, TBM_GETPOS, 0, 0);
    swprintf(text, 8, L"%d", volume);
    SetDlgItemTextW(window, PERCENT, text);
    if (id != TB_THUMBTRACK) keep(window, L"volumen", text);
    return 0;
  }
  case WM_DESTROY: PostQuitMessage(0); return 0;
  case WM_COMMAND: {
    int chosen = id == FILTER || id == SCALE ? (int)SendDlgItemMessageW(window, id, CB_GETCURSEL, 0, 0) : 0;
    if (id == FILTER && event == CBN_SELCHANGE && chosen >= 0) {
      keep(window, L"filtro", filters[chosen].word);
      SetDlgItemTextW(window, NOTE, filters[chosen].note);
      InvalidateRect(window, 0, TRUE);
    } else if (id == SCALE && event == CBN_SELCHANGE && chosen >= 0) keep(window, L"resolucion", scales[chosen].word);
    else if (id == FULL) keep(window, L"pantalla_completa", IsDlgButtonChecked(window, FULL) ? L"si" : L"no");
    else if (id == TEXT) keep(window, L"texto_hd", IsDlgButtonChecked(window, TEXT) ? L"si" : L"no");
    else if (id == BANDS) keep(window, L"mod_bandas", IsDlgButtonChecked(window, BANDS) ? L"si" : L"no");
    else if (id == EDIT_BANDS) ShellExecuteW(window, L"open", L"notepad.exe", L"mods\\bandas.txt", 0, SW_SHOWNORMAL);
    else if (id == SAVES) ShellExecuteW(window, L"open", L"saves", 0, 0, SW_SHOWNORMAL);
    else if (id == KEYS) ShellExecuteW(window, L"open", L"notepad.exe", L"controllers.ini", 0, SW_SHOWNORMAL);
    else if (id == PLAY) { if (!play(window)) DestroyWindow(window); }
    else if (id == IDCANCEL) DestroyWindow(window);
    return 0;
  }
  }
  return DefWindowProcW(window, message, first, second);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show) {
  (void)previous;
  static wchar_t folder[32768];
  DWORD length = GetModuleFileNameW(0, folder, 32768);
  while (length && folder[length - 1] != L'\\') length--;
  folder[length] = 0;
  if (!SetCurrentDirectoryW(folder)) return fail(0, L"No se puede abrir la carpeta del juego.");
  if (!GetFullPathNameW(L"graficos.ini", 32768, options_file, 0)) return fail(0, L"No se puede abrir la carpeta del juego.");
  CreateMutexW(0, FALSE, L"Local\\ff4tay-recomp");
  if (GetLastError() == ERROR_ALREADY_EXISTS) return fail(0, L"El juego ya está abierto.");
  if (wcsstr(arguments, L"--jugar")) return play(0);  // For a shortcut that skips the window.

  INITCOMMONCONTROLSEX controls = {sizeof controls, ICC_STANDARD_CLASSES | ICC_BAR_CLASSES};
  InitCommonControlsEx(&controls);
  HDC screen = GetDC(0);
  dpi = GetDeviceCaps(screen, LOGPIXELSY);
  ReleaseDC(0, screen);
  font = CreateFontW(-at(15), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
  WNDCLASSW kind = {.lpfnWndProc = on_message, .hInstance = instance, .hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW),
                    .hbrBackground = GetSysColorBrush(COLOR_BTNFACE), .lpszClassName = L"ff4tay-launcher", .hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION)};
  RegisterClassW(&kind);
  DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
  RECT size = {0, 0, at(424), at(366)};
  AdjustWindowRect(&size, style, FALSE);
  int width = size.right - size.left, height = size.bottom - size.top;
  HWND window = CreateWindowExW(0, kind.lpszClassName, NAME, style, (GetSystemMetrics(SM_CXSCREEN) - width) / 2,
                                (GetSystemMetrics(SM_CYSCREEN) - height) / 2, width, height, 0, 0, instance, 0);
  if (!window) return fail(0, L"No se pudo crear la ventana.");
  ShowWindow(window, show);
  MSG message;
  while (GetMessageW(&message, 0, 0, 0) > 0) {
    if (IsDialogMessageW(window, &message)) continue;  // Tab, Enter, Escape and the underlined letters.
    TranslateMessage(&message);
    DispatchMessageW(&message);
  }
  return 0;
}
