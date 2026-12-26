"""Time the entire cold command and recompute its paired costs offline."""
import json
import os
from pathlib import Path
import resource
from statistics import median
import sys
import time

from joint import ARMS, HERE, command, digest, require

FIELDS = ("cpu_ns", "wall_ns", "rss_kib")


def schedule():
    return [list(ARMS[i:] + ARMS[:i]) for i in range(3)]


def report(rows):
    require(len(rows) == 3, "missing cold round")
    for row, order in zip(rows, schedule()):
        require(row["order"] == order and set(row) == {"order", *ARMS}, "wrong cold schedule")
        for arm in ARMS:
            require(row[arm]["mode"] == ("joint" if arm == "joint" else "separate") and
                    all(type(row[arm][k]) is int and row[arm][k] > 0 for k in FIELDS),
                    "wrong cold observation")
    result = {}
    for field in FIELDS:
        triples = [(r["a"][field], r["aa"][field], r["joint"][field]) for r in rows]
        ratios = [2*j/(a+b) for a,b,j in triples]
        result[field] = dict(separate=median((a+b)/2 for a,b,_ in triples),
                             joint=median(j for _,_,j in triples), paired_ratio=median(ratios),
                             aa_gap=median(2*abs(a-b)/(a+b) for a,b,_ in triples),
                             wins=sum(r < 1 for r in ratios))
    return result


def pins():
    return {f: digest(HERE / f) for f in ("COLD.md", "results.json", "cold.py")}


def elapsed_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((r.ru_utime + r.ru_stime) * 1e9)


def run(work):
    require(os.sched_getaffinity(0) == {1}, "run with taskset -c 1")
    work.mkdir(parents=True)
    rows = []
    for index, order in enumerate(schedule()):
        row = dict(order=order)
        for arm in order:
            flags = [] if arm == "joint" else ["--separate"]
            start, before = time.monotonic_ns(), elapsed_cpu()
            result = command("/usr/bin/time", "-f", "peak %M", sys.executable, "-B",
                             HERE / "cold.py", work / f"{index}-{arm}", *flags)
            cpu_ns, wall_ns = elapsed_cpu() - before, time.monotonic_ns() - start
            require(result.stdout.startswith("PASS 14 original obligations") and
                    result.stderr.startswith("peak "), "unexpected diagnostics")
            row[arm] = dict(mode="separate" if flags else "joint", cpu_ns=cpu_ns, wall_ns=wall_ns,
                            rss_kib=int(result.stderr.split()[1]))
            print(index, arm, row[arm], flush=True)
        rows.append(row)
    data = dict(cpu=1, pins=pins(), rows=rows, results=report(rows))
    (work / "cold.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        data = json.loads((HERE / "cold.json").read_text())
        require(data["cpu"] == 1 and data["pins"] == pins() and
                data["results"] == report(data["rows"]), "cold report changed")
        print("PASS all nine independent cold checks accounted for")
    else:
        run(Path(sys.argv[1]).resolve())
