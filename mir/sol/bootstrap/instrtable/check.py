#!/usr/bin/env python3
"""Check the package from scratch and replay it in both AnTT kernels."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from common import HERE, antt, antt_core, audited

BIND = ("decode-pinned", "encode-pinned", "decode-canonical", "bytes-eq-sound", "bind-sound",
        "bind-pinned")
ACCOUNTING = ("coverage-complete", "instruction-count", "function-count", "declaration-count",
              "call-edge-count", "assign-count", "goto-count", "branch-count", "call-count",
              "return-count", "store-count", "allocate-count", "found-member",
              "all-referenced-found", "lookup-total")


def claims():
    lookups = re.findall(r"^pub (lookup-\S+) :", (HERE / "src" / "Lookup.antt").read_text(), re.M)
    if len(lookups) != 36 + 14:
        raise ValueError(f"expected 50 lookup lemmas, found {len(lookups)}")
    return ([f"InstrTable.Bind.{n}" for n in BIND]
            + [f"InstrTable.Accounting.{n}" for n in ACCOUNTING]
            + [f"InstrTable.Lookup.{n}" for n in lookups])


def main():
    subprocess.run([sys.executable, "-B", str(HERE / "witness.py"), "--check"], check=True)
    for source in sorted((HERE / "src").rglob("*.antt")):
        code = "\n".join(l.split("--")[0] for l in source.read_text().splitlines())
        if re.search(r"(?<![\w-])(axiom|sorry|postulate)(?![\w-])", code):
            sys.exit(f"{source}: unchecked assumption")
    names = claims()
    with tempfile.TemporaryDirectory() as work:
        cache = Path(work) / "cache"
        build = antt(HERE, cache)
        summary = [l for l in build.stdout.splitlines() if "checked together" in l]
        if build.returncode or "warning:" in build.stdout or not summary or " 0 not," not in summary[0]:
            sys.exit(build.stdout + "\nFAIL antt check")
        print(summary[0])
        report = antt_core(cache, names)
        tail = report.stdout[report.stdout.rfind("\nkernel: proved"):]
        if not audited(report, len(names)):
            sys.exit(report.stdout[-4000:] + "\nFAIL antt-core replay or axiom audit")
        rests = [line.removeprefix("-- it ") for line in report.stdout.splitlines()
                 if line.startswith("-- it rests on ")]
        for name, dependency_report in zip(names, rests):
            print(f"  {name} {dependency_report}")
        for line in tail.splitlines():
            if line.startswith(("checked:", "native extensions")):
                print(line)
    print(f"PASS both kernels replayed the package; {len(names)} named claims, axioms: none")


if __name__ == "__main__":
    main()
