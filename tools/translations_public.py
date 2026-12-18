"""Make the published translations: the files of mods/spanish and mods/portuguese without the game's own English text.

Usage:  python -I tools/translations_public.py [<ff4tay-translations folder>]
Each "[en]" (or "[en 63]") and the English text after it become "[en #print]" (or "[en 63 #print]"): the print of that
text, from which the text can't be read back, and by which the game finds it (print_of in the engine's spanish.c:
FNV-1a, 64 bits, of the text's UTF-8 bytes, tidied as tidy() there does). The lines before the first [en] (the notes
at the top) and the translated texts stay as they are. The folder is ../ff4tay-translations unless another is given.
At the end it checks that no entry of the result kept its English text.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGUAGES = {'spanish': '[es]', 'portuguese': '[pt]'}


def tidy(text):
    """As tidy() in spanish.c: no blanks around it, no \\r, no spaces at the end of its lines."""
    text = text.lstrip(' \n\r').replace('\r', '')
    return '\n'.join(line.rstrip(' ') for line in text.split('\n')).rstrip(' \n\r')


def print_of(text):
    value = 14695981039346656037
    for byte in text.encode('utf-8'):
        value = ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return value


def public(source, mark):
    """The file's text with prints instead of English, and the English texts it had (to check the result)."""
    text = '\n' + source  # As the engine reads it: every mark starts a line.
    starts = [m.start() for m in re.finditer(r'\n\[en', text)]
    if not starts:
        return source, []
    out, english = [text[1:starts[0]]], []
    for n, start in enumerate(starts):
        entry = text[start:starts[n + 1] if n + 1 < len(starts) else len(text)]
        end, translated = entry.find(']'), entry.find('\n' + mark)
        if end < 0 or translated < 0 or end > translated:
            sys.exit('stop: no %s after "%s"' % (mark, entry[1:41]))
        head = entry[1:end]  # "[en" or "[en 63"
        if '#' in head:  # Already a print.
            out.append(entry)
            continue
        words = tidy(entry[end + 1:translated])
        english.append(words)
        out.append('\n%s #%016x]%s' % (head, print_of(words), entry[translated:]))
    result = ''.join(out)
    return (result[1:] if result.startswith('\n') else result), english


def main():
    target = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), 'ff4tay-translations'))
    for language, mark in LANGUAGES.items():
        folder = os.path.join(ROOT, 'mods', language)
        os.makedirs(os.path.join(target, language), exist_ok=True)
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name), 'rb') as f:
                raw = f.read().decode('utf-8')
            newline = '\r\n' if '\r\n' in raw else '\n'
            made, english = public(raw.replace('\r\n', '\n'), mark)
            with open(os.path.join(target, language, name), 'wb') as f:
                f.write(made.replace('\n', newline).encode('utf-8'))
            print('%s/%s: %d prints' % (language, name, len(english)))
    # Every entry of the result has a print and nothing between its mark and the translation.
    for language, mark in LANGUAGES.items():
        for name in os.listdir(os.path.join(target, language)):
            with open(os.path.join(target, language, name), encoding='utf-8') as f:
                text = '\n' + f.read().replace('\r\n', '\n')
            for entry in re.split(r'(?=\n\[en)', text)[1:]:
                end, translated = entry.find(']'), entry.find('\n' + mark)
                if '#' not in entry[:end] or entry[end + 1:translated].strip():
                    sys.exit('stop: %s/%s has an entry with English: "%s"' % (language, name, entry[1:61]))
    print('%s: no English text of the game' % target)


if __name__ == '__main__':
    main()
