"""Make the game from the player's own WAD: its data, and bin/title.dll (its code, translated and compiled here).

Usage:  python from_wad.py [--key common-key.bin] --game <game folder> game.wad [dlc.wad]
Without --key it looks for common-key.bin or BootMii's keys.bin beside the WADs, in the game folder and in Dolphin's,
`--key dolphin` reads it instead from Dolphin's source on GitHub (see from_dolphin), which needs the Internet.
The WADs can come in any order; the DLC is optional. Saves and settings are not touched. If the folder already has
data/nand or data/disc it stops, unless --replace is given. Nothing is put in the folder until everything has worked.
With the DLC's WAD alone, in a folder where the game is already made, it only adds the DLC (see add_dlc): no compiling.
`--rebuild <title.dll> --game <game folder>` only makes the code again, from the folder's own main.dol and without a WAD: for update.py.
It runs in this repository, or inside the kit made by public_kit.py, with the translator and the compiler beside it.
"""
import argparse
import ctypes
import glob
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP = os.path.dirname(HERE)  # The kit's "setup" folder, or this repository.
IN_KIT = os.path.isdir(os.path.join(SETUP, 'engine'))
ENGINE = os.path.join(SETUP, 'engine') if IN_KIT else os.path.join(os.path.dirname(SETUP), 'recomp-tools', 'wii-recomp', 'recomp')
CLANG = os.path.join(SETUP, 'compiler', 'bin', 'clang.exe') if IN_KIT else r'C:\msys64\clang64\bin\clang.exe'
CONSOLE = os.path.join(ENGINE, 'build', 'libconsole.a')
GAME, DLC = '0001000157463445', '0001000577463445'  # WF4E and wF4E: the American version.
MAIN_DOL = 'd95626c0fd165f12378475a2e29685ad0b4f6ca4'  # SHA-1 of the only executable the hooks and mods were made for.
COMMON_KEY = 'ebeae6d2762d4d3ea160a6d8327fac9a25f8062b'  # SHA-1 of the Wii's common key, to check the one found.
# Where Dolphin keeps it (IOSC.cpp, the Retail console): a fixed commit first, so that a change of theirs can't break it.
DOLPHIN = ['https://raw.githubusercontent.com/dolphin-emu/dolphin/%s/Source/Core/Core/IOS/IOSC.cpp' % commit
           for commit in ('f581ec5f3258156d48ed224b63122c9df48ed803', 'master')]
NEEDS_KEY = 3  # What it returns if the common key is missing: the launcher asks for it.
PROGRAM_INDEX = 1  # The content with the game's executable, compressed.


def stop(text):
    sys.exit('stop: ' + text)


def aes_decrypt(key, iv, data):
    """AES-128-CBC without padding, by Windows itself (bcrypt.dll)."""
    lib = ctypes.WinDLL('bcrypt')
    wide, pointer, number = ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_ulong
    lib.BCryptOpenAlgorithmProvider.argtypes = [pointer, wide, wide, number]
    lib.BCryptSetProperty.argtypes = [pointer, wide, pointer, number, number]
    lib.BCryptGenerateSymmetricKey.argtypes = [pointer, pointer, pointer, number, pointer, number, number]
    lib.BCryptDecrypt.argtypes = [pointer, pointer, number, pointer, pointer, number, pointer, number, pointer, number]
    lib.BCryptDestroyKey.argtypes = [pointer]
    lib.BCryptCloseAlgorithmProvider.argtypes = [pointer, number]

    def check(status):
        if status:
            stop('Windows could not decrypt (0x%08X)' % (status & 0xFFFFFFFF))
    algorithm, handle, done = pointer(), pointer(), number()
    check(lib.BCryptOpenAlgorithmProvider(ctypes.byref(algorithm), 'AES', None, 0))
    mode = ctypes.create_unicode_buffer('ChainingModeCBC')
    check(lib.BCryptSetProperty(algorithm, 'ChainingMode', mode, ctypes.sizeof(mode), 0))
    check(lib.BCryptGenerateSymmetricKey(algorithm, ctypes.byref(handle), None, 0, key, len(key), 0))
    vector, out = ctypes.create_string_buffer(iv, 16), ctypes.create_string_buffer(len(data))
    check(lib.BCryptDecrypt(handle, data, len(data), None, vector, 16, out, len(data), ctypes.byref(done), 0))
    lib.BCryptDestroyKey(handle)
    lib.BCryptCloseAlgorithmProvider(algorithm, 0)
    return out.raw[:done.value]


