"""Cross-check launch validity and ordinary exits in the x86 model."""
import argparse
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
VERIFY = ROOT / "mir/sol/native-optimizer/verify-image.py"


def trial(model, cwd, seed, stack):
    result = subprocess.run(
        [model, "--count", "--seed", str(seed), "--stack", str(stack), "./mixie"],
        cwd=cwd, env={"LC_ALL": "C"}, text=True, capture_output=True, timeout=180,
    )
    steps = re.search(r"x86-run: (\d+) steps", result.stderr)
    if stack == 0:
        if result.returncode != 125 or "stack limit is too small" not in result.stderr or steps:
            raise RuntimeError(f"Expected launch refusal, got {result}")
        return "launch refused"
    if result.returncode or not steps or int(steps[1]) == 0 or result.stdout:
        raise RuntimeError(f"Expected a silent successful run, got {result}")
    return f"exit 0, {steps[1]} steps"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="path to x86-run")
    model = parser.parse_args().model.resolve(strict=True)
    project = ROOT / "out/analyzer-native"
    verifier = runpy.run_path(str(VERIFY))
    checked = verifier["checked_image"](project)
    verifier["compare"](project / "mixie", checked)
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work) / "mixie"
        binary.write_bytes(checked)
        binary.chmod(0o700)
        for seed in (61, 62):
            for stack in (0, 1, 8):
                outcome = trial(model, work, seed, stack)
                print(f"seed {seed}, stack {stack} MiB, {outcome}", flush=True)


if __name__ == "__main__":
    main()
