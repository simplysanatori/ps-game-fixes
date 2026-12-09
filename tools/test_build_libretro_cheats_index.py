#!/usr/bin/env python3
"""Tests for build_libretro_cheats_index.py. Run: python3 -I -m unittest discover -s tools"""
import hashlib
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_libretro_cheats_index as b  # noqa: E402

COMMIT = "c" * 40
PS1_DAT = os.path.join(HERE, "fixtures", "libretro-ps1.dat")
PSP_DAT = os.path.join(HERE, "fixtures", "libretro-psp.dat")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


PS1_FILES = [(n + ".cht", ("code " + n).encode()) for n in [
    "Breath of Fire III (USA) (GameShark)",
    "Breath of Fire III (Europe) (Game Buster)",
    "Breath of Fire III (Europe) (Xploder)",
    "Final Fantasy VII (USA) (GameShark)",
    "Unknown Game (USA) (GameShark)",
    "Breath of Fire III (World) (Beta) (GameShark)",
]] + [("notes.txt", b"not a cheat file")]
PSP_FILES = [
    ("Daxter [US] [UCUS-98618].cht", b"a"),
    ("Some Homebrew [HB] [HB12345678].cht", b"b"),
    ("Daxter (Europe).cht", b"c"),
]


def build():
    return b.build(COMMIT, [("ps1", read(PS1_DAT), PS1_FILES), ("psp", read(PSP_DAT), PSP_FILES)])


def rows(text):
    return [l.split("\t") for l in text.split("\n") if l and not l.startswith("#")][2:]


class Dat(unittest.TestCase):
    def test_parse(self):
        games = b.parse_dat(read(PS1_DAT))
        self.assertEqual(games[0], {"name": "Breath of Fire III (USA)", "serials": ["SLUS-00422"]})
        by = {g["name"]: g["serials"] for g in games}
        self.assertEqual(by["Odd Serial (USA)"], [])
        self.assertEqual(by["No Serial (USA)"], [])

    def test_garbage(self):
        self.assertEqual(b.parse_dat(""), [])
        self.assertEqual(b.parse_dat("\x00\xff" * 100), [])


class Names(unittest.TestCase):
    def test_base_name(self):
        self.assertEqual(b.base_name("Game (USA) (GameShark)"), "Game (USA)")
        self.assertEqual(b.base_name("Game (USA) (Rev 1)"), "Game (USA) (Rev 1)")

    def test_split(self):
        t, regions, discs, others = b.split_name("Game (USA, Europe) (En,Fr) (Disc 1) (Beta) (GameShark)")
        self.assertEqual((t, regions, discs, others), ("Game", {"usa", "europe"}, {"disc 1"}, ["beta"]))


class Index(unittest.TestCase):
    def setUp(self):
        self.text = build()
        self.rows = rows(self.text)

    def by(self, name):
        return sorted(r[1] for r in self.rows if r[4] == name)

    def test_header(self):
        lines = self.text.split("\n")
        self.assertEqual(lines[0], b.MAGIC)
        self.assertEqual(lines[1], "libretro " + COMMIT)
        self.assertIn("CC-BY-SA-4.0", self.text)
        self.assertIn("Changes:", self.text)

    def test_exact_and_device_variants(self):
        self.assertEqual(self.by("Breath of Fire III (USA) (GameShark)"), ["SLUS-00422"])

    def test_europe_fits_germany_and_every_device_file_is_listed(self):
        self.assertEqual(self.by("Breath of Fire III (Europe) (Game Buster)"), ["SLES-01304"])
        self.assertEqual(self.by("Breath of Fire III (Europe) (Xploder)"), ["SLES-01304"])

    def test_discs_share_a_file(self):
        self.assertEqual(self.by("Final Fantasy VII (USA) (GameShark)"), ["SCUS-94163", "SCUS-94164"])

    def test_no_match_is_dash(self):
        self.assertEqual(self.by("Unknown Game (USA) (GameShark)"), ["-"])

    def test_other_tags_must_agree(self):
        # the Beta file is for the Beta game only (World fits any region), not for the USA release
        self.assertEqual(self.by("Breath of Fire III (World) (Beta) (GameShark)"), ["SLPS-99999"])

    def test_non_cht_left_out(self):
        self.assertFalse(any("notes" in r[4] for r in self.rows))

    def test_size_and_hash(self):
        r = [r for r in self.rows if r[4] == "Daxter (Europe)"][0]
        self.assertEqual((r[2], r[3]), ("1", hashlib.sha256(b"c").hexdigest()))

    def test_psp_serial_in_name_then_dat(self):
        self.assertEqual(self.by("Daxter [US] [UCUS-98618]"), ["UCUS-98618"])
        self.assertEqual(self.by("Daxter (Europe)"), ["UCES-00130"])
        self.assertEqual(self.by("Some Homebrew [HB] [HB12345678]"), ["-"])

    def test_check_passes(self):
        self.assertEqual(b.check(self.text), [])

    def test_check_problems(self):
        self.assertTrue(b.check("x\n"))
        self.assertTrue(b.check(self.text.replace("libretro " + COMMIT, "libretro nope")))
        self.assertTrue(b.check(self.text + "ps1\tSLUS-00422\n"))
        self.assertTrue(b.check(self.text + "ps2\t-\t1\t" + "0" * 64 + "\tn\n"))
        self.assertTrue(b.check(self.text + "ps1\tBAD\t1\t" + "0" * 64 + "\tn\n"))
        self.assertTrue(b.check(self.text + "ps1\t-\tx\t" + "0" * 64 + "\tn\n"))
        self.assertTrue(b.check(self.text + "ps1\t-\t1\t" + "0" * 64 + "\t../n\n"))

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            b.build("abc", [])
        with self.assertRaises(ValueError):
            b.build(COMMIT, [("ps2", "", [])])

    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "cht")
            os.mkdir(folder)
            for n, data in PS1_FILES:
                with open(os.path.join(folder, n), "wb") as f:
                    f.write(data)
            out = os.path.join(d, "i.tsv")
            self.assertEqual(b.main(["--libretro-commit", COMMIT, "--system", "ps1", PS1_DAT, folder,
                                     "--out", out]), 0)
            self.assertEqual(b.main(["--check", out]), 0)


if __name__ == "__main__":
    unittest.main()
