import json
from pathlib import Path
import tempfile
import unittest

from roots import BASE, CLAIMS, HERE, MOUNTS, ROOTS, check_identity, prepare


class RootsTest(unittest.TestCase):
    def test_prepare_copies_sources_without_checking(self):
        with tempfile.TemporaryDirectory() as work:
            projects = prepare(Path(work) / "projects")
            self.assertEqual(tuple(projects), ROOTS)
            self.assertEqual(tuple(CLAIMS), ROOTS)
            for name, project in projects.items():
                with self.subTest(root=name):
                    self.assertEqual((project / "src/Lib.antt").read_bytes(),
                                     (BASE / name / "src/Lib.antt").read_bytes())
                    config = json.loads((project / "antt-project.json").read_text())
                    self.assertEqual(config["mounts"], MOUNTS)
                    self.assertFalse((project / "cache").exists())

    def test_changed_object_identity_is_refused(self):
        expected = json.loads((HERE / "roots.json").read_text())
        changed = json.loads((HERE / "roots.json").read_text())
        original = changed["abi"]["objects"]
        changed["abi"]["objects"] = ("0" if original[0] != "0" else "1") + original[1:]
        check_identity(expected, expected)
        with self.assertRaisesRegex(ValueError, "stock root identity changed"):
            check_identity(changed, expected)


if __name__ == "__main__":
    unittest.main()
