"""Mutation tests for the scale archive validator."""

from copy import deepcopy
import unittest

import evidence
import workload


def fixture():
    """Construct an internally consistent archive without invoking AnTT."""
    graphs = {}
    rows = []
    for round_id in range(4):
        for index, mode in enumerate(("separate", "a", "staged", "aa")):
            events = ("cold",) if mode == "separate" else (
                "cold", "restart", "proof", "offsets", "common",
            )
            for event in events:
                graph = workload.label(mode, event)
                record = graphs.setdefault(graph, {
                    "files": {"group": {"module": "0" * 64}},
                    "counts": {"group": 1},
                    "sources": {"project": "1" * 64},
                    "statements": "2" * 64,
                    "laws": "3" * 64,
                    "claims": 24,
                    "law_count": 6 if mode == "staged" else 0,
                })
                hits = {
                    "restart": ["Offsets", "Take"],
                    "proof": ["Offsets", "Take"],
                    "offsets": ["Take"],
                }
                rows.append(dict(workload.fields(record), round=round_id,
                                 mode=mode, event=event, cpu=(0, 1, 2, 4)[(round_id + index) % 4],
                                 hits=hits.get(event, []) if mode == "staged" else [],
                                 kernels=["new", "proved"], audit_ns=1,
                                 cpu_ns=2, wall_ns=3, rss_kib=4))
    return rows, dict(protocol=workload.digest(workload.HERE / "PROTOCOL.md"), graphs=graphs)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.rows, self.pins = fixture()

    def test_complete_matrix(self):
        self.assertEqual(len(self.rows), 64)
        evidence.validate(self.rows, self.pins)

    def test_invalid_matrix(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1],
                     [self.rows[1], self.rows[0], *self.rows[2:]],
                     [*self.rows[:1], *self.rows[:-1]]):
            with self.subTest(length=len(rows)), self.assertRaises(ValueError):
                evidence.validate(rows, self.pins)

    def test_field_mutations(self):
        changes = dict(round=False, cpu=2, mode="aa", event="proof",
                       cpu_ns=True, audit_ns=0, wall_ns=-1, rss_kib=4.0,
                       hits=["Take"], kernels=["new"], modules=2, items=5,
                       graphs=2, claims=23, law_count=1, statements="4" * 64,
                       laws="4" * 64, objects="4" * 64, sources="4" * 64)
        for field, value in changes.items():
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                rows = deepcopy(self.rows)
                rows[0][field] = value
                evidence.validate(rows, self.pins)

    def test_audit_cannot_exceed_total(self):
        self.rows[0]["audit_ns"] = self.rows[0]["cpu_ns"] + 1
        with self.assertRaisesRegex(ValueError, "audit exceeds"):
            evidence.validate(self.rows, self.pins)

    def test_extra_and_missing_fields(self):
        with self.assertRaisesRegex(ValueError, "fields"):
            del self.rows[0]["hits"]
            self.rows[0]["unexpected"] = []
            evidence.validate(self.rows, self.pins)

    def test_missing_pin(self):
        del self.pins["graphs"]["stock-cold"]
        with self.assertRaisesRegex(ValueError, "missing pin stock-cold"):
            evidence.validate(self.rows, self.pins)

    def test_protocol_drift(self):
        self.pins["protocol"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "protocol pin"):
            evidence.validate(self.rows, self.pins)


if __name__ == "__main__":
    unittest.main()
