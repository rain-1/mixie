"""Cross-process Mini-AnTT builds. All paths are relative to the Mixie root."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from time import perf_counter_ns

from store import artifact_key

HERE = Path("mini-antt/modules")
WORKER = HERE / "worker.ss"


@dataclass(frozen=True)
class Definition:
    name: str
    source: str
    imports: tuple[str, ...] = ()
    domain: str = "nat"  # nat or list, always returning Nat
    # Extra inputs, e.g. the source of the imported AnTT declaration.
    provenance: str = ""


def scheme():
    if "SCHEME" in os.environ:
        return shlex.split(os.environ["SCHEME"])
    chez = Path(".tools/chez/usr")
    boot = sorted(chez.glob("lib/csv*/*/scheme.boot"))
    if boot:
        return [str(chez / "bin/chezscheme"), "-b", str(boot[0].resolve())]
    return ["chezscheme"]


def compiler_id():
    """Bind all code that participates in checking, specialization and linking."""
    files = [Path("lab.ss"), Path("mix.scm"), WORKER, HERE / "persistent.py"]
    files.extend(Path("mini-antt") / name for name in
                 ("compiler.ss", "core.ss", "values.ss", "evaluator.scm", "lower.ss"))
    data = [(str(p), hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def order(definitions):
    lookup = {}
    for d in definitions:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", d.name) or d.name in lookup:
            raise ValueError(f"invalid or duplicate name {d.name}")
        if d.domain not in ("list", "nat") or len(set(d.imports)) != len(d.imports):
            raise ValueError(f"invalid domain or duplicate import for {d.name}")
        lookup[d.name] = d

    ordered, visiting = {}, set()

    def visit(name):
        if name not in lookup:
            raise ValueError(f"missing import {name}")
        if name in visiting:
            raise ValueError(f"cycle at {name}")
        if name not in ordered:
            visiting.add(name)
            for dep in lookup[name].imports:
                visit(dep)
            visiting.remove(name)
            ordered[name] = lookup[name]

    for name in lookup:
        visit(name)
    return ordered


def query_text(d, value):
    def nat(n):
        if type(n) is not int or n < 0:
            raise ValueError(f"non-natural argument for {d.name}")
        return str(n)

    if d.domain == "list":
        if not isinstance(value, (tuple, list)):
            raise ValueError(f"expected a list for {d.name}")
        arg = "(" + " ".join(map(nat, value)) + ")"
    else:
        arg = nat(value)
    return f"({d.name} {arg})"


def build(definitions, queries, store, *, environment="chez-v1"):
    """Build a typed DAG in a new Chez process. Return (answers, per-definition report).

    Inputs are trusted project sources. Cache hits undergo an independent structural
    check in the worker before linking. A miss or refused write is not a build error.
    """
    ordered = order(definitions)
    calls = [query_text(ordered[name], arg) for name, arg in queries]
    identity = compiler_id()
    report, plan = {}, []
    with tempfile.TemporaryDirectory(prefix="mini-build-") as directory:
        work = Path(directory)
        for name, d in ordered.items():
            start = perf_counter_ns()
            deps = [report[dep]["key"] for dep in d.imports]
            source = json.dumps([d.domain, list(d.imports), d.source, d.provenance])
            key = artifact_key(name, source, deps, identity, environment)
            cached = store.get(key) if store is not None else None
            if cached is not None:
                (work / f"{name}.in").write_bytes(cached)
            report[name] = dict(key=key, lookup_ns=perf_counter_ns()-start)
            # Keep source datums out of the graph manifest. In particular a
            # trailing form must never become another module declaration.
            (work / f"{name}.source").write_text(d.source)
            plan.append(f"({name} {d.domain} ({' '.join(d.imports)}))")
        (work / "plan.scm").write_text("(\n" + "\n".join(plan) + "\n)\n")
        (work / "queries.scm").write_text("(\n" + "\n".join(calls) + "\n)\n")
        result = subprocess.run([*scheme(), "--script", WORKER, work], capture_output=True,
                                text=True, timeout=120)
        if result.returncode:
            raise RuntimeError(f"Mini-AnTT build failed\n{result.stderr[-1800:]}")
        answers = [int(s) for s in (work / "answers.txt").read_text().splitlines()]
        if len(answers) != len(calls) or any(x < 0 for x in answers):
            raise ValueError("incomplete or invalid worker answers")
        rows = (work / "stats.tsv").read_text().splitlines()
        if len(rows) != len(report):
            raise ValueError("incomplete worker report")
        # No writes until the entire graph and all requested observations passed.
        for name, line in zip(ordered, rows):
            label, mode, check_ns, validate_ns, compile_ns, link_ns = line.split("\t")
            if label != name or mode not in ("hit", "miss", "rejected"):
                raise ValueError(f"unexpected worker row {line}")
            artifact = (work / f"{name}.out").read_bytes()
            report[name].update(status=mode, check_ns=int(check_ns), validate_ns=int(validate_ns),
                                compile_ns=int(compile_ns), link_ns=int(link_ns), size=len(artifact))
            if mode != "hit" and store is not None:
                report[name]["saved"] = store.put(report[name]["key"], artifact)
    return answers, report
