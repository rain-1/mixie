from copy import deepcopy
import sys
import unittest
from unittest.mock import patch

import policy

sys.path.insert(0, str(policy.BOOTSTRAP / "derive"))
from prepare_clients import environment


class PolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = dict(
            experimental=True,
            graph=policy.source_graph(policy.BOOTSTRAP / "instrtable"),
            environment=environment(),
            sources={name: (policy.RESULTS / f"Fast{name}.antt").read_bytes()
                     for name in policy.LAWS},
            effects=dict.fromkeys(policy.LAWS, "pure"),
        )

    def select(self, kernel="new", **changes):
        return policy.select(kernel, **(self.inputs | changes))

    def test_stock_default_and_supported_kernels(self):
        self.assertEqual(self.select(experimental=False), ())
        self.assertEqual(self.select("both"), ())
        self.assertEqual(self.select([]), ())
        self.assertEqual(self.select(), ("Take", "Offsets"))
        self.assertEqual(self.select("proved"), ("Offsets",))

    def test_budget_counts_actual_modules_and_refuses_partial_pair(self):
        take, offsets = [len(self.inputs["sources"][name]) for name in policy.LAWS]
        self.assertEqual((take, offsets), (2410, 2474))
        self.assertEqual(self.select(budget=take + offsets), ("Take", "Offsets"))
        self.assertEqual(self.select(budget=take + offsets - 1), ())
        self.assertEqual(self.select("proved", budget=offsets), ("Offsets",))
        self.assertEqual(self.select("proved", budget=offsets - 1), ())

    def test_graph_checker_and_source_drift(self):
        graph = self.inputs["graph"]
        self.assertEqual(self.select(graph=graph | {"Other.antt": b""}), ())
        self.assertEqual(self.select(graph=graph | {"Bytes.antt": graph["Bytes.antt"] + b"\n"}), ())
        changed_checker = deepcopy(self.inputs["environment"])
        changed_checker["tools"]["antt-core"] = "0" * 64
        self.assertEqual(self.select(environment=changed_checker), ())
        sources = self.inputs["sources"]
        self.assertEqual(self.select(sources={}), ())
        self.assertEqual(self.select(sources=sources | {"Take": sources["Take"] + b"\n"}), ())
        self.assertEqual(self.select(effects={"Take": "stateful", "Offsets": "pure"}), ())

    def test_missing_law_in_review_record(self):
        review = policy._review()
        review["Take"]["claims"].pop()
        with patch.object(policy, "_review", return_value=review):
            self.assertEqual(self.select(), ())

    def test_verifier_failure_is_final(self):
        seen = []

        def reject(selection):
            seen.append(selection)
            return False

        with self.assertRaisesRegex(ValueError, "AnTT verification failed"):
            policy.check_selected(self.select(), reject)
        self.assertEqual(seen, [("Take", "Offsets")])
        policy.check_selected(self.select(experimental=False), lambda selected: selected == ())
