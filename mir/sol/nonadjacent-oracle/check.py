"""Compare the mathematical oracle, original Scheme, and production Rattle MIR."""

import argparse
from itertools import combinations, product
import json
import os
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[2]
LIMIT = 2**64 - 1
sys.path.insert(0, str(ROOT / "mir/mvp"))
from ten import original
sys.path.insert(0, str(PROJECT.with_name("nonadjacent-source")))
from check import check as export


def oracle(weights):
    """Enumerate subsets of positions, retaining only nonadjacent selections."""
    return max(
        sum(weights[index] for index in selected)
        for size in range(len(weights) + 1)
        for selected in combinations(range(len(weights)), size)
        if all(right - left > 1 for left, right in zip(selected, selected[1:]))
    )


def harness(cases):
    lines = ["use nonadjacent_source::nonadjacent;", "", "fn main() -> u8 {"]
    for number, (weights, expected) in enumerate(cases, 1):
        # Keep nonzero sentinels on both sides so the slice is strictly interior.
        backing = ", ".join(f"{weight}u64" for weight in (99, 98, *weights, 97))
        lines.extend([
            f"    let values = [{backing}];",
            "    let slice: &[u64] = &values;",
            f"    if nonadjacent(&slice[2..{len(weights) + 2}]) != {expected}u64 "
            f"{{ return {number}; }}",
        ])
    return "\n".join([*lines, "    0", "}", ""])


def check(rattle_root, rattle_bin, output):
    exhaustive = [weights for size in range(5) for weights in product((0, 1, 3), repeat=size)]
    boundary = [(LIMIT,), (LIMIT, LIMIT), (LIMIT - 1, 0, 1), (LIMIT, 0, 1)]
    weights = exhaustive + boundary
    expected = [oracle(case) for case in weights]
    observed = original([("nonadjacent", case) for case in weights])
    for case, want, got in zip(weights, expected, observed, strict=True):
        if want != got:
            raise ValueError(f"Scheme mismatch for {case}: oracle {want}, Scheme {got}")

    work = export(rattle_root, rattle_bin, output)
    fitting = [(case, want) for case, want in zip(weights, expected) if want <= LIMIT]

    def execute(crate, source_text):
        source = work / f"{crate}.rt"
        source.write_text(source_text)
        module = work / f"{crate}.mir"
        result = work / f"{crate}.txt"
        for step, artifact, args in (
            ("mir", module, ["--interface", work / "core.rti",
                             "--interface", work / "nonadjacent_source.rti", source]),
            ("interpret", result, [work / "core.mir", work / "nonadjacent.mir", module]),
        ):
            subprocess.run(
                [rattle_bin, step, "--crate-name", crate, "--library-crates", "core",
                 "--threads", "3", "--output", artifact, *args],
                cwd=ROOT, check=True,
            )
        return result.read_text().splitlines()

    outcome = execute("oracle", harness(fitting))
    if not outcome or outcome[0] != "returned 0":
        if outcome and outcome[0].startswith("returned "):
            number = int(outcome[0].removeprefix("returned "))
            case, want = fitting[number - 1]
            raise ValueError(f"MIR mismatch for {case}: oracle {want}; see {work / 'oracle.rt'}")
        raise ValueError(f"MIR oracle failed. See {work / 'oracle.txt'}.")

    overflowing = [(case, 0) for case, want in zip(weights, expected) if want > LIMIT]
    fault = execute("oracle_overflow", harness(overflowing))
    if (not fault or fault[0] != "faulted: Overflow"
            or not any("in nonadjacent_source::nonadjacent " in line for line in fault[1:])):
        raise ValueError(f"Expected overflow in the scan. See {work / 'oracle_overflow.txt'}.")

    report = {
        "exhaustive_cases": len(exhaustive),
        "scheme_comparisons": len(weights),
        "mir_subslice_comparisons": len(fitting),
        "overflow_oracle": expected[-1],
        "mir_overflow": fault[0],
    }
    (work / "oracle.json").write_text(json.dumps(report, indent=2) + "\n")
    return work


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle-root", type=Path,
                        default=Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")))
    parser.add_argument("--rattle", type=Path,
                        default=Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")))
    parser.add_argument("--out", type=Path, default=ROOT / "out/sol/nonadjacent-oracle")
    args = parser.parse_args()
    print(check(args.rattle_root.resolve(), args.rattle.resolve(), args.out.resolve()))


if __name__ == "__main__":
    main()
