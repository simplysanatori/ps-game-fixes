#!/usr/bin/env python3
"""Builds patches/ppsspp-compat-index.tsv: which fixes PPSSPP applies by itself to which PSP game.

PPSSPP's assets/compat.ini has one [Setting] section per fix, listing the game IDs it applies to
(`ULUS10410 = true`). The Mods tab shows these as built-in fixes (`builtin` entries with emulator
ppsspp point at a line here). Nothing is applied from the index; it only says what PPSSPP does.

Input: assets/compat.ini of a PPSSPP checkout (https://github.com/hrydgard/ppsspp), read offline.

  build_ppsspp_compat_index.py --commit <40 hex> --compat assets/compat.ini --out patches/ppsspp-compat-index.tsv
  build_ppsspp_compat_index.py --check patches/ppsspp-compat-index.tsv

The commit is the last one of PPSSPP's repository that changed the file. A game ID is kept as the
file writes it (`ULES00211/P`, `ULUS10563FV`); the serial column is that ID as Redump writes it
(`ULUS-10410`) where the ID is four letters and five digits, else "-". The value is the text after
"=" without a trailing "# comment". Comments are not carried.

Index format:
  psxr-ppsspp-compat-index 1
  ppsspp <40 hex> <SHA-256 of compat.ini>
  <setting> TAB <game ID> TAB <serial or -> TAB <value>
"""
import argparse
import hashlib
import re
import sys

MAGIC = "psxr-ppsspp-compat-index 1"
SERIAL = re.compile(r"[A-Z]{4}-[0-9]{5}")
SETTING = re.compile(r"[A-Za-z0-9_]+")
GAME_ID = re.compile(r"[A-Za-z0-9_/.-]+")
ID_PLAIN = re.compile(r"([A-Z]{4})([0-9]{5})")


def parse(text):
    """[(setting, game ID, value)] of a compat.ini, in file order, without exact repeats."""
    rows, seen, section = [], set(), None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        m = re.fullmatch(r"\[([^\]]+)\]", line)
        if m:
            section = m.group(1)
            continue
        if section is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.split("#", 1)[0].strip()
        row = (section, key, value)
        if key and row not in seen:
            seen.add(row)
            rows.append(row)
    return rows


def serial_of(game_id):
    m = ID_PLAIN.fullmatch(game_id)
    return "%s-%s" % m.groups() if m else "-"


def build(commit, text):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("the PPSSPP commit must be 40 lower-case hex digits")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    rows = parse(text)
    body = ["\t".join((s, g, serial_of(g), v)) for s, g, v in rows]
    lines = [MAGIC, "ppsspp %s %s" % (commit, digest),
             "# Built by tools/build_ppsspp_compat_index.py from PPSSPP's assets/compat.ini",
             "# (https://github.com/hrydgard/ppsspp, GPL-2.0-or-later) at the commit above.",
             "# Shared under GPL-2.0-or-later, as PPSSPP; no part of PPSSPP is copied here.",
             "# Changes: reduced to setting name, game ID, serial and value; comments left out.",
             "# %d lines, %d settings, %d game IDs" % (
                 len(rows), len({r[0] for r in rows}), len({r[1] for r in rows}))]
    return "\n".join(lines + body) + "\n"


def check(text):
    """Problems in an index ([] when it is fine)."""
    problems = []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    body = [(i + 1, l) for i, l in enumerate(lines) if l and not l.startswith("#")]
    if len(body) < 2 or body[0][1] != MAGIC:
        return ["first line is not %r" % MAGIC]
    if not re.fullmatch(r"ppsspp [0-9a-f]{40} [0-9a-f]{64}", body[1][1]):
        problems.append("line %d: not a ppsspp commit and SHA-256" % body[1][0])
    for n, line in body[2:]:
        f = line.split("\t")
        if len(f) != 4:
            problems.append("line %d: not four fields" % n)
        elif not SETTING.fullmatch(f[0]):
            problems.append("line %d: bad setting name" % n)
        elif not GAME_ID.fullmatch(f[1]):
            problems.append("line %d: bad game ID" % n)
        elif f[2] != serial_of(f[1]):
            problems.append("line %d: serial does not follow the game ID" % n)
        elif any(ord(c) < 0x20 for c in f[3]):
            problems.append("line %d: bad value" % n)
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--commit")
    ap.add_argument("--compat")
    ap.add_argument("--out")
    ap.add_argument("--check", metavar="INDEX")
    a = ap.parse_args(argv)
    if a.check:
        with open(a.check, encoding="utf-8") as f:
            problems = check(f.read())
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    if not a.commit or not a.compat or not a.out:
        ap.error("--commit, --compat and --out are needed")
    with open(a.compat, encoding="utf-8", errors="replace", newline="") as f:
        text = f.read()
    out = build(a.commit, text)
    problems = check(out)
    if problems:
        for p in problems:
            print(p, file=sys.stderr)
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    sys.stdout.write("".join(l + "\n" for l in out.split("\n") if l.startswith("# ") and "lines" in l))
    return 0


if __name__ == "__main__":
    sys.exit(main())
