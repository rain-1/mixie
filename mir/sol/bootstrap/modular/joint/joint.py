"""Measure whether sharing common inputs saves time in two full stock checks."""
from itertools import permutations
import json
import os
from pathlib import Path
import re
import resource
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "coverage"), str(HERE.parent)]
from expand import checked_inputs, client, NAMES
from definitions import BASE, command, require
from measure import summary
from prepare import objects, signatures
from store import audit, digest, key
from replication.run import CLAIMS, PROJECT, IMPORTS, setup, definitions, sha

FIRST = [PROJECT + "." + claim for claim in CLAIMS]
ARMS = ("a", "aa", "joint")
KERNELS = ("new", "proved")
MODULES = {"producer": 48, "four": 43, "common": 36, "joint": 55}


def merge(destination, left, right, *, common=False):
    """Snapshot each object once. Check all overlaps before writing any file."""
    a, b = [{p.name: p.read_bytes() for p in root.glob("*.oantt")} for root in (left, right)]
    shared = a.keys() & b.keys()
    for name in sorted(shared):
        require(a[name] == b[name], f"conflicting module {name}")
    files = {name: a[name] for name in shared} if common else a | b
    destination.mkdir()
    for name, data in files.items():
        (destination / name).write_bytes(data)
    return len(files)


def conflict(work, caches):
    name = min(set(objects(caches[0])) & set(objects(caches[1])))
    bad = work / "conflict"
    bad.mkdir()
    (bad / name).write_bytes((caches[1] / name).read_bytes() + b"x")
    try:
        merge(work / "refused", caches[0], bad)
    except ValueError as exc:
        require(str(exc) == f"conflicting module {name}" and not (work / "refused").exists(),
                "unexpected conflict handling")
        return name
    raise ValueError("accepted conflicting module")


def items(text, modules):
    checked = re.findall(r"(\d+) modules checked; not checked: 0 files with statements alone, "
                         r"0 second files with the same items", text)
    n = re.findall(r"^checked: (\d+) items$", text, re.M)
    require(checked and all(int(v) == modules for v in checked) and len(n) == 1
            and text.rstrip().endswith("passed"), "incomplete replay")
    return int(n[0])


def prepare(work):
    work.mkdir(parents=True)
    producer = work / "producer"
    producer.mkdir()
    text = (BASE / "producer7/Simulation.antt").read_text()
    source, cache, _ = setup(producer, definitions() + [text])
    source.write_text(IMPORTS + source.read_text())
    prior = json.loads((HERE.parent / "lookup/reads.json").read_text())["producer"]
    require(sha(source.read_bytes()) == prior["source"] and FIRST == prior["claims"], "producer drift")
    command("antt", "check", "-j", "1", source.parent, cache=cache)
    four, _ = checked_inputs(work / "inputs")
    result = client(work / "four", four, False)
    pins = json.loads((HERE.parent / "coverage/expanded.json").read_text())
    require(result == pins["reference"], "unexpected expanded codec")
    caches = {"producer": cache, "four": work / "four/proof/cache"}
    paths = list(caches.values())
    rejected = conflict(work, paths)
    for name in ("joint", "common"):
        caches[name] = work / name
        merge(caches[name], *paths, common=(name == "common"))
    data, claims = {}, {}
    for name, names in (("producer", FIRST), ("four", NAMES), ("joint", FIRST + NAMES), ("common", [])):
        log = work / (name + ".log")
        audit(caches[name], names, log)
        claims[name] = signatures(log, names)
        files = objects(caches[name])
        require(len(files) == MODULES[name], "unexpected module count")
        data[name] = dict(modules=len(files), items=items(log.read_text(), len(files)),
                          objects=key(files), statements=key(claims[name]))
    require(claims["producer"] | claims["four"] == claims["joint"], "different public claims")
    require(data["producer"]["items"] + data["four"]["items"] ==
            data["joint"]["items"] + data["common"]["items"], "inconsistent overlap")
    return caches, dict(graphs=data, conflict=rejected, protocol=digest(HERE / "PROTOCOL.md"),
                        claims=FIRST + NAMES, cpu=1)


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns() + round((usage.ru_utime + usage.ru_stime) * 1e9)


def measure(work, caches, data, kernel, order, joint):
    start, before = time.monotonic_ns(), cpu()
    peaks = []
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        if joint:
            dest = Path(tmp) / "union"
            require(merge(dest, caches["producer"], caches["four"]) == MODULES["joint"],
                    "changed module count")
            jobs = [("joint", dest)]
        else:
            jobs = [(name, caches[name]) for name in order]
        for name, path in jobs:
            check = command("/usr/bin/time", "-f", "peak %M", "antt-core", "--kernel", kernel,
                            "--allow-native-ext", "nat", "-j", "1", path)
            require(items(check.stdout, MODULES[name]) == data[name]["items"] and
                    re.fullmatch(r"peak \d+\n", check.stderr), "changed item count or diagnostics")
            peaks.append(int(check.stderr.split()[1]))
    return dict(cpu_ns=cpu() - before, wall_ns=time.monotonic_ns() - start, rss_kib=max(peaks),
                jobs=[name for name, _ in jobs])


def schedule():
    for index, order in enumerate(permutations(ARMS)):
        direction = 1 if index % 2 == 0 else -1
        for kernel in KERNELS[::direction]:
            yield dict(group="joint", index=index, kernel=kernel, order=list(order),
                       sequential=["producer", "four"][::direction])


def run(work):
    require(os.sched_getaffinity(0) == {1}, "run with taskset -c 1")
    caches, record = prepare(work)
    rows = []
    for row in schedule():
        for arm in row["order"]:
            row[arm] = measure(work, caches, record["graphs"], row["kernel"], row["sequential"],
                               arm == "joint")
        print(row["index"], row["kernel"], [row[k]["cpu_ns"] for k in ARMS], flush=True)
        rows.append(row)
    for name, path in caches.items():
        require(key(objects(path)) == record["graphs"][name]["objects"], "objects changed")
    record.update(rows=rows, results=summary(rows, "joint"))
    (work / "results.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
