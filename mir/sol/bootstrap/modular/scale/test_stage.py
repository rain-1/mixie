"""Check the staged source lifecycle and the complete table on both kernels."""

from pathlib import Path
import tempfile
import unittest

from stage import CLAIMS, EVENTS, LAWS, prepare, step


class StageTest(unittest.TestCase):
    def test_lifecycle_and_checked_table(self):
        with tempfile.TemporaryDirectory(prefix="stage-") as work:
            base = Path(work)
            sources = base / "sources"
            stock = base / "stock"
            stock.mkdir()
            table, hits = prepare(stock, stock / "cache", sources, "cold", False)
            modules = ("FastTake", "FastOffsets", "Codec")
            self.assertEqual(hits, [])
            self.assertFalse(sources.exists())
            for name in modules:
                self.assertFalse((table / f"src/{name}.antt").exists())

            expected = (set(), {"Take", "Offsets"}, {"Take", "Offsets"}, {"Take"}, set())
            cache = base / "cache"
            for event, expected_hits in zip(EVENTS, expected, strict=True):
                with self.subTest(event=event):
                    root = base / event
                    root.mkdir()
                    table, hits = prepare(root, cache, sources, event, True)
                    self.assertEqual(set(hits), expected_hits)
                    for name in modules:
                        self.assertTrue((table / f"src/{name}.antt").is_file())
                        self.assertIn(f"pub mod {name}\n", (table / "src/Lib.antt").read_text())
                    if event == "cold":
                        checked = step.check(table, cache, CLAIMS + LAWS)
                        self.assertEqual(len(CLAIMS), 6)
                        self.assertEqual(len(LAWS), 6)
                        for kernel in ("new", "proved"):
                            self.assertEqual(checked["kernels"][kernel]["laws"], 12)


if __name__ == "__main__":
    unittest.main()
