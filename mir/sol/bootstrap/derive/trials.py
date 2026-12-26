"""Measure the two matched families of generated and hand-directed proof replays."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import shutil

from prepare_clients import environment, store
from definitions import TABLE, require
from measure import GROUPS, KERNELS, sample
from prepare import objects, reviewed

ROUNDS = 8
LABELS = ["a", "hand", "generated", "aa"]


def order(index):
    start = index // 2
    labels = LABELS[start:] + LABELS[:start]
    return labels[::-1] if index % 2 else labels


def run(root, dest, kernel, cpu):
    os.sched_setaffinity(0, {cpu})
    verdicts = {}
    with (dest / f"{kernel}.jsonl").open("x") as log:
        for index in range(ROUNDS):
            step = 1 if (index + KERNELS.index(kernel)) % 2 == 0 else -1
            for group in GROUPS[::step]:
                row = dict(index=index, kernel=kernel, group=group, order=order(index))
                for label in row["order"]:
                    mode = "stock" if label in ("a", "aa") else label
                    name = f"{group}-{mode}"
                    row[label] = sample(root / name / "cache", kernel)
                    verdict = row[label]["output"]
                    require(verdicts.setdefault(name, verdict) == verdict, "unstable verdict")
                print(json.dumps(row), file=log, flush=True)
                print(kernel, group, index, *(row[v]["cpu_ns"]//1_000_000 for v in LABELS),
                      flush=True)


def validate(root, manifest):
    require(reviewed(TABLE), "changed source")
    for mode in ("stock", "hand", "generated"):
        receipts = manifest["receipts"][mode]
        expected = [] if mode == "stock" else ["Offsets", "Take"]
        require(sorted(receipts) == expected, "wrong variant set")
        env = environment() if mode == "generated" else store.fingerprint()
        for kind, receipt in receipts.items():
            spec = store.identity(kind, 8 if kind == "Take" else 32, env)
            entry = root / mode / store.key(spec)
            require(store.verify(entry, spec) == receipt, "changed build")
        for group in GROUPS:
            name = f"{group}-{mode}"
            client = manifest["clients"][name]
            cache = objects(root / name / "cache")
            stock = manifest["clients"][group + "-stock"]
            require(store.key(cache) == client["objects"] and
                    stock["statements"] == client["statements"] and
                    len(cache) == stock["modules"] + len(expected), "changed proof graph")
            for kind, receipt in receipts.items():
                require(cache[f"InstrTable.Fast{kind}.oantt"] == receipt["object"],
                        "different residual object")


def benchmark(root, dest):
    manifest = json.loads((root / "manifest.json").read_text())
    validate(root, manifest)
    cpus = sorted(os.sched_getaffinity(0))
    require(len(cpus) >= 2, "assign two distinct CPUs")
    jobs = dict(zip(KERNELS, cpus))
    dest.mkdir(parents=True)
    shutil.copyfile(root / "manifest.json", dest / "manifest.json")
    for module in (root / "export-generated").glob("Fast*.antt"):
        shutil.copyfile(module, dest / module.name)
    with ProcessPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, root, dest, k, cpu) for k, cpu in jobs.items()]
        for future in futures:
            future.result()
    validate(root, manifest)
    report = dict(cpus=jobs, rounds=ROUNDS, manifest=store.key(manifest))
    (dest / "run.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    benchmark(args.work.resolve(), args.output.resolve())
