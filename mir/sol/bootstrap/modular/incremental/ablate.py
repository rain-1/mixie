"""Follow-up to separate the single-pass reader from persistent object reuse."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from statistics import median
import sys

from bench import arm, ROUNDS
from verify import EVENTS, require, scale, PROJECTS, toolchain, schedule

ARMS = ("a", "reader", "inc")
CORES = (1, 4, 5)


def run(work):
    work.mkdir(parents=True)
    with (work / "trace.jsonl").open("x") as log, ProcessPoolExecutor(max_workers=3) as pool:
        for i in range(ROUNDS):
            jobs = [pool.submit(arm, work / str(i) / mode, i, mode, CORES[(slot + i) % 3])
                    for slot, mode in enumerate(ARMS)]
            for job in jobs:
                for row in job.result():
                    print(json.dumps(row, sort_keys=True), file=log, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
