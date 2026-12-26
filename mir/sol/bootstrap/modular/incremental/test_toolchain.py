import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from modular.incremental import toolchain


class ToolchainTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "original"
        self.pin = self.root / "pin"
        self.pin.mkdir(parents=True)
        for name in ("antt", "antt-core"):
            binary = self.root / name
            binary.write_text(name)
            binary.chmod(0o755)
        native = self.root / "lib/native"
        native.mkdir(parents=True)
        (native / "Nat.antt").write_text("native")
        (native.parent / "Bool.antt").write_text("std")
        pins = self.root / "modular/scale/pins.json"
        pins.parent.mkdir(parents=True)
        pins.write_text("{}")
        for project in toolchain.PROJECTS:
            config = self.root / project / "antt-project.json"
            config.parent.mkdir()
            config.write_text(json.dumps({"mounts": {"std": "../lib", "native": "../lib/native"}}))
        with patch.dict("os.environ", PATH=str(self.root)):
            inventory = toolchain._inventory(self.root)
        (self.pin / "toolchain.json").write_text(json.dumps(inventory))

    def verify_at(self, location):
        with patch.multiple(toolchain, BOOTSTRAP=location, HERE=location / "pin"):
            with patch.dict("os.environ", PATH=str(location)):
                return toolchain.verify()

    def test_binary_drift(self):
        for name in ("antt", "antt-core"):
            with self.subTest(name=name):
                binary = self.root / name
                binary.write_text("changed")
                with self.assertRaisesRegex(ValueError, "binaries"):
                    self.verify_at(self.root)
                binary.write_text(name)

    def test_library_drift(self):
        for name in ("lib/Bool.antt", "lib/native/Nat.antt"):
            with self.subTest(name=name):
                source = self.root / name
                original = source.read_bytes()
                source.write_text("changed")
                with self.assertRaisesRegex(ValueError, "libraries"):
                    self.verify_at(self.root)
                source.write_bytes(original)

    def test_relocation(self):
        relocated = self.root.with_name("relocated")
        shutil.copytree(self.root, relocated)
        self.assertRegex(self.verify_at(relocated), r"^[0-9a-f]{64}$")
        self.assertEqual(self.verify_at(self.root), self.verify_at(relocated))


if __name__ == "__main__":
    unittest.main()
