"""Measure four private arms, with one new process and full audits per event."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from costs import summarize
from evidence import CPUS, validate
from workload import HERE, MODES, EVENTS, cpu_ns, require


def arm(base, index, mode, cpu):
    os.sched_setaffinity(0, {cpu})
    rows = []
    for event in (("cold",) if mode == "separate" else EVENTS):
        args = ["/usr/bin/time", "-f", "peak %M", sys.executable, "-B",
                HERE / "workload.py", base, mode, event]
        start, before = time.monotonic_ns(), cpu_ns()
        proc = subprocess.run(args, text=True, capture_output=True)
        elapsed, cost = time.monotonic_ns() - start, cpu_ns() - before
        require(proc.returncode == 0 and re.fullmatch(r"peak \d+\n", proc.stderr),
                f"{index} {mode} {event}: {proc.stderr[-1700:]}")
        row = json.loads(proc.stdout)
        row.update(round=index, cpu=cpu, cpu_ns=cost, wall_ns=elapsed,
                   rss_kib=int(proc.stderr.split()[1]))
        rows.append(row)
        print(index, mode, event, cost // 1_000_000, flush=True)
    return rows


def run(work):
    require(set(CPUS) <= os.sched_getaffinity(0), "need CPUs 0,1,2,4")
    work.mkdir(parents=True)
    rows = []
    with (work / "trace.jsonl").open("x") as log, ProcessPoolExecutor(max_workers=4) as pool:
        for index in range(4):
            jobs = [pool.submit(arm, work / str(index) / mode, index, mode,
                                CPUS[(i + index) % len(CPUS)]) for i, mode in enumerate(MODES)]
            for job in jobs:
                for row in job.result():
                    print(json.dumps(row, sort_keys=True), file=log, flush=True)
                    rows.append(row)
    validate(rows, json.loads((HERE / "pins.json").read_text()))
    (work / "summary.json").write_text(json.dumps(summarize(rows), indent=2) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
