"""Run six private arms per round, with a new process for each edit."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from verify import EVENTS, MODES, HERE, cpu_ns, require

ROUNDS = 3


def arm(work, index, mode, cpu):
    os.sched_setaffinity(0, {cpu})
    rows = []
    for event in EVENTS:
        args = ["/usr/bin/time", "-f", "peak %M", sys.executable, "-B", HERE / "verify.py",
                work / event, work / "state", mode, event]
        before, start = cpu_ns(), time.monotonic_ns()
        proc = subprocess.run(args, text=True, capture_output=True)
        elapsed, cost = time.monotonic_ns() - start, cpu_ns() - before
        require(proc.returncode == 0 and re.fullmatch(r"peak \d+\n", proc.stderr),
                f"{index} {mode} {event}: {proc.stderr[-1800:]}")
        row = json.loads(proc.stdout)
        other = cost - sum(row["phases"].values())
        require(other >= 0, "phase accounting error")
        row["phases"]["other"] = other
        row.update(round=index, cpu=cpu, cpu_ns=cost, wall_ns=elapsed,
                   rss_kib=int(proc.stderr.split()[1]))
        rows.append(row)
        print(index, mode, event, cost // 1_000_000, "ms", row["restored"], flush=True)
    return rows


def run(work):
    require(set(range(6)) <= os.sched_getaffinity(0), "need CPUs 0 to 5")
    work.mkdir(parents=True)
    with (work / "trace.jsonl").open("x") as log, ProcessPoolExecutor(max_workers=6) as pool:
        for index in range(ROUNDS):
            jobs = [pool.submit(arm, work / str(index) / mode, index, mode, (i + index) % 6)
                    for i, mode in enumerate(MODES)]
            for job in jobs:
                for row in job.result():
                    print(json.dumps(row, sort_keys=True), file=log, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
