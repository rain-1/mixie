"""Check probe schedule and evidence validation without rerunning the benchmark."""
from copy import deepcopy
import unittest

from modular.probes.evidence import validate
from modular.incremental.test_validate_trace import fixture


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        legacy = fixture()
        cls.rows = []
        for index in range(4):
            for slot, (mode, start) in enumerate(
                (("inc", 15), ("fast", 20), ("ii", 25), ("direct", 20))
            ):
                for row in deepcopy(legacy[start:start + 5]):
                    cls.rows.append(dict(row, round=index, cpu=1 + (slot + index) % 4,
                                         mode=mode))

    def test_complete_trace(self):
        self.assertIsNone(validate(iter(self.rows)))

    def test_missing_and_reordered_rows(self):
        for rows in (self.rows[:-1], [self.rows[1], self.rows[0], *self.rows[2:]]):
            with self.assertRaises(ValueError):
                validate(rows)

    def test_corrupted_direct_evidence(self):
        for offset, field, value in (
            (15, "mode", "fast"),
            (15, "identity", None),
            (15, "kernels", ["new"]),
            (15, "sources", ""),
            (15, "objects", ""),
            (15, "claims", 23),
            (15, "law_count", 0),
            (16, "restored", 0),
            (16, "roots", ["abi"]),
            (16, "hits", []),
            (17, "cpu_ns", 0),
            (17, "wall_ns", False),
            (17, "rss_kib", 0),
            (17, "phases", {}),
            (35, "cpu", 4),
            (79, "round", 2),
        ):
            with self.subTest(offset=offset, field=field):
                rows = self.rows.copy()
                rows[offset] = dict(rows[offset], **{field: value})
                with self.assertRaisesRegex(ValueError, field if field != "phases" else "phase"):
                    validate(rows)


if __name__ == "__main__":
    unittest.main()
