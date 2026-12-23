"""Regression tests for the manifest joins and evidence boundaries."""

import copy
import csv
from io import StringIO
import unittest

from replay import HERE, load
from scorecard import read_corpus, render, unique


class ScorecardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.work = read_corpus()
        cls.evidence = load(HERE / "evidence.json")

    def test_complete_reproducible_scorecard(self):
        text = render(self.tasks, self.work, self.evidence)
        self.assertEqual(text, (HERE / "scorecard.csv").read_text())
        rows = list(csv.DictReader(StringIO(text)))
        self.assertEqual(len(rows), 220)
        self.assertEqual({row["Program"] for row in rows}, set(self.tasks))
        self.assertEqual(sum(row["Proof"] == "unsupported" for row in rows), 163)
        self.assertEqual(sum(row["Scheme outcome"] == "declined" for row in rows), 8)
        self.assertTrue(all("#L" in row["Original source"] for row in rows))

    def test_scorecard_distinguishes_evidence_tracks(self):
        text = render(self.tasks, self.work, self.evidence)
        rows = {r["Program"]: r for r in csv.DictReader(StringIO(text))}
        self.assertEqual(rows["increasing-paths"]["Proof"], "unsupported")
        self.assertEqual(rows["increasing-paths"]["Scheme generated work"], "n/a")
        self.assertEqual(rows["edit-distance"]["Scheme outcome"], "win")
        self.assertEqual(rows["edit-distance"]["Admission"], "unsupported")
        self.assertIn("production Rattle", rows["paths"]["Proof"])
        self.assertIn("outside RIV-48 snapshot", rows["paths"]["Transformation"])
        self.assertIn("word/exact differences", rows["segment-products"]["Performance"])
        self.assertIn("including the shared input", rows["suffix-products"]["Performance"])
        self.assertIn("natural-height legal-route minimum", rows["frog-energy"]["Proof"])
        self.assertNotIn("DPInstall", rows["frog-energy"]["Admission"])
        self.assertIn("proved returning-path transitions", rows["climbing"]["Performance"])

    def test_duplicate_manifest_row_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate manifest row"):
            unique([["paths", 1], ["paths", 2]], "manifest")

    def test_missing_evidence_is_rejected(self):
        for family, name in (("summary", "frog-energy"), ("arena", "paths")):
            with self.subTest(family=family):
                evidence = copy.deepcopy(self.evidence)
                del evidence[family][name]
                with self.assertRaisesRegex(ValueError, "missing or unexpected"):
                    render(self.tasks, self.work, evidence)

    def test_inconsistent_mir_measurement_is_rejected(self):
        evidence = copy.deepcopy(self.evidence)
        evidence["arena"]["paths"]["mir"]["optimized_calls"] = 1
        with self.assertRaisesRegex(ValueError, "incomplete arena observations"):
            render(self.tasks, self.work, evidence)

    def test_wrong_sibling_revision_is_rejected(self):
        evidence = copy.deepcopy(self.evidence)
        evidence["siblings"]["suffix-rule"] = evidence["base"]
        with self.assertRaisesRegex(ValueError, "evidence pins differ"):
            render(self.tasks, self.work, evidence)


if __name__ == "__main__":
    unittest.main()
