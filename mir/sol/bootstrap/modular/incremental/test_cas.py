"""Tests for incremental object persistence."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import tempfile
import unittest

from modular.incremental import cas


class CASTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.store = self.root / "store"
        self.live = self.root / "live"
        self.live.mkdir()
        self.contents = b"AnTT object"
        self.digest = hashlib.sha256(self.contents).hexdigest()
        self.expected = {"b.oantt": self.digest, "a.oantt": self.digest}
        for name in self.expected:
            (self.live / name).write_bytes(self.contents)

    def test_roundtrip(self):
        target = self.root / "restored"
        self.assertEqual(cas.restore(self.store, target, self.expected), [])
        cas.publish(self.store, self.live, self.expected)
        self.assertEqual(cas.restore(self.store, target, self.expected), ["a.oantt", "b.oantt"])
        for name in self.expected:
            self.assertEqual((target / name).read_bytes(), self.contents)
        (target / "a.oantt").write_bytes(b"edited")
        self.assertEqual(cas.blob(self.store, self.digest).read_bytes(), self.contents)

    def test_corruption_and_symlink_are_misses(self):
        cas.publish(self.store, self.live, self.expected)
        blob = cas.blob(self.store, self.digest)
        blob.write_bytes(b"corrupt")
        self.assertEqual(cas.restore(self.store, self.root / "corrupt", self.expected), [])
        blob.unlink()
        blob.symlink_to(self.live / "a.oantt")
        self.assertEqual(cas.restore(self.store, self.root / "link", self.expected), [])
        cas.publish(self.store, self.live, self.expected)
        self.assertFalse(blob.is_symlink())
        self.assertEqual(blob.read_bytes(), self.contents)

    def test_invalid_publish_leaves_store_unmodified(self):
        (self.live / "b.oantt").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            cas.publish(self.store, self.live, self.expected)
        self.assertFalse(cas.blob(self.store, self.digest).exists())

    def test_parallel_publish(self):
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(lambda _: cas.publish(self.store, self.live, self.expected), range(8)))
        self.assertEqual(cas.blob(self.store, self.digest).read_bytes(), self.contents)
        self.assertEqual(list(self.store.iterdir()), [cas.blob(self.store, self.digest)])

    def test_restore_rejects_nonempty_and_symlink_cache(self):
        with self.assertRaises(ValueError):
            cas.restore(self.store, self.live, self.expected)
        target = self.root / "target"
        target.symlink_to(self.live)
        with self.assertRaises(ValueError):
            cas.restore(self.store, target, self.expected)
