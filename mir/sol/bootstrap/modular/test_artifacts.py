import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from artifacts import key, load, publish


MODULE = Path(__file__).resolve().parent
FAST_TAKE = MODULE.parent / "derive/results/FastTake.antt"
FAST_TAKE_SHA = "4919faea43b3caccff87e7ee05f8626a1a81f0d8a3307754f77457bcdf02faf1"
WRITER = """
import os
from pathlib import Path
import sys
from artifacts import publish
if sys.argv[4] == "interrupt":
    os.replace = lambda *_: os._exit(15)
publish(Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.stdin.buffer.read())
"""


class StoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "sources"
        self.graph = {
            "leaf": {"interface": "type", "body": "use mid", "deps": {"mid": True}},
            "mid": {"interface": "type", "body": "use base", "deps": {"base": True}},
            "base": {"interface": "type", "body": "first", "deps": {}},
        }
        self.static = {"offset": 1}
        self.environment = {"kernel": "stock", "proof_flags": []}

    def identity(self):
        return key("leaf", self.graph, self.static, self.environment)

    def test_identity_tracks_transitive_inputs_and_opacity(self):
        first = self.identity()
        self.graph["base"]["body"] = "second"
        self.assertNotEqual(first, self.identity())
        self.graph["leaf"]["deps"]["mid"] = False
        opaque = self.identity()
        self.graph["base"]["body"] = "third"
        self.graph["mid"]["body"] = "different mid"
        self.assertEqual(opaque, self.identity())
        self.graph["base"]["interface"] = "different type"
        self.assertNotEqual(opaque, self.identity())
        before = self.identity()
        self.static["offset"] = 2
        self.assertNotEqual(before, self.identity())
        before = self.identity()
        self.environment["proof_flags"] = ["strict"]
        self.assertNotEqual(before, self.identity())

    def test_missing_corrupt_and_wrong_expected(self):
        identity = self.identity()
        data = b"some source"
        digest = hashlib.sha256(data).hexdigest()
        self.assertIsNone(load(self.root, identity, digest))
        with self.assertRaises(ValueError):
            publish(self.root, identity, digest, b"wrong")
        publish(self.root, identity, digest, data)
        self.assertIsNone(load(self.root, identity, "0" * 64))
        (self.root / identity).write_bytes(b"partial")
        self.assertIsNone(load(self.root, identity, digest))
        publish(self.root, identity, digest, data)
        self.assertEqual(load(self.root, identity, digest), data)

    def test_generated_source_restart_and_transitive_change(self):
        self.assertTrue(FAST_TAKE.exists(), "run derive to generate FastTake.antt")
        identity = self.identity()
        data = FAST_TAKE.read_bytes()
        subprocess.run(
            [sys.executable, "-c", WRITER, self.root, identity, FAST_TAKE_SHA, "write"],
            cwd=MODULE, input=data, check=True,
        )
        self.assertEqual(load(self.root, identity, FAST_TAKE_SHA), data)
        self.graph["base"]["body"] = "changed transitive parent"
        self.assertIsNone(load(self.root, self.identity(), FAST_TAKE_SHA))

    def test_interruption_and_concurrent_publication(self):
        data = b"source" * 10000
        digest = hashlib.sha256(data).hexdigest()
        identity = self.identity()
        args = [sys.executable, "-c", WRITER, self.root, identity, digest]
        interrupted = subprocess.run(args + ["interrupt"], cwd=MODULE, input=data)
        self.assertEqual(interrupted.returncode, 15)
        self.assertIsNone(load(self.root, identity, digest))
        source_path = self.root / "writer-input"
        source_path.write_bytes(data)
        with source_path.open("rb") as first_input, source_path.open("rb") as second_input:
            with subprocess.Popen(args + ["write"], cwd=MODULE, stdin=first_input) as first:
                with subprocess.Popen(args + ["write"], cwd=MODULE, stdin=second_input) as second:
                    self.assertEqual(first.wait(timeout=10), 0)
                    self.assertEqual(second.wait(timeout=10), 0)
        self.assertEqual(load(self.root, identity, digest), data)
        interrupted = subprocess.run(args + ["interrupt"], cwd=MODULE, input=data)
        self.assertEqual(interrupted.returncode, 15)
        self.assertEqual(load(self.root, identity, digest), data)
        self.assertEqual(os.stat(self.root / identity).st_mode & 0o777, 0o600)
