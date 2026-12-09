#!/usr/bin/env python3
"""Builds patches/rpcs3-index.tsv: which patch of RPCS3's patch file is for which PS3 game.

RPCS3's Patch Manager downloads one file (a JSON reply whose "patch" field is the YAML patch
list) from https://rpcs3.net/compatibility?patch&api=v1&v=<version>. It has no commit, so the
index pins the version, the date it was fetched and the SHA-256 of the saved reply. `builtin`
entries with emulator rpcs3 point at a line here by hash and patch name. Nothing is applied from
the index and no patch is copied.

Input: the saved reply, read offline (the tool never touches the network).

  build_rpcs3_index.py --response patch-v1.2.json --date 2026-12-09 --out patches/rpcs3-index.tsv
  build_rpcs3_index.py --check patches/rpcs3-index.tsv

The YAML is read line by line, not with a YAML library: top-level keys `PPU-<40 hex>` (also SPU-
and OVL-), under each one the patch names (quoted, two spaces in), and in each patch `Games`,
`Author` and `Patch Version`. `Games` may be a block (game title, then `SERIAL: [ versions ]`) or
an alias of an anchored block, which is resolved. A line is written for each serial of a patch;
a patch with none lists "-". Serials are written as Redump does (BLUS-30443).

Index format:
  psxr-rpcs3-index 1
  rpcs3 <patch file version> <date fetched> <SHA-256 of the reply>
  <hash> TAB <serial or -> TAB <game title or -> TAB <patch name> TAB <author or -> TAB <patch version or -> TAB <game versions or ->
"""
import argparse
import hashlib
import json
import re
import sys

MAGIC = "psxr-rpcs3-index 1"
KEY = re.compile(r"^((?:PPU|SPU|OVL)-[0-9a-f]{40}):\s*(#.*)?$")
HASH = re.compile(r"(PPU|SPU|OVL)-[0-9a-f]{40}")
SERIAL = re.compile(r"[A-Z]{4}-[0-9]{5}")
RAW_SERIAL = re.compile(r"^([A-Z]{4})([0-9]{5}):\s*(?:\[(.*?)\])?\s*(#.*)?$")


def unquote(text):
    text = text.split(" #", 1)[0].strip() if not text.lstrip().startswith(("'", '"')) else text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return re.sub(r'\\(["\\])', r"\1", text[1:-1])
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    return text


def indent(line):
    return len(line) - len(line.lstrip(" "))


def collect_anchors(lines):
    """{name: block lines} for every `key: &name` line: the lines indented deeper than it."""
    anchors = {}
    for i, line in enumerate(lines):
        m = re.match(r"^( *)(?:- )?[^#\n]*?:\s*&([A-Za-z0-9_]+)\s*(#.*)?$", line)
        if not m:
            continue
        depth, block = len(m.group(1)), []
        for nxt in lines[i + 1:]:
            if nxt.strip() and not nxt.lstrip().startswith("#") and indent(nxt) <= depth:
                break
            block.append(nxt)
        anchors[m.group(2)] = block
    return anchors


def parse_games(block, anchors=None, depth=0):
    """[(title, serial, versions text)] of a Games block. A `"Title": *alias` line takes its serials
    from the anchored block."""
    games, title = [], "-"
    for line in block:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        alias = re.match(r'^(.*?):\s*\*([A-Za-z0-9_]+)\s*(#.*)?$', s)
        if alias and anchors and depth < 5 and alias.group(2) in anchors:
            title = unquote(alias.group(1))
            for _, serial, versions in parse_games(anchors[alias.group(2)], anchors, depth + 1):
                games.append((title, serial, versions))
            continue
        m = RAW_SERIAL.match(s)
        if m:
            versions = ", ".join(v.strip().strip("\"'") for v in (m.group(3) or "").split(",") if v.strip())
            games.append((title, "%s-%s" % (m.group(1), m.group(2)), versions or "-"))
        elif s.endswith(":") and not s.startswith("-"):
            title = unquote(s[:-1])
    return games


