"""Build the standalone folder: the launcher, the native game, its libraries, its data and the saves.

Usage:  python -I tools/package.py [target folder]     (default ../FF4-The-After-Years)
Can be run again to update the program: saves, controllers.ini, settings.ini, mods and data/nand that are already there are kept.
The result holds the game: it is for personal use, do not share it.
"""
import os
import shutil
import subprocess
import sys
import zipfile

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


def from_spanish():
    """Folders made before the launcher was in English: carry the settings over and rename the edited files."""
    old = os.path.join(out, 'graficos.ini')
    if os.path.exists(old) and not os.path.exists(os.path.join(out, 'settings.ini')):
        keys = {'resolucion': 'resolution', 'filtro': 'filter', 'pantalla_completa': 'fullscreen', 'texto_hd': 'hd_text', 'volumen': 'volume',
                'mod_bandas': 'mod_bands', 'mod_comandos': 'mod_commands'}
        words = {'si': 'yes', 'nitido': 'sharp', 'suavizado': 'smooth', 'tele': 'scanlines'}
        mine = {}
        for line in open(old, encoding='utf-8', errors='replace'):
            key, equals, value = (x.strip() for x in line.partition('='))
            if equals and key in keys:
                mine[keys[key]] = words.get(value, value)
        lines = open(os.path.join(ROOT, 'settings.ini'), encoding='utf-8').read().split('\n')
        lines = ['%s = %s' % (l.split(' =')[0], mine.get(l.split(' =')[0], l.split('= ')[1])) if ' = ' in l and l[0] != ';' else l for l in lines]
        with open(os.path.join(out, 'settings.ini'), 'w', encoding='utf-8', newline='\r\n') as f:
            f.write('\n'.join(lines))
        os.remove(old)
        print('settings carried over:', mine)
    for before, after in (('bandas.txt', 'bands.txt'), ('comandos.txt', 'commands.txt')):
        if os.path.exists(os.path.join(out, 'mods', before)) and not os.path.exists(os.path.join(out, 'mods', after)):
            os.rename(os.path.join(out, 'mods', before), os.path.join(out, 'mods', after))
    if os.path.exists(os.path.join(out, 'LEEME.txt')):
        os.remove(os.path.join(out, 'LEEME.txt'))


os.makedirs(out, exist_ok=True)
from_spanish()
binary = folder('bin')
for path in [os.path.join(BUILD, n) for n in ('wii-recomp.exe', 'title.dll')] + [os.path.join(CLANG, n) for n in DLLS]:
    shutil.copy2(path, binary)
env = dict(os.environ, PATH=CLANG + os.pathsep + os.environ['PATH'])
resource = os.path.join(BUILD, 'launcher.res.o')
subprocess.run([os.path.join(CLANG, 'windres.exe'), 'launcher.rc', '-O', 'coff', '-o', resource], check=True, env=env, cwd=os.path.join(ROOT, 'launcher'))
subprocess.run([os.path.join(CLANG, 'clang.exe'), '-O2', '-Wall', '-municode', '-mwindows', '-static',
                os.path.join(ROOT, 'launcher', 'launcher.c'), resource, '-lcomctl32', '-lcomdlg32', '-lgdi32', '-lurlmon', '-lwininet', '-luxtheme', '-o', os.path.join(out, 'FF4 The After Years.exe')], check=True, env=env)
folder('data', 'disc', 'files')
for name in ('tmd.bin', os.path.join('sys', 'main.dol'), os.path.join('sys', 'boot.bin'), os.path.join('sys', 'fst.bin')):
    target = os.path.join(out, 'data', 'disc', name)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy2(os.path.join(BUILD, 'disc', name), target)
keep(os.path.join(TOOL, 'wii', 'nand'), 'data', 'nand')
for name in os.listdir(folder('data', 'textures')):  # From before each kind had its own folder.
    if name.endswith('.tga'):
        os.remove(os.path.join(out, 'data', 'textures', name))
shutil.copytree(os.path.join(ROOT, 'textures'), os.path.join(out, 'data', 'textures'), dirs_exist_ok=True)
keep(os.path.join(BUILD, 'saves'), 'saves')
keep(os.path.join(ROOT, 'controllers.ini'), 'controllers.ini')
keep(os.path.join(ROOT, 'settings.ini'), 'settings.ini')
for where, _, names in os.walk(os.path.join(ROOT, 'mods')):
    inside = os.path.relpath(where, ROOT)
    folder(inside)
    for name in names:
        keep(os.path.join(where, name), inside, name)
with zipfile.ZipFile(os.path.join(ROOT, 'bin', 'python-embed', 'python-3.12.3-embed-amd64.zip')) as z:  # For Boss pictures, in the launcher.
    z.extractall(folder('setup', 'python'))
for name in ('boss_pictures.py', 'crystals_bosses.py', 'portraits.py'):
    shutil.copy2(os.path.join(ROOT, 'tools', name), folder('setup', 'tools'))
licenses = folder('licenses')
shutil.copy2(os.path.join(TOOL, 'LICENSE'), os.path.join(licenses, 'wii-recomp-GPLv3.txt'))
shutil.copy2(os.path.join(TOOL, 'CREDITS.md'), os.path.join(licenses, 'wii-recomp-credits.md'))
with open(os.path.join(out, 'README.txt'), 'w', encoding='utf-8-sig', newline='\r\n') as f:
    f.write('''Final Fantasy IV: The After Years - native PC version (personal use)

To play: double click "FF4 The After Years.exe", choose the options and press Play.
A shortcut with --play after the name goes straight to the game.
While playing, F1 (or pressing the left stick of a controller) opens the options:
L and R (X and C, or Page Up and Page Down) go from one menu to the next, up and down choose, left and right change, Enter (A) accepts, Backspace (B) closes. The game waits meanwhile.
The mods can be switched there too, and the language: English, French, Spanish or Portuguese (Brazil; in progress). The texts of the last two are in mods\\spanish and mods\\portuguese. What says "Restart" changes when the game is restarted.

Keys: arrows = move, Enter = accept, Backspace = cancel (hold it on the map to run), 1 = menu, 2 = change character,
      X = flee (hold it in battle) and previous in the menus, C = next, "=" = pause a battle, "-" = auto battle, F11 = full screen.
Controller: A = accept, B = cancel, X = menu, Y = change character, L = flee and previous, R = next, + = pause, - = auto battle.
Change them in F1, Controls, or in controllers.ini.
The options are kept in settings.ini.
Minus erases a saved game in the lists of Save Game and Load Game, after asking.
Saves: the "saves" folder. Copy it somewhere safe from time to time.
Bosses of the Challenge Dungeon of The Crystals: their pictures are read from mods\\bosses as the game starts. Mods, Boss pictures puts them there.
If something fails: look at log.txt.

The folder can be moved as a whole. It holds the game: don't share it.
''')
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
print('%s: %.0f MB' % (out, size / 1e6))
