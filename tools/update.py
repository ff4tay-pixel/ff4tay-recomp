"""Update the PC version to the newest release on GitHub. The launcher runs it with the Python of setup/.

Usage:  python update.py check|prepare|install|recover --game <game folder> [--wait <process id>]
check    prints "new <version> <MB>" if there is a newer release; nothing otherwise, or without the Internet.
prepare  downloads it to update/new, checks its SHA-256 and makes the game's code there, from data/disc/sys/main.dol: no WAD needed.
         The installed version isn't touched.
install  runs from update/run, once the launcher (--wait) has closed: puts the new version in place, and the one before in update/old.
         If something fails, everything goes back. Then it opens the launcher, which shows update/result.txt.
recover  finishes or undoes an install that was cut off (update/installing.json is still there).
Kept: saves, controllers.ini, what the game writes (bestiary.txt...), data/nand, data/disc, the translations, the pictures of the bosses,
the mods' texts that the player edited (the new one goes beside it, as <name>.new.txt), and settings.ini, which only gets the options it lacks.
Only a folder with setup/version.json (public_kit.py writes it) looks for updates: the one made by package.py doesn't.
"""
import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
import zipfile

LATEST = 'https://api.github.com/repos/ff4tay-pixel/ff4tay-recomp/releases/latest'  # Without drafts or pre-releases.
ASSET = 'FF4-The-After-Years-PC.zip'
ROOT = 'FF4-The-After-Years-PC'  # The only folder in it.
PROGRAM = 'FF4 The After Years.exe'
VERSION = os.path.join('setup', 'version.json')
SPACE = 1200  # MB: the download, the new version, the one before and the compiler's files.


def stop(text):
    sys.exit('stop: ' + text)


def order(version):
    """v2026.12.27 or v2026.12.27.1 as numbers to compare, or None."""
    found = re.fullmatch(r'v(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?', version or '')
    return tuple(int(n or 0) for n in found.groups()) if found else None


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read_version(folder):
    """setup/version.json: {"version": ..., "mods": {file: SHA-256 as it was published}}."""
    try:
        with open(os.path.join(folder, VERSION), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def fetch(url, path, size=0):
    """Download to a file. If Python doesn't trust the certificate (Windows gets some only when it needs them), with Windows' own curl."""
    try:
        with urllib.request.urlopen(url, timeout=20) as answer, open(path, 'wb') as f:
            done = shown = 0
            while block := answer.read(1 << 18):
                f.write(block)
                done += len(block)
                if size and done >> 20 != shown:
                    shown = done >> 20
                    print('downloaded %d of %d' % (shown, size >> 20), flush=True)
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ssl.SSLCertVerificationError):
            raise
        curl = os.path.join(os.environ['SystemRoot'], 'System32', 'curl.exe')
        if subprocess.run([curl, '-fsSL', '--connect-timeout', '20', '-o', path, url]).returncode:
            raise


def newest(folder):
    """The latest release if it is newer than the one installed and can be checked: version, address, size, SHA-256."""
    mine = order(read_version(folder).get('version'))
    if not mine:
        return None
    work = os.path.join(folder, 'update')
    os.makedirs(work, exist_ok=True)
    answer = os.path.join(work, 'latest.json')
    fetch(LATEST, answer)
    with open(answer, encoding='utf-8') as f:
        release = json.load(f)
    os.remove(answer)
    theirs = order(release['tag_name'])
    if not theirs or theirs <= mine:
        return None
    for asset in release['assets']:
        kind, _, value = (asset.get('digest') or '').partition(':')
        if asset['name'] == ASSET and kind == 'sha256':
            return release['tag_name'], asset['browser_download_url'], asset['size'], value
    return None


def clean(work):
    for name in ('new', 'part', 'run'):
        shutil.rmtree(os.path.join(work, name), ignore_errors=True)


def check(folder):
    clean(os.path.join(folder, 'update'))
    try:
        found = newest(folder)
    except (OSError, ValueError, KeyError):
        return
    if found:
        print('new %s %d' % (found[0], found[2] >> 20))


