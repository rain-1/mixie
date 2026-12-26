#!/usr/bin/env python3
"""Check old and direct staged generation across cache restart and rollback."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

STEPS = [
    ("fast", "cold", []),
    ("direct", "restart", []),
    ("direct", "proof", ["Offsets", "Take"]),
    ("direct", "cold", ["Offsets", "Take"]),
    ("fast", "restart", ["Offsets", "Take"]),
]


def key(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modular", type=Path, help="integrated modular directory")
    parser.add_argument("scratch", type=Path, help="fresh directory for work and state")
    args = parser.parse_args()
    args.scratch.mkdir()
    with (args.modular / "scale/pins.json").open() as stream:
        graphs = json.load(stream)["graphs"]
    identity = None
    prior_objects = set()
    for number, (mode, event, source_hits) in enumerate(STEPS, start=1):
        work = args.scratch / f"{number}-{mode}-{event}"
        state = args.scratch / "state"
        graph = graphs["staged-proof" if event == "proof" else "staged-cold"]
        files = graph["files"]["joint"]
        expected_restored = sum(digest in prior_objects for digest in files.values())
        start = time.monotonic_ns()
        result = subprocess.run(
            [sys.executable, "-B", str(args.modular / "incremental/verify.py"),
             str(work), str(state), mode, event],
            check=True, stdout=subprocess.PIPE, text=True,
        )
        wall_ns = time.monotonic_ns() - start
        row = json.loads(result.stdout)
        identity = identity or row["identity"]
        expected = {
            "mode": mode, "event": event, "identity": identity,
            "restored": expected_restored, "hits": source_hits,
            "kernels": ["new", "proved"], "graphs": 1, "modules": len(files),
            "items": graph["counts"]["joint"], "claims": 24,
            "law_count": graph["law_count"], "statements": graph["statements"],
            "laws": graph["laws"], "objects": key(graph["files"]),
            "sources": key(graph["sources"]),
        }
        for field, value in expected.items():
            require(row[field] == value, f"{work.name} {field}: {row[field]!r} != {value!r}")
        require(bool(identity), f"{work.name}: missing toolchain identity")
        require(bool(row["roots"]) == (expected_restored < len(files)),
                f"{work.name}: root checks disagree with object restoration")
        log = (work / "joint-audit.log").read_text()
        kernels = [line for line in log.splitlines() if line.startswith("kernel: ")]
        claims = [line for line in log.splitlines() if line.startswith("-- it rests on ")]
        require(kernels == ["kernel: new", "kernel: proved"] and log.rstrip().endswith("passed"),
                f"{work.name}: incomplete kernel audit")
        require(len(claims) == 24 + graph["law_count"]
                and all(line.endswith("; axioms: none") for line in claims),
                f"{work.name}: incomplete claim audit")
        prior_objects.update(files.values())
        print(json.dumps(dict(step=number, wall_ns=wall_ns, **row),
                         sort_keys=True, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
