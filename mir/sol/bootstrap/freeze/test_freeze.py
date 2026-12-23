import json
import struct
import tempfile
import unittest
from pathlib import Path

from freeze_store import Store


class FreezeTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name)
        self.store = self.make_store(self.path, 7)

    @staticmethod
    def make_store(path, first):
        store = Store(path)
        store.put("input", [first, 2**64 - 1])
        store.put("config", [3, 5])
        store.put("output", [11], ("config", "input"))
        store.seal()
        return store

    def test_exact_bytes_and_independent_readback(self):
        self.assertEqual((self.path / "input").read_bytes(), struct.pack("<QQ", 7, 2**64 - 1))
        reader = Store(self.path)
        self.assertEqual(reader.get("input"), [7, 2**64 - 1])
        self.assertEqual(reader.get("output"), [11])
        manifest = json.loads((self.path / "manifest.json").read_bytes())
        self.assertEqual(
            [parent for parent, _ in manifest["artifacts"]["output"]["parents"]],
            ["config", "input"],
        )
        with self.assertRaises(ValueError):
            reader.put("extra", [])

    def test_write_once_before_seal(self):
        with tempfile.TemporaryDirectory() as path:
            store = Store(path)
            store.put("empty", [])
            with self.assertRaises(FileExistsError):
                store.put("empty", [1])
            self.assertEqual(store.get("empty"), [])

    def test_swapped_artifacts(self):
        left = self.path / "input"
        right = self.path / "config"
        left_bytes, right_bytes = left.read_bytes(), right.read_bytes()
        left.write_bytes(right_bytes)
        right.write_bytes(left_bytes)
        with self.assertRaises(ValueError):
            Store(self.path)

    def test_short_artifact(self):
        (self.path / "input").write_bytes(struct.pack("<Q", 7))
        with self.assertRaises(ValueError):
            self.store.get("output")

    def test_stale_artifact_from_other_run(self):
        with tempfile.TemporaryDirectory() as path:
            self.make_store(path, 13)
            (self.path / "input").write_bytes((Path(path) / "input").read_bytes())
        with self.assertRaises(ValueError):
            Store(self.path)

    def test_replaced_parent_record_and_bytes(self):
        manifest_path = self.path / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        with tempfile.TemporaryDirectory() as path:
            other = Path(path)
            self.make_store(other, 13)
            other_manifest = json.loads((other / "manifest.json").read_bytes())
            manifest["artifacts"]["input"] = other_manifest["artifacts"]["input"]
            (self.path / "input").write_bytes((other / "input").read_bytes())
        manifest_path.write_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n")
        with self.assertRaisesRegex(ValueError, "parent commitment mismatch"):
            Store(self.path)


if __name__ == "__main__":
    unittest.main()
