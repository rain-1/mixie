import json
import unittest

from costs import EVENTS, METRICS, MODES, ROUNDS, summarize


def rows_for_test():
    rows = []
    for round_number in ROUNDS:
        for mode in MODES:
            for index, event in enumerate(("cold",) if mode == "separate" else EVENTS):
                cpu = {"separate": 200, "a": 90, "aa": 110,
                       "staged": (120, 90, 80, 60)[round_number]}[mode]
                row = dict(round=round_number, mode=mode, event=event,
                           cpu_ns=cpu + 10 * index, wall_ns=cpu * 2,
                           audit_ns=cpu * 3)
                row["rss_kib"] = {"separate": 1000, "a": 80, "aa": 120,
                                  "staged": 60}[mode]
                if mode == "a" and index == 1 or mode == "aa" and index == 2:
                    row["rss_kib"] *= 2
                rows.append(row)
    return rows


class CostsTest(unittest.TestCase):
    def test_comparisons_and_peaks(self):
        result = summarize(list(reversed(rows_for_test())))
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result["batching"]["cpu_ns"]["median_ratio"], 0.5)
        self.assertEqual(result["batching"]["cpu_ns"]["wins"], 4)
        cold = result["specialization"]["cold"]["cpu_ns"]
        self.assertEqual(cold["median_ratio"], 0.85)
        self.assertEqual(cold["median_aa_gap"], 0.2)
        self.assertEqual(cold["wins"], 3)
        trace = result["specialization"]["trace"]
        self.assertEqual(trace["cpu_ns"]["median_ratio"], 0.875)
        self.assertEqual(trace["rss_kib"]["median_ratio"], 0.3)
        self.assertEqual(trace["rss_kib"]["median_aa_gap"], 0.4)
        self.assertEqual(trace["wall_ns"]["median_ratio"], 0.85)
        self.assertEqual(trace["audit_ns"]["median_ratio"], 0.85)
        self.assertEqual(result["specialization_gate"]["median_trace_cpu_savings"], 0.125)
        self.assertTrue(result["specialization_gate"]["scale_cpu_pass"])

    def test_exact_gate_boundary_and_batching_independence(self):
        rows = rows_for_test()
        for row in rows:
            if row["mode"] == "staged":
                row["cpu_ns"] = 88 + 10 * EVENTS.index(row["event"])
        self.assertTrue(summarize(rows)["specialization_gate"]["scale_cpu_pass"])
        for row in rows:
            if row["mode"] == "staged":
                row["cpu_ns"] += 1
        self.assertFalse(summarize(rows)["specialization_gate"]["scale_cpu_pass"])

    def test_rejects_incomplete_duplicate_and_invalid_rows(self):
        rows = rows_for_test()
        for invalid in (
            rows[1:], rows + rows[:1], [dict(rows[0], round=True), *rows[1:]],
            [dict(rows[0], event="offsets"), *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                summarize(invalid)
        for metric in METRICS:
            with self.assertRaises(ValueError):
                summarize([dict(rows[0], **{metric: 0}), *rows[1:]])
