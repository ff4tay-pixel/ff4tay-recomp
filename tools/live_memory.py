"""Look at the memory of the running game from outside. It only reads: the process is opened without the right to write.

Usage:  python -I tools/live_memory.py read 80544b1e 64          (hex address, bytes)
        python -I tools/live_memory.py save name                 (all the memory, to build/live/name.raw)
        python -I tools/live_memory.py diff before after [80544000 80546000]   (what changed between two, in a range)
        python -I tools/live_memory.py follow 80544b1e 2 ...     (prints each address, of so many bytes, when it changes; 10 minutes)
MEM1 is 80000000-81800000 and MEM2 90000000-94000000. The engine keeps them at a fixed address (guest_memory.h).
"""
import ctypes
import ctypes.wintypes as w
import os
import subprocess
import sys
import time

BASE, MEM1, MEM2 = 0x100000000000, 0x1800000, 0x4000000
FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build', 'live')
kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.OpenProcess.restype = w.HANDLE
kernel.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]


def game():
    listed = subprocess.run(['tasklist', '/fi', 'imagename eq wii-recomp.exe', '/fo', 'csv', '/nh'], capture_output=True, text=True).stdout
    ids = [int(line.split('","')[1]) for line in listed.splitlines() if line.startswith('"wii-recomp.exe')]
    if len(ids) != 1:
        raise SystemExit('the game is not running' if not ids else 'more than one game is running: %s' % ids)
    handle = kernel.OpenProcess(0x0410, False, ids[0])  # Query and read.
    if not handle:
        raise SystemExit('cannot open the game (error %d)' % ctypes.get_last_error())
    return handle


def read(handle, address, size):
    buffer, done = ctypes.create_string_buffer(size), ctypes.c_size_t()
    if not kernel.ReadProcessMemory(handle, BASE + (address & 0x3fffffff), buffer, size, ctypes.byref(done)) or done.value != size:
        raise SystemExit('cannot read %08x' % address)
    return buffer.raw


def page_of(handle, page):
    """One page, or None. The engine closes pages for a moment to see what the game writes, so it tries again."""
    buffer, done = ctypes.create_string_buffer(4096), ctypes.c_size_t()
    for _ in range(50):
        if kernel.ReadProcessMemory(handle, BASE + (page & 0x3fffffff), buffer, 4096, ctypes.byref(done)) and done.value == 4096:
            return buffer.raw
        time.sleep(0.002)
    return None


def part(name, start, end):
    with open(os.path.join(FOLDER, name + '.raw'), 'rb') as f:
        f.seek(start - 0x80000000 if start < 0x90000000 else start - 0x90000000 + MEM1)
        return f.read(end - start)


if __name__ == '__main__':
    command, rest = (sys.argv[1] if len(sys.argv) > 1 else ''), sys.argv[2:]
    if command == 'read':
        start, d = int(rest[0], 16), read(game(), int(rest[0], 16), int(rest[1]))
        for i in range(0, len(d), 16):
            print('%08x  %-48s %s' % (start + i, d[i:i + 16].hex(' '), ''.join(chr(c) if 32 <= c < 127 else '.' for c in d[i:i + 16])))
    elif command == 'save':
        os.makedirs(FOLDER, exist_ok=True)
        handle = game()
        with open(os.path.join(FOLDER, rest[0] + '.raw'), 'wb') as f:
            lost = 0
            for start, size in ((0x80000000, MEM1), (0x90000000, MEM2)):
                for page in range(start, start + size, 4096):
                    d = page_of(handle, page)
                    lost += d is None
                    f.write(d or bytes(4096))
        print('saved', rest[0], '- %d pages could not be read (left as zeros)' % lost if lost else '')
    elif command == 'diff':
        ranges = [(int(rest[2], 16), int(rest[3], 16))] if len(rest) > 3 else [(0x80000000, 0x80000000 + MEM1), (0x90000000, 0x90000000 + MEM2)]
        shown = 0
        for start, end in ranges:
            a, b = part(rest[0], start, end), part(rest[1], start, end)
            for i in range(0, len(a), 4):
                if a[i:i + 4] != b[i:i + 4]:
                    shown += 1
                    if shown <= 400:
                        print('%08x  %s -> %s' % (start + i, a[i:i + 4].hex(), b[i:i + 4].hex()))
        print(shown, 'words changed')
    elif command == 'follow':
        handle, watched, last = game(), [(int(a, 16), int(n)) for a, n in zip(rest[::2], rest[1::2])], {}
        end = time.time() + 600
        while time.time() < end:
            for address, size in watched:
                now = read(handle, address, size).hex()
                if last.get(address) != now:
                    print(time.strftime('%H:%M:%S'), '%08x' % address, last.get(address, ''), '->', now, flush=True)
                    last[address] = now
            time.sleep(0.05)
    else:
        raise SystemExit(__doc__)
