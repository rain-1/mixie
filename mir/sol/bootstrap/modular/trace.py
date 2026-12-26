"""Run four counterbalanced private trees, one fresh process per edit."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from step import HERE, MODES, STEPS, require, store

ROUNDS = 4


def arm(work, index, mode, cpu):
    os.sched_setaffinity(0, {cpu})
    rows = []
    base = work / str(index) / mode
    for event in STEPS:
        start, wall = store.cpu_ns(), time.monotonic_ns()
        cmd = ["/usr/bin/time", "-f", "peak %M", sys.executable, "-B", HERE / "step.py",
               base, mode, event]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        elapsed, cost = time.monotonic_ns()-wall, store.cpu_ns()-start
        require(proc.returncode == 0 and proc.stderr.startswith("peak "),
                f"{index} {mode} {event}: {proc.stderr[-1800:]}")
        row = json.loads(proc.stdout)
        row.update(round=index, cpu=cpu, cpu_ns=cost, wall_ns=elapsed,
                   rss_kib=int(proc.stderr.split()[1]))
        rows.append(row)
        print(index, mode, event, cost // 1_000_000, flush=True)
    return rows


def trace(work, output):
    cpus = sorted(os.sched_getaffinity(0))[:len(MODES)]
    require(len(cpus) == len(MODES), "assign four CPUs")
    work.mkdir(parents=True)
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open("x") as log, ProcessPoolExecutor(max_workers=4) as pool:
        for index in range(ROUNDS):
            jobs = [pool.submit(arm, work, index, mode, cpus[(i+index) % len(cpus)])
                    for i, mode in enumerate(MODES)]
            for job in jobs:
                for row in job.result():
                    print(json.dumps(row, sort_keys=True), file=log, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    trace(args.work.resolve(), args.output.resolve())
