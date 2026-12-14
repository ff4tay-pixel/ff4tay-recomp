"""Build the standalone folder: the launcher, the native game, its libraries, its data and the saves.

Usage:  python -I tools/package.py [target folder]     (default ../FF4-The-After-Years)
Can be run again to update the program: saves, controllers.ini, graficos.ini, mods and data/nand that are already there are kept.
The result holds the game: it is for personal use, do not share it.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(os.path.dirname(ROOT), 'recomp-tools', 'wii-recomp')
BUILD = os.path.join(TOOL, 'recomp', 'build')
CLANG = r'C:\msys64\clang64\bin'
DLLS = ['SDL3.dll', 'glfw3.dll', 'libiconv-2.dll', 'libshaderc_shared.dll', 'libwinpthread-1.dll']
out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), 'FF4-The-After-Years')


def folder(*parts):
    path = os.path.join(out, *parts)
    os.makedirs(path, exist_ok=True)
    return path


def keep(source, *parts):
    """Copy a file or folder only if it isn't there yet."""
    target = os.path.join(out, *parts)
    if os.path.exists(target):
        print('kept', os.path.join(*parts))
    elif os.path.isdir(source):
        shutil.copytree(source, target)
    else:
        shutil.copy2(source, target)


binary = folder('bin')
for path in [os.path.join(BUILD, n) for n in ('wii-recomp.exe', 'title.dll')] + [os.path.join(CLANG, n) for n in DLLS]:
    shutil.copy2(path, binary)
env = dict(os.environ, PATH=CLANG + os.pathsep + os.environ['PATH'])
resource = os.path.join(BUILD, 'launcher.res.o')
subprocess.run([os.path.join(CLANG, 'windres.exe'), 'launcher.rc', '-O', 'coff', '-o', resource], check=True, env=env, cwd=os.path.join(ROOT, 'launcher'))
subprocess.run([os.path.join(CLANG, 'clang.exe'), '-O2', '-Wall', '-municode', '-mwindows', '-static',
                os.path.join(ROOT, 'launcher', 'launcher.c'), resource, '-lcomctl32', '-lgdi32', '-o', os.path.join(out, 'FF4 The After Years.exe')], check=True, env=env)
folder('data', 'disc', 'files')
for name in ('tmd.bin', os.path.join('sys', 'main.dol'), os.path.join('sys', 'boot.bin'), os.path.join('sys', 'fst.bin')):
    target = os.path.join(out, 'data', 'disc', name)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy2(os.path.join(BUILD, 'disc', name), target)
keep(os.path.join(TOOL, 'wii', 'nand'), 'data', 'nand')
shutil.copytree(os.path.join(ROOT, 'textures'), os.path.join(out, 'data', 'textures'), dirs_exist_ok=True)
keep(os.path.join(BUILD, 'saves'), 'saves')
keep(os.path.join(ROOT, 'controllers.ini'), 'controllers.ini')
keep(os.path.join(ROOT, 'graficos.ini'), 'graficos.ini')
for name in os.listdir(os.path.join(ROOT, 'mods')):
    folder('mods')
    keep(os.path.join(ROOT, 'mods', name), 'mods', name)
licenses = folder('licenses')
shutil.copy2(os.path.join(TOOL, 'LICENSE'), os.path.join(licenses, 'wii-recomp-GPLv3.txt'))
shutil.copy2(os.path.join(TOOL, 'CREDITS.md'), os.path.join(licenses, 'wii-recomp-credits.md'))
with open(os.path.join(out, 'LEEME.txt'), 'w', encoding='utf-8-sig', newline='\r\n') as f:
    f.write('''Final Fantasy IV: The After Years - version nativa para PC (uso personal)

Para jugar: doble clic en "FF4 The After Years.exe", elige las opciones y pulsa Jugar.
Un acceso directo con --jugar detras del nombre entra directamente al juego.
Durante el juego, F1 abre las opciones.

Teclas: flechas = moverse, Intro = A, Retroceso = B, 1 = X, 2 = Y, X = L, C = R, Z = ZL, V = ZR,
        "=" = +, "-" = -, H = HOME, F11 = pantalla completa. Se cambian en controllers.ini.
Las opciones se guardan en graficos.ini.
Partidas: carpeta "saves". Haz copia de ella de vez en cuando.
Si algo falla: mira log.txt.

La carpeta se puede mover entera. Contiene el juego: no la compartas.
''')
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
print('%s: %.0f MB' % (out, size / 1e6))
