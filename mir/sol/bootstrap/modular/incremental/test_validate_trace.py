"""Exercise the validator without running the workload."""
import copy
import hashlib
import json
import unittest

from validate_trace import validate
from verify import EVENTS, MODES, PHASES, PROJECTS, scale, schedule, toolchain


def fixture():
    graphs = json.loads((scale.HERE / "pins.json").read_text())["graphs"]
    identity = hashlib.sha256(toolchain._canonical(
        json.loads((toolchain.HERE / "toolchain.json").read_text())
    )).hexdigest()
    rows = []
    for index in range(3):
        for slot, mode in enumerate(MODES):
            seen = set()
            incremental = mode in ("inc", "ii", "fast")
            staged = mode in ("staged", "fast")
            for event in EVENTS:
                pins = graphs[scale.label("staged" if staged else "a", event)]
                files = pins["files"]["joint"]
                restored = [name for name, value in files.items() if value in seen]
                phases = dict.fromkeys(PHASES, 10)
                if incremental:
                    seen.update(files.values())
                else:
                    phases.update(restore=0, publish=0)
                phases["other"] = 1
                rows.append(dict(
                    round=index, cpu=(slot + index) % 6, mode=mode, event=event,
                    identity=identity if incremental else None, phases=phases,
                    roots=schedule.plan(files, restored) if incremental else list(PROJECTS),
                    restored=len(restored), hits=list(scale.HITS[event]) if staged else [],
                    kernels=["new", "proved"], cpu_ns=sum(phases.values()), wall_ns=200,
                    rss_kib=100, **scale.fields(pins),
                ))
    return rows


class ValidateTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = fixture()

    def test_complete_trace(self):
        self.assertIsNone(validate(self.rows))

    def test_missing_duplicate_and_reordered_rows(self):
        rows = self.rows
        for bad in (rows[:-1], [rows[1], *rows[1:]], [rows[1], rows[0], *rows[2:]]):
            with self.assertRaises(ValueError):
                validate(bad)

    def test_evidence_mutations(self):
        mutations = (
            (0, "round", False), (0, "kernels", ["new"]), (0, "claims", 23),
            (0, "items", 1), (0, "statements", ""), (0, "laws", ""),
            (0, "objects", ""), (0, "sources", ""), (0, "roots", []),
            (0, "wall_ns", 0), (0, "rss_kib", 1.5), (0, "cpu_ns", 100),
            (0, "phases", {"other": 81}), (6, "hits", []),
            (15, "restored", 1), (16, "restored", 0), (16, "roots", ["abi"]),
            (18, "restored", 0), (19, "identity", "0" * 64), (30, "cpu", 0),
        )
        for index, name, value in mutations:
            with self.subTest(index=index, field=name):
                rows = copy.deepcopy(self.rows)
                rows[index][name] = value
                message = "phase CPU" if name in ("cpu_ns", "phases") else name
                with self.assertRaisesRegex(ValueError, message):
                    validate(rows)

    def test_balanced_negative_phase_is_invalid(self):
        rows = copy.deepcopy(self.rows)
        rows[0]["phases"]["identity"] = -1
        rows[0]["phases"]["other"] += 11
        with self.assertRaisesRegex(ValueError, "phase CPU"):
            validate(rows)


if __name__ == "__main__":
    unittest.main()
