"""Verify the borrowed-slice Rattle theorem and compare it with Chez Scheme."""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[3]
CRATE = "spaced_source"
SOURCE = PROJECT / "spaced.rt"
NONADJACENT = PROJECT.parents[1] / "nonadjacent-source"

# Load the shared production core contract builder with its sibling imports.
sys.path.insert(0, str(NONADJACENT))
spec = importlib.util.spec_from_file_location("nonadjacent_prove", NONADJACENT / "prove.py")
production = importlib.util.module_from_spec(spec)
spec.loader.exec_module(production)
sys.path.pop(0)
paths = production.paths


def setup(directory):
    paths["check_pin"]()
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
    output = ROOT / "out/challenges-rattle"
    output.mkdir(parents=True, exist_ok=True)
    work = directory.resolve() if directory else Path(tempfile.mkdtemp(prefix="spaced-", dir=output))
    work.mkdir(parents=True, exist_ok=True)
    print(work, flush=True)
    logic = paths["logic_flags"](work, project_libraries={"SolSpaced": PROJECT / "src"})
    if not (work / "core.contracts").exists():
        print("Checking the production core contracts.", flush=True)
        production.build_core(work, compiler, logic)
    return work, compiler, logic


def prove(work, compiler, logic):
    common = ["--crate-name", CRATE, "--library-crates", "core", "--threads", "3",
              "--contracts", work / "core.contracts", *logic]
    interfaces = ["--interface", work / "core.rti", "--codegen-interface", work / "core.rtc"]

    def run(stage, artifact, *args):
        print(f"Checking spaced {stage}.", flush=True)
        subprocess.run([compiler, stage, *common, "--output", work / artifact, *args],
                       check=True)

    run("contracts", "spaced.contracts", *interfaces,
        "--antt", f"Lib.antt={PROJECT}/specs/Lib.antt", "--untracked", SOURCE)
    run("theorem", "spaced.theorem", *interfaces, "--contracts", work / "spaced.contracts",
        "--antt", f"Lib.antt={PROJECT}/proofs/Lib.antt",
        "--antt", f"Invariants.antt={PROJECT}/proofs/Invariants.antt", "--untracked", SOURCE)
    run("typing", "spaced.typed", work / "spaced.theorem")
    stages = ("core.contracts", "spaced.contracts", "spaced.theorem", "spaced.typed")
    claims = [f"Rattle-{CRATE}-{name}" for name in (
        "crate-theorems.spaced", "crate-src.spaced", "contracts.spaced-requires-as-written",
        "contracts.spaced-ensures-as-written", "crate-proofs.spaced-loop-index-preserved",
        "crate-proofs.spaced-overflow_add-take", "crate-proofs.spaced-returns",
    )]
    claims.append("SolSpaced.Scan.correct")
    paths["replay"]([work / f"{stage}.cache" for stage in stages], claims,
                 work / "kernels.txt", stock_axioms=True)


def compare(work, compiler):
    limit = (1 << 64) - 1
    fixtures = [
        (), (7,), (3, 8), (9, 2, 9), (9, 2, 1, 9), (6, 9, 9, 6),
        (0, 0, 0, 0), (5, 1, 1, 5, 1, 1, 5), (1, 9, 2, 3, 8, 2, 1),
        tuple(range(1, 18)), (limit, limit, limit), (limit - 1, 0, 0, 1),
        (limit, 0, 0, 1),
    ]
    local = ROOT / ".tools/chez/usr"
    boot = next(local.glob("lib/csv*/*/scheme.boot"), None)
    chez = [local / "bin/chezscheme", "-b", boot] if boot else ["chezscheme"]
    inputs = "".join("(" + " ".join(map(str, case)) + ")\n" for case in fixtures)
    answers = paths["output"]([*chez, "--script", PROJECT / "oracle.ss"], input=inputs)
    cases = list(zip(fixtures, map(int, answers.splitlines()), strict=True))
    paths["require"](cases[-1][1] == limit + 1 and all(result <= limit for _, result in cases[:-1]),
                  "expected 12 in-domain fixtures and one out-of-domain overflow")

    def run(stage, crate, filename, *args):
        artifact = work / filename
        paths["run"]([compiler, stage, "--crate-name", crate, "--library-crates", "core",
                   "--threads", "3", "--output", artifact, *args])
        paths["require"](artifact.stat().st_size, f"empty artifact {artifact}")
        return artifact

    core = run("mir", "core", "core.mir", production.CORE / "src/lib.rt")
    interface = run("interface", CRATE, "spaced.rti", "--interface", work / "core.rti", SOURCE)
    spaced = run("mir", CRATE, "spaced.mir", "--interface", work / "core.rti", SOURCE)

    def evaluate(crate, body):
        source = work / f"{crate}.rt"
        source.write_text(f"use {CRATE}::spaced;\n\nfn main() -> u8 {{\n{body}    0\n}}\n")
        harness = run("mir", crate, f"{crate}.mir", "--interface", work / "core.rti",
                      "--interface", interface, source)
        return run("interpret", crate, f"{crate}.txt", core, spaced, harness).read_text().splitlines()

    def literal(case):
        return ", ".join(f"{weight}u64" for weight in case)

    body = "".join(
        f"    if spaced(&[{literal(case)}]) != {answer}u64 {{ return {index}; }}\n"
        for index, (case, answer) in enumerate(cases[:-1], 1)
    )
    result = evaluate("spaced_comparison", body)
    paths["require"](result == ["returned 0"], f"Scheme fixture mismatch: {result}")
    overflow = evaluate("spaced_overflow", f"    let _score = spaced(&[{literal(cases[-1][0])}]);\n")
    paths["require"](overflow and overflow[0] == "faulted: Overflow"
                  and any(f"in {CRATE}::spaced " in line for line in overflow[1:]),
                  f"expected overflow in the exported Rattle scan: {overflow}")
    print(f"{len(cases) - 1} Scheme fixtures matched and the out-of-domain addition overflowed.",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, help="retain and reuse this run's core contracts")
    parser.add_argument("--mixie", action="store_true", help="also test the adapted scan in Mixie")
    args = parser.parse_args()
    work, compiler, logic = setup(args.work_dir)
    prove(work, compiler, logic)
    compare(work, compiler)

    if args.mixie:
        sys.path.insert(0, str(PROJECT.parent))
        from slices.bridge import run
        run("spaced", (work / "kernels.txt").read_text(),
            Path(tempfile.mkdtemp(prefix="mixie-", dir=work)))
