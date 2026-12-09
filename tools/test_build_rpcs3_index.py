#!/usr/bin/env python3
"""Tests for build_rpcs3_index.py. Run: python3 -I -m unittest discover -s tools"""
import hashlib
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_rpcs3_index as b  # noqa: E402

REPLY = os.path.join(HERE, "fixtures", "rpcs3-reply.json")
H1 = "PPU-83681f6110d33442329073b72b8dc88a2f677172"
H2 = "PPU-1b40cda726a12a28393206edcd63252df76ca39c"
H3 = "SPU-5177cbc4bf45c8a0a6968c2a722da3a9e6cfb28b"


def reply():
    with open(REPLY, "rb") as f:
        return f.read()


def rows():
    return b.parse(json.loads(reply())["patch"])


class Parse(unittest.TestCase):
    def test_block_games(self):
        r = rows()
        self.assertIn((H1, "BLUS-30443", "Demon's Souls", "Unlock FPS", "Whatcookie, Gibbed", "3.0", "01.00"), r)
        self.assertIn((H1, "BLES-00932", "Demon's Souls", "Unlock FPS", "Whatcookie, Gibbed", "3.0", "01.00"), r)

    def test_alias_games(self):
        r = rows()
        self.assertIn((H1, "BCAS-20071", "Demon's Souls", "Aspect Ratio", "Whatcookie", "1.0", "01.04"), r)

    def test_nested_alias_and_comment_after_key(self):
        self.assertIn((H2, "NPUA-80001", "ICO", "Disable MLAA", "illusion", "1.0", "01.00"), rows())

    def test_no_games(self):
        self.assertIn((H3, "-", "-", "No MLAA", "x", "1.0", "-"), rows())

    def test_count(self):
        self.assertEqual(len(rows()), 5)

    def test_garbage(self):
        self.assertEqual(b.parse(""), [])
        self.assertEqual(b.parse("\x00\xff" * 50), [])
        self.assertEqual(b.parse("PPU-xyz:\n  \"A\":\n    Author: x\n"), [])


class Build(unittest.TestCase):
    def test_header(self):
        out = b.build(reply(), "2026-12-09")
        lines = out.split("\n")
        self.assertEqual(lines[0], b.MAGIC)
        self.assertEqual(lines[1], "rpcs3 1.2 2026-12-09 " + hashlib.sha256(reply()).hexdigest())
        self.assertIn("states none", out)
        self.assertEqual(b.check(out), [])

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            b.build(reply(), "yesterday")
        with self.assertRaises(ValueError):
            b.build(json.dumps({"return_code": 1}).encode(), "2026-12-09")
        with self.assertRaises(ValueError):
            b.build(b"not json", "2026-12-09")

    def test_check_problems(self):
        good = b.build(reply(), "2026-12-09")
        self.assertTrue(b.check("x\n"))
        self.assertTrue(b.check(good + "PPU-1\tA\n"))
        self.assertTrue(b.check(good + "PPU-xyz\t-\tt\tn\ta\t1\t-\n"))
        self.assertTrue(b.check(good + H1 + "\tBLUS30443\tt\tn\ta\t1\t-\n"))

    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "i.tsv")
            self.assertEqual(b.main(["--response", REPLY, "--date", "2026-12-09", "--out", out]), 0)
            self.assertEqual(b.main(["--check", out]), 0)


if __name__ == "__main__":
    unittest.main()
