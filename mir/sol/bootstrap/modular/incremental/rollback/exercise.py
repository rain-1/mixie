"""Exercise rollback and stock/staged isolation through the verifier CLI."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(verifier, base, seed):
    pins = json.loads((verifier.parent.parent / "scale" / "pins.json").read_text())["graphs"]
    base.mkdir()
    store = base / "state"
    if seed:
        shutil.copytree(seed, store)
    identity = None
    corrupt = None
    for name, mode, event, sources in (
        ("original", "inc", "cold", []),
        ("proof-edit", "inc", "proof", []),
        ("rollback", "inc", "cold", []),
        ("staged", "fast", "cold", []),
        ("staged-restart", "fast", "restart", ["Offsets", "Take"]),
        ("stock-return", "inc", "cold", []),
    ):
        graph = ("staged" if mode == "fast" else "stock") + "-" + (
            "cold" if event == "restart" else event
        )
        expected = pins[graph]
        files = expected["files"]["joint"]
        work = base / name
        if name == "rollback":
            target = next(d for path, d in files.items() if path.startswith("InstrTable.")
                          and d not in pins["stock-proof"]["files"]["joint"].values())
            corrupt = store / identity / "objects" / target
            corrupt.write_bytes(b"invalid object bytes")
        namespace = store / identity if identity else next(iter(store.glob("*")), None)
        hits = 0 if namespace is None else sum(
            (blob := namespace / "objects" / sha).is_file() and digest(blob) == sha
            for sha in files.values()
        )
        result = subprocess.run(
            [sys.executable, "-B", str(verifier), str(work), str(store), mode, event],
            check=True, stdout=subprocess.PIPE, text=True,
        )
        row = json.loads(result.stdout)
        identity = identity or row["identity"]
        require(row["identity"] == identity and row["mode"] == mode and row["event"] == event,
                f"{name}: wrong mode, event, or toolchain")
        require(row["restored"] == hits and row["hits"] == sources, f"{name}: wrong hit counts")
        require(bool(row["roots"]) == (hits < len(files)), f"{name}: wrong elaboration schedule")
        if name in ("proof-edit", "rollback", "staged"):
            require(row["roots"] == ["instrtable"], f"{name}: expected only InstrTable elaboration")
        require(row["items"] == expected["counts"]["joint"], f"{name}: wrong audited item count")
        if name == "original":
            require(hits == (len(files) if seed else 0), "unexpected stock seed")
        if name in ("proof-edit", "staged"):
            require(0 < hits < len(files), f"{name}: expected partial reuse")
        if name == "rollback":
            require(hits == len(files) - 1 and digest(corrupt) == corrupt.name,
                    "rollback did not restore old identities and repair the damaged blob")
        if name in ("staged-restart", "stock-return"):
            require(hits == len(files), f"{name}: expected full object reuse")
        actual = {p.name: digest(p) for p in (work / "cache").glob("*.oantt")}
        require(actual == files, f"{name}: audited cache differs from pinned objects")
        for field in ("statements", "laws", "claims", "law_count"):
            require(row[field] == expected[field], f"{name}: wrong {field}")
        require(row["claims"] == 24 and (row["law_count"] > 0) == (mode == "fast"),
                f"{name}: wrong stock or staged obligations")
        log = (work / "joint-audit.log").read_text()
        kernels = ["new", "proved"]
        require(re.findall(r"^kernel: (.+)$", log, re.M) == row["kernels"] == kernels
                and re.findall(r'": (\d+) modules checked;', log) == [str(len(files))] * 2
                and log.rstrip().endswith("passed"), f"{name}: incomplete dual-kernel audit")
        entry = dict(step=name, mode=mode, restored=hits, modules=len(files),
                     roots=row["roots"], source_hits=sources, laws=row["law_count"], kernels=kernels)
        print(json.dumps(entry), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("verifier", type=Path)
    cli.add_argument("work", type=Path, help="new directory for the exercise")
    cli.add_argument("--seed", type=Path, help="copy an existing stock store; omit for cold stock")
    args = cli.parse_args()
    run(args.verifier.resolve(), args.work.resolve(), args.seed)
