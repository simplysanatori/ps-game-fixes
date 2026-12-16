#!/usr/bin/env python3
"""Checks every entries/**/*.json against AGENTS.md and writes catalog/mods.json, textures.json and
cheats.json. The top level follows gc-wii-game-fixes' catalogues: {"schema": 1, "mods": [...]},
{"schema": 1, "packs": [...]}, and {"schema": 1, "collections": [...]} for cheats.

  build.py                    check everything, write catalog/ (only when nothing failed)
  build.py --allow-failures   write catalog/ without the entries that failed, and list them
  build.py --check [FILE...]  check only (all entries, or just FILEs), write nothing

Entries that fail are listed, never dropped silently. A texture entry that is not finished (no
size or texture format yet, or an `updated` of a year only) is accepted and listed as INCOMPLETE.
"""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONSOLES = ("ps1", "ps2", "psp", "ps3")
SERIAL = {c: re.compile(r"^[A-Z]{4}-[0-9]{5}$") for c in CONSOLES}
KINDS = {"pnach": "ps2", "builtin": None, "gameshark": "ps1", "cwcheat": "psp",
         "rpcs3_patch": "ps3", "disc_patch": None, "settings": None}
CATEGORIES = {"widescreen", "framerate", "fix", "graphics", "controls", "gameplay", "cheat",
              "translation", "region", "mod"}
EMULATORS = {"pcsx2", "duckstation", "ppsspp", "rpcs3"}
CHEAT_FORMATS = {"duckstation_cht", "pcsx2_pnach", "ppsspp_cheatdb", "libretro_cht", "rpcs3_patch"}
SOURCES = {"github_release": ["repo", "tag", "asset_pattern"],
           "github_repo_path": ["repo", "ref", "path"], "gamebanana": ["mod"],
           "gdrive": ["file_id"], "gdrive_folder": ["folder_id", "file_pattern"],
           "mega": ["link"], "https": ["url"], "link": []}
DISC_FORMATS = {"xdelta", "ppf", "ips", "bps", "tkp"}

COMMON = {"id": str, "console": str, "name": str, "title": str, "serials": list, "author": str,
          "licence": str, "homepage": str, "notes": str, "verified": bool, "recommended": bool}
OPTIONAL = {"author_url", "updated"}
MOD = {"kind", "category", "aspect", "settings", "lines", "yaml", "crc", "hash", "emulator",
       "code_name", "format", "source"}
TEX = {"emulator", "source", "parts", "size", "sha256", "format", "layout", "textures", "scale",
       "downloads", "hash", "crc"}
COLLECTION = {"id": str, "console": str, "name": str, "author": str, "licence": str,
              "homepage": str, "updated": str, "source": dict, "format": str, "games": int,
              "notes": str}
URL = re.compile(r"^https?://\S+$")
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
CRC = re.compile(r"^[0-9A-F]{1,8}$")
HASH = re.compile(r"^(PPU|SPU|OVL)-[0-9a-f]{40}$")
DATE = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")
PNACH_LINE = re.compile(r"^patch=[0-3],(EE|IOP),[0-9A-Fa-f]{1,8},[a-z0-9]+,[0-9A-Fa-f]+\b.*$")
GAMESHARK_LINE = re.compile(r"^[0-9A-Fa-f]{8} [0-9A-Fa-f]{4}$")
CWCHEAT_LINE = re.compile(r"^_L 0x[0-9A-Fa-f]{8,9} 0x[0-9A-Fa-f]{1,8}$")


def check_source(source, bad):
    if not isinstance(source, dict):
        bad("source is not an object")
        return
    kind = source.get("type")
    if kind not in SOURCES:
        bad(f"source type {kind}")
        return
    for key in SOURCES[kind]:
        if key not in source:
            bad(f"source {kind} needs {key}")
    for key in ("url", "link"):
        if key in source and not str(source[key]).startswith("https://"):
            bad(f"source {key} must be https")
    if ".." in str(source.get("path", "")):
        bad("source path")


def check_common(entry, bad, collection=False):
    """Fields, types, id, console, homepage, updated. False when later checks make no sense."""
    spec = COLLECTION if collection else COMMON
    for key, kind in spec.items():
        value = entry.get(key)
        if not isinstance(value, kind) or isinstance(value, bool) != (kind is bool):
            bad(f"{key} is missing or not a {kind.__name__}")
            return False
        if kind in (str, list, dict) and not value and key not in ("updated", "notes"):
            bad(f"{key} is empty")
            return False
    if entry["console"] not in CONSOLES:
        bad(f"console {entry['console']}")
    if not ID.match(entry["id"]):
        bad("id must be [a-z0-9-]")
    elif not entry["id"].startswith(entry["console"] + "-"):
        bad("id must start with the console and a dash")
    if not URL.match(entry["homepage"]):
        bad("homepage is not an address")
    if "author_url" in entry and entry["author_url"] and not URL.match(str(entry["author_url"])):
        bad("author_url is not an address")
    return True


