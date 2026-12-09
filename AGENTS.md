# AGENTS.md

Technical detail kept out of the README: how the repo is laid out and how a fix or an entry is added. The layout follows [ds-gba-game-fixes](https://github.com/simplysanatori/ds-gba-game-fixes): big upstream databases are indexed at a pinned commit, never copied. Linked downloads (texture packs, mods, disc patches) use the entry format of [gc-wii-game-fixes](https://github.com/simplysanatori/gc-wii-game-fixes), which Boto VR reads. PSXR reads `catalog/`, `patches/` and `cheats/`.

## Layout

```
games/<console>/<game>-<region>/                  our own fixes: README.md, AGENTS.md, the patch or codes, images/
patches/<source>-index.tsv                        which upstream patch is for which game (built, see Indexes)
cheats/<source>-index.tsv                         which upstream cheat file is for which game (built, see Indexes)
entries/<console>/mods/<serial>--<slug>.json      linked mods, disc patches and single codes of one game
entries/<console>/textures/<serial>--<slug>.json  linked texture packs of one game
entries/<console>/cheats/<source>.json            cheat collections, one file per source
catalog/mods.json, textures.json, cheats.json     built from entries/ and games/ by tools/build.py
docs/USER_GUIDE.md                                how patches, mods and texture packs are installed
notes/research/                                   working notes from searches, not read by anything
tools/                                            build.py and the index builders, each with its test
```

## Indexes

Each index lists one upstream database at one commit: one line a patch or file, with the game's serial (and CRC or hash), the upstream file name, its size and SHA-256, and the patch name exactly as upstream has it. Nothing upstream is stored here. An index carries its source's licence in its header, with the source, the commit and what was reduced; the repository's MIT licence covers the tools, not the indexes. PSXR pins this repo's commit and each source's, and reads an index only from the pinned commit. Each builder has `--check <file>` and a test.

| Index | Source | Gives |
|---|---|---|
| `patches/pcsx2-index.tsv` | [pcsx2_patches](https://github.com/PCSX2/pcsx2_patches) (PCSX2 and ARMSX2 ship it as `patches.zip`) | PS2 widescreen, 60 FPS, no-interlace, fixes, by serial and CRC |
| `patches/rpcs3-index.tsv` | RPCS3's patch file | PS3 patches by serial and PPU hash |
| `patches/ppsspp-compat-index.tsv` | PPSSPP `assets/compat.ini` | PSP fixes PPSSPP applies by itself, for the Mods tab to show |
| `cheats/libretro-index.tsv` | [libretro-database](https://github.com/libretro/libretro-database) `cht/` (CC-BY-SA-4.0) | PS1 and PSP cheat files by serial |
| `cheats/<db>-index.tsv` | the PSP cheat database and PS2 pnach collections chosen from notes/research/cheats.md | as above |

The **Patches** list shows an index's widescreen and 60 FPS patches first, as TWiLight Menu++'s widescreen hacks are in ds-gba-game-fixes. An entry in `entries/` can point at an index line (`kind` `builtin`) to give it a badge or notes.

- `<console>`: `ps1`, `ps2`, `psp`, `ps3`.
- A game is named by its disc serial as Redump writes it, upper case with a dash: `SLUS-20946` (PS2), `SCUS-94900` (PS1), `ULUS-10041` (PSP), `BLUS-30443` / `NPUB-30001` (PS3). An entry file is named after the first serial it lists, then `--` and a short slug of who added it, so two searches never write the same file. tools/build.py joins every file of a game.
- Texture packs and other people's mods are never in this repo: they are downloaded from their authors.

## An entry (mods and textures)

| Field | |
|---|---|
| `id` | `[a-z0-9-]`, unique across the repo: `<console>-<serial lower>-<short name>` |
| `console` | `ps1`, `ps2`, `psp`, `ps3` |
| `name` | what the list shows: short, title case, no game name ("Widescreen 16:9", "60 FPS", "HD Textures 4x") |
| `title` | the game's name, as Redump has it |
| `serials` | every serial it works on (each region and edition it was made for) |
| `crc` | PS2 only: the game's ELF CRC(s) as PCSX2 shows them, required for `pnach` |
| `hash` | PS3 only: RPCS3's PPU hash the patch is keyed on |
| `author`, `author_url` | as the source credits them |
| `licence` | as stated by the author, else `Not stated` |
| `homepage` | the page the entry came from |
| `updated` | `YYYY-MM` or `YYYY-MM-DD`, from the source |
| `notes` | one or two short sentences: what it does, what it needs |
| `verified` | true only when tested here: booted, with before/after pictures of the same scene. Always false from a search |
| `recommended` | the maintainer's pick. Always false from a search; candidates go in notes/research |

## mods: `kind`

- `pnach`: PS2. `lines`: the patch lines exactly as the source has them (`patch=1,EE,...`), with `crc`. Optional `settings`.
- `builtin`: a patch the emulator already ships: `emulator` (`pcsx2` = PCSX2/ARMSX2 `patches.zip`, `duckstation` = its GameDB or built-in hacks, `ppsspp` = `compat.ini`, `rpcs3` = its `patch.yml`) and `code_name`, exactly as there.
- `gameshark`: PS1. `lines`: the codes as DuckStation's cheat files have them (`80012345 0001`).
- `cwcheat`: PSP. `lines`: `_L 0x....` lines as PPSSPP's `cheat.db` has them.
- `rpcs3_patch`: PS3. `yaml`: the patch block exactly as RPCS3's patch file has it, with `hash`.
- `disc_patch`: a patch the player applies to their own disc image (`xdelta`, `ppf`, `ips`, `bps`): `format` and `source` (below). Translations and restorations go here.
- `settings`: only `settings`.

`category`: `widescreen`, `framerate`, `fix`, `graphics`, `controls`, `gameplay`, `cheat`, `translation`, `region`, `mod`.
- `region`: what makes a disc play where or how it otherwise can't: anti-modchip and LibCrypt bypasses, PAL 60 Hz or NTSC modes, language unlocks.

`aspect`: `16:9` for anything that makes the picture wide; with it, `settings` that make the emulator output 16:9 (`{"emulator": "pcsx2", "section": "EmuCore/GS", "key": "AspectRatio", "value": "16:9"}`).

`settings`: `{"emulator", "section", "key", "value"}`, keys as the emulator's own ini has them.

## textures

`emulator` (`pcsx2`, `duckstation`, `ppsspp`, `rpcs3`), `source` or `parts` (a list, joined in order), `size` (bytes), `sha256` (optional), `format` (`zip`, `7z`, `rar`), `layout`: `single` or `variants`, `textures` (`png`, `dds`, `ktx2`), `scale` (`2x`, `4x`), optional `downloads`.

## cheats

A collection: `id`, `console`, `name`, `author`, `licence`, `homepage`, `updated`, `source` (below), `format` (`duckstation_cht`, `pcsx2_pnach`, `ppsspp_cheatdb`, `libretro_cht`, `rpcs3_patch`), `games` (rough count), `notes`. Single codes worth a badge go in `mods` as their own entry.

## `source`

```
{"type": "github_release", "repo": "owner/name", "tag": "latest", "asset_pattern": "Name-*.zip"}
{"type": "github_repo_path", "repo": "owner/name", "ref": "main", "path": "dir/"}
{"type": "gamebanana", "mod": 12345, "file_pattern": "*.zip"}
{"type": "gdrive", "file_id": "..."}
{"type": "gdrive_folder", "folder_id": "...", "file_pattern": "*.zip"}
{"type": "mega", "link": "https://mega.nz/file/<handle>#<key>"}
{"type": "https", "url": "https://..."}
{"type": "link"}                     can only be opened in a browser (homepage)
```

## Rules

- Open every address before adding an entry. No guesses: no page, no entry.
- Codes and patch lines: copied exactly, with their serial and CRC or hash. Where the source gives none, `notes` say so.
- Other people's work: link to the author. A file is copied here only with the author's permission or a licence that allows it. Codes are credited.
- No game files, BIOS files or disc images, and nothing that carries a game's own data. No links to them either.

## How this was made

I started this project and used AI (Claude) to speed up development. I write, review and fix code by hand all the way through, keep the AI's work checked and reined in, and aim to keep the patches as lightweight as possible.
