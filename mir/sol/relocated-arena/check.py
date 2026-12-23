"""Recheck the relocated memory rules and replay the installed optimizer."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mvp"))
from compile import recheck, run


def main():
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        run("antt", "check", "-j", "3", HERE / "src", env=env)
        names = ("Initial.copied", "Bridge.twice", "Bridge.observed", "Example.path",
                 "Stores.copied", "Compare.confirmed", "Compare.fetch-at")
        recheck(cache, [], include=["RelocatedArena." + name for name in names],
                axiom_free=True)
    subprocess.run(["antt", "check", "--step-limit", "400000000000", "-j", "3",
                    HERE / "loaded/src"], check=True)


if __name__ == "__main__":
    main()