def check_updated(entry, bad, incomplete, allow_year):
    updated = entry.get("updated", "")
    if updated == "" or (isinstance(updated, str) and DATE.match(updated)):
        return
    if allow_year and isinstance(updated, str) and re.fullmatch(r"\d{4}", updated):
        incomplete("updated is a year only")
        return
    bad("updated must be YYYY-MM or YYYY-MM-DD")


def check_serials(entry, bad):
    for serial in entry["serials"]:
        pattern = SERIAL.get(entry["console"])
        if not isinstance(serial, str) or not pattern or not pattern.match(serial):
            bad(f"serial {serial!r} is not a {entry['console']} serial (AAAA-00000)")


def check_crc(entry, bad, required):
    crc = entry.get("crc")
    if crc is None:
        if required:
            bad("a pnach entry needs crc")
        return
    if entry["console"] != "ps2":
        bad("crc is for ps2 only")
    values = crc if isinstance(crc, list) else [crc]
    if not values:
        bad("crc is empty")
    for value in values:
        if not isinstance(value, str) or not CRC.match(value):
            bad(f"crc {value!r} is not up to 8 upper-case hex digits")


def check_settings(settings, bad):
    if not isinstance(settings, list):
        bad("settings is not a list")
        return
    for s in settings:
        if (not isinstance(s, dict) or set(s) != {"emulator", "section", "key", "value"}
                or not all(isinstance(v, str) and v for v in s.values())
                or s["emulator"] not in EMULATORS):
            bad(f"setting {s!r} needs emulator, section, key, value as non-empty strings")


def check_mod(entry, bad, incomplete):
    for key in entry.keys() - COMMON.keys() - OPTIONAL - MOD:
        bad(f"unknown field {key}")
    check_updated(entry, bad, incomplete, False)
    check_serials(entry, bad)
    kind = entry.get("kind")
    if kind not in KINDS:
        bad(f"kind {kind}")
        return
    if KINDS[kind] and entry["console"] != KINDS[kind]:
        bad(f"kind {kind} is for {KINDS[kind]}")
    if entry.get("category") not in CATEGORIES:
        bad(f"category {entry.get('category')}")
    if "aspect" in entry and entry["aspect"] != "16:9":
        bad("aspect can only be 16:9")
    if entry.get("category") == "widescreen" and entry.get("aspect") != "16:9":
        bad("a widescreen entry needs aspect 16:9")
    if "settings" in entry:
        check_settings(entry["settings"], bad)
    if kind == "settings" and not entry.get("settings"):
        bad("no settings")
    check_crc(entry, bad, kind == "pnach")
    lines_rule = {"pnach": PNACH_LINE, "gameshark": GAMESHARK_LINE, "cwcheat": CWCHEAT_LINE}.get(kind)
    if lines_rule:
        lines = entry.get("lines")
        if not isinstance(lines, list) or not lines:
            bad("no lines")
        else:
            for line in lines:
                if not isinstance(line, str) or not lines_rule.match(line):
                    bad(f"{kind} line {line!r}")
    elif "lines" in entry:
        bad(f"lines are not for kind {kind}")
    if kind == "rpcs3_patch" and not (isinstance(entry.get("yaml"), str) and entry["yaml"]):
        bad("no yaml")
    elif kind != "rpcs3_patch" and "yaml" in entry:
        bad("yaml is for kind rpcs3_patch")
    if kind in ("rpcs3_patch",) or (kind == "builtin" and entry.get("emulator") == "rpcs3"):
        if not isinstance(entry.get("hash"), str) or not HASH.match(entry["hash"]):
            bad("hash must be PPU-<40 hex>")
    elif "hash" in entry:
        bad("hash is for ps3 rpcs3 entries")
    if "hash" in entry and entry["console"] != "ps3":
        bad("hash is for ps3 only")
    if kind == "builtin":
        if entry.get("emulator") not in EMULATORS:
            bad(f"emulator {entry.get('emulator')}")
        if not isinstance(entry.get("code_name"), str) or not entry["code_name"]:
            bad("no code_name")
    elif "code_name" in entry:
        bad("code_name is for kind builtin")
    if kind == "disc_patch":
        if "format" not in entry:
            incomplete("no patch format yet")
        elif entry["format"] not in DISC_FORMATS:
            bad("disc_patch format must be xdelta, ppf, ips, bps or tkp")
        check_source(entry.get("source"), bad)
    elif "format" in entry or "source" in entry:
        bad("format and source are for kind disc_patch")


