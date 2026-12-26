"""Integration boundaries for the real graph pins and verifier output."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from verify_scale import check_pins, read, unique
from workload import HERE, items, execute


def output():
    summary = ('"cache": 177 modules checked; left for last: 13 large proofs; '
               'not checked: 0 files with statements alone, 0 second files with the same items; '
               'not read: 0 other files\n')
    return "kernel: new\n" + summary + "kernel: proved\n" + summary + "checked: 11563 items\npassed\n"


class ScaleTests(unittest.TestCase):
    def test_large_proof_protocol(self):
        text = output()
        self.assertEqual(items(text, 177), 11563)
        self.assertEqual(items(text.replace("left for last: 13 large proofs; ", ""), 177), 11563)
        for old, new in (("kernel: proved", "kernel: new"), ("0 files with", "1 file with"),
                         ("177 modules", "175 modules"), ("passed", "refused"),
                         ("checked: 11563 items", "")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                items(text.replace(old, new, 1), 177)

    def test_root_union_and_signature_drift(self):
        pins = read(HERE / "pins.json")
        check_pins(pins)
        for graph, field in (("stock-cold", "files"), ("staged-common", "statements")):
            changed = deepcopy(pins)
            record = changed["graphs"][graph]
            if field == "files":
                record[field]["joint"].popitem()
            else:
                record[field] = "0" * 64
            self.assertRaises(ValueError, check_pins, changed)

    def test_duplicate_fields_rejected(self):
        self.assertRaises(ValueError, unique, [("round", 0), ("round", 1)])

    def test_never_start_cold_with_prior_cache(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertRaises(FileExistsError, execute, Path(work), "a", "cold")
