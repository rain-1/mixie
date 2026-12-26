"""One fresh-process step in the RIV-217/212 development trace."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import artifacts
from planner import choose

HERE = Path(__file__).resolve().parent
DERIVE = HERE.parent / "derive"
sys.path.insert(0, str(DERIVE))
from prepare_clients import codec, environment, offsets, parser, store
from clients import library
from definitions import TABLE, command, project, require
from prepare import BIND, objects, reviewed, signatures
from sites import edit

STEPS = ("cold", "restart", "proof", "offsets", "common")
MODES = ("a", "shared", "aa", "isolated")
SIZES = {"Take": 8, "Offsets": 32}
CLAIMS = BIND + ["InstrTable.Accounting.instruction-count"]
CODEC = ["decode-law", "encode-law"]
PINNED = json.loads((DERIVE / "results/manifest.json").read_text())["receipts"]["generated"]


def edit_source(path, before, after):
    text = path.read_text()
    require(text.count(before) == 1, f"source drift in {path}")
    path.write_text(text.replace(before, after))


def prepare_table(root, event):
    require(reviewed(TABLE), "unreviewed inputs")
    table = library(root / "table")
    stage = STEPS.index(event)
    if stage >= 2:
        edit_source(table / "src/Accounting.antt", "instruction-count = refl", "instruction-count = (refl)")
    if stage >= 3:
        edit_source(table / "src/Checksum.antt", "checksum-state = 10320795882804747133",
                    "checksum-state = 10320795882804747133 + 0")
    if stage >= 4:
        edit_source(table / "src/Bytes.antt", "length [] = 0", "length [] = 0 + 0")
    return table


def identities(table, env):
    graph = {}
    for name, deps in (("Bytes", {}), ("Checksum", {"Bytes": True})):
        digest = store.digest(table / f"src/{name}.antt")
        graph[name] = dict(interface=digest, body=digest, deps=deps)
    for name, dep in (("Take", "Bytes"), ("Offsets", "Checksum")):
        graph[name] = dict(interface=store.key(store.CLAIMS[name]), body=PINNED[name]["source"],
                           deps={dep: True})
    return {name: artifacts.key(name, graph, {"width": width}, env) for name, width in SIZES.items()}


def seed(source, target):
    """Reuse only local elaborator prerequisites, never the temporary probes."""
    target.mkdir(exist_ok=True, parents=True)
    for obj in source.glob("*.oantt"):
        if (obj.name.startswith(("std.", "native.")) or
                obj.name in {"InstrTable.Bytes.oantt", "InstrTable.Checksum.oantt"}):
            if not (target / obj.name).exists():
                shutil.copyfile(obj, target / obj.name)


def generate(root, table, cache, shared, ids, sources, *, direct=False, reducer=None):
    sizes = {k: (DERIVE / f"results/Fast{k}.antt").stat().st_size for k in SIZES}
    kinds = choose(sizes, 5_000)
    require(set(kinds) == set(SIZES), "full pair outside the experiment budget")
    hits = []
    for name in kinds:
        expected = PINNED[name]["source"]
        # Exercise custom reducers on every call, without reading or writing
        # the persistent source store under another implementation's key.
        data = artifacts.load(sources, ids[name], expected) if reducer is None else None
        if data is not None:
            hits.append(name)
        else:
            probe = root / ("probe-" + name)
            if shared and not direct:
                seed(cache, probe / "cache")
            source = (parser(probe, table, 8, direct=direct, reducer=reducer) if name == "Take"
                      else offsets(probe, table, direct=direct, reducer=reducer))
            data = source.encode()
            require(hashlib.sha256(data).hexdigest() == expected, "different generated source")
            if shared and not direct:
                seed(probe / "cache", cache)
            if reducer is None:
                artifacts.publish(sources, ids[name], expected, data)
        (table / f"src/Fast{name}.antt").write_bytes(data)
    for name in ("Wire", "Unit"):
        path = table / f"src/{name}.antt"
        path.write_text(edit(name, path.read_text(), kinds))
    with (table / "src/Lib.antt").open("a") as out:
        for name in kinds:
            print(f"\npub mod Fast{name}", file=out)
    return hits


def check(project_dir, cache, names):
    start = store.cpu_ns()
    run = command("antt", "check", "-j", "1", project_dir / "src", cache=cache)
    (project_dir / "check.log").write_text(run.stdout + run.stderr)
    elapsed = store.cpu_ns() - start
    flags = [value for name in names for value in ("--show", name)]
    kernels = {}
    for kernel in ("new", "proved"):
        start = store.cpu_ns()
        log = project_dir / f"{kernel}.log"
        result = command("antt-core", "--kernel", kernel, "--allow-native-ext", "nat",
                         "-j", "1", *flags, cache)
        duration = store.cpu_ns() - start
        logs = result.stdout.splitlines()
        deps = [line for line in logs if line.startswith("-- it rests on ")]
        require(result.stdout.rstrip().endswith("passed") and len(deps) == len(names)
                and all(line.endswith("; axioms: none") for line in deps), "incomplete audit")
        log.write_text(result.stdout)
        sigs = signatures(log, names)
        kernels[kernel] = dict(cpu_ns=duration, laws=len(deps), signatures=store.key(sigs))
    require(kernels["new"]["signatures"] == kernels["proved"]["signatures"], "signature mismatch")
    return dict(elaboration_ns=elapsed, kernels=kernels, modules=len(objects(cache)),
                graph=store.key(objects(cache)))


def execute(base, mode, event):
    start = store.cpu_ns()
    root = base / event
    root.mkdir(parents=True)
    table = prepare_table(root, event)
    cache = base / "cache"
    hits, ids, checks = [], {}, {}
    names = list(CLAIMS)
    if mode in ("shared", "isolated"):
        ids = identities(table, environment())
        hits = generate(root, table, cache, mode == "shared", ids, base / "sources")
        names.extend(f"InstrTable.Fast{k}.{law}" for k in SIZES for law in store.CLAIMS[k])
        text = codec.source(table)
        if mode == "shared":
            (table / "src/Codec.antt").write_text(text)
            with (table / "src/Lib.antt").open("a") as out:
                print("pub mod Codec", file=out)
            names.extend("InstrTable.Codec." + law for law in CODEC)
        else:
            extra = root / "codec"
            project(extra, "Codec", table)
            (extra / "src/Lib.antt").write_text(text)
    prep = store.cpu_ns() - start
    checks["table"] = check(table, cache, names)
    if mode == "isolated":
        checks["codec"] = check(extra, base / "codec-cache", ["Codec." + law for law in CODEC])
    statements = store.key(signatures(table / "new.log", CLAIMS))
    return dict(mode=mode, event=event, hits=hits, ids=ids, prep_ns=prep,
                checks=checks, statements=statements)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("mode", choices=MODES)
    cli.add_argument("event", choices=STEPS)
    args = cli.parse_args()
    print(json.dumps(execute(args.base.resolve(), args.mode, args.event)))
