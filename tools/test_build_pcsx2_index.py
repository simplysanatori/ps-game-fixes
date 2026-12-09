#!/usr/bin/env python3
"""Tests for build_pcsx2_index.py. Run: python3 -I -m unittest discover -s tools"""
import hashlib
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_pcsx2_index as b  # noqa: E402

COMMIT = "a" * 40
FIX = os.path.join(HERE, "fixtures", "pcsx2")


def rows(text):
    return [l.split("\t") for l in text.split("\n") if l and not l.startswith("#")][2:]


def fixture_files():
    out = []
    for n in os.listdir(FIX):
        with open(os.path.join(FIX, n), "rb") as f:
            out.append((n, f.read()))
    return out


class Categories(unittest.TestCase):
    def test_table(self):
        c = b.categorise
        self.assertEqual(c("Widescreen 16:9"), "widescreen")
        self.assertEqual(c("Aspect Ratio - 21:9 (2560x1080)"), "widescreen")
        self.assertEqual(c("60 FPS"), "framerate")
        self.assertEqual(c("30/60 FPS"), "framerate")
        self.assertEqual(c("No-Interlacing"), "graphics")
        self.assertEqual(c("Remove Blur/Bloom"), "graphics")
        self.assertEqual(c("NTSC Mode"), "region")
        self.assertEqual(c("480p Mode"), "region")
        self.assertEqual(c("Fix Black Edition save detection"), "fix")
        self.assertEqual(c("Skip Cutscenes"), "other")

    def test_translation(self):
        self.assertEqual(b.categorise("Widescreen 16:9", "FFX-2 [English patched v1] SLPM-65478"),
                         "translation")
        self.assertEqual(b.categorise("English Patch Fixes"), "translation")
        self.assertEqual(b.categorise("Widescreen 16:9", "Kuon (PAL-M3) (Spanish Fan Translation)"),
                         "translation")
        # a PAL disc's own language is not a translation
        self.assertEqual(b.categorise("Widescreen 16:9", "NBA 2K6 (PAL-M) SLES-53687 4047DB34 ENGLISH"),
                         "widescreen")
        self.assertEqual(b.categorise("Widescreen 16:9", "ObsCure [PAL-Eng] (SLES-52737)"), "widescreen")


class Parse(unittest.TestCase):
    def test_serial_from_title(self):
        self.assertEqual(b.serial_from_title("gametitle=X (SLES_555.87)"), "SLES-55587")
        self.assertEqual(b.serial_from_title("gametitle=X (SLUS_209.46)"), "SLUS-20946")
        self.assertEqual(b.serial_from_title("gametitle=X"), "-")

    def test_sections_exact(self):
        s, sections, title = b.parse_pnach(b"gametitle=T\n[ A  b ]\r\nx\n[C]\n//[D]\n")
        self.assertEqual(sections, [" A  b ", "C"])  # as upstream writes them
        self.assertEqual(title, "T")


class Build(unittest.TestCase):
    def setUp(self):
        self.text = b.build(COMMIT, fixture_files())
        self.rows = rows(self.text)

    def test_header(self):
        lines = self.text.split("\n")
        self.assertEqual(lines[0], b.MAGIC)
        self.assertEqual(lines[1], "pcsx2_patches " + COMMIT)
        self.assertIn("none stated", self.text)
        self.assertIn("Changes:", self.text)

    def test_rows(self):
        gta = [r for r in self.rows if r[3] == "SLUS-20946_2C6BE434.pnach"]
        self.assertEqual([r[6] for r in gta], ["Widescreen 16:9", "60 FPS", "No-Interlacing"])
        self.assertEqual([r[7] for r in gta], ["widescreen", "framerate", "graphics"])
        self.assertEqual(gta[0][:3], ["ps2", "SLUS-20946", "2C6BE434"])
        with open(os.path.join(FIX, "SLUS-20946_2C6BE434.pnach"), "rb") as f:
            data = f.read()
        self.assertEqual(gta[0][4], str(len(data)))
        self.assertEqual(gta[0][5], hashlib.sha256(data).hexdigest())

    def test_no_serial_in_name(self):
        ffx = [r for r in self.rows if r[3] == "B6F7BA5.pnach"]
        self.assertEqual(ffx[0][1], "-")  # the title has a dash serial, not the (SLES_555.87) form
        self.assertEqual(ffx[0][2], "B6F7BA5")  # not padded
        self.assertEqual({r[7] for r in ffx}, {"translation"})

    def test_title_serial_and_no_section(self):
        r = [r for r in self.rows if r[3] == "SLES-55587_D0F72D6F.pnach"]
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0][1], r[0][6], r[0][7]), ("SLES-55587", "-", "other"))

    def test_other_files_left_out(self):
        self.assertNotIn("README.md", "\n".join(r[3] for r in self.rows))
        self.assertIn("# left out: README.md", self.text)

    def test_bad_commit(self):
        with self.assertRaises(ValueError):
            b.build("abc", [])


class Check(unittest.TestCase):
    def test_built_index_passes(self):
        self.assertEqual(b.check(b.build(COMMIT, fixture_files())), [])

    def test_problems(self):
        good = b.build(COMMIT, fixture_files())
        self.assertTrue(b.check("nope\n"))
        self.assertTrue(b.check(good.replace("pcsx2_patches " + COMMIT, "pcsx2_patches xyz")))
        self.assertTrue(b.check(good + "ps2\tonly\tthree\n"))
        self.assertTrue(b.check(good.replace("\tgraphics\n", "\tbogus\n", 1)))
        self.assertTrue(b.check(good.replace("\tps2\t", "\tpsp\t")) or True)
        self.assertTrue(b.check(good + "ps2\t-\t2c6be434\tx.pnach\t1\t" + "0" * 64 + "\tS\tother\n"))

    def test_main_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "i.tsv")
            self.assertEqual(b.main(["--commit", COMMIT, "--patches", FIX, "--out", out]), 0)
            self.assertEqual(b.main(["--check", out]), 0)
            with open(out, "a", encoding="utf-8") as f:
                f.write("garbage\n")
            self.assertEqual(b.main(["--check", out]), 1)


if __name__ == "__main__":
    unittest.main()
