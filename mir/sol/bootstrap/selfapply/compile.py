"""Build the native stage and the production MIR for exactly the same sources."""
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/sw3"
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
RATTLE = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve()


def compile_units(directory, crates):
    directory.mkdir(parents=True, exist_ok=True)
    flags = []
    for name, source in crates:
        for step, ext in (("interface", "rti"), ("mir", "mir")):
            subprocess.run([COMPILER, step, "--crate-name", name, "--library-crates", "core",
                            "--threads", "3", "--output", directory / f"{name}.{ext}",
                            *flags, source], check=True)
        flags.extend(["--interface", directory / f"{name}.rti"])


def build():
    compile_units(OUT, [("core", RATTLE / "rattle/library/core/src/lib.rt"),
                        ("analysis", HERE.parent / "bta/analysis.rt"),
                        ("emitter", HERE.parent / "emitter/emit.rt"),
                        ("optimizer", HERE / "optimizer.rt")])
    subprocess.run(["bash", HERE / "build.sh", OUT / "driver"], check=True)


if __name__ == "__main__":
    build()
