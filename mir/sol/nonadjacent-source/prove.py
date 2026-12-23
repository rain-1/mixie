"""Check the production library theorem for the borrowed Nonadjacent scan."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from check import CRATE, PROJECT, ROOT, sha256

paths = runpy.run_path(str(PROJECT.parent / "paths-source/check.py"))
RATTLE = ROOT.parent / "rattle"
CORE = RATTLE / "rattle/library/core"
BIN = RATTLE / "antt/target/release"
PROOF = PROJECT.parent / "nonadjacent-proof/src"
OUT = ROOT / "out/sol/nonadjacent-theorem"


def build_core(work, compiler, logic):
    source = CORE / "src/lib.rt"
    base = ["--crate-name", "core", "--threads", "3", "--library-crates", "core"]
    subprocess.run([compiler, "interface", *base, "--output", work / "core.rti",
                    "--codegen-output", work / "core.rtc", source], check=True)
    # Match the core contract inputs in Rattle's bazel/proofs.bzl.
    specs = sorted((CORE / "specs").rglob("*.antt"))
    impls = [CORE / "proofs/Impls.antt", *sorted((CORE / "proofs/Impls").glob("*.antt"))]
    files = [(f.relative_to(CORE / "specs"), f) for f in specs]
    files.extend((Path("..") / f.relative_to(CORE), f) for f in impls)
    args = [arg for name, f in files for arg in ("--antt", f"{name}={f}")]
    subprocess.run([compiler, "contracts", *base, "--output", work / "core.contracts",
                    *logic, *args, "--untracked", source], check=True)


def setup():
    paths["check_pin"]()
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="run-", dir=OUT))
    print(work, flush=True)
    logic = paths["logic_flags"](work, project_libraries={"SolNonadjacentProof": PROOF})
    build_core(work, compiler, logic)
    return work, compiler, logic


def prove(work, compiler, logic):
    source = PROJECT / "nonadjacent.rt"
    base = ["--crate-name", CRATE, "--library-crates", "core", "--threads", "3",
            "--contracts", work / "core.contracts", *logic]
    common = [*base, "--interface", work / "core.rti", "--codegen-interface", work / "core.rtc"]
    subprocess.run([compiler, "contracts", *common, "--output", work / "scan.contracts",
                    "--antt", f"Lib.antt={PROJECT}/specs/Lib.antt", "--untracked", source],
                   check=True)
    theorem = [compiler, "theorem", *common, "--contracts", work / "scan.contracts",
               "--antt", f"Lib.antt={PROJECT}/proofs/Lib.antt",
               "--antt", f"Invariants.antt={PROJECT}/proofs/Invariants.antt"]
    subprocess.run([*theorem, "--output", work / "scan.theorem", "--untracked", source],
                   check=True)
    subprocess.run([compiler, "typing", *base, "--output", work / "scan.typed",
                    work / "scan.theorem"], check=True)

    claims = [f"Rattle-{CRATE}-{name}" for name in (
        "crate-theorems.nonadjacent", "crate-src.nonadjacent",
        "contracts.nonadjacent-requires-as-written", "contracts.nonadjacent-ensures-as-written",
        "crate-proofs.nonadjacent-loop-index-preserved", "crate-proofs.nonadjacent-overflow_add-take",
    )]
    stages = ("core.contracts", "scan.contracts", "scan.theorem", "scan.typed")
    paths["replay"]([work / f"{stage}.cache" for stage in stages], claims,
                    work / "kernels.txt", stock_axioms=True)

    original = source.read_text()
    if original.count("    next\n}") != 1:
        raise RuntimeError("update the negative control for the scan's return expression")
    bad = work / "bad.rt"
    bad.write_text(original.replace("    next\n}", "    after_next\n}"))
    trial = subprocess.run([*theorem, "--output", work / "bad.theorem", "--trial",
                            "--untracked", bad], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True)
    (work / "negative.log").write_text(trial.stdout)
    if trial.returncode != 1 or "nonadjacent-returns-goal" not in trial.stdout:
        raise RuntimeError(f"expected a failed return obligation, see {work}/negative.log")
    report = {"compiler": sha256(compiler), "source": sha256(source), "claims": claims,
              "artifacts": {stage: sha256(work / stage) for stage in stages},
              "wrong_return_rejected": True}
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    prove(*setup())
