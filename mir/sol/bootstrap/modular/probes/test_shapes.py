"""Mutation tests for the direct generators' supported source shapes."""

from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from definitions import TABLE
import offsets
import parser_batch


class UnsupportedShapes(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.table = self.root / "table"
        self.probe = self.root / "unused"

    def check(self, module, filename, cases):
        source = (TABLE / "src" / filename).read_text()
        (self.table / "src").mkdir(parents=True)
        for name in ("Bytes.antt", "Checksum.antt"):
            shutil.copyfile(TABLE / "src" / name, self.table / "src" / name)
        args = (2,) if module is parser_batch else ()
        with patch.object(module, "command", side_effect=AssertionError("direct path invoked AnTT")):
            self.assertTrue(module.generate(self.probe, self.table, *args, direct=True))
        self.assertFalse(self.probe.exists())
        for name, old, new in cases:
            with self.subTest(case=name):
                self.assertIn(old, source)
                change = source.replace(old, new, 1)
                self.assertNotEqual(source, change)
                (self.table / "src" / filename).write_text(change)
                with patch.object(module, "command", side_effect=AssertionError("direct path invoked AnTT")):
                    with self.assertRaises(ValueError):
                        module.generate(self.probe, self.table, *args, direct=True)
                self.assertFalse(self.probe.exists())

    def test_parser(self):
        self.check(parser_batch, "Bytes.antt", [
            ("stationary cursor", "(p + 1) xs", "(p + 0) xs"),
            ("nonliteral cursor", "(p + 1) xs", "(p + x) xs"),
            ("undeclared failure", "error truncated", "error unknown"),
            ("applied failure", "error truncated", "error (truncated p)"),
            ("overlapping take", "take zero p xs =", "take _ p xs = error truncated\ntake zero p xs ="),
            ("duplicate region", "region n m p xs =", "region _ m p xs = error truncated\nregion n m p xs ="),
            ("overlapping region", "error trailing ]", "error trailing ]\nregion zero m p xs = m p xs"),
            ("aliased take binders", "take zero p xs = ok (record { value = []; pos = p; rest = xs })",
             "take zero p p = ok (record { value = []; pos = p; rest = p })"),
            ("aliased region binders", "region n m p xs = bind (take n p xs)",
             "region n m p p = bind (take n p p)"),
        ])

    def test_checksum(self):
        self.check(offsets, "Checksum.antt", [
            ("changed slice", "x ∷ take-front n xs", "take-front n xs"),
            ("changed advance", "= drop-front n xs", "= xs"),
            ("zero read width", "take-front 8", "take-front 0"),
            ("zero read spacing", "(8 * i)", "(0 * i)"),
            ("crossing read", "word-at 3 xs", "word-at 4 xs"),
            ("mismatched stride", "n / 32", "n / 31"),
            ("wrong lane source", "a = mix l.a", "a = mix l.b"),
            ("duplicate lane", "b = mix l.b", "a = mix l.a"),
            ("nonliteral lane index", "word-at 0 xs", "word-at (1 + 1) xs"),
            ("duplicate lanes", "lanes zero l xs = block l xs",
             "lanes zero l xs = block l xs\nlanes zero l xs = l"),
            ("overlapping lanes", "lanes zero l xs =", "lanes _ l xs = l\nlanes zero l xs ="),
            ("duplicate block", "abbrev pub lanes :",
             "block l xs = l\nabbrev pub lanes :"),
            ("duplicate checksum", "        xs))", "        xs))\nchecksum xs = xs"),
            ("duplicate read", "word-at i xs = value-le (take-front 8 (drop-front (8 * i) xs))",
             "word-at i xs = value-le (take-front 8 (drop-front (8 * i) xs))\nword-at i xs = 0"),
            ("duplicate take", "take-front zero xs = []", "take-front zero xs = []\ntake-front zero xs = xs"),
            ("duplicate drop", "drop-front zero xs = xs", "drop-front zero xs = xs\ndrop-front zero xs = []"),
            ("aliased lanes binders", "lanes (suc blocks) l xs = lanes blocks (block l xs) (drop-front 32 xs)",
             "lanes (suc l) l xs = lanes l (block l xs) (drop-front 32 xs)"),
        ])

    def test_reader(self):
        self.check(offsets, "Bytes.antt", [
            ("changed byte order", "b + 256 * value-le bs", "256 * b + value-le bs"),
            ("duplicate value-le", "value-le [] = 0", "value-le [] = 0\nvalue-le [] = 1"),
        ])


if __name__ == "__main__":
    unittest.main()
