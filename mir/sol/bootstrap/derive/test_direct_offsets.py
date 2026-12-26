"""Check direct read derivation against stock normalization and source drift."""

from unittest import TestCase

from definitions import TABLE
from offsets import generate
import test_offsets


class DirectOffsetsTests(TestCase):
    setUp = test_offsets.OffsetsTests.setUp

    def direct(self):
        probe = self.root / "direct"
        result = generate(probe, self.table, direct=True)
        self.assertFalse(probe.exists())
        return result

    def test_reviewed_checksum(self):
        output = self.direct()
        self.assertEqual(output, generate(self.root / "stock", self.table))
        fixture = TABLE.parent / "derive/results/FastOffsets.antt"
        self.assertEqual(output, fixture.read_text())

    def test_changed_width_spacing_and_radix(self):
        self.checksum.write_text(
            self.checksum.read_text().replace("take-front 8", "take-front 1")
            .replace("8 * i", "10 * i")
        )
        reader = self.table / "src/Bytes.antt"
        reader.write_text(reader.read_text().replace("256 * value-le bs", "128 * value-le bs"))
        self.assertEqual(self.direct(), generate(self.root / "stock", self.table))
        self.checksum.write_text(self.checksum.read_text().replace("take-front 1", "take-front 2"))
        self.assertEqual(self.direct(), generate(self.root / "stock-wide", self.table))
        self.assertIn("b30 + 128 * (b31 + 0)", self.direct())
        self.checksum.write_text(self.checksum.read_text().replace("take-front 2", "take-front 3"))
        with self.assertRaisesRegex(ValueError, "extends beyond the block"):
            self.direct()

    def test_rejects_equation_drift(self):
        reader = self.table / "src/Bytes.antt"
        for path, old, new, error in (
            (reader, "b + 256 * value-le bs", "256 * b + value-le bs", "value-le"),
            (self.checksum, "= x ∷ take-front n xs", "= take-front n xs", "take function"),
            (self.checksum, "= drop-front n xs", "= xs", "advancing function"),
        ):
            with self.subTest(equation=old):
                source = path.read_text()
                path.write_text(source.replace(old, new))
                try:
                    with self.assertRaisesRegex(ValueError, error):
                        self.direct()
                finally:
                    path.write_text(source)
