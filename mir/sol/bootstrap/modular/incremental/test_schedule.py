"""Exercise scheduling against the reviewed scale inventories."""
import json
import unittest

from schedule import OWNERS, PINS, PROJECTS, plan


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graphs = json.loads(PINS.read_text())["graphs"]

    def test_cold_and_warm_across_all_joint_graphs(self):
        for graph, data in self.graphs.items():
            if graph == "separate":
                continue
            with self.subTest(graph=graph):
                expected = data["files"]["joint"]
                self.assertEqual(plan(expected, []), list(PROJECTS))
                self.assertEqual(plan(expected, list(expected)), [])

    def test_each_single_miss_has_a_producer(self):
        separate = self.graphs["separate"]["files"]
        for graph in ("stock-cold", "staged-cold"):
            expected = self.graphs[graph]["files"]["joint"]
            for name in expected:
                with self.subTest(graph=graph, name=name):
                    roots = plan(expected, [hit for hit in expected if hit != name])
                    prefix = name.split(".", 1)[0]
                    if prefix in OWNERS:
                        self.assertEqual(roots, [OWNERS[prefix]])
                    else:
                        self.assertEqual(roots, [next(
                            root for root in PROJECTS if name in separate[root]
                        )])

    def test_shared_object_reuses_selected_producer(self):
        expected = self.graphs["stock-cold"]["files"]["joint"]
        missing = {"SolBootstrapCertificate.oantt", "std.Bool.oantt"}
        self.assertEqual(plan(expected, sorted(expected.keys() - missing)), ["certificate"])

    def test_rejects_bad_inputs(self):
        expected = self.graphs["stock-cold"]["files"]["joint"]
        with self.assertRaises(ValueError):
            plan(expected, ["absent.oantt"])
        with self.assertRaises(ValueError):
            plan({"InstrTable.Invented.oantt": "a" * 64}, [])
        with self.assertRaises(ValueError):
            plan({"SolBootstrapABI.oantt": "abc"}, [])
