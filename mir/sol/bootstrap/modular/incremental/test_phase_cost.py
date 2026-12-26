import json
import unittest

from phase_cost import EVENTS, MODES, summarize


def rows():
    costs = dict(zip(MODES, (10, 12, 14, 6, 8, 10)))
    for round_index in range(3):
        for event_index, event in enumerate(EVENTS):
            for mode in MODES:
                cost = (costs[mode] + event_index + round_index) * 10**9
                peak = 100 if (mode == "a" and event_index == 0
                               or mode == "aa" and event_index == 1) else 20
                yield dict(round=round_index, mode=mode, event=event, cpu_ns=cost,
                           wall_ns=cost * 2, rss_kib=peak,
                           phases={"audit": 10**9, "other": cost - 10**9})


class PhaseCostTest(unittest.TestCase):
    def test_paired_summary(self):
        result = summarize(reversed(list(rows())))
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(result["rounds"], 3)
        cold = result["events"]["cold"]
        persistence = cold["comparisons"]["persistence"]
        self.assertAlmostEqual(persistence["metrics"]["cpu_ns"]["median_ratio"], 9 / 13)
        self.assertEqual(persistence["metrics"]["wall_ns"]["median_delta"], -8)
        self.assertEqual(persistence["metrics"]["cpu_ns"]["wins"], 3)
        self.assertEqual(persistence["phase_delta_seconds"]["non_audit"], -4)
        self.assertEqual(persistence["phase_delta_seconds"]["audit"], 0)
        self.assertEqual(cold["controls"]["stock"]["metrics"]["cpu_ns"]["median_delta"], 4)
        trace = result["trace"]["comparisons"]
        self.assertEqual(trace["fast_vs_original"]["metrics"]["cpu_ns"]["median_delta"], -20)
        self.assertEqual(trace["fast_vs_original"]["metrics"]["rss_kib"]["median_ratio"], .2)
        self.assertEqual(trace["specialization"]["metrics"]["cpu_ns"]["wins"], 0)

    def test_rejects_bad_accounting(self):
        trace = list(rows())
        trace[0]["phases"]["other"] += 1
        with self.assertRaisesRegex(ValueError, "phase accounting"):
            summarize(trace)

    def test_rejects_missing_or_duplicate_pair(self):
        trace = list(rows())
        with self.assertRaisesRegex(ValueError, "complete"):
            summarize(trace[1:])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            summarize(trace + trace[:1])


if __name__ == "__main__":
    unittest.main()
