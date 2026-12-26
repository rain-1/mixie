"""Adversarial tests for the cache guard."""

import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from modular.scale.guard import check, union


def sha(data):
    return hashlib.sha256(data).hexdigest()


class GuardTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="s4-guard-", dir=os.getenv("GUARD_SCRATCH"))
        self.addCleanup(scratch.cleanup)
        self.cache = Path(scratch.name)
        self.name = "std.Élément with spaces.oantt"
        self.path = self.cache / self.name
        self.path.write_bytes(b"object")
        self.expected = {self.name: sha(b"object")}

    def test_exact_cache_and_shared_object(self):
        (self.cache / "records").mkdir()
        (self.cache / "records" / "metadata").write_text("metadata")
        check(self.cache, union({"left": self.expected, "right": self.expected}))

    def test_bad_manifest(self):
        for manifest in (
            {}, {"project": {}}, {"": self.expected},
            {"project": {"../x.oantt": sha(b"object")}},
            {"project": {".oantt": sha(b"object")}},
            {"project": {"x.oantt": sha(b"object").upper()}},
            {"project": {"x.oantt": "missing"}},
        ):
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                union(manifest)

    def test_cache_mismatch(self):
        other = self.cache / "extra.oantt"
        other.write_bytes(b"object")
        with self.assertRaisesRegex(ValueError, "extra"):
            check(self.cache, self.expected)
        other.unlink()
        self.path.write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            check(self.cache, self.expected)
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            check(self.cache, self.expected)

    def test_nonregular_objects(self):
        self.path.unlink()
        self.path.mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            check(self.cache, self.expected)
        self.path.rmdir()
        source = self.cache / "real-source"
        source.write_bytes(b"object")
        self.path.symlink_to(source)
        with self.assertRaisesRegex(ValueError, "symlink"):
            check(self.cache, self.expected)

    def test_conflict(self):
        with self.assertRaisesRegex(ValueError, "conflicting object"):
            union({"left": self.expected, "right": {self.name: sha(b"modified")}})

    @unittest.skipUnless(os.getenv("GUARD_REAL_CACHE"), "real cache not specified")
    def test_real_cache_and_conflict(self):
        cache = Path(os.environ["GUARD_REAL_CACHE"])
        real = {path.name: sha(path.read_bytes()) for path in cache.glob("*.oantt")}
        check(cache, union({"project": real}))
        first, second = list(real)[:2]
        self.assertNotEqual(real[first], real[second])
        with self.assertRaisesRegex(ValueError, "conflicting object"):
            union({"left": real, "right": {first: real[second]}})


if __name__ == "__main__":
    unittest.main()
