"""Audit-report regression tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reporting import read


SUMMARY = ('"cache": 2 modules checked; left for last: 1 large proof; '
           'not checked: 0 files with statements alone, 0 second files with the same items;')
REPORT = f"""kernel: new
{SUMMARY}
kernel: proved
{SUMMARY}
checked: 23 items
"A" : Type 0
"A" : Type 0
-- it rests on one item; axioms: none
"L" : Type 0
-- it rests on one item; axioms: none
passed
"""


class ReportingTests(unittest.TestCase):
    def read_report(self, report):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "audit.log"
            path.write_text(report)
            return read(path, ["A"], ["L"], 2)

    def test_exact_signatures_and_item_count(self):
        self.assertEqual(self.read_report(REPORT),
                         ({"A": '"A" : Type 0'}, {"L": '"L" : Type 0'}, 23))

    def test_reject_incomplete_reports(self):
        for old, new in [
            ("kernel: proved", "kernel: new"),
            ("2 modules checked", "3 modules checked"),
            ("0 files with statements alone", "1 file with statements alone"),
            ("0 second files", "1 second file"),
            (SUMMARY + "\n", ""),
            ("checked: 23 items", "checked: 23 items\nchecked: 23 items"),
            ('"L" : Type 0', ""),
            ('"A" : Type 0\n', '"A" : Type 1\n',),
            ("; axioms: none", "; axioms: an_axiom"),
            ("-- it rests on one item; axioms: none\n", ""),
            ("passed", "failed"),
            ("passed", "not passed"),
            ("checked: 23 items", "checked: 0 items"),
            ('"L" : Type 0', '"L" : Type 0\n"A" : Type 0'),
        ]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                self.read_report(REPORT.replace(old, new, 1))


if __name__ == "__main__":
    unittest.main()
