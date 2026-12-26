"""Check that preparation copies the original sources and wires only mounts."""
import json
from pathlib import Path
import tempfile
import unittest

from deep import BASE, CLAIMS, MOUNTS, ROOTS, prepare, source_key


class DeepProjects(unittest.TestCase):
    def test_prepare(self):
        with tempfile.TemporaryDirectory() as work:
            scratch = Path(work)
            table = scratch / "supplied-table"
            projects = prepare(scratch / "projects", table)
            self.assertEqual(tuple(projects), ROOTS)
            self.assertEqual(set(CLAIMS), set(ROOTS))
            for name, project in projects.items():
                with self.subTest(root=name):
                    self.assertEqual(source_key(project), source_key(BASE / name))
                    config = json.loads((project / "antt-project.json").read_text())
                    self.assertEqual(config["native-extensions"], ["nat"])
                    mounts = config["mounts"]
                    self.assertEqual(mounts["InstrTable"], str(table))
                    for mount, location in MOUNTS.items():
                        self.assertEqual(mounts[mount], location)
                    for mount in set(mounts) - set(MOUNTS) - {"InstrTable"}:
                        self.assertEqual(mounts[mount], str(projects[mount.lower()]))
                    self.assertEqual({p.name for p in project.iterdir()},
                                     {"src", "antt-project.json"})
                    for claim in CLAIMS[name]:
                        parts = claim.split(".")
                        self.assertEqual(parts[0], config["name"])
                        source = project.joinpath("src", *parts[1:-1]).with_suffix(".antt")
                        self.assertIn(f"pub {parts[-1]} :", source.read_text())


if __name__ == "__main__":
    unittest.main()
