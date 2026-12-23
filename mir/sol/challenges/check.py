"""Verify actual Rattle challenge sources before testing specialization."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = importlib.util.spec_from_file_location("paths", HERE.parent / "paths-source/check.py")
paths = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paths)
OUT = ROOT / "out/challenges-rattle"


def verify(name, work, quick):
    project = HERE / name
    crate = name + "_source"
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
    flags = paths.logic_flags(work, project_libraries={"Sol" + name.capitalize(): project / "src"})
    source = project / (name + ".rt")
    contracts = work / (name + ".contracts")
    theorem = work / (name + ".theorem")
    verdict = work / (name + ".verdict.mir")

    def step(stage, artifact, *args):
        print(name, stage, flush=True)
        paths.run([compiler, stage, "--crate-name", crate, "--threads", "2",
                   "--output", artifact, *flags, *args])

    step("contracts", contracts, "--antt", f"Lib.antt={project / 'specs/Lib.antt'}", source)
    step("theorem", theorem, "--contracts", contracts,
         "--antt", f"Lib.antt={project / 'proofs/Lib.antt'}",
         "--antt", f"Invariants.antt={project / 'proofs/Invariants.antt'}", source)
    step("verdict", verdict, "--mir", theorem)
    paths.require(verdict.stat().st_size and not Path(f"{verdict}.axioms").exists(),
                  "missing verdict or axiom-dependent proof")
    if quick:
        return
    caches = [Path(f"{a}.cache") for a in (contracts, theorem, verdict)]
    claims = ["Program.theorem", f"Program.{crate}-is_same",
              f"Rattle-{crate}-crate-theorems.{name}", f"Quoted-{crate}.code",
              f"Rattle-{crate}-crate-src.{name}", f"Rattle-{crate}-crate-goals.{name}-size",
              f"Rattle-{crate}-contracts.{name}-requires-as-written",
              f"Rattle-{crate}-contracts.{name}-ensures-as-written"]
    listing = paths.replay(caches, claims, work / "kernels.txt", stock_axioms=True)
    finish(name, work, compiler, listing)


def finish(name, work, compiler, listing):
    import oracle
    import mix
    vectors = oracle.cases(name)
    oracle.check_source(name, work, compiler, vectors)
    env = dict(os.environ, ANTT_CACHE_DIR=str(work / "mix-cache"))
    report = mix.experiment(name, listing, work / "mixie", vectors, env, paths)
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=("climbing", "strides", "delannoy"))
    parser.add_argument("--quick", action="store_true", help="stop after the production verdict")
    args = parser.parse_args()
    paths.check_pin()
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["PATH"] = str(paths.BIN) + os.pathsep + os.environ["PATH"]
    os.environ["TMPDIR"] = str(OUT)
    work = Path(tempfile.mkdtemp(prefix=args.name + "-", dir=OUT))
    print(work, flush=True)
    verify(args.name, work, args.quick)


if __name__ == "__main__":
    main()
