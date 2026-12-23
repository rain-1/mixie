"""Check the slice bridge, optionally replaying real listings from environment paths."""

import ctypes
import os
from pathlib import Path
import unittest
from unittest.mock import Mock

from slices import bridge, donations, wide
from slices.production import records


WORD = bridge.mix.bootstrap.Word
MAX_WORD = (1 << 64) - 1


class InvokeTests(unittest.TestCase):
    def setUp(self):
        self.memory = (WORD * bridge.CAPACITY)()
        self.native = Mock(return_value=0)

    def test_rejects_bad_names_and_arenas(self):
        for name, arena in (
            ("other", self.memory),
            ("spaced", (WORD * bridge.HIGH)()),
            ("frog", (WORD * (bridge.CAPACITY + 1))()),
            ("frog", (ctypes.c_uint32 * bridge.CAPACITY)()),
        ):
            with self.subTest(name=name, arena=type(arena)):
                with self.assertRaisesRegex(ValueError, "complete word arena"):
                    bridge.invoke(name, self.native, arena, 0, 0)
        self.native.assert_not_called()

    def test_rejects_invalid_spans(self):
        for name, limit in (("frog", bridge.HIGH), ("spaced", bridge.CAPACITY)):
            for start, length in (
                (-1, 0), (0, -1), (False, 0), (0, True), (0.0, 0),
                (0, "0"), (limit + 1, 0), (limit, 1), (limit - 1, 2),
                (1, 1 << 64),
            ):
                with self.subTest(name=name, start=start, length=length):
                    with self.assertRaisesRegex(ValueError, "invalid input span"):
                        bridge.invoke(name, self.native, self.memory, start, length)
        self.native.assert_not_called()

    def test_accepts_empty_spans_at_each_limit(self):
        for name, limit in (("frog", bridge.HIGH), ("spaced", bridge.CAPACITY)):
            with self.subTest(name=name):
                self.assertEqual(bridge.invoke(name, self.native, self.memory, limit, 0), 0)
                self.native.assert_called_with(self.memory, limit, 0)

    def test_spaced_rejects_candidate_overflow(self):
        self.memory[7:11] = (MAX_WORD, 0, 0, 1)
        with self.assertRaisesRegex(OverflowError, "candidate exceeds u64"):
            bridge.invoke("spaced", self.native, self.memory, 7, 4)
        self.native.assert_not_called()

    def test_spaced_accepts_adjacent_max_words_and_ignores_outside_span(self):
        self.memory[6:11] = (MAX_WORD, MAX_WORD, MAX_WORD, 0, MAX_WORD)
        self.native.return_value = MAX_WORD
        self.assertEqual(bridge.invoke("spaced", self.native, self.memory, 7, 2), MAX_WORD)
        self.native.assert_called_once_with(self.memory, 7, 2)

    def test_frog_combines_both_result_words(self):
        def scan(arena, start, length):
            self.assertEqual((start, length), (bridge.HIGH - 4, 4))
            arena[bridge.HIGH] = 2
            return MAX_WORD

        self.assertEqual(
            bridge.invoke("frog", scan, self.memory, bridge.HIGH - 4, 4),
            (2 << 64) | MAX_WORD,
        )


class LowerTests(unittest.TestCase):
    def test_rejects_unknown_name(self):
        with self.assertRaisesRegex(ValueError, "unknown production slice"):
            bridge.lower("other", "")

    def test_rejects_incomplete_listing(self):
        with self.assertRaisesRegex(ValueError, "dual-kernel replay"):
            bridge.lower("spaced", "kernel: new\npassed\n")

    def check_reviewed_listing(self, name, variable, generator):
        path = os.environ.get(variable)
        if not path:
            self.skipTest(f"set {variable} to a successful replay listing")
        listing = Path(path).read_text()
        self.assertEqual(bridge.lower(name, listing), generator())
        wrong_name = "frog" if name == "spaced" else "spaced"
        with self.assertRaisesRegex(ValueError, "axiom-free theorem"):
            bridge.lower(wrong_name, listing)

        for function, record in records(name, listing).items():
            for field in ("generics", "body"):
                with self.subTest(function=function, field=field):
                    marker = f"{field} = "
                    changed = record.replace(marker, marker + " ", 1)
                    self.assertNotEqual(changed, record)
                    tampered = listing.replace(f" = {record}\n", f" = {changed}\n", 1)
                    self.assertNotEqual(tampered, listing)
                    with self.assertRaisesRegex(ValueError, "unrecognized production slice function"):
                        bridge.lower(name, tampered)

    def test_reviewed_spaced_listing(self):
        self.check_reviewed_listing("spaced", "SPACED_KERNEL_LISTING", donations.generate)

    def test_reviewed_frog_listing(self):
        self.check_reviewed_listing("frog", "FROG_KERNEL_LISTING", wide.generate)


if __name__ == "__main__":
    unittest.main()
