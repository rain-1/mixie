"""Compare complete-route costs to the arena's frog-energy definition."""

from functools import cache
from itertools import combinations, product
import json
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
U64_MAX = (1 << 64) - 1


@cache
def legal_paths(length):
    if length < 2:
        return (tuple(range(length)),)

    # Every route is determined by the subset of interior stones it visits.
    paths = []
    for count in range(length - 1):
        for interior in combinations(range(1, length - 1), count):
            path = (0, *interior, length - 1)
            if all(end - start <= 2 for start, end in zip(path, path[1:])):
                paths.append(path)
    return tuple(paths)


def route_costs(heights):
    return [
        sum(abs(heights[start] - heights[end]) for start, end in zip(path, path[1:]))
        for path in legal_paths(len(heights))
    ]


def arena_answers(inputs):
    local = ROOT / ".tools/chez/usr"
    boots = sorted(local.glob("lib/csv*/*/scheme.boot"))
    scheme = [local / "bin/chezscheme", "-b", boots[0]] if boots else ["chezscheme"]
    result = subprocess.run(
        [*scheme, "--script", HERE / "arena.ss"],
        cwd=ROOT,
        input="".join("(" + " ".join(map(str, heights)) + ")\n" for heights in inputs),
        text=True,
        stdout=subprocess.PIPE,
        check=True,
    )
    return [tuple(map(int, row.split())) for row in result.stdout.splitlines()]


def main():
    fixture = json.loads((HERE / "fixture.json").read_text())
    lengths = fixture["lengths"]
    exhaustive = [
        heights for length in lengths for heights in product(fixture["alphabet"], repeat=length)
    ]
    examples = fixture["examples"] + fixture["u64_examples"]
    inputs = exhaustive + [case["heights"] for case in examples]
    answers = arena_answers(inputs)
    if len(answers) != len(inputs):
        raise SystemExit(f"expected {len(inputs)} Chez answer rows, got {len(answers)}")

    cases_by_length = dict.fromkeys(lengths, 0)
    mutant_mismatches = 0
    first_witness = None
    for heights, (actual, mutant) in zip(exhaustive, answers):
        expected = min(route_costs(heights))
        if actual != expected:
            raise SystemExit(f"{heights}: oracle cost {expected}, arena cost {actual}")
        cases_by_length[len(heights)] += 1
        if mutant != expected:
            mutant_mismatches += 1
            if first_witness is None:
                first_witness = {"heights": heights, "cost": expected, "mutant_cost": mutant}

    if first_witness is None:
        raise SystemExit("the exhaustive suite did not detect the one-step-only mutant")

    for case, (actual, _) in zip(examples, answers[len(exhaustive):]):
        costs = route_costs(case["heights"])
        name = case["name"]
        expected = case["cost"]
        if min(costs) != expected or actual != expected:
            raise SystemExit(f"{name}: fixture cost {expected}, oracle cost {min(costs)}, arena cost {actual}")
        if costs.count(expected) != case["optimal_paths"]:
            raise SystemExit(f"{name}: unexpected number of optimal paths")
        if "overflowing_paths" in case:
            if sum(cost > U64_MAX for cost in costs) != case["overflowing_paths"]:
                raise SystemExit(f"{name}: unexpected number of overflowing paths")

    print(json.dumps({
        "cases_by_length": cases_by_length,
        "exhaustive_cases": len(exhaustive),
        "example_cases": len(fixture["examples"]),
        "u64_cases": len(fixture["u64_examples"]),
        "arena_mismatches": 0,
        "exhaustive_mutant_mismatches": mutant_mismatches,
        "first_mutant_witness": first_witness,
    }, indent=2))


if __name__ == "__main__":
    main()
