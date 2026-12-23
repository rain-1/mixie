"""Elaborate the encoder and replay its proof with both AnTT kernels."""

import os
from pathlib import Path
import re
import subprocess
import tempfile


PROJECT = Path(__file__).resolve().parent
TOOLS = PROJECT.parents[3] / "rattle/antt/target/release"
CLAIMS = (
    "Copy.checked", "Copy.rejected", "Grid.staged-template",
    "Grid.image-correct", "Grid.output-table", "Grid.verified", "Grid.outside",
)


def main():
    names = {f"SolRowProducer.{claim}" for claim in CLAIMS}
    shows = [arg for name in sorted(names) for arg in ("--show", name)]
    with tempfile.TemporaryDirectory(prefix="mixie-row-producer-") as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        subprocess.run(
            [TOOLS / "antt", "check", "-j", "3", PROJECT / "src"],
            env=env, check=True,
        )
        with subprocess.Popen(
            [TOOLS / "antt-core", "--kernel", "both", "--allow-native-ext",
             "nat,char,string", "-j", "3", *shows, cache],
            env=env, stdout=subprocess.PIPE, text=True,
        ) as process:
            previous = ""
            confirmed = set()
            for line in process.stdout:
                if line.startswith(("kernel:", "checked:", "passed")):
                    print(line.rstrip(), flush=True)
                if line.startswith("-- it rests on ") and line.rstrip().endswith("; axioms: none"):
                    match = re.search(r'"([^"]+)"', previous)
                    if match and match[1] in names:
                        confirmed.add(match[1])
                        print(match[1], line.rstrip(), flush=True)
                previous = line
            if process.wait():
                raise SystemExit("Dual-kernel replay failed.")
        if confirmed != names:
            raise SystemExit(f"Missing axiom-free reports: {sorted(names - confirmed)}")


if __name__ == "__main__":
    main()
