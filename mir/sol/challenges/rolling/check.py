"""Check the handwritten rolling Rattle implementations."""
import argparse
from contextlib import nullcontext
import importlib.util
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
CHALLENGES = HERE.parent
ROOT = CHALLENGES.parents[2]
MODEL_CLAIMS = tuple(f"SolRolling.{name}" for name in (
    "climb_window", "stride_window", "climb_next_fits", "stride_next_fits",
    "stride_inner_fits",
))


def load(name):
    spec = importlib.util.spec_from_file_location(name, CHALLENGES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prove_model(work, paths):
    cache = work / "window-cache"
    paths.run([paths.BIN / "antt", "check", "-j", "3", HERE / "src"],
              env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
    paths.replay([cache], MODEL_CLAIMS, work / "window-kernels.txt")


def prove(name, work, compiler, paths):
    project = HERE / name
    crate = f"{name}_rolling"
    library = f"Sol{name.capitalize()}"
    flags = paths.logic_flags(work, project_libraries={library: CHALLENGES / name / "src"})
    source = project / f"{name}.rt"
    contracts = work / "rolling.contracts"
    theorem = work / "rolling.theorem"
    verdict = work / "rolling.verdict.mir"

    def run(stage, artifact, *args):
        print(f"{name} rolling {stage}", flush=True)
        paths.run([compiler, stage, "--crate-name", crate, "--threads", "4",
                   "--output", artifact, *flags, *args])

    specs = f"Lib.antt={project / 'specs/Lib.antt'}"
    run("contracts", contracts, "--antt", specs, "--untracked", source)
    # Elaborate the specs with the theorem so both share the same logic artifacts.
    run("theorem", theorem, "--spec", specs, "--untracked",
        "--antt", f"Lib.antt={project / 'proofs/Lib.antt'}",
        "--antt", f"Invariants.antt={project / 'proofs/Invariants.antt'}", source)
    run("verdict", verdict, "--mir", theorem)
    paths.require(verdict.stat().st_size and not Path(f"{verdict}.axioms").exists(),
                  "missing verdict or axiom-dependent proof")
    paths.replay([Path(f"{artifact}.cache") for artifact in (theorem, verdict)],
                 ["Program.theorem", f"Rattle-{crate}-crate-theorems.{name}"],
                 work / "kernels.txt", stock_axioms=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=("climbing", "strides"))
    parser.add_argument("--oracle-only", action="store_true")
    parser.add_argument("--production", action="store_true",
                        help="also check a production source theorem and verdict")
    parser.add_argument("--work-dir", type=Path, help="retain the compiler artifacts here")
    args = parser.parse_args()
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
    proof = load("check")
    oracle = load("oracle")
    proof.paths.check_pin()
    if args.work_dir is None:
        work_dir = tempfile.TemporaryDirectory(prefix=f"{args.name}-rolling-")
    else:
        args.work_dir.mkdir(parents=True, exist_ok=True)
        work_dir = nullcontext(args.work_dir.resolve())
    with work_dir as directory:
        work = Path(directory)
        answers = oracle.cases(args.name)
        # Reuse the shared harness with the rolling source directory.
        oracle.HERE = HERE
        oracle.check_source(args.name, work, compiler, answers)
        if not args.oracle_only:
            prove_model(work, proof.paths)
        if args.production:
            prove(args.name, work, compiler, proof.paths)


if __name__ == "__main__":
    main()