def check_texture(entry, bad, incomplete):
    for key in entry.keys() - COMMON.keys() - OPTIONAL - TEX:
        bad(f"unknown field {key}")
    check_updated(entry, bad, incomplete, True)
    check_serials(entry, bad)
    check_crc(entry, bad, False)
    if entry.get("emulator") not in EMULATORS:
        bad(f"emulator {entry.get('emulator')}")
    if ("parts" in entry) == ("source" in entry):
        bad("needs exactly one of source or parts")
    parts = entry.get("parts") if "parts" in entry else [entry.get("source")]
    if not isinstance(parts, list) or not parts:
        bad("parts is empty")
        parts = []
    for part in parts:
        check_source(part, bad)
    linked = any(isinstance(p, dict) and p.get("type") == "link" for p in parts)
    if entry.get("format") not in ("zip", "7z", "rar"):
        if not linked:
            bad("format must be zip, 7z or rar")
    if entry.get("layout") not in ("single", "variants"):
        bad("layout must be single or variants")
    if "size" not in entry:
        incomplete("no size yet")
    elif not isinstance(entry["size"], int) or isinstance(entry["size"], bool) or entry["size"] <= 0:
        bad("size must be a number of bytes")
    if "textures" not in entry:
        incomplete("no texture format yet")
    else:
        t = entry["textures"]
        if (not isinstance(t, list) or not t or any(x not in ("png", "dds", "ktx2") for x in t)):
            bad("textures must be a list of png, dds, ktx2")
    if "scale" in entry and entry["scale"] not in ("2x", "4x"):
        bad("scale must be 2x or 4x")
    if "sha256" in entry and not re.fullmatch(r"[0-9a-f]{64}", str(entry["sha256"])):
        bad("sha256")
    if "category" in entry or "kind" in entry:
        bad("kind and category are for mods")


def check_collection(entry, bad, incomplete):
    for key in entry.keys() - COLLECTION.keys():
        bad(f"unknown field {key}")
    if entry.get("format") not in CHEAT_FORMATS:
        bad(f"format {entry.get('format')}")
    if not DATE.match(entry.get("updated", "")):
        bad("updated must be YYYY-MM or YYYY-MM-DD")
    if isinstance(entry.get("games"), int) and entry["games"] < 0:
        bad("games is negative")
    check_source(entry.get("source"), bad)


def load(path):
    """(list of entries or None, error text)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        return None, str(error)
    return data, ""


def run(files, write, allow_failures):
    errors, incompletes, ids = [], [], {}
    out = {"mods": [], "textures": [], "cheats": []}
    count = 0
    for path in files:
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        parts = rel.parts
        group = parts[-2] if len(parts) >= 2 else ""
        if group not in ("mods", "textures", "cheats"):
            errors.append(f"{rel}: not in a mods, textures or cheats folder")
            continue
        console = parts[-3] if len(parts) >= 3 else ""
        data, why = load(path)
        if data is None:
            errors.append(f"{rel}: {why}")
            continue
        if group == "cheats":
            if not isinstance(data, dict):
                errors.append(f"{rel}: a cheat collection file holds one object")
                continue
            items = [data]
        else:
            if not isinstance(data, list):
                errors.append(f"{rel}: a {group} file holds a list")
                continue
            items = data
        for entry in items:
            count += 1
            name = entry.get("id", "?") if isinstance(entry, dict) else "?"
            bad_here, inc_here = [], []
            bad, inc = bad_here.append, inc_here.append
            if not isinstance(entry, dict):
                bad("entry is not an object")
            elif check_common(entry, bad, group == "cheats"):
                if entry["console"] != console:
                    bad(f"console {entry['console']} in the {console} folder")
                if group == "mods":
                    check_mod(entry, bad, inc)
                elif group == "textures":
                    check_texture(entry, bad, inc)
                else:
                    check_collection(entry, bad, inc)
            if name in ids and name != "?":
                bad(f"id used twice (also in {ids[name]})")
            ids.setdefault(name, str(rel))
            errors += [f"{rel}: {name}: {t}" for t in bad_here]
            incompletes += [f"{rel}: {name}: {t}" for t in inc_here]
            if not bad_here:
                out[group].append(entry)
    for e in errors:
        print("ERROR", e)
    for i in incompletes:
        print("INCOMPLETE", i)
    print(f"{count} entries, {len(errors)} errors, {len(incompletes)} incomplete")
    if errors and not allow_failures:
        return 1
    if write:
        (ROOT / "catalog").mkdir(exist_ok=True)
        for group, key, file in (("mods", "mods", "mods.json"), ("textures", "packs", "textures.json"),
                                 ("cheats", "collections", "cheats.json")):
            text = json.dumps({"schema": 1, key: out[group]}, indent=1, ensure_ascii=False) + "\n"
            (ROOT / "catalog" / file).write_text(text, encoding="utf-8")
        print(f"wrote {len(out['mods'])} mods, {len(out['textures'])} packs, "
              f"{len(out['cheats'])} collections")
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--check", action="store_true", help="check only, write nothing")
    ap.add_argument("--allow-failures", action="store_true",
                    help="write the catalog without the entries that failed")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args(argv)
    files = [pathlib.Path(f).resolve() for f in a.files] or sorted(ROOT.glob("entries/**/*.json"))
    return run(files, not a.check and not a.files, a.allow_failures)


if __name__ == "__main__":
    sys.exit(main())
