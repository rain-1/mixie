"""One exploratory Linux timing run. Keep profiling and instrumentation out."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from run import FIXTURE, check, claim, core, digest, require, round_trip, walk


def benchmark(work, output, rounds):
    require(rounds >= 4 and rounds % 2 == 0, "use an even number of rounds >= 4")
    report = json.loads((work / "report.json").read_text())
    for name in ("stock", "candidate"):
        require(digest(work / name) == report["binaries"][name], f"changed binary: {name}")
    output.mkdir(parents=True)
    source = FIXTURE + "".join(claim(f"case-{i}", f"walk 50000 {i}", walk(50000, i))
                               for i in range(10, 18))
    paths = {"walk": core(output, "probe", source),
             "modules": round_trip(output, "modules", 1024, 2**64 - 17)}
    for path in paths.values():
        check("antt-core", path, kernel="both")
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    result = dict(cpu=cpu, compiler=report["compiler"],
                  binaries={name: digest(work / name) for name in ("stock", "candidate")},
                  runs={key: sample_pairs(work, path, rounds) for key, path in paths.items()})
    (output / "timing.json").write_text(json.dumps(result, indent=2) + "\n")


def sample_pairs(work, path, rounds):
    expected = check(work / "stock", path)

    def time_check(binary):
        start = perf_counter_ns()
        result = check(work / binary, path)
        elapsed = perf_counter_ns() - start
        require((result.stdout, result.stderr) == (expected.stdout, expected.stderr),
                "check or diagnostics changed")
        return elapsed

    for binary in ("candidate", "stock", "candidate"):
        time_check(binary)
    # Reverse both the inter-pair and intra-pair order on odd rounds.
    pairs = {"stock": [], "candidate": []}
    for i in range(rounds):
        for other in (("candidate", "stock") if i % 2 else ("stock", "candidate")):
            order = ("stock", other)
            pair = [time_check(name) for name in (reversed(order) if i % 2 else order)]
            pairs[other].append(pair[::-1] if i % 2 else pair)
    ratios = {name: median(b / a for a, b in samples) for name, samples in pairs.items()}
    print(path.parent.name, "median second/stock wall time", ratios, flush=True)
    return dict(core=digest(path), pairs_ns=pairs, median_second_over_stock=ratios)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rounds", type=int, default=16)
    args = parser.parse_args()
    benchmark(args.work.resolve(), args.output.resolve(), args.rounds)
