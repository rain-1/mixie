"""Check the reverse-window emitter and replay its proof objects."""

import os
from pathlib import Path
import re
import subprocess
import tempfile


PROJECT = Path(__file__).resolve().parent
WORKTREE = PROJECT.parents[2]
BIN = WORKTREE.parent / "rattle/antt/target/release"


def main():
    with tempfile.TemporaryDirectory(prefix="window-producer-") as directory:
        cache = Path(directory) / "cache"
        cache.mkdir()
        result = subprocess.run(
            [BIN / "antt", "check", PROJECT / "src"],
            cwd=WORKTREE,
            env=dict(os.environ, ANTT_CACHE_DIR=str(cache)),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        print(result.stdout, end="", flush=True)
        result.check_returncode()
        for module in sorted((PROJECT / "src").glob("*.antt")):
            path = re.escape(str(module))
            relative = re.escape(str(module.relative_to(WORKTREE)))
            if not re.search(
                rf"^(?:{path}|{relative}): \d+ declaration\(s\) admitted, "
                r"0 rejected, 0 with holes$",
                result.stdout,
                re.MULTILINE,
            ):
                raise SystemExit(f"Missing clean fresh elaboration for {module.name}")
        claims = ("Cells.capture-runs", "Emit.rejected-plan", "Emit.rejected-room",
                  "Agreement.factory-exact", "Agreement.emitted-contract",
                  "Agreement.output-correct")
        flags = [arg for name in claims for arg in ("--show", f"WindowProducer.{name}")]
        output = subprocess.check_output(
            [BIN / "antt-core", "--kernel", "both", "--allow-native-ext",
             "nat,char,string", "-j", "3", *flags, cache],
            cwd=WORKTREE, text=True,
        )
        reports = [line for line in output.splitlines() if line.startswith("-- it rests on ")]
        if len(reports) != len(claims) or any(not r.endswith("; axioms: none") for r in reports):
            raise SystemExit("Missing or axiom-dependent window producer claim")
        print(f"Both kernels checked {len(reports)} named claims without axioms.")


if __name__ == "__main__":
    main()
