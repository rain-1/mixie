"""Measure the producer7 audit and profile only the named D1 tuning artifacts."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / "live"))
from check import ROOT, digest, emit, measure

MANIFEST = BASE / "corpus/corpus-v1.json"
WORKLOADS = ("self-application", "rolling-proofs")
CLAIMS = ("normalize", "advance", "simulation", "producer-law", "lift-row", "preserve",
          "specialization", "trace-stable", "trace-entry", "successful-specialization")


def producer(work):
    sys.path.insert(0, str(BASE / "checked5"))
    from specialize import setup, CORE, PROJECT, IMPORTS, definitions

    work.mkdir(parents=True)
    source, cache, env = setup(work, definitions() + [(BASE / "producer7/Simulation.antt").read_text()])
    source.write_text(IMPORTS + source.read_text())
    command = [shutil.which("antt"), "check", str(source.parent)]
    emit(kind="producer_input", source_sha256=digest(source), front_sha256=digest(Path(command[0])),
         cache=str(cache), command=command)
    start = time.perf_counter_ns()
    report = subprocess.run(command, env=env, text=True, capture_output=True, check=True)
    elapsed = time.perf_counter_ns() - start
    emit(kind="elaboration", wall_ns=elapsed, stdout=report.stdout, stderr=report.stderr)
    replay_flags = [*CORE[1:], "proved", "-j", "1"]
    claims = tuple(f"{PROJECT}.{name}" for name in CLAIMS)
    replay_flags.extend(value for claim in claims for value in ("--show", claim))
    emit(kind="workload", workload="producer7", flags=replay_flags, inputs={str(cache): digest(cache)})
    return replay_flags, [cache], 5564, claims


def tuning(artifact_map):
    cases = {case["id"]: case["artifact"] for case in json.loads(MANIFEST.read_text())
             if case["id"] in WORKLOADS}
    for name in WORKLOADS:
        case = cases[name]
        inputs = [(ROOT / artifact_map.get(path, path)).resolve() for path in case["inputs"]]
        for path, expected in zip(inputs, case["inputs"].values()):
            if digest(path) != expected:
                raise ValueError(f"Tuning artifact digest changed: {path}")
        flags = list(case["flags"])
        flags[flags.index("--kernel") + 1] = "proved"
        flags[flags.index("-j") + 1] = "1"
        flags.extend(value for claim in case["claims"] for value in ("--show", claim))
        emit(kind="workload", workload=name, flags=flags, paths=list(map(str, inputs)),
             inputs=case["inputs"])
        yield name, (flags, inputs, case["items"], case["claims"])


def run(arms, label, workload, pairs):
    flags, paths, items, claims = workload
    judgments = set()
    counts = {}
    for pair in range(pairs):
        order = list(arms) if pair % 2 == 0 else list(reversed(arms))
        for arm in order:
            sample = measure(arms[arm], flags, paths, label, items, claims)
            if bool(sample["operations"]) != (arm == "profiled"):
                raise ValueError(f"Unexpected probe presence for {arm}")
            judgments.add(sample["judgment_sha256"])
            if len(judgments) != 1:
                raise ValueError(f"{label}: judgment changed")
            calls = {key: value["calls"] for key, value in sample["operations"].items()}
            if counts.setdefault(arm, calls) != calls:
                raise ValueError(f"{label}: call counts changed for {arm}")
            emit(kind="sample", workload=label, pair=pair, arm=arm, **sample)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", choices=("producer7", "phases"), required=True)
    parser.add_argument("--stock", type=Path, default=ROOT / "out/live2/stock")
    parser.add_argument("--profiled", type=Path, required=True)
    parser.add_argument("--producer-dir", type=Path, default=ROOT / "out/profile9/producer7")
    parser.add_argument("--artifact-map", type=Path)
    parser.add_argument("--pairs", type=int, default=2)
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be at least one")
    arms = {"stock_a": args.stock.resolve(), "profiled": args.profiled.resolve(),
            "stock_b": args.stock.resolve()}
    emit(kind="inputs", host=platform.platform(), affinity=sorted(os.sched_getaffinity(0)),
         manifest_sha256=digest(MANIFEST), binaries={name: {
             "path": str(path), "sha256": digest(path)} for name, path in arms.items()})
    if args.experiment == "producer7":
        run(arms, "producer7", producer(args.producer_dir.resolve()), args.pairs)
    else:
        artifact_map = json.loads(args.artifact_map.read_text()) if args.artifact_map else {}
        for label, workload in tuning(artifact_map):
            run(arms, label, workload, args.pairs)


if __name__ == "__main__":
    main()
