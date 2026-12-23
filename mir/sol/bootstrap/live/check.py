"""Measure standalone proved-kernel replay on D1 tuning artifacts only."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "corpus"))
from replay import ROOT, digest

PROBE = re.compile(r"^LIVE_PROFILE (\S+) (\d+) (\d+)$")


def emit(**record):
    print(json.dumps(record, sort_keys=True), flush=True)


def measure(binary, flags, paths, workload, expected, claims):
    start = time.perf_counter_ns()
    proc = subprocess.run([binary, *flags, *paths], capture_output=True, text=True, cwd=ROOT)
    elapsed = time.perf_counter_ns() - start
    counts = re.findall(r"^checked: (\d+) items?\b", proc.stdout, re.M)
    if proc.returncode or "passed" not in proc.stdout.splitlines() or len(counts) != 1:
        raise ValueError(f"{workload}: invalid replay: {proc.stdout[-1000:]}\n{proc.stderr[-1000:]}")
    if expected is not None and int(counts[0]) != expected:
        raise ValueError(f"{workload}: expected {expected} checked items, got {counts[0]}")
    for claim in claims:
        if not re.search(rf'^"{re.escape(claim)}"(?: \{{[^}}]*\}})? : [^\n]*\n'
                         r'-- it rests on [^\n]*; axioms: none$', proc.stdout, re.M):
            raise ValueError(f"{workload}: missing axiom-free judgment for {claim}")
    operations = {}
    stderr = []
    for line in proc.stderr.splitlines():
        probe = PROBE.fullmatch(line)
        if probe:
            op, calls, own = probe.groups()
            totals = operations.setdefault(op, {"calls": 0, "own_ns": 0})
            totals["calls"] += int(calls)
            totals["own_ns"] += int(own)
        else:
            stderr.append(line)
    identity = hashlib.sha256((proc.stdout + "\n".join(stderr)).encode()).hexdigest()
    return dict(wall_ns=elapsed, operations=operations, checked_items=int(counts[0]),
                judgment_sha256=identity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "out/live2")
    parser.add_argument("--workload", action="append", help="select tuning artifact workload(s)")
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--artifact-map", type=Path)
    args = parser.parse_args()
    if args.pairs < 2:
        parser.error("--pairs must be at least two")
    manifest = HERE.parent / "corpus/corpus-v1.json"
    workloads = {s["id"]: s["artifact"] for s in json.loads(manifest.read_text()) if "artifact" in s}
    selected = args.workload or ["self-application", "rolling-proofs"]
    if set(selected) - workloads.keys():
        parser.error("unknown tuning artifact workload")
    mapping = json.loads(args.artifact_map.read_text()) if args.artifact_map else {}
    binaries = {name: args.work_dir.resolve() / name for name in ("stock", "profiled")}
    emit(kind="inputs", host=platform.platform(), manifest_sha256=digest(manifest),
         binaries={name: digest(path) for name, path in binaries.items()})

    for workload in selected:
        artifact = workloads[workload]
        flags = list(artifact["flags"])
        flags[flags.index("--kernel") + 1] = "proved"
        flags[flags.index("-j") + 1] = "1"
        flags.extend(value for claim in artifact["claims"] for value in ("--show", claim))
        paths = []
        for path, expected in artifact["inputs"].items():
            source = (ROOT / mapping.get(path, path)).resolve()
            if digest(source) != expected:
                raise ValueError(f"Artifact digest changed: {source}")
            paths.append(source)
        emit(kind="workload", workload=workload, flags=flags, inputs=artifact["inputs"])
        results = []
        for pair in range(args.pairs):
            order = ("stock_a", "stock_b", "profiled") if pair % 2 == 0 else (
                "profiled", "stock_b", "stock_a")
            trial = {}
            for arm in order:
                instrumented = arm == "profiled"
                binary = binaries["profiled" if instrumented else "stock"]
                sample = measure(binary, flags, paths, workload, artifact.get("items"),
                                 artifact["claims"])
                if bool(sample["operations"]) != instrumented:
                    raise ValueError(f"{arm}: unexpected probe presence")
                emit(kind="sample", workload=workload, pair=pair, arm=arm, **sample)
                trial[arm] = sample
            results.append(trial)
        if len({s["judgment_sha256"] for t in results for s in t.values()}) != 1:
            raise ValueError(f"{workload}: replay output changed across arms")
        stock = [t[arm]["wall_ns"] for t in results for arm in ("stock_a", "stock_b")]
        noise = [abs(t["stock_a"]["wall_ns"] - t["stock_b"]["wall_ns"]) for t in results]
        profiled = [t["profiled"] for t in results]
        med = statistics.median
        names = profiled[0]["operations"].keys()
        if any(s["operations"].keys() != names for s in profiled):
            raise ValueError(f"{workload}: probe categories varied")
        emit(kind="summary", workload=workload, stock_median_ns=med(stock),
             stock_range_ns=[min(stock), max(stock)], aa_median_ns=med(noise), aa_max_ns=max(noise),
             profiled_median_ns=med(s["wall_ns"] for s in profiled),
             operations={name: {
                 "calls_range": [min(s["operations"][name]["calls"] for s in profiled),
                                 max(s["operations"][name]["calls"] for s in profiled)],
                 "own_median_ns": med(s["operations"][name]["own_ns"] for s in profiled),
                 "aa_break_even_ns_per_call": max(noise) / med(
                     s["operations"][name]["calls"] for s in profiled),
                 "profiled_wall_share": med(s["operations"][name]["own_ns"] / s["wall_ns"]
                                            for s in profiled),
             } for name in names})


if __name__ == "__main__":
    main()
