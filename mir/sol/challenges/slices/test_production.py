import unittest

from production import records


SOURCE = '"Rattle-spaced_source-crate-src.spaced"'
RECORD = 'record {generics = record {}; body = "RattleLanguage.Syntax.skip"}'
DECLARATION = f'{SOURCE} : "RattleLanguage.Syntax.Function"'
DEFINITION = f"{SOURCE} = {RECORD}"
AXIOMS = "-- it rests on 10 other items; items that took an answer from native code: 2; axioms: none"
LISTING = f"""kernel: new
kernel: proved
{DECLARATION}
{DEFINITION}

"Rattle-spaced_source-crate-goals.spaced" = λ this_target R S. "RattleGenerated.Linking.GoalOf" {{𝓁}} R S ("Rattle-spaced_source-crate-goals.spaced-uses" {{𝓁}} this_target) {SOURCE} ("RattleGenerated.Linking.by_contract" (\\nat 0) ("Rattle-spaced_source-contracts.spaced-contract" {{𝓁}} this_target) "std.Option.none")

"Rattle-spaced_source-crate-theorems.spaced" {{𝓁}} : premise → "Rattle-spaced_source-crate-goals.spaced" {{𝓁}} this_target R S
{AXIOMS}

{DECLARATION}
{AXIOMS}
passed
"""


class ProductionTests(unittest.TestCase):
    def test_extract_exact_definition_with_repeated_type(self):
        self.assertEqual(records("spaced", LISTING), {"spaced": RECORD})

    def test_reject_ambiguous_definition(self):
        repeated = LISTING.replace(DEFINITION, f"{DEFINITION}\n{DEFINITION}")
        with self.assertRaisesRegex(ValueError, "unique source definition"):
            records("spaced", repeated)

    def test_reject_goal_linked_to_different_source(self):
        unlinked = LISTING.replace(f"this_target) {SOURCE}", 'this_target) "some.other.source"')
        with self.assertRaisesRegex(ValueError, "contract linkage"):
            records("spaced", unlinked)

    def test_reject_theorem_with_axioms(self):
        open_theorem = LISTING.replace(AXIOMS, AXIOMS.replace("none", "Prim.Axiom.ac"), 1)
        with self.assertRaisesRegex(ValueError, "axiom-free theorem"):
            records("spaced", open_theorem)

    def test_reject_incomplete_replay(self):
        with self.assertRaisesRegex(ValueError, "dual-kernel replay"):
            records("spaced", LISTING.removesuffix("passed\n"))


if __name__ == "__main__":
    unittest.main()