def decompress(data):
    """Nintendo's LZ77, type 0x11."""
    if data[0] != 0x11:
        stop('the executable is not compressed as expected')
    size, at, out = int.from_bytes(data[1:4], 'little'), 4, bytearray()
    if not size:
        size, at = int.from_bytes(data[4:8], 'little'), 8
    while len(out) < size:
        flags = data[at]
        at += 1
        for bit in range(7, -1, -1):
            if len(out) >= size:
                break
            if not flags >> bit & 1:
                out.append(data[at])
                at += 1
                continue
            kind = data[at] >> 4
            if kind > 1:
                count, at = kind + 1, at
            elif kind == 0:
                count, at = ((data[at] & 15) << 4 | data[at + 1] >> 4) + 0x11, at + 1
            else:
                count, at = ((data[at] & 15) << 12 | data[at + 1] << 4 | data[at + 2] >> 4) + 0x111, at + 2
            back = ((data[at] & 15) << 8 | data[at + 1]) + 1
            at += 2
            for _ in range(count):
                out.append(out[-back])
    return bytes(out[:size])


class Wad:
    def __init__(self, path):
        with open(path, 'rb') as f:
            self.data = data = f.read()
        self.path = path
        if len(data) < 64 or data[4:6] not in (b'Is', b'ib'):
            stop('%s is not a WAD' % path)
        header, _, _, certificates, revoked, ticket, tmd, _, _ = struct.unpack('>I2sH6I', data[:32])
        at = self.round(header) + self.round(certificates) + self.round(revoked)
        self.ticket = data[at:at + ticket]
        at += self.round(ticket)
        self.tmd = data[at:at + tmd]
        self.start = at + self.round(tmd)
        if len(self.ticket) < 0x2A4 or len(self.tmd) < 0x1E4:
            stop('%s is cut short' % path)
        self.title = self.tmd[0x18C:0x194].hex()

    @staticmethod
    def round(size):
        return size + 63 & ~63

    def contents(self, common_key):
        """(id, index, type, bytes) of each content, checked against the hash in the WAD."""
        key = aes_decrypt(common_key, self.ticket[0x1DC:0x1E4] + bytes(8), self.ticket[0x1BF:0x1CF])
        at = self.start
        for i in range(struct.unpack('>H', self.tmd[0x1DE:0x1E0])[0]):
            entry = self.tmd[0x1E4 + 36 * i:0x1E4 + 36 * (i + 1)]
            number, index, kind, size = struct.unpack('>IHHQ', entry[:16])
            body = aes_decrypt(key, entry[4:6] + bytes(14), self.data[at:at + (size + 15 & ~15)])[:size]
            if hashlib.sha1(body).digest() != entry[16:]:
                stop('content %d of %s is wrong: the common key is not the right one, or the WAD is damaged' % (index, self.path))
            yield number, index, kind, body
            at += self.round(size)


def american_console():
    """setting.txt, scrambled as the Wii keeps it. Without it the engine makes a European console."""
    text = 'AREA=USA\r\nMODEL=RVL-001(USA)\r\nDVD=0\r\nMPCH=0x7FFE\r\nCODE=LU\r\nSERNO=000000000\r\nVIDEO=NTSC\r\nGAME=US\r\n'
    data, key = bytearray(text.encode().ljust(256, b'\0')), 0x73B5DBFA
    for i in range(256):
        data[i] ^= key & 0xFF
        key = (key >> 31 | key << 1) & 0xFFFFFFFF
    return bytes(data)


