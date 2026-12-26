"""Verify current proof sources with a private cache and reusable reviewed objects."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import verify as v
import impact
from prepare import objects

BASE = v.HERE.parents[1]


def snapshot(source, work):
    layout = json.loads((v.HERE / "layout.json").read_text())
    projects = {name: work / "projects" / name for name in v.PROJECTS}
    for name, project in projects.items():
        incoming = source / name
        before = impact.source_key(incoming)
        config = impact.read_config(incoming / "antt-project.json")
        v.require(config == impact.read_config(BASE / name / "antt-project.json"),
                  f"unexpected project configuration at {name}")
        config["mounts"] = {
            label: v.MOUNTS[label] if label in v.MOUNTS else str(projects[label.lower()])
            for label in config["mounts"]
        }
        shutil.copytree(incoming / "src", project / "src", symlinks=True)
        (project / "antt-project.json").write_text(json.dumps(config))
        v.require(impact.source_key(project) == before, f"source changed while copying {name}")
        files = sorted(p.relative_to(project / "src").as_posix()
                       for p in (project / "src").rglob("*.antt"))
        v.require(files == layout[name], f"module layout changed in {name}")
    return projects


def run(source, work, store):
    work.mkdir(parents=True)
    identity = v.toolchain.verify(v.MOUNTS)
    state = store / identity / "objects"
    projects = snapshot(source, work)
    sources = {n: impact.source_key(p) for n, p in projects.items()}
    manifest = json.loads((v.scale.HERE / "pins.json").read_text())
    v.require(manifest["protocol"] == v.digest(v.scale.HERE / "PROTOCOL.md"), "protocol drift")
    stock = {label: r for label, r in manifest["graphs"].items() if label.startswith("stock-")}
    # An unreviewed tree is never allowed to supply a cache receipt for its own objects.
    label = next((name for name, pin in stock.items() if pin["sources"] == sources), "stock-cold")
    expected = stock[label]
    dirty = impact.affected(projects, expected["sources"])
    pinned = expected["files"]["joint"]
    trusted = {n: h for n, h in pinned.items()
               if v.schedule.OWNERS.get(n.split(".", 1)[0]) not in dirty}
    cache = work / "cache"
    hits = v.cas.restore(state, cache, trusted)
    selected = v.schedule.plan(pinned, hits)
    v.require(set(dirty) <= set(selected), "incomplete invalidation")
    for name in selected:
        result = v.command("antt", "check", "-j", "1", projects[name] / "src", cache=cache)
        (work / f"{name}.log").write_text(result.stdout + result.stderr)
    files = objects(cache)
    v.require(files.keys() == pinned.keys(), "changed compiled module set")
    v.require(all(files[n] == h for n, h in trusted.items()), "unaffected object changed")
    times = dict.fromkeys(v.PHASES, 0)
    record = v.proof(cache, work / "joint-audit.log", files, False, True, times)
    for name in ("claims", "statements", "laws", "law_count"):
        v.require(record[name] == expected[name], f"changed public contract: {name}")
    if not dirty:
        v.require(record["counts"] == expected["counts"], "changed item count")
    for name, project in projects.items():
        v.require(impact.source_key(source / name) == sources[name] == impact.source_key(project),
                  f"source changed during verification: {name}")
        v.require(impact.read_config(source / name / "antt-project.json") ==
                  impact.read_config(BASE / name / "antt-project.json"), "configuration drift")
    # Only independently pinned, unmodified bytes can enter persistent storage.
    skip = set(hits) | (files.keys() - trusted.keys())
    v.cas.publish(state, cache, files, restored=skip)
    return dict(identity=identity, reference=label, affected=dirty, roots=selected,
                restored=len(hits), modules=len(files), items=record["counts"]["joint"],
                statements=record["statements"], objects=v.key(files), claims=record["claims"],
                kernels=["new", "proved"], sources=v.key(sources))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sources", type=Path, default=BASE)
    cli.add_argument("--store", type=Path, required=True)
    cli.add_argument("--work", type=Path, help="new directory in which to retain the audit")
    args = cli.parse_args()
    if args.work:
        print(json.dumps(run(args.sources.resolve(), args.work.resolve(), args.store.resolve())))
    else:
        with tempfile.TemporaryDirectory(prefix="antt-joint-") as temp:
            print(json.dumps(run(args.sources.resolve(), Path(temp) / "build", args.store.resolve())))
