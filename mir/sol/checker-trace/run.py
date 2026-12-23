#!/usr/bin/env python3
"""Build the real kernel, replay its MIR specialization, and compare executions."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
DEFAULT_RATTLE = HERE.parents[3] / "rattle"
TOOLCHAIN = "+nightly-2026-08-15"


def run(*command, **kwargs):
    subprocess.run(command, check=True, **kwargs)


def unique(directory, pattern):
    found = list(directory.rglob(pattern))
    if len(found) != 1:
        raise ValueError(f"expected one {pattern} under {directory}, found {found}")
    return found[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, default=DEFAULT_RATTLE)
    parser.add_argument("--dump-mir", type=Path, help="save the full compiler-emitted MIR here")
    args = parser.parse_args()
    manifest = args.rattle.resolve() / "antt" / "Cargo.toml"
    with tempfile.TemporaryDirectory(prefix="mixie-checker-") as temp:
        work = Path(temp)
        target = work / "target"
        run("cargo", TOOLCHAIN, "rustc", "--offline", "--locked", "--manifest-path", manifest,
            "--target-dir", target, "-p", "antt-proved-kernel", "--lib", "--", "--emit=mir")
        mir = unique(target, "antt_proved_kernel-*.mir")
        if args.dump_mir:
            shutil.copyfile(mir, args.dump_mir)
        residual, trace = work / "residual.rs", work / "trace.txt"
        run(sys.executable, HERE / "specialize.py", mir, residual, trace)
        for generated in (residual, trace):
            if generated.read_bytes() != (HERE / generated.name).read_bytes():
                raise ValueError(f"generated {generated.name} differs from checked-in result")
        shutil.copyfile(HERE / "compare.rs", work / "compare.rs")
        deps = sorted({str(rlib.parent) for rlib in target.rglob("*.rlib")})
        search = [arg for path in deps for arg in ("-L", f"dependency={path}")]
        executable = work / "compare"
        run("rustc", TOOLCHAIN, "--edition=2024", "-O", work / "compare.rs",
            "--extern", f"antt_proved_kernel={target / 'debug' / 'libantt_proved_kernel.rlib'}",
            *search, "-o", executable)
        run(executable)


if __name__ == "__main__":
    main()
