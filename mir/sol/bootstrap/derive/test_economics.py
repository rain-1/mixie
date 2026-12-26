import json
from pathlib import Path
import tempfile
import unittest

from economics import FIELDS, GROUPS, KERNELS, report


def reading(value):
    return dict.fromkeys(FIELDS, value)


def trial(group, kernel, index, stock, hand, generated, gap=0):
    return dict(group=group, kernel=kernel, index=index,
                a=reading(stock - gap), aa=reading(stock + gap),
                hand=reading(hand), generated=reading(generated))


class EconomicsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        clients = {
            f"{group}-{mode}": {"client_cpu_ns": value + extra}
            for group, extra in zip(GROUPS, (0, 7))
            for mode, value in (("stock", 50), ("hand", 55), ("generated", 61))
        }
        manifest = dict(clients=clients, preparation=dict(stock=2, hand=17, generated=31))
        (self.root / "manifest.json").write_text(json.dumps(manifest))
        (self.root / "run.json").write_text(json.dumps({"rounds": 2}))
        for kernel in KERNELS:
            rows = [
                trial(group, kernel, index, *values)
                for group in GROUPS
                for index, values in enumerate(((100, 80, 84, 4), (200, 190, 192, 8)))
            ]
            self.write_rows(kernel, rows)

    def write_rows(self, kernel, rows):
        (self.root / f"{kernel}.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows)
        )

    def test_paired_recovery_and_net_cost(self):
        results = report(self.root)
        self.assertEqual(len(results), 4)
        result = results["table-new"]
        self.assertEqual(result["rounds"], 2)
        self.assertAlmostEqual(float(result["generated_recovery_ratio"]), 0.8)
        self.assertTrue(result["generated_meets_recovery_screen"])
        hand = result["variants"]["hand"]
        self.assertEqual(hand["metrics"]["cpu_ns"]["paired_saving_median"], 15)
        self.assertAlmostEqual(float(hand["metrics"]["cpu_ns"]["stock_noise_median"]), 0.08)
        self.assertEqual(hand["setup_cpu_ns"], 20)
        self.assertEqual(hand["break_even_replays"], 2)
        self.assertEqual([row["net_cpu_ns_median"] for row in hand["workloads"]],
                         [-5, 130, 1480, 1460])
        generated = result["variants"]["generated"]
        self.assertEqual(generated["setup_cpu_ns"], 40)
        self.assertEqual(generated["break_even_replays"], 4)
        self.assertNotEqual(hand["workloads"][0]["net_fractional_cpu_saving_median"],
                            results["theorem-new"]["variants"]["hand"]["workloads"][0]
                            ["net_fractional_cpu_saving_median"])

    def test_never_and_no_recovery_when_reference_equals_noise(self):
        self.write_rows("new", [
            trial(group, "new", index, 100, 90, 110, 5)
            for group in GROUPS for index in range(2)
        ])
        result = report(self.root)["table-new"]
        self.assertIsNone(result["generated_recovery_ratio"])
        self.assertEqual(result["variants"]["generated"]["break_even_replays"], "never")

    def test_missing_stock_pair(self):
        row = trial("table", "new", 0, 100, 80, 84)
        del row["aa"]
        self.write_rows("new", [row])
        with self.assertRaisesRegex(ValueError, "new.jsonl:1: 'aa'"):
            report(self.root)

    def test_missing_round(self):
        self.write_rows("new", [trial("table", "new", 0, 100, 80, 84)])
        with self.assertRaisesRegex(ValueError, r"missing table rounds \[1\]"):
            report(self.root)

    def test_duplicate_round(self):
        row = trial("table", "new", 0, 100, 80, 84)
        self.write_rows("new", [row, row])
        with self.assertRaisesRegex(ValueError, "duplicate round 0"):
            report(self.root)


if __name__ == "__main__":
    unittest.main()
