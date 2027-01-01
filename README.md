# Final Fantasy IV: The After Years - unofficial PC version

A native Windows version of *Final Fantasy IV: The After Years* (WiiWare), made by recompiling the game's code to run
on a PC, with no emulator. It uses your own copy of the game: **nothing of the game is included here or in the
download.**

**[Download](../../releases/latest)** | [How to play](#playing) | [What it adds](#what-it-adds)

## Before and after

The original game on the left, this version on the right. **[See all the comparisons](docs/features.md)**

**Title menu**, with the bestiary, the Bands and the music player

![Title menu, before and after](docs/screenshots/features/title.png)

**Select Story** shows the picture and the summary of each tale

![Select Story, before and after](docs/screenshots/features/story.png)

**Battle**: the commands no longer cover the names, and you see whose turn it is

![Battle, before and after](docs/screenshots/features/battle.png)

**Portrait** of who is choosing, beside the commands (optional). Off on the left, on on the right

![Portrait beside the commands, off and on](docs/screenshots/features/portrait.png)

In a Band, the portrait of each member as you choose their command

![The portrait of each member of a Band](docs/screenshots/features/band_portrait.png)

**Equip** with stats, elements and immunities, Remove All, and Optimize for the stat you choose

![Equip, before and after](docs/screenshots/features/equip.png)

**Atmosphere**: mist in the mountains, dark caves, sun in the forests

![A mountain, before and after](docs/screenshots/features/mountain.png)

**Minimap** with the chest count (optional)

![Minimap, before and after](docs/screenshots/features/minimap.png)

**Thought bubbles** (optional): stand still, and the leader thinks of the story, in every tale

![Thought bubbles, on a map and on the world map](docs/screenshots/features/thoughts.png)

And new things that the original doesn't have:

| | |
|---|---|
| ![Effects of a Band](docs/screenshots/features/effects.png) | ![Bestiary](docs/screenshots/features/bestiary.png) |
| Bands gain levels and learn effects | Bestiary |
| ![Options](docs/screenshots/features/f1.png) | ![Auto battle](docs/screenshots/features/auto.png) |
| Options in the game (F1) | Auto battle with Minus |
| ![The launcher](docs/screenshots/launcher.png) | |
| The launcher, which says when there is a new version | |

Pictures of the game © Square Enix.

## What it adds

It plays the whole game, the DLC tales included, with sound and saving, and adds:

- **Options in the game (F1)**, in six menus side by side (L and R, or Page Up and Page Down): resolution up to 4x, picture filters (sharp, smooth, scanlines, CRT...), sharper text,
  volume, controls for keyboard and gamepads, random battles off / normal / high.
- **Bestiary and Band list**: every enemy you have beaten and every Band you have learned, with what each one does.
- **Effects for the Bands**: what each Band can use depends on who takes part in it. Each Band gains levels with the battles won, and learns an effect at each one.
- **Atmosphere**: dark caves, sun in the forests, mist in the mountains, sparks among machines, sparkles on crystal, shadows of clouds and a glittering sea on the world map (glowing lava in the Underworld, starlight on the moon), and fire, clouds or falling stars around the last bosses of the Challenge Dungeon of The Crystals (off, soft or strong).
- **Music player** with the game's 59 tracks.
- **Built in**: faster walking, a Quicksave that stays after loading, party changes on the Falcon, status in the
  party setup, the two hidden Bands can be learned, auto battle with Minus, saved games can be erased with Minus, Save Game only
  lists the tale being played and the empty slots, Ceodore's
  Challenge Dungeon restored, no opening logos, a fix so that Cover stays after a Band, music that goes on after a battle,
  a way back to the Blue Planet in The Crystals Part 2, and a new Challenge Dungeon for The Crystals Part 3 made from
  unused maps, with five bosses from other Final Fantasies at its end.
- **Hint of Bands to discover**: a "!" in the Bands menu and in battle when a character can discover one with your party.
- **Equip screen**: Remove All, and Optimize asks what to look for: as in the game, a stat or Magic Defense.
- **Optional mods** (on or off in the launcher or F1): an ATB rebalance, time stops while you choose (CTB), full EXP
  for everyone, Piercing Sight, Analyze, Bluff and Payback Wave work on bosses,
  Pressure and Illusions on all enemies, a minimap with the chest count, the portrait of who is choosing beside the battle commands, bubbles with what the leader thinks, music in silent maps, and descriptions that say what Bands and spells really do.
- **Spanish and Portuguese (Brazil)** translations, downloaded when you choose the language
  ([ff4tay-translations](https://github.com/ff4tay-pixel/ff4tay-translations)).

## Playing

You need:
- **Your own WAD** of the American WiiWare release (`WF4E`). The DLC's WAD is optional.
- **Windows 10 or 11, 64-bit**, a processor with AVX2 (most since 2013) and a graphics card with Vulkan.
- **An Internet connection the first time** only if the Wii's common key isn't on your computer (see below).

Steps:
1. Download `FF4-The-After-Years-PC.zip` from [Releases](../../releases) and extract the whole folder, for example
   in Documents (not in Program Files).
2. Open `FF4 The After Years.exe` and choose your WAD. To add the DLC, choose both WADs, holding Ctrl.
3. The WAD is encrypted. If the Wii's common key isn't on your computer (`common-key.bin`, or BootMii's `keys.bin`,
   beside the WAD or in Dolphin's folder), it asks: read it from
   [Dolphin's source code](https://github.com/dolphin-emu/dolphin) on GitHub, or choose your own key file.
4. Wait a few minutes while the game is made on your computer, then press Play.

Keys: arrows = move, Enter = A, Backspace = B, 1 = X, 2 = Y, X = L, C = R, Z = ZL, V = ZR, `=` = +, `-` = -,
F11 = full screen, F1 = options. Gamepads work too, and every key can be changed in F1.
The five bosses of the new Challenge Dungeon borrow pictures of the game's enemies. To give them their own, use **Boss
pictures...** in the launcher's Mods window: it downloads them from the Final Fantasy Wiki, or you can add those of The Spriters Resource by hand.
Saves are in the `saves` folder. If something fails, look at `setup-log.txt` (making the game) or `log.txt` (playing).

**Updates**: when there is a new version of the program or of your translation, a line at the bottom of the launcher says so, with **Update now**. For the program, it downloads it from GitHub and makes the game again, without the WAD;
saves, settings and the texts you edited are kept. Versions up to v2026.12.27 don't have this yet: extract the new one to a new folder,
make the game, and copy `saves`, `bestiary.txt`, `bands_learned.txt` and `skill_trees.txt` from the old one.
To stop looking for new versions, `check_updates = no` in `settings.ini`.

Once the game is made, the folder holds it: **don't share that folder**, share the original download.
The programs aren't signed, so Windows or an antivirus may warn the first time.

## How it works

The launcher (`launcher/launcher.c`) takes your WAD, decrypts and decompresses it, translates the game's PowerPC code
into C with [wii-recomp](https://github.com/Zontex/wii-recomp), and compiles it on your computer with the clang that
comes in the download (`tools/from_wad.py`). The engine runs the result as a native program: graphics through Vulkan,
sound, controllers and saves. The changes made here to the engine are in `patches/wii-recomp-0001-ff4tay.patch`; the
mods are hooks in the translated code (`tools/apply_hooks.py`) that call C code in the engine (`runtime/mods.c` once
the patch is applied).

## Building from source

What you need:
- [MSYS2](https://www.msys2.org/) in `C:\msys64`, with the CLANG64 packages: `pacman -S mingw-w64-clang-x86_64-{clang,lld,ninja,glfw,sdl3,vulkan-headers,vulkan-loader,shaderc}`
- Python 3.12
- Your own WAD (`WF4E`) and the Wii's common key

Folders: this repository and the engine go side by side.
```
work/
  ff4tay-recomp/                 this repository
  recomp-tools/wii-recomp/       the engine
```

Steps (in Git Bash, with `export PATH=/c/msys64/clang64/bin:$PATH`):
1. Get the engine at the commit the patch was made for, and apply the patch:
   ```
   git clone https://github.com/Zontex/wii-recomp recomp-tools/wii-recomp
   cd recomp-tools/wii-recomp
   git checkout dba8093
   git apply ../../ff4tay-recomp/patches/wii-recomp-0001-ff4tay.patch
   ```
2. Build the engine: `python translate/build_file.py build` in `recomp`, then `ninja` in `recomp/build`.
3. Make the game from your WAD: `python tools/from_wad.py --game <folder> game.wad [dlc.wad]` in this repository
   (add `--key dolphin` to read the common key from Dolphin's source).
4. `python -I tools/package.py` makes a standalone folder with the launcher, next to this repository;
   `python -I tools/public_kit.py build/kit v2026.12.29` (the tag of the release) makes the download for players and the zip with its source.

These steps are a summary of how it is built here; they haven't been tried on a fresh computer yet. Issues about
them are welcome.

## Repository

| Path | What |
|---|---|
| `launcher/` | the launcher: first-time setup, settings, mods |
| `patches/` | our changes to wii-recomp: options screen (F1), bestiary, Band list, music player, mods, translations, picture filters |
| `tools/` | making the game from a WAD (`from_wad.py`), the hooks of the mods (`apply_hooks.py`), packaging, the Challenge Dungeon of The Crystals, picture and text tools |
| `mods/` | description texts of the mods (Bands, spells) |
| `config/WF4E/` | the map of the game's functions and data (for [decomp-toolkit](https://github.com/encounter/decomp-toolkit)) |
| `textures/` | sharper letters for the game's font, and smooth corners for its windows |

## License

GNU General Public License, version 3 or later: see `LICENSE`. The engine, wii-recomp, has the same one.
It covers this repository's own work, not the game.

*Final Fantasy* and all related names belong to Square Enix. This is an unofficial fan project, not affiliated with
or endorsed by Square Enix or Nintendo. Please don't open issues or pull requests with game files, WADs, keys or
links to them.
