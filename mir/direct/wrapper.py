#!/usr/bin/env python3
"""Cargo workspace wrapper. Only the target kernel goes through the driver."""
from pathlib import Path
import os
import sys
import subprocess

args = sys.argv[1:]
if "--crate-name" in args and args[args.index("--crate-name") + 1] == "antt_proved_kernel":
    work = Path(os.environ["MIXIE_WORK"])
    pos, = [i for i, arg in enumerate(args) if arg.endswith("/src/lib.rs")]
    if Path(args[pos]).resolve() != Path(os.environ["MIXIE_SOURCE"]) / "lib.rs":
        raise RuntimeError("Unexpected kernel root")
    args[pos] = str(work / "src/lib.rs")
    args.extend(["-Ztrim-diagnostic-paths=no", "-Zinline-mir=no", "-Zvalidate-mir=yes", "-Zmir-include-spans=no",
                 f"--emit=mir={work}/kernel.mir"])
    # Ask the stock provider for a comparable before-image. Keep the
    # same item universe and codegen options, and emit no Cargo artifacts.
    before = [a for a in args if not a.startswith("--emit=")]
    subprocess.run([*before, f"--emit=mir={work}/before.mir"], check=True, close_fds=False)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from direct.graph import functions, read_policy

    order = functions((work / "before.mir").read_text(), read_policy())
    (work / "order").write_text("\n".join(order) + "\n")
    args.insert(0, str(work / "driver"))
os.execv(args[0], args)