def extract(wads, common_key, out):
    """data/nand and data/disc as the engine wants them."""
    def put(path, data):
        path = os.path.join(out, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
    shared = []
    for wad in wads:
        folder = wad.title[:8] + '/' + wad.title[8:]
        put('nand/title/%s/content/title.tmd' % folder, wad.tmd)
        put('nand/ticket/%s.tik' % folder, wad.ticket)
        for number, index, kind, body in wad.contents(common_key):
            if kind & 0x8000:  # Shared between titles: found by its hash.
                digest = hashlib.sha1(body).digest()
                if digest not in shared:
                    put('nand/shared1/%08x.app' % len(shared), body)
                    shared.append(digest)
            else:
                put('nand/title/%s/content/%08x.app' % (folder, number), body)
            if wad.title == GAME and index == PROGRAM_INDEX:
                program = decompress(body)
                if hashlib.sha1(program).hexdigest() != MAIN_DOL:
                    stop('this is another version of the game: its executable is not the one the mods were made for')
                put('disc/sys/main.dol', program)
                put('disc/tmd.bin', wad.tmd)
    put('nand/shared1/content.map', b''.join(b'%08x' % i + digest for i, digest in enumerate(shared)))
    put('nand/title/00000001/00000002/data/setting.txt', american_console())
    put('disc/sys/boot.bin', bytes(0x440))
    put('disc/sys/fst.bin', b'\1' + bytes(10) + b'\1\0')
    os.makedirs(os.path.join(out, 'disc', 'files'), exist_ok=True)


def add_dlc(wad, common_key, data):
    """The DLC beside a game made without it: its contents and ticket go into data/nand, the program stays as it is."""
    nand = os.path.join(data, 'nand')
    with tempfile.TemporaryDirectory(prefix='from-wad-', dir=data) as fresh:
        print('Reading the WAD...', flush=True)
        extract([wad], common_key, fresh)
        new = os.path.join(fresh, 'nand')
        shared_map = os.path.join(nand, 'shared1', 'content.map')
        with open(shared_map, 'rb') as f:
            entries = f.read()
        with open(os.path.join(new, 'shared1', 'content.map'), 'rb') as f:
            added = f.read()
        known = {entries[at + 8:at + 28] for at in range(0, len(entries), 28)}
        for at in range(0, len(added), 28):  # Shared contents: numbered after those already there.
            digest = added[at + 8:at + 28]
            if digest not in known:
                number = len(entries) // 28
                shutil.copyfile(os.path.join(new, 'shared1', added[at:at + 8].decode() + '.app'), os.path.join(nand, 'shared1', '%08x.app' % number))
                entries += b'%08x' % number + digest
                known.add(digest)
        for name in (os.path.join('ticket', DLC[:8], DLC[8:] + '.tik'), os.path.join('title', DLC[:8], DLC[8:])):
            target = os.path.join(nand, name)
            if os.path.isdir(target):
                shutil.rmtree(target)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.replace(os.path.join(new, name), target)
        with open(shared_map, 'wb') as f:
            f.write(entries)
    print('Done, the DLC is added.')


def read_key(path):
    """The common key from a file of 16 bytes, or from BootMii's keys.bin."""
    with open(path, 'rb') as f:
        data = f.read(1025)
    return data if len(data) == 16 else data[0x114:0x124] if len(data) == 1024 else None


def from_dolphin():
    """The common key from Dolphin's source, which carries it, so that the player needs only the WAD. None without the Internet."""
    for url in DOLPHIN:
        try:
            with urllib.request.urlopen(url, timeout=30) as answer:
                source = answer.read().decode('utf-8', 'replace')
        except OSError:
            continue
        found = re.search(r'case ConsoleType::Retail:\s*m_key_entries\[HANDLE_COMMON_KEY\]\s*=\s*\{[^{]*\{\{([^}]*)\}\}', source)
        if found:
            key = bytes(int(byte, 16) for byte in re.findall(r'0x([0-9a-fA-F]{2})', found.group(1)))
            if hashlib.sha1(key).hexdigest() == COMMON_KEY:
                print('common key: from Dolphin\'s source')
                return key
    return None


def find_key(folders):
    for folder in folders:
        for name in ('common-key.bin', 'keys.bin'):
            path = os.path.join(folder, name)
            if os.path.isfile(path) and read_key(path):
                return read_key(path)
    print('stop: the common key was not found')
    sys.exit(NEEDS_KEY)


def run(command, **options):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', **options)
    if result.returncode:
        stop('%s failed:\n%s' % (os.path.basename(command[0]), result.stdout[-4000:]))


def translate_and_compile(disc, work):
    """The game's code: PowerPC -> C -> title.dll. The C includes ../../runtime, so the work goes inside the engine's folder."""
    sys.path.insert(0, os.path.join(ENGINE, 'translate'))
    import build_file
    from pathlib import Path
    generated, objects = os.path.join(work, 'generated'), os.path.join(work, 'obj')
    os.makedirs(objects)
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PATH=os.path.dirname(CLANG) + os.pathsep + os.environ['PATH'])
    start = time.time()
    run([sys.executable, os.path.join(ENGINE, 'translate', 'emit.py'), os.path.join(disc, 'sys', 'main.dol'), generated, '--all-code', '--virtual-bluetooth'], env=environment)
    run([sys.executable, os.path.join(HERE, 'apply_hooks.py'), generated], env=environment)
    print('The code is translated (%.0f s). Compiling it, which is the longest part...' % (time.time() - start), flush=True)
    start = time.time()
    flags = [build_file.GAME_OPTIMIZATION] + build_file.FLAGS.split() + ['-fPIC', '-fvisibility=hidden', build_file.interface_check(Path(ENGINE, 'runtime'))]
    names = sorted(n[:-2] for n in os.listdir(generated) if n.endswith('.c'))
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        jobs = [pool.submit(run, [CLANG] + flags + ['-c', 'generated/%s.c' % n, '-o', 'obj/%s.o' % n], cwd=work, env=environment) for n in names]
        try:
            for i, job in enumerate(jobs):
                job.result()
                print('\r  compiled %d of %d' % (i + 1, len(jobs)), end='', flush=True)
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    library = os.path.join(work, 'title.dll')
    run([CLANG] + ['obj/%s.o' % n for n in names] + ['-o', library, '-shared', os.path.join(ENGINE, 'translate', 'title.def'), CONSOLE], cwd=work, env=environment)
    print(' in %.0f s' % (time.time() - start), flush=True)
    return library


