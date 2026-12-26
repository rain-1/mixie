"""Measure four incremental arms with a separate store per round and arm."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "incremental"))
from bench import arm
from verify import require

MODES = ("inc", "fast", "ii", "direct")
CORES = (1, 2, 3, 4)
ROUNDS = 4


def run(work):
    require(set(CORES) <= os.sched_getaffinity(0), "need CPUs 1–4")
    work.mkdir(parents=True)
    with (work / "trace.jsonl").open("x") as log, ProcessPoolExecutor(max_workers=4) as pool:
        for index in range(ROUNDS):
            jobs = [pool.submit(arm, work / str(index) / mode, index, mode,
                                CORES[(slot + index) % len(CORES)])
                    for slot, mode in enumerate(MODES)]
            for job in jobs:
                for row in job.result():
                    print(json.dumps(row, sort_keys=True), file=log, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
