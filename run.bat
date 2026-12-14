@echo off
rem Starts the native build. Saves are written to recomp\build\saves, never to Dolphin's folder.
setlocal
set "PATH=C:\msys64\clang64\bin;%PATH%"
set "WII_RECOMP_MUTE="
cd /d "%~dp0..\recomp-tools\wii-recomp\recomp\build" || (pause & exit /b 1)
"./wii-recomp.exe" disc/sys ../../wii/nand 2> last_run.log
if errorlevel 1 (type last_run.log & pause)
