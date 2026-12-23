"""Check the Delannoy pass regressions with a fresh cache and both kernels."""

import json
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
    f"SolPassTests.{name}"
    for name in (
        "dp-accepted", "middle-installed", "middle-call-free", "accepted",
        "final-table", "agreement", "first-declined", "first-rollback",
        "guard-admits-source", "last-declined", "last-rollback",
    )
}
WRONG_LAW = """

pub wrong-law : C.Effects D.arena start optimized.table
wrong-law = optimized.sound accepted
"""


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


def reject_wrong_law(project, env):
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config["mounts"] = {name: str((PROJECT / path).resolve())
                        for name, path in config["mounts"].items()}
    mutant = project / "src/Lib.antt"
    mutant.parent.mkdir(parents=True)
    (project / "antt-project.json").write_text(json.dumps(config))
    mutant.write_text(LIB.read_text() + WRONG_LAW)
    result = subprocess.run([BIN / "antt", "check", mutant], env=env,
                            capture_output=True, text=True)
    output = result.stderr + result.stdout
    if (result.returncode != 1 or "TypeMismatch: in `wrong-law`" not in output
            or ", 1 rejected, 0 with holes;" not in output):
        raise SystemExit(f"Expected a single type mismatch at wrong-law.\n{output}")
    print("Wrong-law mutation rejected at its declaration (TypeMismatch).", flush=True)


def main():
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="mixie-pass-tests-") as work:
        work = Path(work)
        cache = work / "cache"
        cache.mkdir()
        env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
        subprocess.run([BIN / "antt", "check", LIB.parent], env=env, check=True)
        surface = time.perf_counter()
        replay(cache, env)
        kernels = time.perf_counter()
        reject_wrong_law(work / "mutation", env)
        end = time.perf_counter()
    print(f"Wall time {end - start:.2f}s (fresh check {surface - start:.2f}s, "
          f"dual-kernel replay {kernels - surface:.2f}s, mutation {end - kernels:.2f}s).")


if __name__ == "__main__":
    main()
