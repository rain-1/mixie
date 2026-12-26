"""Reproduce the fixed expanded proof replay or check the committed observations."""
from itertools import permutations
import json
import os
from pathlib import Path
import sys

from expand import HERE, checked_inputs, client
import codec
from definitions import require
from measure import sample, summary
from prepare import objects
from store import digest, key

ARMS = ("a", "aa", "staged")
KERNELS = ("new", "proved")


def schedule():
    for index, order in enumerate(permutations(ARMS)):
        for kernel in KERNELS[::1 if index % 2 == 0 else -1]:
            yield dict(group="four", index=index, kernel=kernel, order=list(order))


def verify(data):
    require(data["cpu"] == 1 and data["protocol"] == digest(HERE / "PROTOCOL.md"),
            "unexpected schedule")
    pins = json.loads((HERE / "expanded.json").read_text())
    require(data["proofs"] == pins and pins["diagnosis"] == digest(HERE / "diagnosis.json"),
            "different experiment")
    rows = data["rows"]
    require(len(rows) == 12, "incomplete sample")
    seen = {}
    for plan, row in zip(schedule(), rows):
        require(set(row) == set(plan) | set(ARMS) and all(row[k] == v for k, v in plan.items()),
                "wrong sequence")
        for arm in ARMS:
            result = row[arm]
            require(result["arm"] == arm and result["kernel"] == plan["kernel"]
                    and result["index"] == plan["index"], "mislabelled sample")
            for k in ("cpu_ns", "wall_ns", "rss_kib"):
                require(type(result[k]) is int and result[k] > 0, "invalid observation")
            for k, group in (("output", (arm, plan["kernel"])), ("objects", arm)):
                value = result[k]
                require(len(value) == 64 and all(c in "0123456789abcdef" for c in value) and
                        seen.setdefault(group, value) == value, "replay evidence changed")
    require(summary(rows, "staged") == data["results"], "report drift")
    print("PASS 36 paired kernel runs and recomputed summary")


def run(work):
    require(os.sched_getaffinity(0) == {1}, "run with taskset -c 1")
    source, proofs = checked_inputs(work)
    pins = json.loads((HERE / "expanded.json").read_text())
    caches = {}
    for arm in ARMS:
        mode = "staged" if arm == "staged" else "reference"
        proofs[mode] = client(work / arm, source, arm == "staged")
        require(proofs[mode] == pins[mode], f"changed {arm} proof")
        caches[arm] = work / arm / "proof/cache"
    codec.check(work / "codec", work / "staged/table", [], None)
    proofs["open_laws"] = ["Codec.decode-law", "Codec.encode-law"]
    # The negative tests belong to the separately checked RIV-219 manifest.
    require(proofs == {k: v for k, v in pins.items() if k not in ("false_result", "missing_tag")},
            "changed coverage evidence")
    hashes = {arm: key(objects(cache)) for arm, cache in caches.items()}
    rows = []
    for row in schedule():
        for arm in row["order"]:
            result = sample(caches[arm], row["kernel"])
            row[arm] = dict(result, arm=arm, kernel=row["kernel"], index=row["index"],
                            objects=hashes[arm])
        rows.append(row)
        print(row["index"], row["kernel"], [row[k]["cpu_ns"] for k in ARMS], flush=True)
    require(hashes == {arm: key(objects(cache)) for arm, cache in caches.items()},
            "object change during replay")
    data = dict(cpu=1, protocol=digest(HERE / "PROTOCOL.md"), proofs=pins,
                rows=rows, results=summary(rows, "staged"))
    verify(data)
    (work / "paired.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify(json.loads((HERE / "paired.json").read_text()))
    else:
        run(Path(sys.argv[1]).resolve())
