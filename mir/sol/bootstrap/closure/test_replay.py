"""Regression tests for comparisons between stock AnTT kernels."""
import unittest

from check import TARGETS, validate_replay


def sample(native=4, dependencies=6, digest="a", axioms="none"):
    summary = (f"-- it rests on {dependencies} other items; "
               f"items that took an answer from native code: {native}; axioms: {axioms}")
    return {"items": 99, "seconds": 1,
            "target_results": [(name, digest * 64, summary) for name in TARGETS]}


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.record = {}
        validate_replay(self.record, "proved", sample(), 99)

    def test_native_counts_are_kernel_specific(self):
        validate_replay(self.record, "new", sample(native=3), 99)
        with self.assertRaises(ValueError):
            validate_replay(self.record, "new", sample(native=2), 99)

    def test_logical_changes_are_rejected_across_kernels(self):
        incomplete = sample()
        incomplete["target_results"].pop()
        for case in (incomplete, sample(dependencies=5), sample(digest="b"), sample(axioms="lem")):
            with self.assertRaises(ValueError):
                validate_replay(self.record, "new", case, 99)


if __name__ == "__main__":
    unittest.main()