def rebuild(library, data):
    """title.dll again, for a new version of the mods or the engine."""
    disc = os.path.join(data, 'disc')
    program = os.path.join(disc, 'sys', 'main.dol')
    if not os.path.isfile(program):
        stop('%s is missing' % program)
    with open(program, 'rb') as f:
        if hashlib.sha1(f.read()).hexdigest() != MAIN_DOL:
            stop('%s is not the executable the mods were made for' % program)
    with tempfile.TemporaryDirectory(prefix='build-wad-', dir=ENGINE) as work:
        shutil.copyfile(translate_and_compile(disc, work), library + '.part')
    os.replace(library + '.part', library)
    print('Done.')


def main():
    parser = argparse.ArgumentParser(description='Make the game from your own WAD.')
    parser.add_argument('--key', help="the Wii's common key: a file of 16 bytes, BootMii's keys.bin, or dolphin (from Dolphin's source, with the Internet)")
    parser.add_argument('--game', required=True, help='the folder of the PC version')
    parser.add_argument('--replace', action='store_true', help='replace the data that is already there')
    parser.add_argument('--rebuild', metavar='TITLE.DLL', help='only make the code again, there, from the game already in the folder')
    parser.add_argument('wads', nargs='*')
    options = parser.parse_args()
    if bool(options.wads) == bool(options.rebuild):
        parser.error('give the WADs, or --rebuild')
    for path in [CLANG, CONSOLE] + ([options.key] if options.key else []) + options.wads:
        if not os.path.isfile(path):
            stop('%s is missing' % path)
    if options.rebuild:
        return rebuild(os.path.abspath(options.rebuild), os.path.join(os.path.abspath(options.game), 'data'))
    wads = {wad.title: wad for wad in map(Wad, options.wads)}
    for title in wads:
        if title not in (GAME, DLC):
            stop('%s is another title (%s)' % (wads[title].path, title))
    data = os.path.join(os.path.abspath(options.game), 'data')
    made = os.path.isfile(os.path.join(data, 'nand', 'title', GAME[:8], GAME[8:], 'content', 'title.tmd')) and \
        os.path.isfile(os.path.join(data, 'nand', 'shared1', 'content.map')) and os.path.isfile(os.path.join(os.path.dirname(data), 'bin', 'title.dll'))
    if GAME not in wads and not made:
        stop('none of these is the American version of the game (WF4E)' + (', and the DLC alone needs the game made first' if DLC in wads else ''))
    home = os.path.expanduser('~')
    if options.key == 'dolphin':
        common_key = from_dolphin()
        if not common_key:
            print('stop: the common key could not be read from Dolphin\'s source (no Internet?)')
            sys.exit(NEEDS_KEY)
    else:
        common_key = read_key(options.key) if options.key else find_key([os.path.dirname(os.path.abspath(p)) for p in options.wads] + [
            os.path.abspath(options.game), os.path.join(home, 'Documents', 'Dolphin Emulator', 'Wii'),
            os.path.join(os.environ.get('APPDATA', home), 'Dolphin Emulator', 'Wii')])
    if not common_key:
        stop('%s is not a key: it has to have 16 bytes, or be the keys.bin of BootMii' % options.key)
    if GAME not in wads:
        return add_dlc(wads[DLC], common_key, data)
    there = [n for n in ('nand', 'disc') if os.path.exists(os.path.join(data, n))]
    if there and not options.replace:
        stop('%s already has %s' % (data, ' and '.join(there)))
    os.makedirs(data, exist_ok=True)
    binary = os.path.join(os.path.dirname(data), 'bin')
    os.makedirs(binary, exist_ok=True)
    for left in glob.glob(os.path.join(glob.escape(data), 'from-wad-*')) + glob.glob(os.path.join(glob.escape(ENGINE), 'build-wad-*')):
        shutil.rmtree(left, ignore_errors=True)  # From a run that was cut off.
    with tempfile.TemporaryDirectory(prefix='from-wad-', dir=data) as fresh, tempfile.TemporaryDirectory(prefix='build-wad-', dir=ENGINE) as work:
        print('Reading the WAD%s...' % ('s' if len(wads) > 1 else ''), flush=True)
        extract([wads[title] for title in (GAME, DLC) if title in wads], common_key, fresh)
        print('Making the program (once, it takes a few minutes)...', flush=True)
        library = translate_and_compile(os.path.join(fresh, 'disc'), work)
        for name in ('nand', 'disc'):
            target = os.path.join(data, name)
            if os.path.exists(target):
                shutil.rmtree(target)
            os.rename(os.path.join(fresh, name), target)
        shutil.copyfile(library, os.path.join(binary, 'title.part'))
        os.replace(os.path.join(binary, 'title.part'), os.path.join(binary, 'title.dll'))  # Last and whole: with it the game is complete.
    print('Done. Without the DLC.' if DLC not in wads else 'Done, with the DLC.')


if __name__ == '__main__':
    main()
