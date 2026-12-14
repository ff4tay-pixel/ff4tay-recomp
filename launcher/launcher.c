// Starts the native build from its own folder, with no console window: runs bin\wii-recomp.exe, keeps its
// messages in log.txt, and shows them if it fails. One copy at a time, as two would write the same saves.
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

static const wchar_t NAME[] = L"Final Fantasy IV: The After Years";

static int fail(const wchar_t *text) {
  MessageBoxW(0, text, NAME, MB_ICONERROR);
  return 1;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show) {
  (void)instance; (void)previous; (void)arguments; (void)show;
  static wchar_t folder[32768];
  DWORD length = GetModuleFileNameW(0, folder, 32768);
  while (length && folder[length - 1] != L'\\') length--;
  folder[length] = 0;
  if (!SetCurrentDirectoryW(folder)) return fail(L"Cannot open the game's folder.");
  CreateMutexW(0, FALSE, L"Local\\ff4tay-recomp");
  if (GetLastError() == ERROR_ALREADY_EXISTS) return fail(L"The game is already running.");

  SetEnvironmentVariableW(L"WII_RECOMP_SAVES", L"saves");
  SetEnvironmentVariableW(L"WII_RECOMP_CONTROLLERS", L"controllers.ini");
  SECURITY_ATTRIBUTES inherit = {sizeof inherit, 0, TRUE};
  HANDLE log = CreateFileW(L"log.txt", GENERIC_WRITE, FILE_SHARE_READ, &inherit, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (log == INVALID_HANDLE_VALUE) return fail(L"Cannot write in the game's folder. Move it to one you can write to, such as Documents.");
  STARTUPINFOW start = {.cb = sizeof start, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = log, .hStdError = log};
  PROCESS_INFORMATION game;
  wchar_t command[] = L"bin/wii-recomp.exe data/disc/sys data/nand";
  if (!CreateProcessW(L"bin\\wii-recomp.exe", command, 0, 0, TRUE, CREATE_NO_WINDOW, 0, 0, &start, &game))
    return fail(L"Cannot start bin\\wii-recomp.exe. Is the folder complete?");
  WaitForSingleObject(game.hProcess, INFINITE);
  DWORD code = 0;
  GetExitCodeProcess(game.hProcess, &code);
  if (!code) return 0;
  wchar_t text[256];
  swprintf(text, 256, L"The game stopped with error 0x%08lX.\nThe details are in log.txt, in the game's folder.", code);
  return fail(text);
}
