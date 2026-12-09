#!/usr/bin/env python3
"""Builds patches/pcsx2-index.tsv: which section of which pnach file of pcsx2_patches is for which game.

Nothing of pcsx2_patches is copied here: the index holds one line a [section] of each pnach with the
game's serial and CRC, the file name, its size and SHA-256, the section name exactly as upstream
has it, and a category guessed from that name alone (table below). PSXR reads the index at a pinned
commit of this repo and downloads the one file from pcsx2_patches at the commit the index names.

Input: a checkout of https://github.com/PCSX2/pcsx2_patches (its patches/ folder), read offline.

  build_pcsx2_index.py --commit <40 hex> --patches <checkout>/patches --out patches/pcsx2-index.tsv
  build_pcsx2_index.py --check patches/pcsx2-index.tsv

File names are <CRC>.pnach or <serial>_<CRC>.pnach (the CRC is as upstream writes it, not padded).
The serial is the one in the file name; a file with none gets the serial in its `gametitle=` line
(for example "(SLES_555.87)" -> SLES-55587), else "-". A file with no [section] has one line with
section "-": its lines always apply.

Index format:
  psxr-pcsx2-index 1
  pcsx2_patches <40 hex>
  ps2 TAB <serial or -> TAB <CRC> TAB <file name> TAB <size> TAB <SHA-256> TAB <section> TAB <category> TAB <translation or ->
"""
import argparse
import hashlib
import os
import re
import sys

MAGIC = "psxr-pcsx2-index 1"
CATEGORIES = ("widescreen", "framerate", "graphics", "fix", "region", "other")
SERIAL = re.compile(r"[A-Z]{4}-[0-9]{5}")
CRC = re.compile(r"[0-9A-Fa-f]{1,8}")
NAME = re.compile(r"^(?:([A-Z]{4}-[0-9]{5})_)?([0-9A-Fa-f]{1,8})\.pnach$")
SECTION = re.compile(r"^\[(.+)\]\s*$")
TITLE_SERIAL = re.compile(r"\(([A-Z]{4})[_-]([0-9]{3})\.?([0-9]{2})\)")

# The first row whose pattern is found in the section title (case-insensitive) gives the category.
# Fixed on purpose: no guessing from the patch lines, and "other" when nothing fits.
CATEGORY_TABLE = (
    ("widescreen", r"widescreen|wide screen|\b16 ?[:x] ?(9|10)\b|\b(21|20|15|32) ?[:x] ?(9|10)\b|aspect|\bwide\b"),
    ("framerate", r"\bfps\b|frame ?rate"),
    ("region", r"\bntsc\b|\bpal\b|region|language|\b(480|576|720|1080)[pi]\b|\bmode (480|576)p\b|progressive"),
    ("graphics", r"interlac|blur|bloom|filter|ghost|dither|depth of field|noise|brume|black ?bars|"
                 r"speed effect|texture|shadow|resolution|anti-?alias|fxaa|mipmap|\bhud\b"),
    ("fix", r"\bfix|\bcrash\b|\bglitch|\bbug\b|workaround"),
)


LANGS = "english|spanish|russian|portuguese|french|german|italian|polish|chinese|turkish|arabic|korean"
# A fan translation build: the file's gametitle or a section title says so. A plain "ENGLISH" or "SPANISH" after
# a PAL disc's serial is that disc's own language, not a translation, and does not match.
TRANSLATION = re.compile(r"translat|\b(%s)[ -]*(fan[ -]*)?patch|\bpatched\b.*\b(%s)\b|\b(%s)\b.*\bpatched\b|"
                         r"fan[ -]?(trans|sub|dub)" % (LANGS, LANGS, LANGS), flags=re.I)


def is_translation(section, gametitle=""):
    """True when the section or the file's gametitle says it is a fan translation or English patch."""
    return bool(TRANSLATION.search(section) or TRANSLATION.search(gametitle))


def categorise(section):
    for category, pattern in CATEGORY_TABLE:
        if re.search(pattern, section, flags=re.I):
            return category
    return "other"


def clean(text):
    """A field with no tab or control character in it."""
    return bool(text) and not any(ord(c) < 0x20 or ord(c) == 0x7F for c in text)


def serial_from_title(text):
    m = TITLE_SERIAL.search(text)
    return "%s-%s%s" % m.groups() if m else "-"


def parse_pnach(data):
    """(gametitle serial or "-", [section names], gametitle) of a pnach file's bytes."""
    text = data.decode("utf-8", errors="replace")
    serial, sections, title = "-", [], ""
    for line in text.splitlines():
        if line.lower().startswith("gametitle=") and not title:
            title = line[10:]
            serial = serial_from_title(line)
        m = SECTION.match(line)
        if m:
            sections.append(m.group(1))
    return serial, sections, title


