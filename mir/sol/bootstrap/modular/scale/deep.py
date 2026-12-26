"""Independently elaborate and audit the production Sol proof projects."""
import argparse
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE / "reuse"))
from definitions import MOUNTS, command
from prepare import objects, signatures
from store import audit, digest, key

ROOTS = ("mirsem", "heap", "corecalls", "segcert")
CLAIMS = {
    "mirsem": ["MirSem.Determinism.no-fuel-exhausts", "MirSem.Preservation.start-typed"],
    "heap": ["Heap.Copy.copy-correct", "Heap.Separation.follow-other"],
    "corecalls": ["CoreCalls.Append.append-entered", "CoreCalls.Charge.charge-entered"],
    "segcert": ["SegCert.Cert.certified-accepted", "SegCert.Sim.binary-sound"],
}


def prepare(directory: Path, table: Path) -> dict[str, Path]:
    """Copy the sources and wire the mounts, without elaborating any modules."""
    directory = directory.resolve()
    projects = {name: directory / name for name in ROOTS}
    for name, project in projects.items():
        source = BASE / name
        config = json.loads((source / "antt-project.json").read_text())
        mounts = config["mounts"]
        for mount in mounts:
            if mount in MOUNTS:
                mounts[mount] = MOUNTS[mount]
            elif mount == "InstrTable":
                mounts[mount] = str(table.resolve())
            else:
                mounts[mount] = str(projects[mount.lower()])
        shutil.copytree(source / "src", project / "src")
        (project / "antt-project.json").write_text(json.dumps(config, indent=2) + "\n")
    return projects


def source_key(project):
    source = project / "src"
    return key({path.relative_to(source).as_posix(): digest(path)
                for path in source.rglob("*.antt")})


def run(work, table):
    projects = prepare(work / "projects", table)
    results = {}
    for name, project in projects.items():
        cache = work / (name + "-cache")
        cache.mkdir()
        checked = command("antt", "check", "-j", "1", project / "src", cache=cache)
        (work / (name + "-check.log")).write_text(checked.stdout + checked.stderr)
        log = work / (name + "-audit.log")
        audit(cache, CLAIMS[name], log)
        found = objects(cache)
        results[name] = {
            "source": source_key(project),
            "modules": len(found),
            "objects": key(found),
            "statements": key(signatures(log, CLAIMS[name])),
        }
        print(name, results[name], file=sys.stderr, flush=True)
    return {"claims": CLAIMS, "instrtable_source": source_key(table), "roots": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("table", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.work.resolve(), args.table.resolve()), indent=2))
