#!/usr/bin/env python3
"""Run the memory of record against `Machine`.

The cases are those of `../mirsem`: real functions of the pinned producer
(slices, `from_mut`, ranged indexing, the specializer itself) and its
synthetic programs, now executed over `Heap.Model.heap-memory` instead of the
test model `MirSem.Reference`. To these it adds programs that run into each
memory fault. AnTT must compute `Machine`'s outcome, every memory cell, the
(function, pc) trace and the exact budget by `refl`, and both stock kernels
replay the result.

    python3 -B executions.py [--work DIR]
"""
import argparse
from pathlib import Path
import re
import sys
import tempfile
import time

from project import MIRSEM, antt, antt_core, audited, make_project

sys.path.append(str(MIRSEM))
import differential as base  # noqa: E402
import edges  # noqa: E402
import model  # noqa: E402
from model import machine  # noqa: E402

from faults import fault_modules  # noqa: E402


def retarget(text):
    """Point a module generated for `MirSem.Reference` at the memory of record."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if not line.startswith("from MirSem.Reference use "):
            continue
        names = [n.strip() for n in line.split(" use ", 1)[1].split(",")]
        ours = {"Ptr": "Heap.Model use Ptr", "Heap": "Heap.Model use Mem",
                "reference": "Heap.Model use heap-memory", "ptr": "Heap.Observe use ptr",
                "cell": "Heap.Observe use cell", "heap": "Heap.Observe use heap",
                "observe": "Heap.Observe use observe"}
        moved = [f"from {ours[n]}" for n in names if n in ours]
        kept = [n for n in names if n not in ours]
        if kept:
            moved.append(f"from MirSem.Reference use {', '.join(kept)}")
        lines[i] = "\n".join(moved)
    text = "\n".join(lines)
    for old, new in (("execute reference ", "execute heap-memory "),
                     ("trace reference ", "trace heap-memory "),
                     ("Config Ptr Heap", "Config Ptr Mem")):
        text = text.replace(old, new)
    code = [l for l in text.split("\n") if not l.startswith(("from ", "--"))]
    if any(re.search(r"(?<![\w-])reference(?![\w-])", l) for l in code):
        sys.exit("FAIL a generated module still runs the test model")
    if "heap-memory" not in text:
        sys.exit("FAIL a generated module does not run the memory of record")
    return text


def producer_modules():
    modules, report = base.generate(base.cases())
    steps = sum(r[2] for r in report)
    return ({f"Producer_{n[5:]}": sound(retarget(t), ns) for n, (t, ns) in modules.items()},
            len(report), steps)


def sound(text, names):
    """Also claim that the run's initial memory satisfies the statics invariant."""
    found = re.findall(r"^state-[\w-]+ = start .* \((heap .*)\)$", text, re.M)
    if len(found) != 1:
        sys.exit("FAIL cannot find the initial memory of a producer case")
    lines = text.split("\n")
    first = next(i for i, line in enumerate(lines) if line.startswith("from "))
    lines.insert(first, "from Heap.Steps use sound-check")
    claim = (f"\npub statics-sound : sound-check ({found[0]}) ≡ true\n"
             "statics-sound = refl\n")
    return "\n".join(lines) + claim, names + ["statics-sound"]


def synthetic_modules():
    modules, report = edges.program_modules()
    return ({n: (retarget(t), ns) for n, (t, ns) in modules.items()},
            len(report))


def check(modules, work):
    project = make_project(work / "cases", {name: text for name, (text, _) in modules.items()})
    cache = work / "cache"
    build = antt(project, cache)
    summary = [l for l in build.stdout.splitlines() if "checked together" in l]
    if build.returncode or "warning:" in build.stdout or not summary or " 0 not," not in summary[0]:
        sys.exit(build.stdout[-6000:] + "\nFAIL antt check of the differential")
    names = [f"Cases.{module}.{n}" for module, (_, ns) in modules.items() for n in ns]
    report = antt_core(cache, names)
    if not audited(report, len(names)):
        sys.exit(report.stdout[-6000:] + "\nFAIL antt-core replay of the differential")
    return summary[0], report, names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work")
    options = parser.parse_args()
    started = time.time()
    producer, runs, steps = producer_modules()
    synthetic, programs = synthetic_modules()
    faults, fault_report = fault_modules()
    for name, fuel, outcome in fault_report:
        print(f"  {name:28} {fuel:3} steps  {outcome}")
    modules = {**producer, **synthetic, **{n: (retarget(t), ns) for n, (t, ns) in faults.items()}}
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(options.work) if options.work else Path(scratch)
        summary, replay, names = check(modules, work)
    print(summary)
    for line in replay.stdout.splitlines():
        if line.startswith(("checked:", "native extensions")):
            print(line)
    print(f"PASS over the memory of record: {runs} runs of real producer functions "
          f"({steps} instructions), {programs} synthetic programs and {len(fault_report)} memory "
          f"programs agree with Machine; {len(names)} claims in both kernels, axioms: none "
          f"({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
