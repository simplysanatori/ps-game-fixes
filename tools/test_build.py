#!/usr/bin/env python3
"""Tests for build.py. Run: python3 -I -m unittest discover -s tools"""
import copy
import json
import os
import pathlib
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as b  # noqa: E402

PNACH = {
    "id": "ps2-slus-20946-widescreen", "console": "ps2", "kind": "pnach", "category": "widescreen",
    "name": "Widescreen 16:9", "title": "Grand Theft Auto: San Andreas", "serials": ["SLUS-20946"],
    "crc": ["2C6BE434"], "lines": ["patch=1,EE,00123456,word,3FAAAAAB"], "aspect": "16:9",
    "author": "Someone", "licence": "Not stated", "homepage": "https://example.com/x",
    "updated": "2026-11", "notes": "Wide.", "verified": False, "recommended": False,
}
TEXTURE = {
    "id": "ps2-slus-20946-hd", "console": "ps2", "name": "HD", "title": "GTA SA", "serials": ["SLUS-20946"],
    "author": "A", "licence": "Not stated", "homepage": "https://example.com/t", "updated": "2026-10-14",
    "notes": "n", "verified": False, "recommended": False, "emulator": "pcsx2",
    "source": {"type": "gdrive", "file_id": "abc"}, "format": "zip", "layout": "single",
    "textures": ["dds"], "size": 100,
}
COLLECTION = {
    "id": "ps2-x", "console": "ps2", "name": "X", "author": "A", "licence": "Not stated",
    "homepage": "https://example.com/c", "updated": "2026-12-08",
    "source": {"type": "github_repo_path", "repo": "a/b", "ref": "main", "path": "p/"},
    "format": "pcsx2_pnach", "games": 10, "notes": "n",
}
RPCS3 = {
    "id": "ps3-blus-30443-unlock-fps", "console": "ps3", "kind": "builtin", "emulator": "rpcs3",
    "code_name": "Unlock FPS", "category": "framerate", "name": "Unlock FPS", "title": "Demon's Souls",
    "serials": ["BLUS-30443"], "hash": "PPU-" + "a" * 40, "author": "x", "author_url": "",
    "updated": "", "licence": "Not stated", "homepage": "https://rpcs3.net/x", "notes": "n",
    "verified": False, "recommended": False,
}


def problems(kind, entry, console="ps2"):
    errors, incomplete = [], []
    bad, inc = errors.append, incomplete.append
    if b.check_common(entry, bad, kind == "cheats"):
        {"mods": b.check_mod, "textures": b.check_texture, "cheats": b.check_collection}[kind](entry, bad, inc)
    return errors, incomplete


def mutated(base, **changes):
    e = copy.deepcopy(base)
    for k, v in changes.items():
        if v is KeyError:
            e.pop(k, None)
        else:
            e[k] = v
    return e


class Mods(unittest.TestCase):
    def test_good(self):
        self.assertEqual(problems("mods", PNACH), ([], []))
        self.assertEqual(problems("mods", RPCS3), ([], []))

    def test_bad_cases(self):
        cases = [
            mutated(PNACH, crc=KeyError), mutated(PNACH, crc=["xyz"]), mutated(PNACH, unknown=1),
            mutated(PNACH, serials=["SLUS20946"]), mutated(PNACH, serials=[]),
            mutated(PNACH, kind="nope"), mutated(PNACH, category="nope"),
            mutated(PNACH, aspect=KeyError), mutated(PNACH, verified="no"),
            mutated(PNACH, lines=["junk"]), mutated(PNACH, lines=[]),
            mutated(PNACH, id="PS2 bad"), mutated(PNACH, id="gc-x"), mutated(PNACH, updated="2026"),
            mutated(PNACH, homepage="nope"), mutated(PNACH, console="ps9"),
            mutated(PNACH, settings=[{"emulator": "pcsx2", "section": "a", "key": "b"}]),
            mutated(RPCS3, hash="PPU-123"), mutated(RPCS3, code_name=KeyError),
            mutated(PNACH, kind="gameshark", lines=["80012345 0001"]),  # gameshark is ps1 only
            mutated(PNACH, recommended=1),
        ]
        for case in cases:
            self.assertTrue(problems("mods", case)[0], case.get("id") + str({k: case.get(k) for k in case if case[k] != PNACH.get(k)}))

    def test_other_kinds(self):
        ps1 = mutated(PNACH, id="ps1-scus-94154-ws", console="ps1", kind="gameshark", crc=KeyError,
                      serials=["SCUS-94154"], lines=["80017BFC 0C00"])
        self.assertEqual(problems("mods", ps1)[0], [])
        psp = mutated(PNACH, id="psp-x", console="psp", kind="cwcheat", crc=KeyError, serials=["ULUS-10041"],
                      lines=["_L 0x20229230 0x3FE60BDE"])
        self.assertEqual(problems("mods", psp)[0], [])
        yml = mutated(RPCS3, kind="rpcs3_patch", emulator=KeyError, code_name=KeyError, yaml="x: y")
        self.assertEqual(problems("mods", yml)[0], [])


