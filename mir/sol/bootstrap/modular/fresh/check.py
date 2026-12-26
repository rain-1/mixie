"""Measure fresh production MIR round trips with the frozen RIV-212 policy."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "derive"), str(HERE.parents[1] / "reuse")]
from policy import select, source_graph
from prepare_clients import environment
import crates
from clients import library
from definitions import BASE, TABLE, command, project, require
from measure import sample, summary
from prepare import objects, reviewed, signatures
from store import CLAIMS, cpu_ns, digest, fingerprint

SOURCES = {
    "linked_dep": "linked/fixtures/dependency.rt",
    "linked_client": "linked/fixtures/client.rt",
}
MODES = {"stock": (), "staged": ("Take", "Offsets"), "offsets": ("Offsets",)}
POLICY = {"new": "staged", "proved": "offsets"}


def timed(action):
    start, cpu = time.monotonic_ns(), cpu_ns()
    result = action()
    return result, dict(wall_ns=time.monotonic_ns()-start, cpu_ns=cpu_ns()-cpu)


def audit(cache, kernel, names, log):
    flags = [value for name in names for value in ("--show", name)]
    run = command("/usr/bin/time", "-f", "peak %M", "antt-core", "--kernel", kernel,
                  "--allow-native-ext", "nat", "-j", "1", *flags, cache)
    log.write_text(run.stdout)
    rows = [line for line in run.stdout.splitlines() if line.startswith("-- it rests on ")]
    require(len(rows) == len(names) and all(line.endswith("; axioms: none") for line in rows)
            and run.stdout.rstrip().endswith("passed"), f"incomplete audit: {log}")
    return {"rss_kib": int(run.stderr.split()[1])}


def setup_module(work, generated, kind):
    spec = generated["receipts"]["generated"][kind]
    source = BASE / "derive/results" / f"Fast{kind}.antt"
    require(digest(source) == spec["source"], f"changed {kind} source")
    root = work / f"module-{kind}"
    project(root, "InstrTable")
    imports = list(spec["identity"]["parents"])
    for name in imports:
        parent = TABLE / f"src/{name}.antt"
        require(digest(parent) == spec["identity"]["parents"][name], f"changed {name}")
        shutil.copyfile(parent, root / "src" / parent.name)
    shutil.copyfile(source, root / "src" / source.name)
    (root / "src/Lib.antt").write_text("".join(f"pub mod {n}\n" for n in [*imports, source.stem]))
    command("antt", "check", "-j", "1", root / "src", cache=root / "cache")
    return root / "cache" / f"InstrTable.{source.stem}.oantt"


def client(work, mode, label, modules, source):
    root = work / label
    root.mkdir()
    folder = root / "export"
    folder.mkdir()
    kinds = MODES[mode]
    for kind in kinds:
        name = f"Fast{kind}.antt"
        shutil.copyfile(BASE / "derive/results" / name, folder / name)
    table = library(root / "table", folder if kinds else None)
    proof = root / "proof"
    project(proof, "RoundTrips", table)
    (proof / "src/Lib.antt").write_text(source)
    cache = proof / "cache"
    cache.mkdir()
    stamps = {}
    for kind in kinds:
        obj = modules[kind]
        destination = cache / obj.name
        shutil.copyfile(obj, destination)
        stamps[destination] = destination.stat().st_mtime_ns
    run = command("/usr/bin/time", "-f", "peak %M", "antt", "check", "-j", "1",
                  proof / "src", cache=cache)
    (root / "check.log").write_text(run.stdout)
    for path, stamp in stamps.items():
        require(path.stat().st_mtime_ns == stamp, f"rebuilt {path}")
        require(digest(path) == digest(next(p for p in modules.values() if p.name == path.name)),
                f"changed {path}")
    require(not (cache / "InstrTable.Bind.oantt").exists(), "unexpected pinned proof")
    return proof, int(run.stderr.splitlines()[-1].split()[1])


def main(work):
    require(os.sched_getaffinity(0) == {1}, "run with taskset -c 1")
    require(reviewed(TABLE), "changed table source")
    work.mkdir(parents=True)
    env = fingerprint()
    units = work / "units"
    _, compile_time = timed(lambda: crates.compile_units(
        units, [("core", crates.RATTLE / "rattle/library/core/src/lib.rt"),
                *((name, BASE / path) for name, path in SOURCES.items())]))
    crates.SOURCES = {k: v for k, v in SOURCES.items() if k != "linked_dep"}
    source, inputs = crates.module(units)
    generated = json.loads((BASE / "derive/results/manifest.json").read_text())
    # This is a fixed experiment. Never label an ineligible stock run as a policy run.
    pinned = json.loads((HERE / "results.json").read_text())
    require(inputs == pinned["inputs"], "changed fresh client")
    candidates = {name: (BASE / f"derive/results/Fast{name}.antt").read_bytes()
                  for name in MODES["staged"]}
    current = environment()
    graph = source_graph(TABLE)
    for kernel, mode in POLICY.items():
        choices = select(kernel, experimental=True, graph=graph, environment=current,
                         sources=candidates, effects=dict.fromkeys(candidates, "pure"))
        require(choices == MODES[mode], "unreviewed policy arm, keep stock")
    modules, prep = {}, {}
    for kind in ("Take", "Offsets"):
        modules[kind], prep[kind] = timed(lambda: setup_module(work, generated, kind))
    claims = [f"RoundTrips.check-{name}" for name in crates.SOURCES]
    paths, frontend, signatures_seen, counts = {}, {}, {}, {}
    for label, mode in (("a", "stock"), ("staged", "staged"), ("offsets", "offsets"),
                        ("aa", "stock")):
        (paths[label], rss), setup = timed(lambda: client(work, mode, label, modules, source))
        cache = paths[label] / "cache"
        counts[label] = len(objects(cache))
        require(counts[label] == counts["a"] + len(MODES[mode]), "changed proof graph")
        frontend[label] = {"check_and_link": {**setup, "rss_kib": rss}, "audit": {}}
        laws = [f"InstrTable.Fast{kind}.{law}" for kind in MODES[mode] for law in CLAIMS[kind]]
        for kernel in POLICY:
            log = paths[label] / f"audit-{kernel}.log"
            metrics, timing = timed(lambda: audit(cache, kernel, claims + laws, log))
            frontend[label]["audit"][kernel] = {**timing, **metrics}
            sig = signatures(log, claims)
            require(signatures_seen.setdefault(kernel, sig) == sig, "changed public obligations")
        print(label, counts[label], frontend[label], flush=True)
    require(signatures_seen["new"] == signatures_seen["proved"], "kernels disagree on obligations")

    bad = work / "bad-output"
    project(bad, "RoundTrips", work / "staged/table")
    corrupted = source.replace("encode-unit ≡ ok linked_client", "encode-unit ≡ ok []", 1)
    require(corrupted != source, "mutation missed obligation")
    (bad / "src/Lib.antt").write_text(corrupted)
    result = command("antt", "check", "-j", "1", bad / "src", cache=bad / "cache", status=1)
    require("check-linked_client" in result.stdout + result.stderr and
            "TypeMismatch" in result.stdout + result.stderr, "bad output was not rejected by the target proof")

    rows, verdicts = [], {}
    for index in range(4):
        for kernel in tuple(POLICY)[::1 if index % 2 == 0 else -1]:
            label = POLICY[kernel]
            orders = [("a", label, "aa"), (label, "aa", "a"),
                      ("aa", "a", label), ("aa", label, "a")]
            row = dict(group="fresh", kernel=kernel, index=index, order=orders[index])
            for arm in row["order"]:
                metrics = sample(paths[arm] / "cache", kernel)
                verdict = metrics.pop("output")
                require(verdicts.setdefault((kernel, arm), verdict) == verdict, "unstable replay")
                row[label if arm == label else arm] = metrics
            row["policy"] = row[label]
            rows.append(row)
            print(row, flush=True)
    out = dict(cpu=1, inputs=inputs, tools=env["tools"], library=env["library"],
               module_sources={k: generated["receipts"]["generated"][k]["source"] for k in modules},
               counts=counts, compile=compile_time, module_prebuild=prep, frontend=frontend,
               public_obligations=signatures_seen["new"], bad_output="TypeMismatch at check-linked_client",
               rounds=rows, results=summary(rows, "policy"))
    (work / "results.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    main(parser.parse_args().work.resolve())
