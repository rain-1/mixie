"""Reconstruct a joint proof from current, independently pinned inputs."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale"), str(HERE.parents[1])]
import workload as scale
from workload import (PROJECTS, NAMES, EVENTS, stage, roots, deep, guard, signatures,
                      require, key, digest, audit, command, cpu_ns)
from definitions import MOUNTS
import cas
import schedule
import reporting
import toolchain

MODES = ("a", "staged", "aa", "inc", "fast", "ii")
PHASES = ("identity", "restore", "prepare", "projects", "elaborate", "guard",
          "audit", "report", "publish")


@contextmanager
def charge(times, name):
    start = cpu_ns()
    try:
        yield
    finally:
        times[name] += cpu_ns() - start


def proof(cache, log, files, staged, single_pass, times):
    """No fallback after any checker error, even on an exact object hit."""
    laws = list(stage.LAWS) if staged else []
    with charge(times, "guard"):
        guard.check(cache, files)
    with charge(times, "audit"):
        audit(cache, NAMES + laws, log)
    with charge(times, "guard"):
        guard.check(cache, files)
    with charge(times, "report"):
        if single_pass:
            public, extra, count = reporting.read(log, NAMES, laws, len(files))
        else:
            text = log.read_text()
            count = scale.items(text, len(files))
            public = signatures(log, NAMES)
            extra = signatures(log, laws)
        require(set(public) == set(NAMES) and len(public) == 24, "missing public claims")
        return {"statements": key(public), "laws": key(extra), "claims": len(public),
                "law_count": len(extra), "counts": {"joint": count}}


def execute(work, store, mode, event, *, reducer=None):
    require(reducer is None or mode == "direct", "custom reducer needs direct recognition")
    require(mode in (*MODES, "reader", "direct") and event in EVENTS, "unknown arm or edit")
    times = dict.fromkeys(PHASES, 0)
    incremental = mode in ("inc", "ii", "fast", "direct")
    staged = mode in ("staged", "fast", "direct")
    work.mkdir(parents=True)
    with charge(times, "identity"):
        manifest = json.loads((scale.HERE / "pins.json").read_text())
        require(manifest["protocol"] == digest(scale.HERE / "PROTOCOL.md"), "protocol drift")
        expected = manifest["graphs"][scale.label("staged" if staged else "a", event)]
        files = expected["files"]["joint"]
        identity = toolchain.verify(MOUNTS) if incremental else None
        # The incremental source key reuses the already validated library and tool identity.
        env = None
        if staged and incremental:
            generation = {d + "/" + p.name: digest(p) for d in ("derive", "reuse")
                          for p in (HERE.parents[1] / d).iterdir() if p.suffix in (".py", ".in") and not p.name.startswith("test_")}
            env = dict(toolchain=identity, generators=generation, driver=digest(HERE.parent / "step.py"),
                       stage=digest(scale.HERE / "stage.py"))
        state = store / identity if incremental else store
    cache = work / "cache" if incremental else state / "cache"
    restored, checked = [], list(PROJECTS)
    if incremental:
        with charge(times, "restore"):
            restored = cas.restore(state / "objects", cache, files)
            checked = schedule.plan(files, restored)
    with charge(times, "prepare"):
        table, hits = stage.prepare(work, cache, state / "sources", event, staged,
                                    environment=env, direct=mode == "direct", reducer=reducer)
    with charge(times, "projects"):
        projects = roots.prepare(work / "clients")
        projects["instrtable"] = table
        projects.update(deep.prepare(work / "clients", table))
        sources = {name: deep.source_key(p) for name, p in projects.items()}
        require(tuple(projects) == PROJECTS and sources == expected["sources"], "unreviewed inputs")
    with charge(times, "elaborate"):
        for name in checked:
            result = command("antt", "check", "-j", "1", projects[name] / "src", cache=cache)
            (work / f"{name}.log").write_text(result.stdout + result.stderr)
    record = proof(cache, work / "joint-audit.log", files, staged, incremental or mode == "reader", times)
    record.update(sources=sources, files={"joint": files})
    require(record == expected, "different checked obligations")
    if incremental:
        with charge(times, "publish"):
            cas.publish(state / "objects", cache, files, restored=restored)
    return dict(mode=mode, event=event, identity=identity, phases=times, roots=checked,
                restored=len(restored), hits=sorted(hits), kernels=["new", "proved"], **scale.fields(record))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path, help="new directory for this invocation")
    cli.add_argument("store", type=Path, help="private state directory shared across edits")
    cli.add_argument("mode", choices=(*MODES, "reader", "direct"))
    cli.add_argument("event", choices=EVENTS)
    args = cli.parse_args()
    print(json.dumps(execute(args.work.resolve(), args.store.resolve(), args.mode, args.event)))