class Textures(unittest.TestCase):
    def test_good(self):
        self.assertEqual(problems("textures", TEXTURE), ([], []))

    def test_bad(self):
        for case in (mutated(TEXTURE, format="exe"), mutated(TEXTURE, size=-1), mutated(TEXTURE, size="1"),
                     mutated(TEXTURE, emulator=KeyError), mutated(TEXTURE, textures=["jpg"]),
                     mutated(TEXTURE, source={"type": "ftp"}), mutated(TEXTURE, parts=[{"type": "link"}]),
                     mutated(TEXTURE, kind="pnach"), mutated(TEXTURE, scale="3x"),
                     mutated(TEXTURE, source={"type": "https", "url": "http://x"})):
            self.assertTrue(problems("textures", case)[0], case)

    def test_incomplete_is_listed_not_failed(self):
        errors, inc = problems("textures", mutated(TEXTURE, size=KeyError, textures=KeyError, updated="2025"))
        self.assertEqual(errors, [])
        self.assertEqual(len(inc), 3)


class Collections(unittest.TestCase):
    def test_good(self):
        self.assertEqual(problems("cheats", COLLECTION), ([], []))

    def test_bad(self):
        for case in (mutated(COLLECTION, games=None), mutated(COLLECTION, format="x"),
                     mutated(COLLECTION, extra=1), mutated(COLLECTION, source={"type": "nope"})):
            self.assertTrue(problems("cheats", case)[0], case)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.old = b.ROOT
        b.ROOT = self.root

    def tearDown(self):
        b.ROOT = self.old
        self.tmp.cleanup()

    def put(self, rel, data):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))

    def files(self):
        return sorted(self.root.glob("entries/**/*.json"))

    def test_writes_catalogs(self):
        self.put("entries/ps2/mods/SLUS-20946--x.json", [PNACH])
        self.put("entries/ps2/textures/SLUS-20946--x.json", [TEXTURE])
        self.put("entries/ps2/cheats/x.json", COLLECTION)
        self.assertEqual(b.run(self.files(), True, False), 0)
        mods = json.loads((self.root / "catalog/mods.json").read_text())
        self.assertEqual(list(mods), ["schema", "mods"])
        self.assertEqual(mods["schema"], 1)
        self.assertEqual(list(json.loads((self.root / "catalog/textures.json").read_text())), ["schema", "packs"])
        self.assertEqual(list(json.loads((self.root / "catalog/cheats.json").read_text())), ["schema", "collections"])

    def test_failure_writes_nothing_unless_allowed(self):
        self.put("entries/ps2/mods/a.json", [PNACH, mutated(PNACH, id="ps2-bad", crc=KeyError)])
        self.assertEqual(b.run(self.files(), True, False), 1)
        self.assertFalse((self.root / "catalog").exists())
        self.assertEqual(b.run(self.files(), True, True), 1)
        mods = json.loads((self.root / "catalog/mods.json").read_text())["mods"]
        self.assertEqual([m["id"] for m in mods], [PNACH["id"]])

    def test_duplicate_id_unreadable_and_wrong_folder(self):
        self.put("entries/ps2/mods/a.json", [PNACH])
        self.put("entries/ps2/mods/b.json", [PNACH])
        (self.root / "entries/ps2/mods/c.json").write_text("{not json")
        self.put("entries/ps2/other/d.json", [])
        self.put("entries/ps1/mods/e.json", [mutated(PNACH, id="ps2-in-ps1-folder")])
        self.assertEqual(b.run(self.files(), False, False), 1)

    def test_real_entries_shape(self):
        # the repository's own entries load and each file has the right top-level type
        real = pathlib.Path(HERE).parent / "entries"
        for path in real.glob("**/*.json"):
            data = json.loads(path.read_text())
            self.assertIsInstance(data, dict if path.parent.name == "cheats" else list, path)


if __name__ == "__main__":
    unittest.main()
