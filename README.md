# PlayStation Game Fixes

Widescreen patches, 60 FPS patches, fixes, translations, cheats and texture packs for PS1, PS2, PSP and PS3 games.

The sister repository of [3DS Game Fixes](https://github.com/simplysanatori/3ds-game-fixes), [DS and GBA Game Fixes](https://github.com/simplysanatori/ds-gba-game-fixes) and [GameCube and Wii Game Fixes](https://github.com/simplysanatori/gc-wii-game-fixes).

## Why this exists

Good patches, fixes and texture packs keep getting lost. Forums go down, links die, and what's left is buried in Reddit threads from five to ten years ago. I got tired of hunting for them, so I keep them here in one place, each linked to whoever made it.

## What is here

- 217 entries in [catalog/mods.json](catalog/mods.json): 68 cheats, 47 widescreen, 39 frame rate, 30 graphics, 23 fan translations, 9 region fixes, 1 gameplay
- 21 texture packs in [catalog/textures.json](catalog/textures.json): 18 PS2, 3 PSP
- 5 cheat collections in [catalog/cheats.json](catalog/cheats.json)
- PS1 cheats from [PSX Datacenter](https://psxdatacenter.com/) for 31 games, each linked to its page. Codes DuckStation already has are left out.
- Our own fixes, one folder per game under `games/` (none yet)

Nothing is rehosted. Texture packs, translations and mods are downloaded from where their authors keep them.

## Widescreen and 60 FPS

The emulators already ship most of these. The indexes say which patch is for which disc, by serial:

- [PS2](patches/pcsx2-index.tsv): PCSX2's patches. Widescreen for 4,080 discs, 60 FPS for 551.
- [PS3](patches/rpcs3-index.tsv): RPCS3's patches. Widescreen for about 134 discs, frame rate for about 698.
- [PSP](patches/ppsspp-compat-index.tsv): the fixes PPSSPP applies by itself, 60 FPS for 92 discs.
- PS1: widescreen codes for 17 games, in [catalog/mods.json](catalog/mods.json).

## Use it

The [user guide](docs/USER_GUIDE.md) has the steps for PCSX2, DuckStation, PPSSPP and RPCS3.

Entries are listed as their authors describe them. None is verified here yet.

## Requirements

- Your own copy of the game, in the region and version the entry names

## More

- [User guide](docs/USER_GUIDE.md): patches, cheats, texture packs and disc patches by hand
- [AGENTS.md](AGENTS.md): the entry format and the rules, for developers and AI agents

## Support

https://ko-fi.com/sana748653

## Licence

MIT, for the list and the fixes made here. Linked work by other people keeps its own licence, and the indexes keep their sources' (see each file's header). Codes are credited to their authors.
