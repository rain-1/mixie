import json
import unittest

from .original import TRACE, summarize
from ..scale.costs import EVENTS, MODES, ROUNDS


class OriginalTests(unittest.TestCase):
    def test_archived_trace(self):
        with TRACE.open() as trace:
            result = summarize(map(json.loads, trace))
        self.assertEqual(result["trace"]["median_delta_ns"], 3_871_787_250)
        self.assertEqual(result["trace"]["median_control_gap_ns"], 72_781_500)
        self.assertTrue(all(entry["wins"] == 0 for entry in result.values()))
        with TRACE.parents[2].joinpath("incremental/original.json").open() as saved:
            self.assertEqual(result, json.load(saved))

    def test_pairs_and_sums_before_medians(self):
        rows = []
        for round_number in ROUNDS:
            for mode in MODES:
                for event in ("cold",) if mode == "separate" else EVENTS:
                    non_audit = 100
                    audit = 10
                    if mode == "aa":
                        non_audit += 2 if event == "cold" else -2 if event == "proof" else 0
                    if mode == "staged":
                        audit = 70
                        if event in ("cold", "proof") and round_number in (0, 3):
                            non_audit += 10
                        if (round_number, event) in ((0, "cold"), (3, "proof")):
                            non_audit += 20
                    rows.append(dict(round=round_number, mode=mode, event=event,
                                     cpu_ns=non_audit + audit, audit_ns=audit,
                                     rss_kib=1, wall_ns=1))
        result = summarize(reversed(rows))
        self.assertEqual(result["cold"]["median_delta_ns"], 4)
        self.assertEqual(result["proof"]["median_delta_ns"], 6)
        self.assertEqual(result["trace"]["median_delta_ns"], 20)
        self.assertEqual(result["cold"]["median_control_gap_ns"], 2)
        self.assertEqual(result["trace"]["median_control_gap_ns"], 0)
        self.assertEqual(result["cold"]["wins"], 2)
        self.assertEqual(result["trace"]["wins"], 0)
