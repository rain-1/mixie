"""Exercise base cases and source branch conditions in the work model."""

import unittest

from work import BINARY_SUFFIX, work_counts


class WorkCountsTest(unittest.TestCase):
    def assert_calls(self, name, inputs, count):
        self.assertEqual(work_counts(name, inputs),
                         {"method": "source_model", "recurrence_calls": count})

    def test_grid_base_and_branch_counts(self):
        for name, interior_count in (("paths", 11), ("delannoy", 19)):
            with self.subTest(name=name):
                self.assert_calls(name, (0, 3), 1)
                self.assert_calls(name, (2, 2), interior_count)

    def test_unconditional_suffixes(self):
        for name in BINARY_SUFFIX:
            with self.subTest(name=name):
                self.assert_calls(name, (), 1)
                self.assert_calls(name, (7,), 1)
                self.assert_calls(name, (7, 0, 2, 1), 9)

    def test_broken_bridge_stops_at_broken_tile(self):
        self.assert_calls("broken-bridge", (1, 0, 0), 1)
        self.assert_calls("broken-bridge", (0, 1, 0), 3)
        self.assert_calls("broken-bridge", (0, 0, 0), 5)

    def test_decode_checks_zero_and_pair_cutoff(self):
        self.assert_calls("decode-digits", (0, 1, 1), 1)
        self.assert_calls("decode-digits", (2, 6), 3)
        self.assert_calls("decode-digits", (2, 7), 2)
        self.assert_calls("decode-digits", (1, 0, 1), 3)

    def test_tilings_check_both_tiles_before_pairing(self):
        self.assert_calls("tilings-with-holes", (1, 0), 2)
        self.assert_calls("tilings-with-holes", (0, 1), 2)
        self.assert_calls("tilings-with-holes", (0, 0), 3)

    def test_nonadjacent_loop_bodies(self):
        for inputs in ((), (3, 0, 2)):
            self.assertEqual(work_counts("nonadjacent", inputs),
                             {"method": "source_model", "loop_iterations": len(inputs)})

    def test_unknown_port(self):
        with self.assertRaises(ValueError):
            work_counts("unknown", ())
