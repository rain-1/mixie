"""Corrupt temporary copies of a completed archive and check that each fails."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from check_archive import ORIGINAL_MANIFEST, check, store

ARCHIVE = Path(__file__).resolve().parent / "results"


class ArchiveControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "archive"
        shutil.copytree(ARCHIVE, self.directory)

    def json_edit(self, name, edit):
        path = self.directory / name
        data = json.loads(path.read_text())
        edit(data)
        path.write_text(json.dumps(data))
        return data

    def manifest_edit(self, edit):
        data = self.json_edit("manifest.json", edit)
        self.json_edit("run.json", lambda run: run.update(manifest=store.key(data)))

    def row_edit(self, edit):
        path = self.directory / "new.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        edit(rows)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def test_completed_run(self):
        check(self.directory)

    def test_repackaged_historical_run(self):
        # Even a plausible new measurement cannot use historical inputs.
        if json.loads((self.directory / "run.json").read_text())["manifest"] != ORIGINAL_MANIFEST:
            self.skipTest("requires the original archived measurements")
        self.manifest_edit(lambda m: m["preparation"].update(stock=17))
        with self.assertRaisesRegex(ValueError, "changed derived generator"):
            check(self.directory)

    def test_partial_run(self):
        (self.directory / "run.json").unlink()
        with self.assertRaises(FileNotFoundError):
            check(self.directory)

    def test_manifest_digest(self):
        self.json_edit("manifest.json", lambda m: m["preparation"].update(stock=1))
        with self.assertRaisesRegex(ValueError, "manifest hash"):
            check(self.directory)

    def test_duplicate_cpu(self):
        self.json_edit("run.json", lambda r: r["cpus"].update(proved=r["cpus"]["new"]))
        with self.assertRaisesRegex(ValueError, "distinct CPU"):
            check(self.directory)

    def test_client_signature(self):
        self.manifest_edit(
            lambda m: m["clients"]["theorem-generated"].update(statements="0" * 64))
        with self.assertRaisesRegex(ValueError, "changed signatures"):
            check(self.directory)

    def test_client_count(self):
        self.manifest_edit(lambda m: m["clients"]["table-stock"].update(modules=3))
        with self.assertRaisesRegex(ValueError, "wrong module count"):
            check(self.directory)

    def test_generator_hash(self):
        self.manifest_edit(lambda m: m["receipts"]["generated"]["Take"]["identity"]["env"]
                           ["derive"].update({"parser_batch.py": "0" * 64}))
        with self.assertRaisesRegex(ValueError, "changed derived generator"):
            check(self.directory)

    def test_parent_hash(self):
        self.manifest_edit(lambda m: m["receipts"]["hand"]["Offsets"]["identity"]["parents"]
                           .update(Checksum="0" * 64))
        with self.assertRaisesRegex(ValueError, "changed parent source"):
            check(self.directory)

    def test_residuals(self):
        for kind in ("Offsets", "Take"):
            with self.subTest(kind=kind):
                path = self.directory / f"Fast{kind}.antt"
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.assertRaisesRegex(ValueError, f"Fast{kind}.antt: residual"):
                    check(self.directory)
                path.write_bytes(original)

    def test_round_count(self):
        self.row_edit(lambda rows: rows.pop())
        with self.assertRaisesRegex(ValueError, "round coverage"):
            check(self.directory)

    def test_group_order(self):
        self.row_edit(lambda rows: rows.reverse())
        with self.assertRaisesRegex(ValueError, "unexpected round, kernel or group"):
            check(self.directory)

    def test_replay_order(self):
        self.row_edit(lambda rows: rows[0]["order"].reverse())
        with self.assertRaisesRegex(ValueError, "changed replay order"):
            check(self.directory)

    def test_unstable_verdict(self):
        self.row_edit(lambda rows: rows[0]["aa"].update(output="0" * 64))
        with self.assertRaisesRegex(ValueError, "unstable verdict"):
            check(self.directory)

    def test_invalid_metric(self):
        self.row_edit(lambda rows: rows[0]["a"].update(cpu_ns=True))
        with self.assertRaisesRegex(ValueError, "expected integer"):
            check(self.directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    ARCHIVE = parser.parse_args().archive
    unittest.main(argv=[__file__])
