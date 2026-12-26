"""Exercise the integrated scale stage using the reviewed source bytes."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import stage


class SourceCacheTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.sources = self.root / "sources"
        self.env = {"fixture": "source-cache"}
        self.direct_env = dict(self.env, reduction="direct-v1")
        self.reviewed = {
            name: (stage.step.DERIVE / f"results/Fast{name}.antt").read_bytes()
            for name in stage.step.SIZES
        }
        self.parser = self.enterContext(
            patch.object(stage.step, "parser", return_value=self.reviewed["Take"].decode())
        )
        self.offsets = self.enterContext(
            patch.object(stage.step, "offsets", return_value=self.reviewed["Offsets"].decode())
        )
        self.run_number = 0

    def prepare(self, event="cold", *, direct=True):
        self.run_number += 1
        return stage.prepare(
            self.root / str(self.run_number), self.root / "objects", self.sources,
            event, True, environment=self.env, direct=direct,
        )

    def assert_sources(self, table):
        for name, reviewed in self.reviewed.items():
            self.assertEqual((table / f"src/Fast{name}.antt").read_bytes(), reviewed)

    def test_direct_and_original_keys_are_isolated(self):
        original, hits = self.prepare(direct=False)
        self.assertEqual(hits, [])
        original_keys = stage.step.identities(original, self.env)
        direct, hits = self.prepare()
        self.assertEqual(hits, [])
        direct_keys = stage.step.identities(direct, self.direct_env)
        self.assertEqual(
            len(set(original_keys.values()) | set(direct_keys.values())), 4
        )
        self.assertEqual(
            {path.name for path in self.sources.iterdir()},
            set(original_keys.values()) | set(direct_keys.values()),
        )
        for generator in (self.parser, self.offsets):
            self.assertEqual(
                [call.kwargs["direct"] for call in generator.call_args_list],
                [False, True],
            )
            generator.reset_mock()
        for direct_mode in (True, False):
            table, hits = self.prepare("restart", direct=direct_mode)
            self.assertCountEqual(hits, self.reviewed)
            self.assert_sources(table)
        self.parser.assert_not_called()
        self.offsets.assert_not_called()
        self.assertEqual(self.env, {"fixture": "source-cache"})

    def test_edits_invalidate_only_dependent_sources(self):
        previous = {}
        for event, expected_hits in (
            ("cold", []),
            ("restart", ["Take", "Offsets"]),
            ("proof", ["Take", "Offsets"]),
            ("offsets", ["Take"]),
            ("common", []),
        ):
            with self.subTest(event=event):
                table, hits = self.prepare(event)
                keys = stage.step.identities(table, self.direct_env)
                self.assertCountEqual(hits, expected_hits)
                self.assertCountEqual(
                    [name for name, key in keys.items() if previous.get(name) == key],
                    expected_hits,
                )
                self.assert_sources(table)
                previous = keys

    def test_corrupt_and_missing_sources_are_regenerated(self):
        table, _ = self.prepare()
        keys = stage.step.identities(table, self.direct_env)
        for name, corrupt in (("Take", True), ("Offsets", False)):
            with self.subTest(name=name):
                artifact = self.sources / keys[name]
                if corrupt:
                    artifact.write_bytes(b"corrupt")
                else:
                    artifact.unlink()
                table, hits = self.prepare("restart")
                self.assertCountEqual(hits, self.reviewed.keys() - {name})
                self.assertEqual(artifact.read_bytes(), self.reviewed[name])
                self.assert_sources(table)
        _, hits = self.prepare("restart")
        self.assertCountEqual(hits, self.reviewed)

    def test_bogus_output_stops_before_publication(self):
        table, _ = self.prepare()
        keys = stage.step.identities(table, self.direct_env)
        for name, generator in (("Take", self.parser), ("Offsets", self.offsets)):
            with self.subTest(name=name):
                artifact = self.sources / keys[name]
                artifact.unlink()
                generator.return_value = "bogus output"
                try:
                    with self.assertRaisesRegex(ValueError, "different generated source"):
                        self.prepare("restart")
                finally:
                    generator.return_value = self.reviewed[name].decode()
                self.assertFalse(artifact.exists())
                self.assertFalse(
                    (self.root / str(self.run_number) / "table/src" / f"Fast{name}.antt").exists()
                )
                self.prepare("restart")


if __name__ == "__main__":
    unittest.main()
