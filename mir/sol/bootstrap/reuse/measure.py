"""Measure whole proof replays, with no patched checker or trusted cache verdict."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
from statistics import median
import time

from definitions import command, require
from prepare import objects
from store import fingerprint, key

MODES = ("take", "offsets", "staged")
GROUPS = ("table", "theorem")
KERNELS = ("new", "proved")


def sample(cache, kernel):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic_ns()
    run = command("/usr/bin/time", "-f", "peak %M", "antt-core", "--kernel", kernel,
                  "--allow-native-ext", "nat", "-j", "1", cache)
    wall = time.monotonic_ns() - start
    end = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = end.ru_utime + end.ru_stime - before.ru_utime - before.ru_stime
    require(run.stdout.rstrip().endswith("passed") and run.stderr.startswith("peak "),
            "unexpected diagnostics")
    return dict(wall_ns=wall, cpu_ns=round(cpu*1e9), rss_kib=int(run.stderr.split()[1]),
                output=sha256(run.stdout.replace(str(cache), "CACHE").encode()).hexdigest())


def summary(rows, mode):
    results = {}
    for group in sorted({r["group"] for r in rows}):
        for kernel in KERNELS:
            trials = [r for r in rows if (r["group"], r["kernel"]) == (group, kernel)]
            out = {}
            for field in ("wall_ns", "cpu_ns", "rss_kib"):
                triples = [(r["a"][field], r[mode][field], r["aa"][field]) for r in trials]
                ratios = [2*b/(a+c) for a,b,c in triples]
                out[field] = dict(stock=median((a+c)/2 for a,_,c in triples),
                                  staged=median(b for _,b,_ in triples),
                                  paired_ratio=median(ratios),
                                  paired_gain=median((a+c)/2-b for a,b,c in triples),
                                  aa_gap=median(2*abs(a-c)/(a+c) for a,_,c in triples),
                                  wins=sum(r < 1 for r in ratios))
            results[f"{group}-{kernel}"] = out
    return results


def order(j):
    labels = ["a", "take", "staged", "aa", "offsets"]
    if j % 2:
        labels.reverse()
    k = (j//2) % len(labels)
    return labels[k:] + labels[:k]


def series(root, kernel, output, rounds, cpu, groups):
    os.sched_setaffinity(0, {cpu})
    rows = []
    observed = {}
    for j in range(rounds):
        for group in groups[::1 if (j + KERNELS.index(kernel)) % 2 == 0 else -1]:
            row = dict(group=group, kernel=kernel, index=j, order=order(j))
            for label in row["order"]:
                mode = "stock" if label in ("a", "aa") else label
                result = sample(root/f"{group}-{mode}"/"cache", kernel)
                tag = f"{group}-{mode}-{kernel}"
                verdict = result.pop("output")
                require(observed.setdefault(tag, verdict) == verdict, "unstable replay")
                row[label] = result
            rows.append(row)
            print(group, kernel, j, *(row[v]["cpu_ns"]//1_000_000 for v in ("a", *MODES, "aa")),
                  flush=True)
            with (output/f"{kernel}.jsonl").open("a") as f:
                print(json.dumps(row), file=f)
    return rows, observed


def benchmark(root, output, rounds, parallel):
    require(rounds >= 10 and rounds % 10 == 0, "use a multiple of ten balanced rounds")
    cpus = sorted(os.sched_getaffinity(0))
    require(not parallel or len(cpus) >= 2, "need two CPUs for parallel timing")
    manifest = json.loads((root/"manifest.json").read_text())
    env = fingerprint()
    for data in manifest["receipts"].values():
        require(data["identity"]["env"] == env, "different toolchain")
    for name, info in manifest["clients"].items():
        require(key(objects(root/name/"cache")) == info["objects"], "changed proof cache")
    groups = ("crates",) if "inputs" in manifest else GROUPS
    output.mkdir(parents=True)
    jobs = {k: cpus[i if parallel else 0] for i, k in enumerate(KERNELS)}
    rows = []
    observed = {}
    with ProcessPoolExecutor(max_workers=2 if parallel else 1) as pool:
        futures = [pool.submit(series, root, kernel, output, rounds, cpu, groups)
                   for kernel, cpu in jobs.items()]
        for future in futures:
            samples, digests = future.result()
            rows.extend(samples)
            observed.update(digests)
    results = {m: summary(rows, m) for m in MODES}
    report = dict(rounds=rounds, cpus=jobs, manifest=key(manifest), observed=observed, results=results)
    (output/"summary.json").write_text(json.dumps(report, indent=2)+"\n")
    for name, result in results["staged"].items():
        print(name, result["cpu_ns"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rounds", default=10, type=int)
    parser.add_argument("--parallel", action="store_true", help="one pinned CPU per kernel")
    args = parser.parse_args()
    benchmark(args.work.resolve(), args.output.resolve(), args.rounds, args.parallel)
