import json
from pathlib import Path
import tempfile
import unittest

from joint import HERE, FIRST, NAMES, ARMS, MODULES, digest, merge, require, schedule, summary


def verify(data):
    require(data["claims"] == FIRST + NAMES and data["cpu"] == 1 and
            data["protocol"] == digest(HERE / "PROTOCOL.md"), "unexpected workload")
    g = data["graphs"]
    require({k: v["modules"] for k, v in g.items()} == MODULES, "unexpected graph")
    require(g["producer"]["items"] + g["four"]["items"] == g["joint"]["items"] +
            g["common"]["items"] and g["common"]["items"] > 0, "missing items")
    require(data["conflict"] == "native.Bool.oantt", "missing conflict control")
    require(len(data["rows"]) == 12, "incomplete run")
    for row, plan in zip(data["rows"], schedule()):
        require(set(row) == set(ARMS) | set(plan) and all(row[k] == v for k, v in plan.items()),
                "wrong schedule")
        for arm in ARMS:
            expected = ["joint"] if arm == "joint" else row["sequential"]
            require(row[arm]["jobs"] == expected, "missing kernel invocation")
            for key in ("cpu_ns", "wall_ns", "rss_kib"):
                require(type(row[arm][key]) is int and row[arm][key] > 0, "invalid observation")
    require(summary(data["rows"], "joint") == data["results"], "report drift")


class Tests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "results.json").read_text())

    def test_archive(self):
        verify(self.data)

    def test_missing_claim(self):
        self.data["claims"].pop()
        self.assertRaises(ValueError, verify, self.data)

    def test_missing_process(self):
        self.data["rows"][2]["aa"]["jobs"].pop()
        self.assertRaises(ValueError, verify, self.data)

    def test_missing_item(self):
        self.data["graphs"]["joint"]["items"] -= 1
        self.assertRaises(ValueError, verify, self.data)

    def test_wrong_report(self):
        self.data["results"]["joint-new"]["cpu_ns"]["wins"] -= 1
        self.assertRaises(ValueError, verify, self.data)

    def test_collision(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            a, b = root / "a", root / "b"
            for side in a, b:
                side.mkdir()
                (side / "Common.oantt").write_bytes(b"same")
                (side / (side.name + ".oantt")).write_bytes(b"unique")
            self.assertEqual(merge(root / "both", a, b), 3)
            self.assertEqual(merge(root / "shared", a, b, common=True), 1)
            (b / "Common.oantt").write_bytes(b"diff")
            with self.assertRaisesRegex(ValueError, "conflicting module"):
                merge(root / "bad", a, b)
            self.assertFalse((root / "bad").exists())
