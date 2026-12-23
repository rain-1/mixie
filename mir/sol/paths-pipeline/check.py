"""Replay the production Paths proof, install DP, and test the exported MIR."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import time


PROJECT = Path(__file__).resolve().parent
MIR = PROJECT.parents[1]
ROOT = MIR.parent
OUT = ROOT / "out/sol/paths-pipeline"
SOURCE = PROJECT.parent / "paths-source/check.py"
ADAPTER = PROJECT.parent / "paths-adapter"
BRIDGE = PROJECT / "Verdict.core.antt"

# Use RIV-35's production cache validation and dual-kernel report checks.
adapter = runpy.run_path(str(ADAPTER / "check.py"))
BIN = adapter["BIN"]
require = adapter["require"]
replay = adapter["replay"]

sys.path.insert(0, str(MIR / "mvp"))

from backend import decode
from compile import function_table


PIPELINE_CLAIMS = tuple(f"SolPathsPipeline.{name}" for name in (
    "compile", "installed", "agrees", "executes", "unique", "call-free", "proof",
    "Mutation.recurrence",
))
VERDICT_CLAIMS = tuple(f"SolPathsPipelineVerdict.{name}" for name in (
    "residual", "compiled", "exact", "preserves", "rejects-recurrence",
))


def logged(command, report, *, check=True, **kwargs):
    with report.open("w", encoding="utf-8") as log:
        return subprocess.run(command, cwd=ROOT, check=check, stdout=log,
                              stderr=subprocess.STDOUT, **kwargs)


def production(work):
    report = work / "production.txt"
    env = os.environ.copy()
    local = ROOT / ".tools/rattle"
    if os.access(local, os.X_OK):
        env.setdefault("RATTLE_BIN", str(local))
    print("Checking paths.rt with the production verifier.", flush=True)
    logged([sys.executable, "-B", SOURCE], report, env=env)
    runs = re.findall(r"^Run directory (out/sol/paths-source/production-[^/\n]+)$",
                      report.read_text(encoding="utf-8"), re.M)
    require(len(runs) == 1, f"expected one fresh production directory in {report}")
    return ROOT / runs[0]


def check_project(project, cache, report):
    logged([BIN / "antt", "check", "-j", "3", project / "src"], report,
           env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))


def export(work, cache):
    lib = PROJECT / "src/Lib.antt"

    def normal(name):
        report = work / f"{name}.txt"
        with (work / f"{name}-diagnostics.txt").open("w", encoding="utf-8") as diagnostics:
            result = subprocess.run([BIN / "antt", "nf", "-j", "3", lib, name],
                                    cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE,
                                    stderr=diagnostics, env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
        report.write_text(result.stdout, encoding="utf-8")
        return result.stdout.strip()

    # With one function, the pin prints singleton lists in prefix form.
    bodies = re.fullmatch(r"std\.List\.◌∷◌ (.+) std\.List\.\[\]", normal("bodies"), re.S)
    layout = re.fullmatch(r"std\.List\.◌∷◌ ([0-9]+) std\.List\.\[\]", normal("layouts"))
    require(bodies and layout, "expected one function and one local layout from the installer")
    trees = decode(f"{bodies[1]} ∷ []")
    text = function_table([(int(layout[1]), None)], trees).split("output = ", 1)[1].strip()
    mir = work / "optimized.mir"
    mir.write_text(text + "\n", encoding="utf-8")

    before = "binary (add wrapping)"
    require(before in text, "missing residual recurrence addition")
    changed = work / "changed-residual.mir"
    changed.write_text(text.replace(before, "binary (mul wrapping)", 1) + "\n", encoding="utf-8")
    return mir, changed


def check_export(work, cache, mir, changed):
    # Re-import the file the independent interpreter will read. The core
    # bridge checks equality of the entire table, including local types.
    project = work / "export"
    src = project / "src"
    src.mkdir(parents=True)
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config.update(name="SolPathsExport", mounts={
        name: str((PROJECT / config["mounts"][name]).resolve())
        for name in ("Mixer", "RattleLanguage", "std")
    })
    (project / "antt-project.json").write_text(json.dumps(config), encoding="utf-8")
    (src / "Lib.antt").write_text(
        """from Mixer.Words use make
from RattleLanguage.Syntax use Function, add, assign, binary, block, cond, constant,
    copy, exit, int, loop, lt, mul, ne, operand, return, seq, skip, sub, u64, wrapping
from std.List use List, [], ◌∷◌
from std.Option use Option, some, none

