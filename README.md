# ff4tay-recomp

Native PC recompilation of Final Fantasy IV: The After Years (WiiWare, WF4E). Work in progress: there is nothing to run yet.
The plan, the results and how to regenerate them are in `docs/recomp.md` of the sibling repository `ff4tay-disassembly`.

Not included (see `.gitignore`), needed to work:
- `orig/main.dol`: content 1 of your own copy, decompressed with `ff4tay-disassembly/tools/wad_contents.py --extract` (SHA-1 `d95626c0fd165f12378475a2e29685ad0b4f6ca4`).
- `bin/dtk.exe`: [decomp-toolkit](https://github.com/encounter/decomp-toolkit) 1.9.1.
- `refs/`: `python -I tools/fetch_refs.py`.
