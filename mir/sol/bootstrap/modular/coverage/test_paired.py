import json
import unittest

from paired import HERE, verify


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "paired.json").read_text())
        self.rows = self.data["rows"]

    def reject(self):
        with self.assertRaises((ValueError, KeyError)):
            verify(self.data)

    def test_correct(self):
        verify(self.data)

    def test_missing(self):
        self.rows.pop()
        self.reject()

    def test_swapped(self):
        row = self.rows[0]
        row["a"], row["staged"] = row["staged"], row["a"]
        self.reject()

    def test_changed_object(self):
        self.rows[-1]["aa"]["objects"] = "0" * 64
        self.reject()

    def test_false_verdict(self):
        self.rows[2]["a"]["output"] = "1" * 64
        self.reject()

    def test_wrong_report(self):
        self.data["results"]["four-new"]["cpu_ns"]["wins"] = 6
        self.reject()

    def test_changed_control(self):
        self.rows[1]["aa"]["wall_ns"] = -1
        self.reject()