abbrev pub Table : Type 0
Table = List Function

abbrev pub Result : Type 0
Result = Option Table

abbrev pub table : Table
table = """ + mir.read_text(encoding="utf-8") + """
abbrev pub changed : Table
changed = """ + changed.read_text(encoding="utf-8") + """
abbrev pub candidate : Result
candidate = some table

abbrev pub declined : Result
declined = none
""", encoding="utf-8")
    check_project(project, cache, work / "export-check.txt")


def reject(work, inputs, claim, attempt, before, after):
    name = f"SolPathsPipelineVerdict.{claim}"
    rejected = f"SolPathsPipelineVerdict.{attempt}"
    section = next(part for part in BRIDGE.read_text(encoding="utf-8").split("\n\n")
                   if part.startswith(f'"{name}" :'))
    negative = work / f"{attempt}.core.antt"
    require(before in section, f"missing mutation site for {name}")
    negative.write_text(section.replace(name, rejected).replace(before, after) + "\n",
                        encoding="utf-8")
    for kernel in ("new", "proved"):
        report = work / f"{attempt}-{kernel}.txt"
        verdict = logged(adapter["core"](kernel, adapter["STOCK_AXIOMS"], [*inputs, negative]),
                         report, check=False)
        message = report.read_text(encoding="utf-8")
        require(verdict.returncode == 1 and f'in the check of `{rejected}`' in message
                and "BoundaryMismatch" in message, f"expected {kernel} to refuse {rejected} in {report}")
    print(f"Both kernels refused {attempt} at the claimed equality.", flush=True)


def independently_execute(work, mir, changed):
    command = [sys.executable, "-B", PROJECT / "execute.py"]
    report = work / "execution.json"
    logged([*command, mir], report)
    observed = json.loads(report.read_text(encoding="utf-8"))
    require(observed["pairs"] == observed["unchanged_memory"] == 861 and observed["axes"] == 81
            and observed["calls"] == 0, f"incomplete residual comparison in {report}")
    failure = work / "changed-residual-execution.txt"
    rejected = logged([*command, changed], failure, check=False)
    require(rejected.returncode == 1 and "Paths(1, 1) returned 1, expected 2" in failure.read_text(),
            f"expected a changed path count in {failure}")
    print("Executed 861 admitted pairs (81 on the axes). Counts and memory matched.", flush=True)
    return observed


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    start = time.monotonic()
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="production-", dir=OUT))
    tmp = work / "tmp"
    tmp.mkdir()
    os.environ["TMPDIR"] = str(tmp)
    print(f"Run directory {work.relative_to(ROOT)}", flush=True)

    source = production(work)
    caches, revisions = adapter["production_inputs"](source)
    cache = work / "cache"
    print("Checking the installer composition and reconstructing its MIR export.", flush=True)
    # The full verdict bridge also references the adapter's own checks.
    check_project(ADAPTER, cache, work / "adapter-check.txt")
    check_project(PROJECT, cache, work / "pipeline-check.txt")
    mir, changed = export(work, cache)
    check_export(work, cache, mir, changed)
    replay([cache], PIPELINE_CLAIMS, work / "pipeline-kernels.txt")

    inputs = [*caches, cache, adapter["BRIDGE"], BRIDGE]
    claims = (*adapter["SOURCE_CLAIMS"], "SolPathsVerdict.certified",
              "SolPathsVerdict.theorem-input", "SolPathsVerdict.agrees", *VERDICT_CLAIMS)
    replay(inputs, claims, work / "verdict-kernels.txt", stock=True)
    reject(work, inputs, "rejects-recurrence", "accepts-changed-recurrence",
           '"SolPathsExport.declined"', '"SolPathsExport.candidate"')
    reject(work, inputs, "exact", "accepts-changed-residual",
           '"SolPathsExport.table"', '"SolPathsExport.changed"')
    observed = independently_execute(work, mir, changed)

    digests = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in
               (source / adapter["VERDICT"], caches[-1] / f'{adapter["QUOTE"]}.oantt', mir)}
    report = {
        "status": "passed",
        "production_run": str(source.relative_to(ROOT)),
        "revisions": revisions.splitlines(),
        "sha256": digests,
        "both_kernels_no_axioms": [*PIPELINE_CLAIMS, *claims],
        "observed": observed,
        "elapsed_seconds": round(time.monotonic() - start, 3),
    }
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Completed the production Paths pipeline in {report['elapsed_seconds']:.3f} s.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Paths pipeline check failed: {error}")
