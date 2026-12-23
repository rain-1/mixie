"""Check the local prerequisites for the MIR challenge workflow."""
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

RATTLE_REV = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
MIR = Path(__file__).resolve().parents[1]
RATTLE = MIR.parent.parent / "rattle"


def require(ok, message):
    if not ok:
        raise SystemExit(f"Setup failed. {message}")


def main():
    require(sys.version_info >= (3, 10), "Use Python 3.10 or later.")
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "The native comparison runner targets x86-64 Linux.")
    for tool in ("git", "gcc", "cargo", "rustc"):
        require(shutil.which(tool), f"Install {tool} and put it on PATH.")
    require((RATTLE / ".git").exists(), f"Clone Rattle at {RATTLE}. See mir/WORKFLOW.md.")
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RATTLE, text=True).strip()
    require(rev == RATTLE_REV, f"Rattle is at {rev}. Check out {RATTLE_REV} in a clean clone.")
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=RATTLE, text=True)
    require(not dirty, f"Rattle has local changes. Use a clean sibling checkout.\n{dirty[:500]}")
    for name, mount in json.loads((MIR / "antt-project.json").read_text())["mounts"].items():
        require((MIR / mount).is_dir(), f"Missing {name} mount at {mount}.")
    for tool in ("antt", "antt-core"):
        expected = RATTLE / "antt/target/release" / tool
        require(shutil.which(tool) == str(expected), f"Run make -C mir tools. Expected {expected}.")
    import ten
    ten.examples()
    try:
        # Exercise the same executable, boot file, source lookup and ABI as the suite.
        result = ten.original([("paths", (2, 3))])
    except (OSError, RuntimeError) as error:
        raise SystemExit(f"Chez Scheme probe failed. See mir/WORKFLOW.md.\n{error}") from error
    require(result == [10], f"Unexpected Scheme Paths(2,3) answer {result}.")
    print(f"Rattle {rev}, Python {platform.python_version()}, {len(ten.CASES)} challenge fixtures.")
    print("Found both AnTT tools and all mounts. Chez Scheme returned 10 for Paths(2,3).")


if __name__ == "__main__":
    main()
