#!/usr/bin/env python3
"""Builds cheats/libretro-index.tsv: which libretro-database cheat file is for which PS1 or PSP game.

PSXR downloads the index from this repo at a pinned commit, finds the player's game in it by serial
and fetches that one cheat file from libretro-database at the commit the index names. Nothing of
libretro's is copied here: the index holds serials, file sizes, SHA-256 and file names.

Inputs, all from one libretro-database checkout, read offline:
  metadat/redump/<system>.dat   clrmamepro DAT: the game names and their serials
  cht/<system>/                 the folder of cheat files (names, sizes and bytes are read)

A cheat file gets the serials of the DAT game with its own name; failing that, of the game with the
same title (everything before the first "(") whose region tags fit and whose revision is the same.
A cheat device tag at the end ("(GameShark)", "(Game Buster)", "(Xploder)", "(DuckStation)") is not
part of the name, and every file of a title is listed (one line each). Disc tags are ignored unless
the file has one. "World" and "Unknown" fit any region, "Europe" fits each European country; a file
with no region tag fits nothing. A PSP file with "[ULUS-10080]" in its name gets that serial first.
A file with no serial found is listed with "-".

Usage:
  build_libretro_cheats_index.py --libretro-commit <40 hex> \\
      --system ps1 "metadat/redump/Sony - PlayStation.dat" "cht/Sony - PlayStation" \\
      --system psp "metadat/redump/Sony - PlayStation Portable.dat" "cht/Sony - PlayStation Portable" \\
      --out cheats/libretro-index.tsv
  build_libretro_cheats_index.py --check cheats/libretro-index.tsv

Index format:
  psxr-cheat-index 1
  libretro <40 hex>
  <ps1|psp> TAB <serial AAAA-00000 or -> TAB <size> TAB <SHA-256 of the file> TAB <cht file name, no .cht>
"""
import argparse
import hashlib
import os
import re
import sys

MAGIC = "psxr-cheat-index 1"
SYSTEMS = ("ps1", "psp")
SERIAL = re.compile(r"[A-Z]{4}-[0-9]{5}")
MAX_NAME = 200
DEVICES = {"gameshark", "game buster", "xploder", "duckstation", "action replay", "codebreaker",
           "code breaker", "cheat engine", "pro action replay"}

REGIONS = {
    "world", "usa", "europe", "japan", "asia", "australia", "brazil", "canada", "china", "france",
    "germany", "hong kong", "italy", "korea", "mexico", "netherlands", "russia", "scandinavia",
    "spain", "sweden", "taiwan", "uk", "unknown", "denmark", "finland", "norway", "poland",
    "portugal", "greece", "india", "ireland", "israel", "new zealand", "south africa",
    "switzerland", "turkey", "ukraine",
}
REGION_ANY = {"world", "unknown"}
EUROPE = {"europe", "denmark", "finland", "france", "germany", "greece", "ireland", "italy",
          "netherlands", "norway", "poland", "portugal", "russia", "scandinavia", "spain", "sweden",
          "switzerland", "uk"}


def valid_name(name):
    if not name or len(name.encode("utf-8")) > MAX_NAME or name.startswith("."):
        return False
    return not any(ord(c) < 0x20 or ord(c) == 0x7F or c in "/\\" for c in name)


