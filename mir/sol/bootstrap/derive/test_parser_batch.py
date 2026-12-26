"""Exercise derived parsers with the stock elaborator and both core kernels."""

from pathlib import Path
import shutil
import tempfile
import unittest

from definitions import TABLE, command, project
from parser_batch import generate
from store import audit


class ParserBatch(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def verify(self, table, width):
        derived = generate(self.root / "probe", table, width)
        output = self.root / "output"
        project(output, "InstrTable")
        # Keep the generated module in the same project as its imported source.
        shutil.copy2(table / "src/Bytes.antt", output / "src/Bytes.antt")
        (output / "src/FastTake.antt").write_text(derived)
        (output / "src/Lib.antt").write_text("pub mod Bytes\npub mod FastTake\n")
        cache = output / "cache"
        command("antt", "check", "-j", "1", output / "src", cache=cache)
        audit(cache, ["InstrTable.FastTake.batch-law", "InstrTable.FastTake.region-law"],
              self.root / "audit.log")
        return derived

    def variant(self, edits):
        table = self.root / "table"
        project(table, "InstrTable")
        shutil.copytree(TABLE / "src", table / "src", dirs_exist_ok=True)
        source = table / "src/Bytes.antt"
        text = source.read_text()
        for old, new in edits:
            self.assertIn(old, text)
            text = text.replace(old, new, 1)
        source.write_text(text)
        return table

    def test_real_definition(self):
        self.verify(TABLE, 8)

    def test_renamed_binders_larger_advance_and_distinct_failure(self):
        table = self.variant([
            ("take (suc n) p [] = error truncated", "take (suc remaining) pos [] = error framing"),
            ("take (suc n) p (x ∷ xs) = bind (take n (p + 1) xs) λ r.",
             "take (suc remaining) pos (x ∷ xs) = bind (take remaining (pos + 2) xs) λ r."),
        ])
        self.assertIn("(p + 2 + 2)", self.verify(table, 2))

    def test_successor_cursor(self):
        self.verify(self.variant([("(p + 1) xs", "(suc p) xs")]), 2)

    def test_bad_cursor(self):
        table = self.variant([("(p + 1) xs", "(p + 0) xs")])
        with self.assertRaisesRegex(ValueError, "cursor"):
            generate(self.root / "probe", table, 4)

    def test_bad_constructor(self):
        table = self.variant([("value = x ∷ r.value", "value = r.value")])
        with self.assertRaisesRegex(ValueError, "constructor"):
            generate(self.root / "probe", table, 4)

    def test_width_limits(self):
        for width in (0, 1, 17, True):
            with self.subTest(width=width), self.assertRaisesRegex(ValueError, "width"):
                generate(self.root / "probe", TABLE, width)
        self.verify(TABLE, 16)

    def test_fallback_is_stock(self):
        derived = self.verify(TABLE, 2)
        self.assertIn("batch n p xs = take n p xs", derived)
        self.assertIn("batch-law _ _ _ = refl", derived)


if __name__ == "__main__":
    unittest.main()
