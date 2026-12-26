#!/usr/bin/env python3
"""Check the package from scratch and replay its theorems in both AnTT kernels."""
from pathlib import Path
import re
import sys
import tempfile

from project import HERE, antt, antt_core, audited

# The named declarations the package stands on, by module.
THEOREMS = {
    "Determinism": ("classes-differ", "no-fuel-exhausts", "run-more", "run-deterministic",
                    "steps-deterministic"),
    "Preservation": ("write-preserves", "make-frame-typed", "step-preserves", "reachable-typed",
                     "start-typed", "returned-typed", "pure-step-keeps-memory"),
    "ArithLaws": ("word-range", "add-exact", "add-overflows", "sub-exact", "sub-underflows",
                  "mul-exact", "mul-overflows", "div-exact", "div-by-zero", "add-wraps",
                  "sub-wraps", "mul-wraps", "eq-exact", "ne-exact", "lt-exact", "le-exact",
                  "gt-exact", "ge-exact", "counter-add-overflows", "counter-negative-is-refused",
                  "counter-order-is-refused", "binary-closed", "complement-closed", "cast-closed",
                  "cast-exact"),
    "Pinned": ("producer-instruction-count", "producer-well-formed"),
}


def claims():
    return [f"MirSem.{module}.{name}" for module, names in THEOREMS.items() for name in names]


def main():
    for source in sorted((HERE / "src").rglob("*.antt")):
        code = "\n".join(l.split("--")[0] for l in source.read_text().splitlines())
        if re.search(r"(?<![\w-])(axiom|sorry|postulate)(?![\w-])", code):
            sys.exit(f"{source}: unchecked assumption")
    names = claims()
    with tempfile.TemporaryDirectory() as work:
        cache = Path(work) / "cache"
        build = antt(HERE, cache)
        summary = [l for l in build.stdout.splitlines() if "checked together" in l]
        if build.returncode or "warning:" in build.stdout or not summary or " 0 not," not in summary[-1]:
            sys.exit(build.stdout[-6000:] + "\nFAIL antt check")
        print(summary[-1])
        report = antt_core(cache, names)
        if not audited(report, len(names)):
            sys.exit(report.stdout[-4000:] + "\nFAIL antt-core replay or axiom audit")
        # `--show` ends each claim's dependency listing with one line.
        rests = [l for l in report.stdout.splitlines() if l.startswith("-- it rests on ")]
        for name, line in zip(names, rests):
            print(f"  {name:48} {line[len('-- it '):]}")
        for line in report.stdout[report.stdout.rfind("\nkernel: proved"):].splitlines():
            if line.startswith(("checked:", "native extensions")):
                print(line)
    print(f"PASS both kernels replayed the package; {len(names)} named theorems, axioms: none")


if __name__ == "__main__":
    main()