def parse(text):
    """[(hash, serial, title, patch name, author, patch version, game versions)]."""
    lines = text.split("\n")
    anchors = collect_anchors(lines)
    rows = []
    key = patch = None
    state = {}

    def flush():
        if key is None or patch is None:
            return
        author = state.get("author") or "-"
        version = state.get("version") or "-"
        games = state.get("games") or [("-", "-", "-")]
        for title, serial, versions in games:
            rows.append((key, serial, title, patch, author, version, versions))

    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = KEY.match(line)
        if m:
            flush()
            key, patch, state = m.group(1), None, {}
            continue
        if indent(line) == 0:  # anything else at the top level ends the hash block
            flush()
            key, patch, state = None, None, {}
            continue
        if key is None:
            continue
        ind, s = indent(line), line.strip()
        if ind == 2 and s.endswith(":") or (ind == 2 and re.match(r'^"[^"]*(\\.[^"]*)*":\s*(#.*)?$', s)):
            flush()
            patch = unquote(re.sub(r":\s*(#.*)?$", "", s))
            state = {}
        elif ind == 4 and patch is not None:
            if s.startswith("Games:"):
                rest = s[len("Games:"):].strip()
                block = []
                if rest.startswith("*"):
                    block = anchors.get(rest[1:].split()[0], [])
                else:
                    while i < len(lines) and (not lines[i].strip() or indent(lines[i]) > 4):
                        block.append(lines[i])
                        i += 1
                state["games"] = parse_games(block, anchors)
            elif s.startswith("Author:"):
                state["author"] = unquote(s[len("Author:"):])
            elif s.startswith("Patch Version:"):
                state["version"] = unquote(s[len("Patch Version:"):])
    flush()
    return rows


def clean(text):
    return bool(text) and not any(ord(c) < 0x20 or ord(c) == 0x7F for c in text)


def build(response_bytes, date):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("the date must be YYYY-MM-DD")
    reply = json.loads(response_bytes.decode("utf-8"))
    if reply.get("return_code") != 0 or not isinstance(reply.get("patch"), str):
        raise ValueError("not a successful reply with a patch field")
    version = str(reply.get("version", ""))
    if not re.fullmatch(r"[0-9][0-9.]*", version):
        raise ValueError("bad patch file version")
    digest = hashlib.sha256(response_bytes).hexdigest()
    rows = parse(reply["patch"])
    body = []
    for r in rows:
        r = tuple(" ".join(f.split()) if f else "-" for f in r)
        body.append("\t".join(r))
    lines = [MAGIC, "rpcs3 %s %s %s" % (version, date, digest),
             "# Built by tools/build_rpcs3_index.py from RPCS3's patch file, fetched with the request",
             "# of its Patch Manager (https://rpcs3.net/compatibility?patch&api=v1&v=%s)." % version,
             "# The file has no commit: version, date fetched and SHA-256 of the saved reply are above.",
             "# Licence: the file states none; RPCS3 itself is GPL-2.0 (rpcs3/RPCS3 LICENSE). Each patch's",
             "# author is in the Author column. No patch is copied here.",
             "# Changes: reduced to hash, serial, game title, patch name, author, patch version and the",
             "# game versions the patch is for.",
             "# %d lines, %d hashes, %d patch names" % (
                 len(rows), len({r[0] for r in rows}), len({(r[0], r[3]) for r in rows}))]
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
    if not re.fullmatch(r"rpcs3 [0-9][0-9.]* \d{4}-\d{2}-\d{2} [0-9a-f]{64}", body[1][1]):
        problems.append("line %d: not an rpcs3 version, date and SHA-256" % body[1][0])
    for n, line in body[2:]:
        f = line.split("\t")
        if len(f) != 7:
            problems.append("line %d: not seven fields" % n)
        elif not HASH.fullmatch(f[0].split("-", 1)[0] + "-" + f[0].split("-", 1)[-1]):
            problems.append("line %d: bad hash" % n)
        elif f[1] != "-" and not SERIAL.fullmatch(f[1]):
            problems.append("line %d: bad serial" % n)
        elif not all(clean(x) for x in f):
            problems.append("line %d: empty field or control character" % n)
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--response", help="the saved reply of the patch request")
    ap.add_argument("--date", help="the day it was fetched, YYYY-MM-DD")
    ap.add_argument("--out")
    ap.add_argument("--check", metavar="INDEX")
    a = ap.parse_args(argv)
    if a.check:
        with open(a.check, encoding="utf-8") as f:
            problems = check(f.read())
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    if not a.response or not a.date or not a.out:
        ap.error("--response, --date and --out are needed")
    with open(a.response, "rb") as f:
        out = build(f.read(), a.date)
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
