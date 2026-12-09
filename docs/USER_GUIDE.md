# User guide

How to use what is listed here by hand, in each emulator.

Every entry names the disc serial it works on, such as `SLUS-21207`. PS2 patches also name the game's CRC, which PCSX2 shows in its game list and log. An entry does nothing on another serial or CRC.

## PS2 (PCSX2)

- **Patches in PCSX2's own list** (widescreen, 60 FPS, no-interlace, fixes): PCSX2 already has them. Right-click the game, open **Properties...**, then **Patches**, and tick the one the entry names.
- **Patches from an entry** (`pnach`): save the lines in `patches/<serial>_<CRC>.pnach` in PCSX2's data folder, under a title in brackets, then tick it under **Patches**. Example: `patches/SLUS-21207_F4715852.pnach`.
- **Cheats**: the same, in `cheats/` and under **Cheats**.
- **Texture packs**: put the pack's `<serial>` folder in `textures/`, so its files are in `textures/<serial>/replacements/`. Turn on **Load Textures** on the **Texture Replacement** tab of the graphics settings.

## PS1 (DuckStation)

- **Codes** (`gameshark`): add them under **Cheats** in the game's settings, or put them in `cheats/<game title>.cht`.
- **Widescreen**: entries with settings turn on **Widescreen Rendering** and set the aspect ratio to 16:9. Use them together with the game's code where it has one.
- **Texture packs**: put the pack in `textures/<serial>/` and turn it on in the graphics settings, on the **Texture Replacements** tab.

## PSP (PPSSPP)

- **Codes** (`cwcheat`): add them to `PSP/Cheats/<game ID>.ini`, then turn them on under **Cheats**.
- **Texture packs**: put the pack in `PSP/TEXTURES/<game ID>/`, with its `textures.ini`, and turn on texture replacement in PPSSPP's developer settings.
- **PPSSPP's own fixes**: it applies the ones in its `compat.ini` by itself. They're listed here so you can see what a game already gets.

## PS3 (RPCS3)

- **Patches**: open **Game Patches**, press **Download latest patches**, and tick the patch the entry names for your game's serial and version.

## Disc patches

Translations and restorations come as a patch file (`xdelta`, `ppf`, `ips` or `bps`) that you apply to your own disc image with a patcher such as Delta Patcher or Floating IPS. Keep a copy of the original. The entry names the disc it needs.

## Cheat collections

`catalog/cheats.json` lists big cheat collections for each console, with where to get them and their licence. `cheats/libretro-index.tsv` says which of libretro's cheat files is for which game.

## Before you report a problem

- Check the serial (and the CRC on PS2) matches the entry.
- Turn off other patches for the game and try again.
- Entries are listed as their authors describe them. A **Verified** one was tested here.
