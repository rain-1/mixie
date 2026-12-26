"""One private elaboration and dual-kernel verification event for the ten roots."""
import argparse
import json
import re
from pathlib import Path

import roots
import deep
import stage
import guard
from definitions import command, require
from prepare import objects, signatures
from store import audit, cpu_ns, digest, key

HERE = Path(__file__).resolve().parent
PROJECTS = (*roots.ROOTS, "instrtable", *deep.ROOTS)
CLAIMS = {**roots.CLAIMS, "instrtable": list(stage.CLAIMS), **deep.CLAIMS}
NAMES = [name for project in PROJECTS for name in CLAIMS[project]]
MODES = ("separate", "a", "staged", "aa")
EVENTS = stage.EVENTS
HITS = {"cold": [], "restart": ["Offsets", "Take"], "proof": ["Offsets", "Take"],
        "offsets": ["Take"], "common": []}


def items(text, modules):
    # The driver defers large proofs until the end of each kernel pass.
    # Require both summaries, zero skipped proof files and a final verdict.
    line = (r'^"[^\n]*": (\d+) modules checked; (?:left for last: \d+ large proofs?; )?'
            r'not checked: 0 files with statements alone, 0 second files with the same items;')
    totals = re.findall(r"^checked: (\d+) items$", text, re.M)
    require(re.findall(line, text, re.M) == [str(modules)] * 2 and
            re.findall(r"^kernel: (.+)$", text, re.M) == ["new", "proved"] and
            len(totals) == 1 and text.rstrip().endswith("passed"), "incomplete scale replay")
    return int(totals[0])


def label(mode, event):
    if mode == "separate":
        return "separate"
    return ("staged" if mode == "staged" else "stock") + "-" + (
        "cold" if event == "restart" else event)


def build(base, mode, event, expected=None):
    """Return checked evidence. Only calibration builds omit pre-existing pins."""
    require(mode in MODES and event in EVENTS and (mode != "separate" or event == "cold"),
            "invalid mode or event")
    root, shared = base / event, base / "cache"
    if event == "cold":
        base.mkdir(parents=True)
    root.mkdir()
    staged = mode == "staged"
    table, hits = stage.prepare(root, shared, base / "sources", event, staged)
    require(sorted(hits) == (HITS[event] if staged and expected else []), "wrong generated-source hits")
    projects = roots.prepare(root / "clients")
    projects["instrtable"] = table
    projects.update(deep.prepare(root / "clients", table))
    require(tuple(projects) == PROJECTS, "wrong projects")
    groups = {name: [name] for name in PROJECTS} if mode == "separate" else {"joint": PROJECTS}
    source_ids = {name: deep.source_key(p) for name, p in projects.items()}
    if expected:
        require(source_ids == expected["sources"], "unreviewed source change")
    all_files, public, extra, counts = {}, {}, {}, {}
    audit_ns = 0
    for group, names in groups.items():
        cache = shared if group == "joint" else root / "caches" / group
        for name in names:
            run = command("antt", "check", "-j", "1", projects[name] / "src", cache=cache)
            (root / f"{name}.log").write_text(run.stdout + run.stderr)
        files = expected["files"][group] if expected else objects(cache)
        guard.check(cache, files)
        claims = [claim for name in names for claim in CLAIMS[name]]
        laws = list(stage.LAWS) if staged else []
        log = root / f"{group}-audit.log"
        started = cpu_ns()
        audit(cache, claims + laws, log)
        audit_ns += cpu_ns() - started
        guard.check(cache, files)
        text = log.read_text()
        counts[group] = items(text, len(files))
        public.update(signatures(log, claims))
        extra.update(signatures(log, laws))
        all_files[group] = files
    require(set(public) == set(NAMES) and len(public) == len(NAMES), "missing or duplicate claims")
    record = dict(files=all_files, counts=counts, sources=source_ids, statements=key(public),
                  laws=key(extra), claims=len(public), law_count=len(extra))
    if expected:
        require(record == expected, "changed signatures, object identities or items")
    if mode == "separate":
        for path, group in (("roots.json", roots.ROOTS), ("deep.json", deep.ROOTS)):
            pins = json.loads((HERE / path).read_text())
            pins = pins.get("roots", pins)
            for name in group:
                require(key(all_files[name]) == pins[name]["objects"] and
                        key({c: public[c] for c in CLAIMS[name]}) == pins[name]["statements"],
                        f"independent audit drift at {name}")
        guard.union(all_files)
    return record, sorted(hits), audit_ns


def fields(record):
    return dict(graphs=len(record["files"]), modules=sum(map(len, record["files"].values())),
                items=sum(record["counts"].values()), claims=record["claims"],
                law_count=record["law_count"], statements=record["statements"],
                laws=record["laws"], objects=key(record["files"]), sources=key(record["sources"]))


def execute(base, mode, event):
    manifest = json.loads((HERE / "pins.json").read_text())
    require(manifest["protocol"] == digest(HERE / "PROTOCOL.md"), "protocol drift")
    expected = manifest["graphs"][label(mode, event)]
    record, hits, audit_ns = build(base, mode, event, expected)
    return dict(mode=mode, event=event, hits=hits, audit_ns=audit_ns,
                kernels=["new", "proved"], **fields(record))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("mode", choices=MODES)
    cli.add_argument("event", choices=EVENTS)
    args = cli.parse_args()
    print(json.dumps(execute(args.base.resolve(), args.mode, args.event)))
