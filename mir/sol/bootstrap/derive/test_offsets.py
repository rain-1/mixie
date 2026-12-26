"""Integration tests for the generated checksum and its stock dual-kernel audit."""

from pathlib import Path
from tempfile import TemporaryDirectory
import re
import shutil
import unittest

from definitions import TABLE, command, project
from offsets import generate
from store import audit


class OffsetsTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.table = self.root / "instrtable"
        project(self.table, "InstrTable")
        for stem in ("Bytes", "Checksum"):
            shutil.copyfile(TABLE / f"src/{stem}.antt", self.table / f"src/{stem}.antt")
        self.lib = self.table / "src/Lib.antt"
        self.lib.write_text("pub mod Bytes\npub mod Checksum\n")
        self.checksum = self.table / "src/Checksum.antt"
        self.output = self.table / "src/FastOffsets.antt"
        self.cache = self.root / "cache"

    def stage(self, source):
        self.output.write_text(source)
        self.lib.write_text("pub mod Bytes\npub mod Checksum\npub mod FastOffsets\n")

    def verify(self, source):
        self.stage(source)
        command("antt", "check", self.output.parent, cache=self.cache)
        audit(self.cache, ["InstrTable.FastOffsets.walk-law",
                           "InstrTable.FastOffsets.full-blocks-law"], self.root / "audit.txt")

    def test_real_checksum_and_proof_rejects_wrong_lane(self):
        source = generate(self.root / "probe", self.table)
        self.verify(source)
        self.stage(source.replace("mix l.a (", "mix l.b ("))
        rejected = command("antt", "check", self.output, cache=self.cache, status=1)
        self.assertIn("walk-law", rejected.stdout + rejected.stderr)

    def test_changed_layout_and_names(self):
        renamed = {"word-at": "read-word", "block": "advance", "mix": "blend"}
        source = self.checksum.read_text()
        source = re.sub(r"\b(?:word-at|block|mix)\b", lambda m: renamed[m[0]], source)
        source = (source.replace("take-front 8", "take-front 4")
                  .replace("8 * i", "6 * i")
                  .replace("drop-front 32", "drop-front 24")
                  .replace("n / 32", "n / 24")
                  .replace("read-word 0 xs", "read-word 2 xs"))
        self.checksum.write_text(source)
        output = generate(self.root / "probe", self.table)
        self.assertIn("b23 ∷ rest", output)
        self.assertNotIn("b24", output)
        self.assertIn("a = blend l.a (b12 +", output)
        self.verify(output)

    def test_rejects_offset_crossing_block_boundary(self):
        source = self.checksum.read_text().replace("word-at 3 xs", "word-at 4 xs")
        self.checksum.write_text(source)
        with self.assertRaisesRegex(ValueError, "extends beyond the block"):
            generate(self.root / "probe", self.table)

    def test_rejects_mismatched_wrapper_stride(self):
        self.checksum.write_text(self.checksum.read_text().replace("n / 32", "n / 31"))
        with self.assertRaisesRegex(ValueError, "unsupported checksum wrapper"):
            generate(self.root / "probe", self.table)


if __name__ == "__main__":
    unittest.main()
