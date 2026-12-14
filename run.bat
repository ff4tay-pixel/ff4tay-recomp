@echo off
rem Starts the native build. Saves are written to recomp\build\saves, never to Dolphin's folder.
set "PATH=C:\msys64\clang64\bin;%PATH%"
cd /d "%~dp0..\recomp-tools\wii-recomp\recomp\build"
wii-recomp.exe disc\sys ..\..\wii\nand 2> last_run.log