def prepare(folder):
    work = os.path.join(folder, 'update')
    try:
        found = newest(folder)
    except (OSError, ValueError, KeyError) as error:
        stop('GitHub could not be read (%s). Is there an Internet connection?' % error)
    if not found:
        stop('there is no newer version now')
    version, url, size, expected = found
    clean(work)
    shutil.rmtree(os.path.join(work, 'old'), ignore_errors=True)
    if shutil.disk_usage(folder).free >> 20 < SPACE:
        stop('there is not enough free space: the update needs about %d MB' % SPACE)
    part, new, run = (os.path.join(work, name) for name in ('part', 'new', 'run'))
    os.makedirs(part)
    print('Downloading %s (%d MB)...' % (version, size >> 20), flush=True)
    package = os.path.join(part, ASSET)
    try:
        fetch(url, package, size)
    except OSError as error:
        stop('the download was cut off (%s). The version you have stays as it was' % error)
    if os.path.getsize(package) != size or digest(package) != expected:
        stop('the download is damaged. The version you have stays as it was; try again')
    print('Extracting it...', flush=True)
    with zipfile.ZipFile(package) as z:
        z.extractall(part)
    os.remove(package)
    if read_version(os.path.join(part, ROOT)).get('version') != version:  # It would offer the same update for ever.
        stop('the download is not version %s' % version)
    again(os.rename, os.path.join(part, ROOT), new)
    shutil.rmtree(part, ignore_errors=True)
    print('Making the program again (it takes a few minutes)...', flush=True)
    made = subprocess.run([os.path.join(new, 'setup', 'python', 'python.exe'), '-X', 'utf8', '-u', os.path.join(new, 'setup', 'tools', 'from_wad.py'),
                           '--rebuild', os.path.join(new, 'bin', 'title.dll'), '--game', folder])
    if made.returncode or not os.path.isfile(os.path.join(new, 'bin', 'title.dll')):
        sys.exit(made.returncode or 1)  # It has already said why.
    # What installs it is the new version's, in a folder that isn't moved.
    shutil.copytree(os.path.join(new, 'setup', 'python'), os.path.join(run, 'python'))
    shutil.copy2(os.path.join(new, 'setup', 'tools', 'update.py'), run)
    print('Ready to install.')


def merge_settings(mine, new):
    """The player's settings.ini, with the options it lacks added at the end as they come (the mods, off) with their notes."""
    key = re.compile(rb'\s*([^;\[=\s][^=]*?)\s*=')
    has = {found[1].lower() for found in map(key.match, mine.splitlines()) if found}
    notes, added = [], []
    for line in new.splitlines():
        found = key.match(line)
        if line.startswith(b';'):
            notes.append(line)
            continue
        if found and found[1].lower() not in has:
            added += notes + [line]
        notes = []
    if not added:
        return mine
    end = b'\r\n' if b'\r\n' in mine else b'\n'
    return mine.rstrip() + end + end + end.join(added) + end


def plan(folder, new):
    """What changes, in order: paths inside both folders, the program last."""
    items = []
    before = read_version(folder).get('mods', {})
    for name in sorted(os.listdir(new)):
        path = os.path.join(new, name)
        if name in ('saves', PROGRAM) or name == 'controllers.ini' and os.path.exists(os.path.join(folder, name)):
            continue
        if name == 'settings.ini' and os.path.exists(os.path.join(folder, name)):
            with open(os.path.join(folder, name), 'rb') as f, open(path, 'rb') as g:
                mine, theirs = f.read(), g.read()
            merged = merge_settings(mine, theirs)
            if merged == mine:
                continue
            with open(path, 'wb') as f:
                f.write(merged)
            items.append(name)
        elif name == 'mods':
            for text in sorted(os.listdir(path)):
                item, there = os.path.join(name, text), os.path.join(folder, name, text)
                if os.path.isfile(there) and digest(there) not in (before.get(text), digest(os.path.join(new, item))):  # Edited.
                    beside = os.path.join(name, '%s.new%s' % os.path.splitext(text))
                    os.replace(os.path.join(new, item), os.path.join(new, beside))
                    item = beside
                items.append(item)
        elif name == 'data':
            items += [os.path.join(name, 'textures', kind) for kind in sorted(os.listdir(os.path.join(path, 'textures')))]
        else:
            items.append(name)
    return items + [PROGRAM]


def again(action, *paths):
    """An antivirus or the Explorer can hold a file for a moment."""
    for left in range(39, -1, -1):
        try:
            return action(*paths)
        except PermissionError:
            if not left:
                raise
            time.sleep(0.25)


