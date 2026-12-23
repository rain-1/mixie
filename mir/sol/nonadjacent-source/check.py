"""Export the borrowed-slice scan with production Rattle and execute its MIR."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[2]
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
OUT = ROOT / "out/sol/nonadjacent-source"
CRATE = "nonadjacent_source"


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def sha256(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def check(rattle_root, rattle_bin, output):
    revision = git(rattle_root, "rev-parse", "HEAD")
    if revision != PIN or git(rattle_root, "status", "--porcelain"):
        raise ValueError(f"expected a clean Rattle checkout at {PIN}, found {revision}")
    if not os.access(rattle_bin, os.X_OK):
        raise ValueError(f"missing executable Rattle compiler {rattle_bin}")
    core_source = rattle_root / "rattle/library/core/src/lib.rt"

    def run(step, crate, artifact, *args):
        subprocess.run(
            [rattle_bin, step, "--crate-name", crate, "--library-crates", "core",
             "--threads", "3", "--output", artifact, *args],
            cwd=ROOT, check=True,
        )
        if artifact.stat().st_size == 0:
            raise ValueError(f"Rattle emitted an empty artifact at {artifact}")

    output.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="production-", dir=output))
    core_interface = work / "core.rti"
    core_mir = work / "core.mir"
    run("interface", "core", core_interface, core_source)
    run("mir", "core", core_mir, core_source)

    source = PROJECT / "nonadjacent.rt"
    scan_interface = work / "nonadjacent_source.rti"
    scan_mir = work / "nonadjacent.mir"
    run("interface", CRATE, scan_interface, "--interface", core_interface, source)
    run("mir", CRATE, scan_mir, "--interface", core_interface, source)

    cases = {"smoke": "returned 0", "overflow": "faulted: Overflow"}
    for case, expected in cases.items():
        harness = work / f"{case}.mir"
        result = work / f"{case}.txt"
        run("mir", case, harness, "--interface", core_interface,
            "--interface", scan_interface, PROJECT / f"{case}.rt")
        run("interpret", case, result, core_mir, scan_mir, harness)
        lines = result.read_text().splitlines()
        if not lines or lines[0] != expected:
            raise ValueError(f"expected {expected!r}, see {result}")
        if case == "overflow" and not any(
            f"in {CRATE}::nonadjacent " in line for line in lines[1:]
        ):
            raise ValueError(f"overflow did not originate in the exported scan, see {result}")

    report = {
        "rattle_revision": revision,
        "rattle_binary_sha256": sha256(rattle_bin),
        "mixie_revision": git(ROOT, "rev-parse", "HEAD"),
        "source_sha256": sha256(source),
        "core_mir_sha256": sha256(core_mir),
        "scan_mir_sha256": sha256(scan_mir),
        "interpret_results": cases,
    }
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return work


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle-root", type=Path,
                        default=Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")))
    parser.add_argument("--rattle", type=Path,
                        default=Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")))
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    print(check(args.rattle_root.resolve(), args.rattle.resolve(), args.out.resolve()))


if __name__ == "__main__":
    main()
