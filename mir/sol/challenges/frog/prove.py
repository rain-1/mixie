"""Prove the production frog-energy library against the arena recurrence."""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
shared = ROOT / "mir/sol/nonadjacent-source"
sys.path.insert(0, str(shared))
spec = importlib.util.spec_from_file_location("nonadjacent_prove", shared / "prove.py")
production = importlib.util.module_from_spec(spec)
spec.loader.exec_module(production)
sys.path.pop(0)


def replay(work):
    stages = ("core.contracts", "frog.contracts", "frog.theorem", "frog.typed")
    claims = [f"Rattle-frog-{name}" for name in (
        "crate-theorems.gap", "crate-theorems.frog_energy", "crate-src.frog_energy",
        "contracts.frog_energy-ensures-as-written",
        "crate-proofs.frog_energy-loop-index-preserved",
    )]
    production.paths["replay"]([work / f"{stage}.cache" for stage in stages],
                               claims, work / "kernels.txt", stock_axioms=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", action="store_true", help="inspect open obligations only")
    parser.add_argument("--work-dir", type=Path, help="retain and reuse this run's core contracts")
    parser.add_argument("--mixie", action="store_true", help="also test the adapted scan in Mixie")
    args = parser.parse_args()
    if args.mixie and args.trial:
        parser.error("--mixie requires a completed proof")
    trial = args.trial
    production.paths["check_pin"]()
    root = ROOT / "out/challenges-rattle"
    root.mkdir(exist_ok=True, parents=True)
    work = (args.work_dir.resolve() if args.work_dir else
            Path(tempfile.mkdtemp(prefix="frog-theorem-", dir=root)))
    work.mkdir(parents=True, exist_ok=True)
    print(work, flush=True)
    logic = production.paths["logic_flags"](
        work, project_libraries={"FrogSpec": ROOT / "mir/sol/frog-spec/src"})
    if not (work / "core.contracts").exists():
        production.build_core(work, COMPILER, logic)
    common = ["--crate-name", "frog", "--library-crates", "core", "--threads", "3",
              "--contracts", work / "core.contracts", *logic]
    interfaces = ["--interface", work / "core.rti", "--codegen-interface", work / "core.rtc"]
    source = HERE / "frog.rt"

    def run(stage, artifact, *args):
        subprocess.run([COMPILER, stage, *common, "--output", work / artifact, *args],
                       check=True)

    run("contracts", "frog.contracts", *interfaces,
        "--antt", f"Lib.antt={HERE}/specs/Lib.antt", "--untracked", source)
    run("theorem", "frog.theorem", *interfaces, "--contracts", work / "frog.contracts",
        "--antt", f"Lib.antt={HERE}/proofs/Lib.antt",
        "--antt", f"Invariants.antt={HERE}/proofs/Invariants.antt",
        "--untracked", *(["--trial"] if trial else []), source)
    if not trial:
        run("typing", "frog.typed", work / "frog.theorem")
        replay(work)
        if args.mixie:
            sys.path.insert(0, str(HERE.parent))
            from slices.bridge import run
            run("frog", (work / "kernels.txt").read_text(),
                Path(tempfile.mkdtemp(prefix="mixie-", dir=work)))


if __name__ == "__main__":
    main()
