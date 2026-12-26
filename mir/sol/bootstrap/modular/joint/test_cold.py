import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cold
from cold_cost import HERE, report


class ColdTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "cold.json").read_text())

    def test_schedule(self):
        self.data["rows"][0], self.data["rows"][1] = self.data["rows"][1], self.data["rows"][0]
        self.assertRaises(ValueError, report, self.data["rows"])

    def test_missing_trial(self):
        self.assertRaises(ValueError, report, self.data["rows"][:-1])

    def test_mode(self):
        self.data["rows"][0]["a"]["mode"] = "joint"
        self.assertRaises(ValueError, report, self.data["rows"])

    def test_changed_object(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            obj = root / "One.oantt"
            obj.write_bytes(b"input")
            expected = dict(modules=1, objects=cold.key(cold.objects(root)))
            cold.check_objects(root, expected)
            obj.write_bytes(b"other")
            self.assertRaises(ValueError, cold.check_objects, root, expected)
            obj.unlink()
            self.assertRaises(ValueError, cold.check_objects, root, expected)

    def test_no_retry_on_failed_verification(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            with patch.object(cold, "audit", side_effect=ValueError("rejected")) as check:
                with self.assertRaisesRegex(ValueError, "rejected"):
                    cold.full_audit(root, "joint", root, [], dict(modules=0, objects=cold.key({})))
                check.assert_called_once()

    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertRaises(FileExistsError, cold.run, Path(work))