def squash(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def split_name(name):
    """(title, regions, discs, other tags) of "Game (USA) (Rev 1) (Disc 1) (GameShark)", the cheat
    device tag left out."""
    title = name.split("(", 1)[0].strip()
    regions, discs, others = set(), set(), []
    for tag in re.findall(r"\(([^)]*)\)", name):
        low = tag.strip().lower()
        parts = [p.strip() for p in low.split(",")]
        if low in DEVICES:
            continue
        if parts and all(p in REGIONS for p in parts):
            regions.update(parts)
        elif re.fullmatch(r"disc [0-9a-z]+", low):
            discs.add(low)
        elif low in ("greatest hits", "platinum", "collector's edition", "classics", "the best", "essential"):
            continue  # budget re-release labels
        elif re.fullmatch(r"([a-z]{2}(-[a-z]{2})?,)*[a-z]{2}(-[a-z]{2})?", low):
            continue  # languages: En,Fr,De
        else:
            others.append(low)
    return title, regions, discs, sorted(others)


def base_name(name):
    """The name without a trailing cheat device tag."""
    m = re.fullmatch(r"(.*?)\s*\(([^()]*)\)", name)
    if m and m.group(2).strip().lower() in DEVICES:
        return m.group(1)
    return name


def parse_dat(text):
    """The games of a clrmamepro DAT: [{name, serials}]."""
    games = []
    for block in re.split(r"^game \(\s*$", text, flags=re.M)[1:]:
        name = re.search(r'^\s*name "(.*)"\s*$', block, flags=re.M)
        if not name:
            continue
        found = re.findall(r'\bserial "([^"]*)"', block)
        serials = []
        for value in found:
            for s in re.split(r"[,\s]+", value):
                if SERIAL.fullmatch(s) and s not in serials:
                    serials.append(s)
        games.append({"name": name.group(1), "serials": serials})
    return games


class Chooser:
    """Which cheat file base name a DAT game gets."""

    def __init__(self, bases):
        self.bases = set(bases)
        self.by_title = {}
        for b in sorted(bases):
            title, regions, discs, others = split_name(b)
            self.by_title.setdefault(squash(title), []).append((b, regions, discs, others))

    def choose(self, game_name):
        if game_name in self.bases:
            return game_name
        title, regions, discs, others = split_name(game_name)
        best = None
        for b, c_regions, c_discs, c_others in self.by_title.get(squash(title), []):
            if c_others != others or (c_discs and c_discs != discs):
                continue
            if not c_regions:
                continue
            if c_regions & REGION_ANY:
                rank = 2
            elif c_regions & regions or ("europe" in c_regions and regions & EUROPE):
                rank = 1
            else:
                continue
            if best is None or rank < best[0]:
                best = (rank, b)
        return best[1] if best else None


def build(commit, systems):
    """The index text. `systems` is [(tag, dat text, [(file name with .cht, bytes)])]."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("the libretro commit must be 40 lower-case hex digits")
    rows, stats = set(), []
    for tag, dat, files in systems:
        if tag not in SYSTEMS:
            raise ValueError("unknown system " + tag)
        info = {}
        for fname, data in files:
            if fname.lower().endswith(".cht"):
                info[fname[:-4]] = (str(len(data)), hashlib.sha256(data).hexdigest())
        by_base = {}
        for n in info:
            by_base.setdefault(base_name(n), []).append(n)
        chooser = Chooser(by_base)
        serials = {n: set() for n in info}
        for n in info:  # a serial in the name: "[ULUS-10080]"
            for m in re.findall(r"\[([A-Z]{4}-[0-9]{5})\]", n):
                serials[n].add(m)
        for g in parse_dat(dat):
            if not g["serials"]:
                continue
            base = chooser.choose(g["name"])
            for n in by_base.get(base, []):
                if not re.search(r"\[[A-Z]{4}-[0-9]{5}\]", n):
                    serials[n].update(g["serials"])
        for n, (size, digest) in info.items():
            if not valid_name(n):
                continue
            for s in sorted(serials[n]) or ["-"]:
                rows.add((tag, s, size, digest, n))
        with_serial = sum(1 for n in info if serials[n])
        stats.append("# %s: %d of %d cheat files with a serial, %d lines" % (
            tag, with_serial, len(info), sum(1 for r in rows if r[0] == tag)))
    lines = [MAGIC, "libretro " + commit,
             "# Built by tools/build_libretro_cheats_index.py from libretro-database",
             "# (https://github.com/libretro/libretro-database, CC-BY-SA-4.0) at the commit above:",
             "# its Redump DATs (metadat/redump) and its cht files (cht/Sony - PlayStation and",
             "# cht/Sony - PlayStation Portable).",
             "# Changes: reduced to serial, file size, SHA-256 and cht file name, matched by name.",
             "# Shared under CC-BY-SA-4.0, as that licence requires; no cheat file is copied here."]
    lines += stats
    for r in sorted(rows, key=lambda r: (SYSTEMS.index(r[0]), r[4], r[1])):
        lines.append("\t".join(r))
    return "\n".join(lines) + "\n"


def check(text):
    """Problems in an index ([] when it is fine)."""
    problems = []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    body = [(i + 1, l) for i, l in enumerate(lines) if l and not l.startswith("#")]
    if len(body) < 2 or body[0][1] != MAGIC:
        return ["first line is not %r" % MAGIC]
    if not re.fullmatch(r"libretro [0-9a-f]{40}", body[1][1]):
        problems.append("line %d: not a libretro commit" % body[1][0])
    for n, line in body[2:]:
        f = line.split("\t")
        if len(f) != 5:
            problems.append("line %d: not five fields" % n)
        elif f[0] not in SYSTEMS:
            problems.append("line %d: unknown system" % n)
        elif f[1] != "-" and not SERIAL.fullmatch(f[1]):
            problems.append("line %d: bad serial" % n)
        elif not f[2].isdigit():
            problems.append("line %d: bad size" % n)
        elif not re.fullmatch(r"[0-9a-f]{64}", f[3]):
            problems.append("line %d: bad SHA-256" % n)
        elif not valid_name(f[4]):
            problems.append("line %d: bad file name" % n)
    return problems


def read_cht_files(path):
    out = []
    for n in sorted(os.listdir(path)):
        full = os.path.join(path, n)
        if n.lower().endswith(".cht") and os.path.isfile(full):
            with open(full, "rb") as f:
                out.append((n, f.read()))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--libretro-commit")
    ap.add_argument("--system", nargs=3, action="append", metavar=("TAG", "DAT", "CHT"), default=[])
    ap.add_argument("--out")
    ap.add_argument("--check", metavar="INDEX")
    a = ap.parse_args(argv)
    if a.check:
        with open(a.check, encoding="utf-8") as f:
            problems = check(f.read())
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    if not a.libretro_commit or not a.system or not a.out:
        ap.error("--libretro-commit, --system and --out are needed")
    systems = []
    for tag, dat, cht in a.system:
        with open(dat, encoding="utf-8", errors="replace") as f:
            systems.append((tag, f.read(), read_cht_files(cht)))
    text = build(a.libretro_commit, systems)
    problems = check(text)
    if problems:
        for p in problems:
            print(p, file=sys.stderr)
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    sys.stdout.write("".join(l + "\n" for l in text.split("\n") if l.startswith("# ") and ": " in l and "files" in l))
    return 0


if __name__ == "__main__":
    sys.exit(main())
