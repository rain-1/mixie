"""Regression tests for paired generation cost accounting."""

import unittest

from modular.probes.report import ARMS, EVENTS, summarize


def observations():
    for round_id, costs in enumerate(((10, 9, 14, 6), (40, 35, 20, 33))):
        for mode, cost in zip(ARMS, costs):
            for step, event in enumerate(EVENTS):
                yield {
                    "round": round_id, "mode": mode, "event": event,
                    "cpu_ns": cost * 10**9, "wall_ns": cost * 2 * 10**9,
                    "rss_kib": cost + step,
                    "phases": {"prepare": 10**9, "elaborate": (cost - 1) * 10**9,
                               "audit": 0},
                }


class ReportTests(unittest.TestCase):
    def test_pairing_and_sequence_aggregation(self):
        report = summarize(observations())
        event = report["events"]["cold"]["direct_vs_stock"]
        cpu = event["metrics"]["cpu_ns"]
        self.assertAlmostEqual(cpu["median_ratio"], (6 / 12 + 33 / 30) / 2)
        self.assertEqual(cpu["median_delta"], -1.5)
        self.assertEqual(cpu["wins"], 1)
        trace = report["trace"]["direct_vs_stock"]
        self.assertEqual(trace["metrics"]["cpu_ns"]["median_delta"], -7.5)
        self.assertEqual(trace["metrics"]["wall_ns"]["median_delta"], -15)
        self.assertEqual(trace["metrics"]["rss_kib"]["median_candidate"], 23.5)
        self.assertEqual(trace["phases"]["prepare_and_elaborate"]["median_delta"], -7.5)
        self.assertIsNone(trace["phases"]["audit"]["median_ratio"])

    def test_signed_and_absolute_duplicate_gaps(self):
        cpu = summarize(observations())["trace"]["ii_vs_inc"]["metrics"]["cpu_ns"]
        self.assertEqual(cpu["median_delta"], -40)
        self.assertEqual(cpu["median_absolute_gap"], 60)

    def test_missing_and_duplicate_rows_fail(self):
        rows = list(observations())
        for malformed in (rows[:-1], [*rows, rows[0]]):
            with self.assertRaises(ValueError):
                summarize(malformed)
