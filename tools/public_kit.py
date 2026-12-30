"""Build the folder to give to others: the PC version without anything of the game, and what makes it from the player's WAD.

Usage:  python -I tools/public_kit.py <new folder> <version>      (v2026.12.27, or v2026.12.27.1 for another one the same day)
The version has to be the tag of the GitHub release: the launcher compares them to offer the update (tools/update.py).
It makes <new folder>/FF4-The-After-Years-PC and two files to publish together: its .zip, and FF4-The-After-Years-PC-source.zip with the
source of the engine (with our changes), the launcher and these tools, as the engine's license (GPLv3) asks.
Needs the engine built (ninja) and Python's own portable build in bin/python-embed (python-3.12.3-embed-amd64.zip, from python.org).
At the end it checks that no file of the game went in: main.dol, title.dll, the generated C or a content of the title.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(os.path.dirname(ROOT), 'recomp-tools', 'wii-recomp', 'recomp')
TOOL = os.path.dirname(ENGINE)
MSYS2 = r'C:\msys64\clang64'
PYTHON = os.path.join(ROOT, 'bin', 'python-embed', 'python-3.12.3-embed-amd64.zip')
GAME_DLLS = ['SDL3.dll', 'glfw3.dll', 'libiconv-2.dll', 'libshaderc_shared.dll', 'libwinpthread-1.dll']
# What clang and its linker load (ldd), and what linking title.dll reads (-Wl,--verbose).
COMPILER = ['bin/clang.exe', 'bin/ld.lld.exe', 'bin/libLLVM-*.dll', 'bin/libclang-cpp.dll', 'bin/libc++.dll', 'bin/libffi-8.dll',
            'bin/libiconv-2.dll', 'bin/libxml2-16.dll', 'bin/libz-1.dll', 'bin/zlib1.dll', 'bin/libzstd.dll', 'bin/libwinpthread-1.dll',
            'bin/libunwind.dll', 'lib/dllcrt2.o', 'lib/crtbegin.o', 'lib/crtend.o', 'lib/clang/*/lib/windows/libclang_rt.builtins-x86_64.a']
COMPILER += ['lib/lib%s.a' % n for n in ('mingw32', 'unwind.dll', 'moldname', 'mingwex', 'msvcrt', 'advapi32', 'shell32', 'user32', 'kernel32')]
# Whose files those are: MSYS2's package, the folder of its license, and what it's for.
PACKAGES = [('sdl3', 'SDL3', 'controllers'), ('glfw', 'glfw', 'the window'), ('libiconv', 'libiconv', 'text encodings'), ('shaderc', 'shaderc', 'shaders'),
            ('glslang', 'glslang', 'part of shaderc'), ('spirv-tools', 'spirv-tools', 'part of shaderc'), ('libwinpthread', 'libwinpthread', 'threads'),
            ('crt', 'crt', 'mingw-w64, the C library'), ('headers', 'headers', 'mingw-w64, its headers'), ('clang', 'clang', 'the compiler'),
            ('clang-libs', 'clang', 'the compiler'), ('lld', 'lld', 'the linker'), ('llvm-libs', 'llvm-libs', 'the compiler'),
            ('compiler-rt', 'compiler-rt', 'the compiler'), ('libc++-runtime', 'libc++', 'the compiler'), ('libunwind', 'libunwind', 'the compiler'),
            ('libffi', 'libffi', 'the compiler'), ('libxml2', 'libxml2', 'the linker'), ('zlib', 'zlib', 'the compiler'), ('zstd', 'zstd', 'the compiler')]
GENERATED = ['part0000', 'title', 'table', 'apploader', 'modules']  # Between them they ask for every header.

README = '''Final Fantasy IV: The After Years - unofficial PC version

This download doesn't hold the game. You need your own copy: the WAD of the American WiiWare version (WF4E).

FIRST TIME
1. Extract the whole folder, for example in Documents (not in Program Files).
2. Open "FF4 The After Years.exe" and choose your WAD. If you also have the DLC's, choose both, holding Ctrl.
3. Wait a few minutes while the game is made on your computer. Then press Play.
   The WAD is opened with the Wii's common key. If it isn't on your computer, it asks: read it from Dolphin's source
   on GitHub (needs the Internet), or choose your own common-key.bin or BootMii's keys.bin.
To add the DLC later: drop both WADs together on "FF4 The After Years.exe". The saves are kept.

It needs 64-bit Windows, a processor with AVX2 (most since 2013) and a graphics card with Vulkan.

UPDATING
When there is a new version of the program or of your translation, a line at the bottom of the launcher says so. Click it to download it from GitHub.
For the program, the game is made again, without the WAD.
Saves, settings and the texts you edited are kept. The version before stays in update\\old: you can delete it.
To stop looking for new versions: check_updates = no in settings.ini.

PLAYING
F1 (or pressing the left stick) opens the options: picture, sound, controls and mods.
Keys: arrows = move, Enter = A, Backspace = B, 1 = X, 2 = Y, X = L, C = R, Z = ZL, V = ZR, "=" = +, "-" = -, F11 = full screen.
Saves: the "saves" folder. Copy it somewhere safe from time to time.
The five bosses of the new Challenge Dungeon of The Crystals Part 3 borrow pictures of the game's enemies. To give them their own,
see Mods, Boss pictures: it downloads them from the Final Fantasy Wiki, or you can add those of The Spriters Resource by hand.
If something fails: look at setup-log.txt (making the game) or log.txt (playing).

Once the game is made, this folder holds it: don't share it then. Share the original download.
Free software under the GPLv3, made with wii-recomp (see "licenses"); the source is published beside this download. Not affiliated with or endorsed by Square Enix or Nintendo.
'''

SOURCE_README = '''Source of the unofficial PC version of Final Fantasy IV: The After Years. It holds nothing of the game.

recomp-tools/wii-recomp   The engine, GPLv3 or later (LICENSE): https://github.com/Zontex/wii-recomp, commit
                          %s, with the changes of
                          ff4tay-recomp/patches/wii-recomp-0001-ff4tay.patch already made (December 2026): the F1 options,
                          filters, high resolution textures, mods and a fix for the texture coordinates.
ff4tay-recomp             The launcher, the mods' texts and the tools, GPLv3 or later (LICENSE).

To build, on Windows with MSYS2 in C:\\msys64 (CLANG64: clang, lld, ninja, glfw, sdl3, vulkan-headers, vulkan-loader, shaderc) and Python 3.12,
keep the two folders as they are here. In recomp-tools/wii-recomp/recomp:
  python translate/build_file.py build      (make the folder "build" first)
  ninja -C build wii-recomp.exe             (the engine)
Then, in ff4tay-recomp, the game from your own WAD:
  python tools/from_wad.py --game <folder> game.wad [dlc.wad]
tools/public_kit.py shows which files make up the download.
'''


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.sha1(f.read()).digest()


def main():
    if len(sys.argv) != 3 or not re.fullmatch(r'v\d{4}\.\d\d\.\d\d(\.\d+)?', sys.argv[2]):
        sys.exit(__doc__)
    release = os.path.abspath(sys.argv[1])
    if os.path.exists(release):
        sys.exit('that folder already exists')
    out = os.path.join(release, 'FF4-The-After-Years-PC')
    build = os.path.join(ENGINE, 'build')
    clang = os.path.join(MSYS2, 'bin', 'clang.exe')
    environment = dict(os.environ, PATH=os.path.join(MSYS2, 'bin') + os.pathsep + os.environ['PATH'])

    def copy(source, *parts):
        target = os.path.join(out, *parts)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(source, target)

    # The program.
    copy(os.path.join(build, 'wii-recomp.exe'), 'bin', 'wii-recomp.exe')
    for name in GAME_DLLS:
        copy(os.path.join(MSYS2, 'bin', name), 'bin', name)
    resource = os.path.join(build, 'launcher.res.o')
    subprocess.run([os.path.join(MSYS2, 'bin', 'windres.exe'), 'launcher.rc', '-O', 'coff', '-o', resource], check=True, env=environment, cwd=os.path.join(ROOT, 'launcher'))
    subprocess.run([clang, '-O2', '-Wall', '-municode', '-mwindows', '-static', os.path.join(ROOT, 'launcher', 'launcher.c'), resource,
                    '-lcomctl32', '-lcomdlg32', '-lgdi32', '-lurlmon', '-lwininet', '-luxtheme', '-o', os.path.join(out, 'FF4 The After Years.exe')], check=True, env=environment)
    os.makedirs(os.path.join(out, 'saves'))
    copy(os.path.join(ROOT, 'controllers.ini'), 'controllers.ini')
    with open(os.path.join(ROOT, 'settings.ini'), 'rb') as f:
        settings, off = re.subn(rb'(?m)^(mod_\w+ *= *)yes', rb'\1no', f.read())
    with open(os.path.join(ROOT, 'launcher', 'launcher.c'), encoding='utf-8') as f:
        mods = set(re.findall(r'\{L"[^"]+", L"(mod_\w+)"', f.read()))
    if not mods or any(not re.search(rb'(?m)^%s *= *no' % m.encode(), settings) for m in mods):  # A missing one would count as on.
        sys.exit('settings.ini does not have all the mods')
    with open(os.path.join(out, 'settings.ini'), 'wb') as f:
        f.write(settings)
    print('%d mods, all off' % off)
    for kind in ('text', 'windows'):
        for path in glob.glob(os.path.join(ROOT, 'textures', kind, '*.tga')):
            copy(path, 'data', 'textures', kind, os.path.basename(path))
    copy(os.path.join(TOOL, 'LICENSE'), 'licenses', 'wii-recomp-GPLv3.txt')
    copy(os.path.join(TOOL, 'CREDITS.md'), 'licenses', 'wii-recomp-credits.md')
    for folder in {folder for _, folder, _ in PACKAGES}:
        shutil.copytree(os.path.join(MSYS2, 'share', 'licenses', folder), os.path.join(out, 'licenses', folder))
    write_third_party(os.path.join(out, 'licenses', 'THIRD-PARTY.txt'))
    os.makedirs(os.path.join(out, 'mods'))
    for name in os.listdir(os.path.join(ROOT, 'mods')):
        if os.path.isdir(os.path.join(ROOT, 'mods', name)):  # A translation: the launcher downloads it from ff4tay-translations.
            continue
        write_mod(os.path.join(ROOT, 'mods', name), os.path.join(out, 'mods', name))

    with open(os.path.join(out, 'README.txt'), 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write(README)

    # The version, and the mods' texts as they are published: the update tells by them which ones the player has edited.
    texts = {}
    for name in sorted(os.listdir(os.path.join(out, 'mods'))):
        with open(os.path.join(out, 'mods', name), 'rb') as f:
            texts[name] = hashlib.sha256(f.read()).hexdigest()
    os.makedirs(os.path.join(out, 'setup'))
    with open(os.path.join(out, 'setup', 'version.json'), 'w', encoding='utf-8') as f:
        json.dump({'version': sys.argv[2], 'mods': texts}, f, indent=1)

    # The translator, with the console's headers and its import library.
    for path in glob.glob(os.path.join(ENGINE, 'translate', '*.*')):
        copy(path, 'setup', 'engine', 'translate', os.path.basename(path))
    copy(os.path.join(build, 'libconsole.a'), 'setup', 'engine', 'build', 'libconsole.a')
    for name in ('from_wad.py', 'apply_hooks.py', 'boss_pictures.py', 'crystals_bosses.py', 'portraits.py', 'update.py'):  # The three before the last: Boss pictures.
        copy(os.path.join(ROOT, 'tools', name), 'setup', 'tools', name)

    # The compiler: only the files used, with the headers the generated C asks for.
    for pattern in COMPILER:
        found = glob.glob(os.path.join(MSYS2, pattern))
        if not found:
            sys.exit('missing: ' + pattern)
        for path in found:
            copy(path, 'setup', 'compiler', os.path.relpath(path, MSYS2))
    headers = {os.path.join(ENGINE, 'runtime', n) for n in ('cpu.h', 'guest_memory.h', 'title.h', 'modules.h')}  # build_file.py reads them all.
    # And those that the hooks (apply_hooks.py) made ask for others of the engine.
    hooked = [os.path.basename(path)[:-2] for path in sorted(glob.glob(os.path.join(build, 'generated', '*.c'))) if b'#include "../../runtime/' in open(path, 'rb').read()]
    for name in dict.fromkeys(GENERATED + hooked):
        listed = subprocess.run([clang, '-M', '-I../runtime/win', '-march=x86-64-v3', '-D_FILE_OFFSET_BITS=64', 'generated/%s.c' % name],
                                cwd=build, env=environment, stdout=subprocess.PIPE, text=True, check=True).stdout
        headers.update(os.path.normpath(os.path.join(build, word)) for word in listed.replace('\\\n', ' ').split() if word.endswith('.h'))
    for path in headers:
        for base, parts in ((MSYS2, ('setup', 'compiler')), (os.path.join(ENGINE, 'runtime'), ('setup', 'engine', 'runtime'))):
            if os.path.normcase(path).startswith(os.path.normcase(base + os.sep)):
                copy(path, *parts, os.path.relpath(path, base))

    # Python. Its ._pth file is the whole list of places it imports from.
    python = os.path.join(out, 'setup', 'python')
    with zipfile.ZipFile(PYTHON) as z:
        z.extractall(python)
    copy(os.path.join(python, 'LICENSE.txt'), 'licenses', 'python', 'LICENSE.txt')
    with open(glob.glob(os.path.join(python, '*._pth'))[0], 'w') as f:
        f.write('python312.zip\n.\n..\\engine\\translate\n..\\tools\n')

    source = os.path.join(release, 'source')
    write_source(source)

    # Nothing of the game.
    nand = os.path.join(TOOL, 'wii', 'nand')
    game = [os.path.join(build, 'title.dll'), os.path.join(build, 'disc', 'sys', 'main.dol')] + glob.glob(os.path.join(build, 'generated', '*'))
    game += glob.glob(os.path.join(nand, 'title', '0001000[15]', '*', '*', '*')) + glob.glob(os.path.join(nand, 'shared1', '*'))
    known = {digest(path) for path in game if os.path.isfile(path)}
    size = 0
    for folder, _, names in os.walk(release):
        for name in names:
            path = os.path.join(folder, name)
            size += os.path.getsize(path)
            if digest(path) in known or name in ('title.dll', 'main.dol') or name.endswith(('.app', '.wad', '.tmd', '.tik')):
                sys.exit('%s is part of the game: do not share this folder' % path)
    for folder, name in ((out, 'FF4-The-After-Years-PC'), (source, 'FF4-The-After-Years-PC-source')):
        shutil.make_archive(os.path.join(release, name), 'zip', *((release, name) if folder == out else (source, None)))
    shutil.rmtree(source)
    print('publish both zips in a release with the tag %s' % sys.argv[2])
    print('%s: %.0f MB, none of %d known files of the game' % (out, size / 1e6, len(known)))


def write_third_party(path):
    """What is bundled, its version, and where its source is."""
    lines = ['What this download carries besides wii-recomp. The license of each is in the folder named after it.', '',
             'Python 3.12.3 (python/): https://www.python.org/downloads/release/python-3123/', '',
             'From MSYS2 (CLANG64), unchanged. The source of each: https://repo.msys2.org/mingw/sources/', '']
    for package, folder, what in PACKAGES:
        full = 'mingw-w64-clang-x86_64-' + package
        found = subprocess.run([r'C:\msys64\usr\bin\pacman.exe', '-Qi', full], stdout=subprocess.PIPE, text=True, env=dict(os.environ, LC_ALL='C'))
        if found.returncode:  # Only needed to build shaderc: no version to tell.
            lines.append('%-16s %-32s %s/' % (package, '(inside shaderc)', folder) + '  ' + what)
            continue
        values = dict(re.findall(r'^(\w+) *: (.*)$', found.stdout, re.M))
        lines.append('%-16s %-32s %s/  %s  [%s]' % (package, values['Version'], folder, what, values.get('Licenses', '?').strip()))
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')


def write_source(target):
    """The engine as it was built, and this repository without the quotes of the game."""
    for base, folder in ((TOOL, 'recomp-tools/wii-recomp'), (ROOT, 'ff4tay-recomp')):
        listed = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=base, stdout=subprocess.PIPE, check=True).stdout
        for name in sorted(set(listed.decode().split('\0')) - {''}):
            path, to = os.path.join(base, name), os.path.join(target, folder, name)
            if not os.path.isfile(path) or name.startswith('docs/screenshots/features/'):  # Those pictures are only for the web page.
                continue
            os.makedirs(os.path.dirname(to), exist_ok=True)
            if base == ROOT and name.startswith('mods/'):
                write_mod(path, to)
            else:
                shutil.copy2(path, to)
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=TOOL, stdout=subprocess.PIPE, text=True, check=True).stdout.strip()
    with open(os.path.join(target, 'README.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(SOURCE_README % commit)


def write_mod(source, target):
    """The mod's texts without the notes that quote the game's own ("# 0. Original: ...")."""
    with open(source, 'rb') as f:
        lines = f.read().split(b'\n')
    kept = [re.sub(rb'^(# \d+\.) Original: .*?(\r?)$', rb'\1\2', line) for line in lines]
    with open(target, 'wb') as f:
        f.write(b'\n'.join(kept).replace(b' The original is noted above each one.', b''))
    print('%s: %d quotes of the game left out' % (os.path.basename(source), sum(a != b for a, b in zip(lines, kept))))


if __name__ == '__main__':
    main()
