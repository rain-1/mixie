"""Compile the borrowed-slice port and compare production MIR to the arena."""
import json
import os
from itertools import product
from pathlib import Path
import runpy
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ORACLE = ROOT / "mir/sol/frog-oracle"
RATTLE = ROOT.parent / "rattle"
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()


def harness(fixture, batches, examples, answers):
    alphabet = ", ".join(f"{n}u64" for n in fixture["alphabet"])
    code = ["use frog::frog_energy;", "fn main() -> u8 {"]
    for status, batch in enumerate(batches, 1):
        length = len(batch[0])
        expected = [str(next(answers)) for _ in batch]
        rows = [", ".join(expected[i:i + 32]) for i in range(0, len(expected), 32)]
        table = ',\n            '.join(rows)
        code.append(f"""
    {{
        let alphabet = [{alphabet}];
        let expected = [{table}];
        let mut ordinal = 0usize;
        while ordinal < expected.len() {{
            let mut heights = [0u64; {length}];
            let mut remainder = ordinal;
            let mut pos = {length}usize;
            while pos != 0 {{
                pos = pos - 1;
                heights[pos] = alphabet[remainder % alphabet.len()];
                remainder = remainder / alphabet.len();
            }}
            if frog_energy(&heights) != expected[ordinal] {{ return {status}; }}
            ordinal = ordinal + 1;
        }}
    }}""")
    for status, case in enumerate(examples, len(batches) + 1):
        values = ", ".join(f"{n}u64" for n in case["heights"])
        answer = next(answers)
        if answer != case["cost"]:
            raise ValueError(f"{case['name']}: unexpected arena answer {answer}")
        code.append(f"    if frog_energy(&[{values}]) != {answer}u128 {{ return {status}; }}")
    return "\n".join([*code, "    0", "}", ""])


def check_model(work):
    paths = runpy.run_path(str(HERE.parents[1] / "paths-source/check.py"))
    paths["check_pin"]()
    cache = work / "scan-cache"
    paths["run"]([paths["BIN"] / "antt", "check", "-j", "3", HERE / "src"],
                 env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
    names = ["scan-correct", "scan-optimal", "candidate-bounds"]
    paths["replay"]([cache], ["FrogScan.Scan." + n for n in names], work / "kernels.txt")


def main():
    fixture = json.loads((ORACLE / "fixture.json").read_text())
    batches = [list(product(fixture["alphabet"], repeat=n)) for n in fixture["lengths"]]
    examples = fixture["examples"] + fixture["u64_examples"]
    inputs = [heights for batch in batches for heights in batch]
    inputs.extend(case["heights"] for case in examples)
    answers = runpy.run_path(str(ORACLE / "check.py"))["arena_answers"](inputs)
    if len(answers) != len(inputs):
        raise ValueError(f"expected {len(inputs)} Chez answers, found {len(answers)}")

    with tempfile.TemporaryDirectory(prefix="frog-energy-") as temp:
        work = Path(temp)
        check_model(work)
        core = RATTLE / "rattle/library/core/src/lib.rt"
        source = HERE / "frog.rt"
        tests = work / "cases.rt"
        tests.write_text(harness(fixture, batches, examples, (value for value, _ in answers)))

        def run(step, crate, artifact, *args):
            subprocess.run(
                [COMPILER, step, "--crate-name", crate, "--library-crates", "core",
                 "--threads", "3", "--output", work / artifact, *args],
                cwd=ROOT, timeout=180, check=True,
            )

        run("interface", "core", "core.rti", core)
        run("mir", "core", "core.mir", core)
        core_interface = ("--interface", work / "core.rti")
        run("interface", "frog", "frog.rti", *core_interface, source)
        run("mir", "frog", "frog.mir", *core_interface, source)
        run("mir", "cases", "cases.mir", *core_interface, "--interface", work / "frog.rti", tests)
        run("interpret", "cases", "result", *(work / f"{name}.mir" for name in ("core", "frog", "cases")))
        verdict = (work / "result").read_text()
        if verdict.strip() != "returned 0":
            labels = [f"exhaustive length {len(batch[0])}" for batch in batches]
            labels.extend(case["name"] for case in examples)
            raise RuntimeError(f"MIR comparison failed: {verdict}Status codes 1 onward: {labels}")
    print(json.dumps({"exhaustive_cases": sum(map(len, batches)), "explicit_cases": len(examples),
                      "mir_mismatches": 0}))


if __name__ == "__main__":
    main()
