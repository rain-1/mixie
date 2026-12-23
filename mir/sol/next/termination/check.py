"""Check the MIR overflow path and optionally run the exact ELF in x86-run."""

import argparse
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
MIR = HERE.parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernels", action="store_true", help="recheck with both kernels and audit axioms")
    parser.add_argument("--model", type=Path, help="path to the x86-run executable")
    parser.add_argument("--seed", type=int, default=23, help="modeled Linux placement seed")
    args = parser.parse_args()
    subprocess.run(
        ["antt", "check", "--step-limit", "400000000000", "-j", "3", HERE / "src"],
        check=True,
    )
    if args.kernels:
        sys.path.insert(0, str(MIR / "native"))
        from recheck import recheck
        recheck(HERE, "Overflow", ["Termination.Overflow.entry_overflow",
                                   "Termination.Overflow.initialized_overflow"])
    if args.model is not None:
        subprocess.run(
            [sys.executable, "-B", MIR / "sol/native-optimizer/verify-image.py",
             "--model", args.model.resolve(), "--seed", str(args.seed)],
            check=True,
        )


if __name__ == "__main__":
    main()
