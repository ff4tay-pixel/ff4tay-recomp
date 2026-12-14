@echo off
rem Starts the native build in its development folder, with a console. To play, use the standalone folder.
setlocal
set "PATH=C:\msys64\clang64\bin;%PATH%"
set "WII_RECOMP_MUTE="
rem Same saves as the standalone folder made by tools\package.py
if exist "%~dp0..\FF4-The-After-Years\saves" set "WII_RECOMP_SAVES=%~dp0..\FF4-The-After-Years\saves"
cd /d "%~dp0..\recomp-tools\wii-recomp\recomp\build" || (pause & exit /b 1)
"./wii-recomp.exe" disc/sys ../../wii/nand 2> last_run.log
if errorlevel 1 (type last_run.log & pause)
