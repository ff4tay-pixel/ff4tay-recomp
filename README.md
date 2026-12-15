# ff4tay-recomp

Native PC recompilation of Final Fantasy IV: The After Years (WiiWare, WF4E).
The game is playable. `python -I tools/package.py` makes a standalone folder with its own launcher; `run.bat` starts the development build. It runs through wii-recomp (`../recomp-tools/wii-recomp`, commit `dba8093`) plus the patches in `patches/`.
The plan, the results and how to regenerate them are in `docs/recomp.md` of the sibling repository `ff4tay-disassembly`.

## From your own WAD
`python tools/from_wad.py --game <folder> game.wad [dlc.wad]` makes the game's data and `title.dll` from the American WAD (WF4E).
`python -I tools/public_kit.py build/kit` makes the download for players, which asks for the WAD the first time, and the zip with its source. Neither holds the game.

## License
GNU General Public License, version 3 or later: see `LICENSE`. The engine, [wii-recomp](https://github.com/Zontex/wii-recomp), has the same one.
It covers this repository's own work, not the game, which belongs to Square Enix. Not affiliated with or endorsed by Square Enix or Nintendo.

## For development
Not included (see `.gitignore`), needed to work:
- `orig/main.dol`: content 1 of your own copy, decompressed with `ff4tay-disassembly/tools/wad_contents.py --extract` (SHA-1 `d95626c0fd165f12378475a2e29685ad0b4f6ca4`).
- `bin/dtk.exe`: [decomp-toolkit](https://github.com/encounter/decomp-toolkit) 1.9.1.
- `refs/`: `python -I tools/fetch_refs.py`.
