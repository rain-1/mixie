"""Follow-up to separate the single-pass reader from persistent object reuse."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from statistics import median
import sys

from bench import arm, ROUNDS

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


def summarize(rows):
    from validate_trace import validate

    validate(rows, ARMS, CORES)
    summary = {}
    for kind in ("cpu_ns", "wall_ns"):
        def totals(mode):
            return [sum(r[kind] for r in rows if r["round"] == i and r["mode"] == mode)
                    for i in range(ROUNDS)]
        table = {mode: totals(mode) for mode in ARMS}
        summary[kind] = {"totals": table}
        for left, right in (("reader", "a"), ("inc", "reader"), ("inc", "a")):
            pairs = list(zip(table[left], table[right]))
            summary[kind][left + "/" + right] = dict(
                median_ratio=median(x / y for x, y in pairs),
                median_seconds=median((x - y) / 1e9 for x, y in pairs),
                wins=sum(x < y for x, y in pairs))
    return summary


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
