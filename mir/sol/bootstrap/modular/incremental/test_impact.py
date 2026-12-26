"""Check invalidation against the real stock scale preparation functions."""
import json
from pathlib import Path
import tempfile
import unittest

from impact import affected
from workload import deep, roots, stage


class ImpactTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        work = Path(temp.name)
        table = stage.step.prepare_table(work, "cold")
        self.projects = {
            **roots.prepare(work / "roots"),
            "instrtable": table,
            **deep.prepare(work / "deep", table),
        }
        self.original = {name: deep.source_key(path) for name, path in self.projects.items()}

    def edit(self, name):
        path = next((self.projects[name] / "src").rglob("*.antt"))
        with path.open("ab") as stream:
            stream.write(b"\n")

    def test_independent_edit(self):
        self.assertEqual(affected(self.projects, self.original), [])
        self.edit("facts")
        self.assertEqual(affected(self.projects, self.original), ["facts"])

    def test_transitive_edits(self):
        self.edit("mirsem")
        self.edit("abi")
        self.assertEqual(
            affected(self.projects, self.original),
            ["abi", "mirsem", "heap", "corecalls", "segcert"],
        )

    def test_deleted_input(self):
        (self.projects["instrtable"] / "src/Accounting.antt").unlink()
        self.assertEqual(
            affected(self.projects, self.original),
            ["instrtable", "mirsem", "heap", "corecalls", "segcert"],
        )

    def test_incompatible_mount(self):
        path = self.projects["heap"] / "antt-project.json"
        config = json.loads(path.read_text())
        config["mounts"]["MirSem"] = str(self.projects["abi"])
        path.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, "configuration or mounts"):
            affected(self.projects, self.original)

    def test_source_symlink(self):
        source = self.projects["abi"] / "src"
        (source / "alias").symlink_to(source, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            affected(self.projects, self.original)
