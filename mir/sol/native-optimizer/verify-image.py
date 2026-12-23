"""Compare a published optimizer ELF to its checked AnTT image."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


MIR = Path(__file__).resolve().parents[2]
# Reuse the step limit used for the generated native project.
sys.path.insert(0, str(MIR / "native"))
from build import LIMIT


def checked_image(project):
    result = subprocess.run(
        ["antt", "nf", "--whole", "--step-limit", LIMIT, "src/Checked.antt", "image"],
        cwd=project, check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8",
    )
    fields = result.stdout.strip().split(" ∷ ")
    if len(fields) < 2 or fields[-1] != "[]":
        raise ValueError("Build.Checked.image did not normalize to a nonempty byte list")
    try:
        return bytes(int(field) for field in fields[:-1])
    except ValueError as error:
        raise ValueError("Build.Checked.image contains a non-byte value") from error


def compare(binary, expected):
    actual = binary.read_bytes()
    if len(actual) != len(expected):
        raise ValueError(f"{binary} has {len(actual)} bytes, expected {len(expected)}")
    if actual != expected:
        offset = next(i for i, (have, want) in enumerate(zip(actual, expected)) if have != want)
        raise ValueError(f"{binary} differs from Build.Checked.image at file offset {offset:#x}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=MIR.parent / "out/analyzer-native")
    parser.add_argument("--binary", type=Path, help="ELF to verify (defaults to PROJECT/mixie)")
    parser.add_argument("--model", type=Path, help="optionally run the checked bytes in x86-run")
    parser.add_argument("--seed", type=int, default=1, help="modeled Linux placement seed")
    args = parser.parse_args()
    binary = args.binary if args.binary is not None else args.project / "mixie"
    try:
        expected = checked_image(args.project)
        compare(binary, expected)
        if args.model is not None:
            # Give the model the bytes we checked, independent of later file changes.
            with tempfile.TemporaryDirectory() as work:
                image = Path(work) / "mixie"
                image.write_bytes(expected)
                image.chmod(0o700)
                subprocess.run([args.model.resolve(), "--count", "--seed", str(args.seed), image],
                               cwd=work, check=True, timeout=600)
            print(f"Modeled exit 0 with placement seed {args.seed}.")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Verified all {len(expected)} bytes of {binary} against Build.Checked.image.")


if __name__ == "__main__":
    main()
