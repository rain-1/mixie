import unittest

from planner import Definition, Planner, choose, recursive_groups


class PlannerTests(unittest.TestCase):
    def test_cycle_is_one_group_and_one_reservation(self):
        definitions = {"a": Definition(("b",), 5), "b": Definition(("a",), 7)}
        group = ("a", "b")
        self.assertEqual(recursive_groups(definitions), {"a": group, "b": group})
        planner = Planner(definitions, 12)
        facts = (("width", "8"),)
        self.assertEqual(planner.request("a", facts), "specialized")
        self.assertEqual(planner.request("b", facts), "specialized")
        self.assertEqual(planner.variants, {(group, facts): 12})

    def test_diamond_and_canonical_facts(self):
        planner = Planner({
            "root": Definition(("left", "right"), 1),
            "left": Definition(("leaf",), 2),
            "right": Definition(("leaf",), 3),
            "leaf": Definition(size=4),
        }, 10)
        facts = (("capacity", "32"), ("width", "8"))
        self.assertEqual(planner.request("root", facts), "specialized")
        self.assertEqual(planner.request("root", facts[::-1] + facts), "specialized")
        self.assertEqual(planner.request("root", (("width", "4"),)), "stock")
        self.assertEqual(planner.bytes, 10)
        self.assertEqual(len(planner.variants), 4)
        self.assertEqual(dict(planner.counts), {"specialized": 2, "stock": 1})

    def test_conflict_and_budget_can_select_same_general_variant(self):
        planner = Planner({
            "root": Definition(("child",), 4, general_size=2),
            "child": Definition(size=3, general_size=1),
        }, 4)
        self.assertEqual(planner.request("root", (("width", "8"),)), "general")
        self.assertEqual(planner.request("root", (("width", "4"), ("width", "8"))),
                         "general")
        self.assertEqual(planner.bytes, 3)
        self.assertEqual(planner.variants, {(("root",), ()): 2, (("child",), ()): 1})

    def test_unsupported_effect_rolls_back_but_opaque_import_is_retained(self):
        planner = Planner({
            "root": Definition(("pure", "io"), 2, general_size=1),
            "pure": Definition(size=2, general_size=1),
            "io": Definition(size=3, general_size=1, effect="io"),
            "client": Definition(("root",), opaque=True),
            "safe": Definition(("client", "external"), 4),
        }, 4)
        facts = (("width", "8"),)
        self.assertEqual(planner.request("root", facts), "stock")
        self.assertEqual(planner.variants, {})
        self.assertEqual(planner.request("client", facts), "stock")
        self.assertEqual(planner.request("safe", facts), "specialized")
        self.assertEqual(planner.variants, {(("safe",), facts): 4})

    def test_checked_modules_share_total_budget(self):
        sizes = {"Offsets": 11, "Take": 7}
        self.assertEqual(choose(sizes, 18), ["Take", "Offsets"])
        self.assertEqual(choose(sizes, 17), ["Take"])
        self.assertEqual(choose(sizes, 6), [])
        self.assertEqual(choose({"Offsets": 11, "Take": 12}, 11), ["Offsets"])
        self.assertEqual(choose({"Offsets": 11}, 11), ["Offsets"])


if __name__ == "__main__":
    unittest.main()