def move(source, target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    again(os.rename, source, target)


def undo(folder, items):
    """Everything as it was. It can be run again if it is cut off too."""
    work = os.path.join(folder, 'update')
    for item, existed in reversed(items):
        now, new, old = os.path.join(folder, item), os.path.join(work, 'new', item), os.path.join(work, 'old', item)
        if item == PROGRAM:  # Replaced in one step, the last one: if it had been, there would be nothing to undo.
            continue
        if os.path.exists(old) or not existed:
            if os.path.exists(now) and not os.path.exists(new):
                move(now, new)
            if os.path.exists(old):
                move(old, now)


def swap(folder):
    work = os.path.join(folder, 'update')
    new, old, journal = os.path.join(work, 'new'), os.path.join(work, 'old'), os.path.join(work, 'installing.json')
    shutil.rmtree(old, ignore_errors=True)
    if os.path.exists(old):
        raise OSError('update/old could not be emptied')
    items = [(item, os.path.exists(os.path.join(folder, item))) for item in plan(folder, new)]
    os.makedirs(old)
    shutil.copy2(os.path.join(folder, PROGRAM), old)
    with open(journal + '.part', 'w', encoding='utf-8') as f:
        json.dump(items, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(journal + '.part', journal)
    try:
        for item, existed in items[:-1]:
            if existed:
                move(os.path.join(folder, item), os.path.join(old, item))
            move(os.path.join(new, item), os.path.join(folder, item))
        again(os.replace, os.path.join(new, PROGRAM), os.path.join(folder, PROGRAM))
    except OSError:
        undo(folder, items)
        os.remove(journal)
        raise
    os.remove(journal)
    return [item for item, _ in items if '.new.' in item]


def recover(folder):
    work = os.path.join(folder, 'update')
    journal = os.path.join(work, 'installing.json')
    with open(journal, encoding='utf-8') as f:
        items = json.load(f)
    if os.path.exists(os.path.join(work, 'new', PROGRAM)):  # The program is the last thing put in place.
        undo(folder, items)
        tell(work, 'failed', 'The last update was cut off. The version from before is back, with your saves and settings.')
    os.remove(journal)


def tell(work, word, text):
    with open(os.path.join(work, 'result.txt'), 'w', encoding='utf-8') as f:
        f.write(word + '\n' + text)


def install(folder, wait):
    work = os.path.join(folder, 'update')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes, kernel.CloseHandle.argtypes = [ctypes.c_void_p, ctypes.c_ulong], [ctypes.c_void_p]
    launcher = kernel.OpenProcess(0x00100000, False, wait) if wait else None  # SYNCHRONIZE
    if launcher:
        kernel.WaitForSingleObject(launcher, 60000)
        kernel.CloseHandle(launcher)
    mutex = kernel.CreateMutexW(None, False, 'Local\\ff4tay-recomp')  # The launcher's own: it can't be opened meanwhile.
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS: it was opened again, or didn't close.
        tell(work, 'failed', 'The update was not installed, as the game was open. Nothing has changed.')
        return
    try:
        beside = swap(folder)
        text = 'Updated to %s. Your saves and settings are kept.' % read_version(folder).get('version')
        if beside:
            text += '\n\nYou had edited some texts of the mods, so yours are still used. The new ones are beside them: %s.' % ', '.join(beside)
        tell(work, 'ok', text)
    except Exception as error:
        traceback.print_exc()
        cut = os.path.exists(os.path.join(work, 'installing.json'))  # Not even undone: the launcher tries again (recover).
        tell(work, 'failed', 'The update could not be installed (%s).%s' % (error, '' if cut else ' The version from before is still here, with your saves and settings.'))
    kernel.CloseHandle(mutex)
    subprocess.Popen([os.path.join(folder, PROGRAM)], cwd=folder)


def main():
    parser = argparse.ArgumentParser(description='Update the PC version from GitHub.')
    parser.add_argument('action', choices=('check', 'prepare', 'install', 'recover'))
    parser.add_argument('--game', required=True)
    parser.add_argument('--wait', type=int, default=0)
    options = parser.parse_args()
    folder = os.path.abspath(options.game)
    if options.action in ('install', 'recover'):  # No window and nobody reading: to a file.
        sys.stdout = sys.stderr = open(os.path.join(folder, 'update', 'install-log.txt'), 'w', encoding='utf-8', buffering=1)
    if options.action == 'install':
        install(folder, options.wait)
    else:
        {'check': check, 'prepare': prepare, 'recover': recover}[options.action](folder)


if __name__ == '__main__':
    main()
