import json
import unittest

from report import EVENTS, MODES, ROUNDS, break_even, read_trace, summarize


def trace_rows():
    for index in ROUNDS:
        for mode, cpu, replay in zip(MODES, (90, 110, 108, 120), (9, 11, 6, 8)):
            checks = {"table": {"kernels": {"new": {"cpu_ns": 2},
                                            "proved": {"cpu_ns": replay - 2}}}}
            if mode == "isolated":
                checks["table"]["kernels"]["proved"]["cpu_ns"] -= 2
                checks["codec"] = {"kernels": {"new": {"cpu_ns": 1},
                                               "proved": {"cpu_ns": 1}}}
            for offset, event in enumerate(EVENTS):
                yield json.dumps(dict(round=index, mode=mode, event=event,
                                      cpu_ns=cpu, wall_ns=cpu * 2, rss_kib=cpu + offset,
                                      checks=checks))


class ReportTest(unittest.TestCase):
    def test_paired_trace_totals(self):
        report = summarize(read_trace(trace_rows()))
        trace = report["observed"]["trace"]
        self.assertEqual(trace["cpu_ns"]["rounds"][0]["arms"]["shared"], 540)
        self.assertEqual(trace["wall_ns"]["rounds"][0]["arms"]["shared"], 1080)
        self.assertEqual(trace["rss_kib"]["rounds"][0]["arms"]["shared"], 112)
        medians = trace["cpu_ns"]["medians"]
        self.assertAlmostEqual(medians["stock_noise_fraction"], 0.2)
        self.assertAlmostEqual(medians["shared_vs_stock_fraction"], 0.08)
        self.assertAlmostEqual(medians["shared_vs_isolated_fraction"], -0.1)

    def test_model_counts_both_projects_and_midpoint_full_check(self):
        model = summarize(read_trace(trace_rows()))["modeled_replay_cpu_ns"]
        horizons = model["horizons"]
        self.assertEqual(horizons["1"]["rounds"][0]["arms"]["isolated"], 120)
        self.assertEqual(horizons["10"]["rounds"][0]["arms"]["isolated"], 192)
        self.assertEqual(horizons["100"]["rounds"][0]["arms"]["isolated"], 912)
        self.assertEqual(horizons["100_midpoint_invalidation"]["rounds"][0]["arms"]["isolated"],
                         1024)
        self.assertEqual(model["first_strictly_cheaper_than_stock_without_invalidation"][0],
                         {"round": 0, "shared": 4, "isolated": 12})

    def test_break_even_edges(self):
        self.assertEqual(break_even(-1, -3), 1)
        self.assertIsNone(break_even(0, 0))

    def test_incomplete_or_duplicate_trace(self):
        rows = list(trace_rows())
        with self.assertRaisesRegex(ValueError, "missing 1 rows"):
            read_trace(rows[:-1])
        with self.assertRaisesRegex(ValueError, "duplicate row"):
            read_trace(rows + rows[:1])


if __name__ == "__main__":
    unittest.main()
