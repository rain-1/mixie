"""Compare source-derived Take cursors with the stock normalization path."""

from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from definitions import TABLE, project
from parser_batch import generate


class DirectTake(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def variant(self, old, new):
        table = Path(tempfile.mkdtemp(dir=self.root))
        source = table / "src/Bytes.antt"
        project(table, "InstrTable")
        shutil.copytree(TABLE / "src", table / "src", dirs_exist_ok=True)
        original = (TABLE / "src/Bytes.antt").read_text()
        self.assertIn(old, original)
        source.write_text(original.replace(old, new, 1))
        return table

    def compare(self, table, width):
        expected = generate(self.root / f"probe-{width}", table, width)
        unused = self.root / "unused"
        with patch("parser_batch.command", side_effect=AssertionError("unexpected command")):
            self.assertEqual(expected, generate(unused, table, width, direct=True))
        self.assertFalse(unused.exists())

    def test_widths(self):
        for width in (2, 8, 16):
            with self.subTest(width=width):
                self.compare(TABLE, width)

    def test_successor(self):
        self.compare(self.variant("(p + 1) xs", "(suc p) xs"), 4)

    def test_larger_step_and_different_failure(self):
        self.compare(self.variant(
            """take (suc n) p [] = error truncated
take (suc n) p (x ∷ xs) = bind (take n (p + 1) xs) λ r.""",
            """take (suc n) pos [] = error framing
take (suc n) pos (x ∷ xs) = bind (take n (pos + 27) xs) λ r.""",
        ), 3)

    def test_unsupported_equations(self):
        variants = [
            ("(p + 1) xs", "(p + 0) xs", "cursor"),
            ("(p + 1) xs", "(1 + p) xs", "cursor"),
            ("error truncated", "error (truncated)", "constructor"),
            ("error truncated", "error unknown", "failure"),
            ("value = x ∷ r.value", "value = r.value", "constructor"),
        ]
        for old, new, message in variants:
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, message):
                generate(self.root / "unused", self.variant(old, new), 2, direct=True)
