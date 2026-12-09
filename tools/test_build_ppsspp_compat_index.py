#!/usr/bin/env python3
"""Tests for build_ppsspp_compat_index.py. Run: python3 -I -m unittest discover -s tools"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ppsspp_compat_index as b  # noqa: E402

COMMIT = "b" * 40
INI = os.path.join(HERE, "fixtures", "ppsspp-compat.ini")


def text():
    with open(INI, encoding="utf-8") as f:
        return f.read()


class Parse(unittest.TestCase):
    def test_rows(self):
        self.assertEqual(b.parse(text()), [
            ("VertexDepthRounding", "ULJM05309", "true"),
            ("VertexDepthRounding", "ULUS10410", "true"),  # the repeat is dropped
            ("VertexDepthRounding", "NPUH90023", "true"),  # trailing comment removed
            ("ForceMax60FPS", "ULES00211/P", "true"),
            ("ForceMax60FPS", "ULUS10160", "0.5"),
        ])

    def test_garbage(self):
        self.assertEqual(b.parse(""), [])
        self.assertEqual(b.parse("A = 1\n[S]\nnot a pair\n"), [])
        self.assertEqual(b.parse("\x00\xff" * 50), [])

    def test_serial(self):
        self.assertEqual(b.serial_of("ULUS10410"), "ULUS-10410")
        self.assertEqual(b.serial_of("ULES00211/P"), "-")
        self.assertEqual(b.serial_of("CF0020046"), "-")


class Build(unittest.TestCase):
    def test_index(self):
        out = b.build(COMMIT, text())
        lines = out.split("\n")
        self.assertEqual(lines[0], b.MAGIC)
        self.assertRegex(lines[1], r"^ppsspp b{40} [0-9a-f]{64}$")
        self.assertIn("GPL-2.0-or-later", out)
        body = [l for l in lines if l and not l.startswith("#")][2:]
        self.assertIn("ForceMax60FPS\tULUS10160\tULUS-10160\t0.5", body)
        self.assertIn("ForceMax60FPS\tULES00211/P\t-\ttrue", body)
        self.assertEqual(len(body), 5)
        self.assertEqual(b.check(out), [])

    def test_bad_commit(self):
        with self.assertRaises(ValueError):
            b.build("b" * 39, text())

    def test_check_problems(self):
        good = b.build(COMMIT, text())
        self.assertTrue(b.check("x\n"))
        self.assertTrue(b.check(good + "A\tB\n"))
        self.assertTrue(b.check(good + "Set\tULUS10410\tULUS-99999\ttrue\n"))
        self.assertTrue(b.check(good + "Bad Name\tULUS10410\tULUS-10410\ttrue\n"))

    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "i.tsv")
            self.assertEqual(b.main(["--commit", COMMIT, "--compat", INI, "--out", out]), 0)
            self.assertEqual(b.main(["--check", out]), 0)


if __name__ == "__main__":
    unittest.main()
