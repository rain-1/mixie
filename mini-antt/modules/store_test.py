import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from store import Store, artifact_key


def key(name="module", source="(lambda (x) x)", dependencies=None, compiler="c", environment="e"):
    return artifact_key(name, source, dependencies or [], compiler, environment)


class StoreTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "cache"
        self.store = Store(self.root)

    def test_roundtrip(self):
        self.assertIsNone(self.store.get(key()))
        self.assertTrue(self.store.put(key(), b"\x00residual\xff"))
        self.assertEqual(Store(self.root).get(key()), b"\x00residual\xff")
        self.assertTrue(self.store.put(key(), b""))
        self.assertEqual(Store(self.root).get(key()), b"")

    def test_keys(self):
        a, b = key(name="a"), key(name="b")
        keys = {
            key(), key(name="other"), key(source="other"), key(compiler="other"),
            key(environment="other"), key(dependencies=[a]), key(dependencies=[a, b]),
            key(dependencies=[b, a]),
        }
        self.assertEqual(len(keys), 8)
        self.assertRegex(key(), r"^[0-9a-f]{64}$")
        self.assertEqual(key(), key(dependencies=[]))

    def test_corruption(self):
        self.assertTrue(self.store.put(key(), b"residual"))
        path = self.root / key()
        blob = path.read_bytes()
        for bad in (b"", blob[:-1], blob[:-1] + b"!", blob + b"!"):
            path.write_bytes(bad)
            self.assertIsNone(self.store.get(key()))
        wrong_key = key(name="other")
        (self.root / wrong_key).write_bytes(blob)
        self.assertIsNone(self.store.get(wrong_key))

    def test_interrupted_replacement(self):
        self.assertTrue(self.store.put(key(), b"old"))
        with patch("store.os.replace", side_effect=OSError("interrupted")):
            self.assertFalse(self.store.put(key(), b"new"))
        self.assertEqual(self.store.get(key()), b"old")
        (self.root / ".pending").write_bytes(b"partial")
        self.assertTrue(Store(self.root).put(key(), b"new"))
        self.assertFalse((self.root / ".pending").exists())

    def test_invalid_key_and_symlink(self):
        for invalid in ("", "../outside", "/" + key(), key().upper(), key() + "\n"):
            with self.subTest(key=invalid):
                with self.assertRaises(ValueError):
                    self.store.get(invalid)
                with self.assertRaises(ValueError):
                    self.store.put(invalid, b"payload")
        self.assertFalse(self.root.exists())
        self.assertTrue(self.store.put(key(), b"payload"))
        path = self.root / key()
        outside = self.root.parent / "outside"
        path.rename(outside)
        path.symlink_to(outside)
        self.assertIsNone(self.store.get(key()))

    def test_quotas(self):
        self.assertTrue(self.store.put(key(), b"a"))
        self.assertIsNone(Store(self.root, max_entries=0).get(key()))
        path = self.root / key()
        size = path.stat().st_size
        os.utime(path, ns=(1, 1))
        other = key(name="other")
        for limited in (
            Store(self.root, max_bytes=size, max_entries=2),
            Store(self.root, max_bytes=size * 2, max_entries=1),
        ):
            self.assertTrue(limited.put(other, b"b"))
            self.assertIsNone(limited.get(key()))
            self.assertEqual(limited.get(other), b"b")
            self.assertTrue(limited.put(key(), b"a"))
            os.utime(path, ns=(1, 1))
        self.assertFalse(Store(self.root, max_bytes=size).put(key(), b"ab"))
        self.assertIsNone(Store(self.root, max_bytes=size - 1).get(key()))
        self.assertFalse(Store(self.root, max_entries=0).put(key(), b""))

    def test_concurrent_writers(self):
        def write(index):
            store = Store(self.root, max_entries=3)
            return store.put(key(name=str(index)), str(index).encode())

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertTrue(all(pool.map(write, range(40))))
        entries = [item for item in self.root.iterdir() if len(item.name) == 64]
        self.assertEqual(len(entries), 3)
        for entry in entries:
            data = self.store.get(entry.name)
            self.assertIsNotNone(data)
            self.assertEqual(key(name=data.decode()), entry.name)
        self.assertFalse((self.root / ".pending").exists())


if __name__ == "__main__":
    unittest.main()