def build(commit, files):
    """The index text. `files` is [(file name, bytes)]. Files that are not pnach names are skipped."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("the commit must be 40 lower-case hex digits")
    rows, skipped = [], []
    for name, data in sorted(files):
        m = NAME.match(name)
        if not m:
            skipped.append(name)
            continue
        serial, crc = m.group(1), m.group(2).upper()
        title_serial, sections, gametitle = parse_pnach(data)
        serial = serial or title_serial
        size, digest = str(len(data)), hashlib.sha256(data).hexdigest()
        for section in sections or ["-"]:
            if not clean(section):
                skipped.append("%s [%r]" % (name, section))
                continue
            category = categorise(section) if section != "-" else "other"
            build_flag = "translation" if is_translation(section if section != "-" else "", gametitle) else "-"
            rows.append("\t".join(("ps2", serial, crc, name, size, digest, section, category, build_flag)))
    lines = [MAGIC, "pcsx2_patches " + commit,
             "# Built by tools/build_pcsx2_index.py from pcsx2_patches",
             "# (https://github.com/PCSX2/pcsx2_patches, patches/) at the commit above.",
             "# Licence: none stated upstream (no LICENSE file; the README only says the repository",
             "# distributes patches with PCSX2 builds and does not create or fix them). The patches are",
             "# credited to their authors in each file's author= lines; none is copied here.",
             "# Changes: reduced to one line per [section]: serial, CRC, file name, size, SHA-256,",
             "# section name as upstream has it, and a category guessed from the section name only",
             "# (widescreen, framerate, graphics, fix, region, other; table in the tool).",
             "# Last column: \"translation\" where the file's gametitle or the section says the file is a fan",
             "# translation or English patch build (the category is not changed by it), else \"-\".",
             "# %d sections in %d files, %d of them translation" % (
                 len(rows), len({r.split("\t")[3] for r in rows}),
                 sum(1 for r in rows if r.endswith("\ttranslation")))]
    for s in skipped:
        lines.append("# left out: " + s.replace("\n", " "))
    return "\n".join(lines + rows) + "\n"


def check(text):
    """Problems in an index ([] when it is fine)."""
    problems = []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    body = [(i + 1, l) for i, l in enumerate(lines) if l and not l.startswith("#")]
    if len(body) < 2 or body[0][1] != MAGIC:
        return ["first line is not %r" % MAGIC]
    if not re.fullmatch(r"pcsx2_patches [0-9a-f]{40}", body[1][1]):
        problems.append("line %d: not a pcsx2_patches commit" % body[1][0])
    for n, line in body[2:]:
        f = line.split("\t")
        if len(f) != 9:
            problems.append("line %d: not nine fields" % n)
        elif f[0] != "ps2":
            problems.append("line %d: console is not ps2" % n)
        elif f[1] != "-" and not SERIAL.fullmatch(f[1]):
            problems.append("line %d: bad serial" % n)
        elif not CRC.fullmatch(f[2]) or f[2] != f[2].upper():
            problems.append("line %d: bad CRC" % n)
        elif not (NAME.match(f[3]) and NAME.match(f[3]).group(2).upper() == f[2]):
            problems.append("line %d: bad file name" % n)
        elif not f[4].isdigit():
            problems.append("line %d: bad size" % n)
        elif not re.fullmatch(r"[0-9a-f]{64}", f[5]):
            problems.append("line %d: bad SHA-256" % n)
        elif not clean(f[6]):
            problems.append("line %d: bad section name" % n)
        elif f[7] not in CATEGORIES:
            problems.append("line %d: unknown category" % n)
        elif f[8] not in ("translation", "-"):
            problems.append("line %d: bad translation flag" % n)
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--commit")
    ap.add_argument("--patches", help="the checkout's patches/ folder")
    ap.add_argument("--out")
    ap.add_argument("--check", metavar="INDEX")
    a = ap.parse_args(argv)
    if a.check:
        with open(a.check, encoding="utf-8") as f:
            problems = check(f.read())
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    if not a.commit or not a.patches or not a.out:
        ap.error("--commit, --patches and --out are needed")
    files = []
    for name in os.listdir(a.patches):
        path = os.path.join(a.patches, name)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                files.append((name, f.read()))
    text = build(a.commit, files)
    problems = check(text)
    if problems:
        for p in problems:
            print(p, file=sys.stderr)
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    sys.stdout.write("".join(l + "\n" for l in text.split("\n") if l.startswith("# ") and "sections" in l))
    return 0


if __name__ == "__main__":
    sys.exit(main())
