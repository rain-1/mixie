"""Rebuild expected object and theorem identities from fresh, independent trees."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from workload import HERE, EVENTS, build, label, fields, digest, require, guard


def build_one(work, mode, event):
    path = work / label(mode, event)
    if event != "cold":
        path.mkdir()
    record, _, _ = build(path, mode, event)
    (path / "reference.json").write_text(json.dumps(record, sort_keys=True) + "\n")
    print(path.name, fields(record)["modules"], fields(record)["items"], flush=True)
    return path.name, record


def combine(graphs):
    separate = graphs["separate"]
    stock = graphs["stock-cold"]
    require(guard.union(separate["files"]) == stock["files"]["joint"] and
            stock["sources"] == separate["sources"], "independent union mismatch")
    require(fields(stock)["modules"] == 177 and fields(stock)["items"] == 11563, "unexpected size")
    for name, result in graphs.items():
        require(result["statements"] == stock["statements"] and result["claims"] == 24,
                f"changed public statements in {name}")
        require(result["law_count"] == (6 if name.startswith("staged-") else 0), "wrong laws")
    return dict(protocol=digest(HERE / "PROTOCOL.md"), graphs=graphs)


def calibrate(work):
    work.mkdir(parents=True)
    pairs = [("separate", "cold")] + [(m, e) for e in EVENTS if e != "restart"
                                      for m in ("a", "staged")]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(build_one, work, m, e) for m, e in pairs]
        graphs = dict(job.result() for job in jobs)
    (work / "pins.json").write_text(json.dumps(combine(graphs), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    calibrate(Path(sys.argv[1]).resolve())
