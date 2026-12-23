"""Compare a standalone Rattle fixture across the compiler and lowering machine."""
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/unseen2"
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
RATTLE = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve()

sys.path[:0] = [str(HERE.parent / folder) for folder in ("linked", "lowering")]
from importer import link, read_unit
from machine import Machine


def run(step, crate, filename, *args):
    subprocess.run([COMPILER, step, "--crate-name", crate, "--library-crates", "core",
                    "--threads", "3", "--output", OUT / filename, *args], check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    core = RATTLE / "rattle/library/core/src/lib.rt"
    for step, ext in (("interface", "rti"), ("mir", "mir")):
        run(step, "core", f"core.{ext}", core)
        run(step, "reconciliation", f"reconciliation.{ext}",
            "--interface", OUT / "core.rti", HERE / "client.rt")
    run("mir", "cases", "cases.mir", "--interface", OUT / "core.rti",
        "--interface", OUT / "reconciliation.rti", HERE / "cases.rt")
    paths = [OUT / f"{name}.mir" for name in ("core", "reconciliation", "cases")]
    run("interpret", "cases", "result.txt", *paths)
    result = (OUT / "result.txt").read_text().splitlines()[0]
    replay = Machine(link([read_unit(path) for path in paths], "cases::main")).run()
    if result != "returned 0" or replay != 0:
        raise AssertionError(f"Rattle {result!r}, lowering returned {replay!r}")
    print("Rattle MIR and lowering passed all reconciliation cases")


if __name__ == "__main__":
    main()
