"""Check the installed Nonadjacent proof with a fresh cache and both kernels."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import time


PROJECT = Path(__file__).resolve().parent
LIB = PROJECT / "src/Lib.antt"
BIN = PROJECT.parents[3] / "rattle/antt/target/release"
CLAIMS = {
    f"SolNonadjacentProof.{name}"
    for name in (
        "accepted", "installed", "call-free-scan", "maximal", "checked",
        "successful", "offset-rejected", "offset-impossible", "bound-rejected",
        "bound-impossible", "offset-accepted", "offset-example", "empty-example",
        "singleton-example", "Scan.invariant", "Scan.safe", "same-as-slice",
        "Borrow.element-address", "Borrow.span", "borrowed-run",
    )
}


def replay(cache, env):
    flags = [arg for name in sorted(CLAIMS) for arg in ("--show", name)]
    command = [BIN / "antt-core", "--kernel", "both", "--allow-native-ext",
               "nat,char,string", "-j", "3", *flags, cache]
    reports = {}
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True) as process:
        previous = ""
        for line in process.stdout:
            # --show includes large transitive bodies. Keep the dependency reports.
            if line.startswith("-- it rests on "):
                match = re.search(r'"([^"]+)"', previous)
                if match:
                    reports[match[1]] = line.rstrip()
            previous = line
        if process.wait():
            raise SystemExit("Dual-kernel replay failed.")
    missing = CLAIMS - reports.keys()
    with_axioms = {name for name, line in reports.items() if not line.endswith("; axioms: none")}
    if missing or with_axioms:
        raise SystemExit(f"Missing dependency reports: {sorted(missing)}. "
                         f"Reports with axioms: {sorted(with_axioms)}.")
    print(f"Both kernels checked {len(CLAIMS)} declarations with zero axioms.", flush=True)


def main():
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="mixie-nonadjacent-proof-") as work:
        work = Path(work)
        cache = work / "cache"
        cache.mkdir()
        env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
        subprocess.run([BIN / "antt", "check", LIB.parent], env=env, check=True)
        surface = time.perf_counter()
        replay(cache, env)
        end = time.perf_counter()
    print(f"Wall time {end - start:.2f}s (fresh check {surface - start:.2f}s, "
          f"dual-kernel replay {end - surface:.2f}s).")


if __name__ == "__main__":
    main()
