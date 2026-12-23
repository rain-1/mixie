"""Certify a fresh RIV-33 production run in the current Mixie worktree."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[2]
RATTLE = ROOT.parent / "rattle"
BIN = RATTLE / "antt/target/release"
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
OUT = ROOT / "out/sol/paths-adapter"
BRIDGE = PROJECT / "Verdict.core.antt"
VERDICT = "paths.verdict.mir"
QUOTE = "Quoted-paths_source"
# Reproduced together by the pinned RIV-33 production builds. These identify
# the whole artifact pair. The kernels still check the actual quotation.
BINARY_SHA256 = "a86e7ea080c5481524a47e4f6cfaa6df339f7e76adedf871c088e9bab1d7ab06"
QUOTE_SHA256 = "181232ff706faa245007ade80031685e15361f354cae1755fb76afbf9f6dadfc"
BASE_FLAGS = ("--allow-native-ext", "nat,char,string", "-j", "3")
STOCK_AXIOMS = ("--allow-axioms", "Prim.Axiom.ac,Prim.Axiom.lem")

ADAPTER_CLAIMS = (
    "Shape.recognize",
    "Shape.admitted",
    "Shape.needs-normalization",
    "Execution.executes",
    "Adapter.adapt",
    "Adapter.domain",
    "Adapter.source",
    "Adapter.agreement",
    "Adapter.transport",
    "Checks.bound-edges",
    "Checks.samples",
)
BRIDGE_CLAIMS = (
    "accepted", "certified", "theorem-input", "agrees",
    "rejects-operand", "rejects-storage", "samples",
)
SOURCE_CLAIMS = (
    "Program.theorem",
    "Program.paths_source-is_same",
    f"{QUOTE}.code",
    "Rattle-paths_source-crate-theorems.paths",
    "Rattle-paths_source-contracts.paths-requires-as-written",
    "Rattle-paths_source-contracts.paths-ensures-as-written",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def core(kernel, flags, inputs):
    return [BIN / "antt-core", "--kernel", kernel, *BASE_FLAGS, *flags, *inputs]


def replay(inputs, claims, report, *, stock=False):
    flags = [arg for name in claims for arg in ("--show", name)]
    if stock:
        flags.extend(STOCK_AXIOMS)
    with report.open("w", encoding="utf-8") as log:
        subprocess.run(core("both", flags, inputs), cwd=ROOT, check=True,
                       stdout=log, stderr=subprocess.STDOUT)
    listing = report.read_text(encoding="utf-8")
    require("kernel: new\n" in listing and "kernel: proved\n" in listing,
            f"missing dual-kernel verdict in {report}")
    require(listing.rstrip().endswith("passed"), f"incomplete replay in {report}")
    for name in claims:
        entry = re.search(
            rf'^"{re.escape(name)}"(?: \{{[^}}]*\}})? : [^\n]*\n'
            r'-- it rests on [^\n]*; axioms: none$',
            listing, re.M,
        )
        require(entry, f"missing axiom-free dependency report for {name} in {report}")
    print(f"Both kernels checked {len(claims)} named declarations with no axioms.",
          flush=True)


def refuse_mutation(inputs, work, case):
    claim = f"SolPathsVerdict.rejects-{case}"
    negative = next(section for section in BRIDGE.read_text(encoding="utf-8").split("\n\n")
                    if section.startswith(f'"{claim}" :'))
    attempt = f"SolPathsVerdict.accepts-{case}"
    # Assert acceptance of the same mutated table whose refusal is
    # already checked by both kernels in the positive replay.
    mutated = negative.replace(claim, attempt).replace('"std.Bool.false"', '"std.Bool.true"')
    file = work / f"{case}.core.antt"
    file.write_text(mutated + "\n", encoding="utf-8")
    report = work / f"{case}-refusal.txt"
    with report.open("w", encoding="utf-8") as log:
        verdict = subprocess.run(core("new", STOCK_AXIOMS, [*inputs, file]),
                                 cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    message = report.read_text(encoding="utf-8")
    require(verdict.returncode == 1 and f'in the check of `{attempt}`' in message
            and "BoundaryMismatch" in message, f"expected rejection of {attempt} in {report}")
    print(f"Kernel rejected attempted admission of the {case} mutation.", flush=True)


def check_artifacts(binary, quote):
    for path, digest in ((binary, BINARY_SHA256), (quote, QUOTE_SHA256)):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                f"{path.name} differs from the pinned production artifact pair")


def production_inputs(source):
    require(source.is_relative_to(ROOT / "out/sol/paths-source"),
            "use a production run from this worktree's paths-source driver")
    require(source.name.startswith("production-") and (source / "passed").is_file(),
            f"missing successful production verdict in {source}")
    revisions = (source / "revisions.txt").read_text(encoding="utf-8")
    require(f"Rattle {PIN}\n" in revisions, "Paths verdict was built with a different pin")
    require((source / VERDICT).stat().st_size > 0, "empty binary verdict")
    require(not (source / f"{VERDICT}.axioms").exists(), "verdict has an axiom sidecar")
    caches = [source / f"{name}.cache" for name in ("paths.contracts", "paths.theorem", VERDICT)]
    require((caches[-1] / f"{QUOTE}.oantt").is_file(), "missing original verdict quotation")
    check_artifacts(source / VERDICT, caches[-1] / f"{QUOTE}.oantt")
    return caches, revisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_run", type=Path, help="directory printed by paths-source/check.py")
    source = parser.parse_args().source_run.resolve()
    require(git("-C", RATTLE, "rev-parse", "HEAD") == PIN, "Rattle checkout differs from the pin")
    require(not git("-C", RATTLE, "status", "--porcelain"), "Rattle checkout must be clean")
    caches, revisions = production_inputs(source)

    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="verdict-", dir=OUT))
    print(f"Run directory {work.relative_to(ROOT)}", flush=True)
    cache = work / "adapter-cache"
    info = [f"Adapter Mixie {git('rev-parse', 'HEAD')}",
            f"Production run {source.relative_to(ROOT)}", revisions.rstrip()]
    for path in (source / VERDICT, caches[-1] / f"{QUOTE}.oantt"):
        info.append(f"SHA256 {hashlib.sha256(path.read_bytes()).hexdigest()} {path.name}")
    (work / "revisions.txt").write_text("\n".join(info) + "\n", encoding="utf-8")

    start = time.monotonic()
    subprocess.run([BIN / "antt", "check", "-j", "3", PROJECT / "src"], cwd=ROOT,
                   env=dict(os.environ, ANTT_CACHE_DIR=str(cache)), check=True)
    replay([cache], [f"SolPathsAdapter.{name}" for name in ADAPTER_CLAIMS],
           work / "adapter-kernels.txt")
    inputs = [*caches, cache]
    replay([*inputs, BRIDGE], [*SOURCE_CLAIMS, *(f"SolPathsVerdict.{n}" for n in BRIDGE_CLAIMS)],
           work / "verdict-kernels.txt", stock=True)
    for case in ("operand", "storage"):
        refuse_mutation(inputs, work, case)
    elapsed = time.monotonic() - start
    (work / "passed").write_text(f"{elapsed:.3f} s\n", encoding="utf-8")
    print(f"Completed the production Paths adapter check in {elapsed:.3f} s.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Paths adapter check failed: {error}")
