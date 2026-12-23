"""Extract the Function records cited by checked production theorem listings."""

import re


CASES = {
    "spaced": ("spaced_source", {"spaced": "spaced_source-contracts"}),
    "frog": ("frog", {"frog_energy": "frog-contracts", "gap": "frog-crate-contracts"}),
}
AXIOM_FREE = re.compile(r"\n-- it rests on [^\n]*; axioms: none\n")


def records(name, listing):
    """Return each exact quoted record expression from a production replay transcript."""
    if name not in CASES:
        raise ValueError(f"unknown production slice {name!r}")
    crate, contracts = CASES[name]
    if (re.findall(r"^kernel: (.+)$", listing, re.M) != ["new", "proved"]
            or not listing.rstrip().endswith("\npassed")):
        raise ValueError(f"missing successful dual-kernel replay for {name}")

    result = {}
    for function, module in contracts.items():
        quoted = f'"Rattle-{crate}-crate-src.{function}"'
        goal = f'"Rattle-{crate}-crate-goals.{function}"'
        uses = f'"Rattle-{crate}-crate-goals.{function}-uses"'
        theorem = f'"Rattle-{crate}-crate-theorems.{function}"'
        contract = f'"Rattle-{module}.{function}-contract"'

        heading = re.escape(theorem) + r" \{[^}\n]+\} : "
        claims = list(re.finditer(rf"^{heading}[^\n]+$", listing, re.M))
        if (len(claims) != 1
                or not claims[0][0].endswith(f' → {goal} {{𝓁}} this_target R S')
                or not AXIOM_FREE.match(listing, claims[0].end())):
            raise ValueError(f"missing unique axiom-free theorem for {function}")

        # Read definitions from the theorem's dependency listing. A separate
        # --show of a source function prints its type again, without a body.
        linked = (
            f'λ this_target R S. "RattleGenerated.Linking.GoalOf" {{𝓁}} R S '
            f'({uses} {{𝓁}} this_target) {quoted} '
            f'("RattleGenerated.Linking.by_contract" (\\nat 0) '
            f'({contract} {{𝓁}} this_target) "std.Option.none")'
        )
        goals = list(re.finditer(rf"^{re.escape(goal)} = ([^\n]*)$", listing, re.M))
        if (len(goals) != 1 or goals[0][1] != linked
                or goals[0].start() >= claims[0].start()):
            raise ValueError(f"missing unique contract linkage for {function}")

        definitions = list(re.finditer(
            rf"^{re.escape(quoted)} = ([^\n]*)$", listing, re.M
        ))
        declaration = f'{quoted} : "RattleLanguage.Syntax.Function"\n'
        if len(definitions) != 1:
            raise ValueError(f"missing unique source definition for {function}")
        definition = definitions[0]
        if (definition.start() >= goals[0].start()
                or listing[definition.start() - len(declaration):definition.start()] != declaration
                or not definition[1].startswith("record {generics = ")
                or "; body = " not in definition[1] or not definition[1].endswith("}")):
            raise ValueError(f"invalid quoted Function record for {function}")
        result[function] = definition[1]
    return result
