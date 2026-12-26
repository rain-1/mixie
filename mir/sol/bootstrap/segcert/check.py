#!/usr/bin/env python3
"""Replay the certificates and theorems from an empty cache in both kernels.

No solver is involved: see project.py. Prints, for each pilot, the time the
kernel takes to accept its certificate and its theorems and the size of what
it accepted.

    python3 -B check.py [--cache DIR]    (keep the built artifacts in DIR)
"""
import argparse
from pathlib import Path
import re
import sys
import tempfile
import time

from project import HERE, KERNELS, antt, antt_core, audited

# The named theorems the package stands on, by module.
THEOREMS = {
    "Linear": ("teq-sound", "seq-sound", "dominates-sound"),
    "Facts": ("check-le-sound", "refutes-sound"),
    "Sound": ("write-sound", "holds-sound"),
    "Sim": ("eval-sound", "store-sound", "effect-sound", "step-sound", "run-sound"),
    "Cert": ("certified-accepted",),
    "Replay": ("tree-sound", "arm-sound", "replay-sound", "never-faults"),
    "Pilot.ChargeCert": ("replayed",),
    "Pilot.Charge": ("charge-paid", "charge-refused"),
    "Pilot.MergeCert": ("replayed",),
    "Pilot.FreshCert": ("replayed",),
    "Pilot.Merge": ("merge-safe", "fresh-returns"),
}

PILOTS = {"charge": ("ChargeCert", "Charge"), "merge": ("MergeCert", "FreshCert", "Merge")}


def claims():
    return [f"SegCert.{module}.{name}" for module, names in THEOREMS.items() for name in names]


def sources():
    for path in sorted((HERE / "src").rglob("*.antt")):
        text = path.read_text()
        code = "\n".join(l.split("--")[0] for l in text.splitlines())
        if re.search(r"(?<![\w-])(axiom|sorry|postulate)(?![\w-])", code):
            sys.exit(f"{path}: unchecked assumption")


def checked(target, cache):
    start = time.time()
    build = antt(HERE, cache, target)
    seconds = time.time() - start
    if build.returncode or "warning:" in build.stdout or " 0 rejected, 0 with holes" not in build.stdout:
        sys.exit(build.stdout[-6000:] + f"\nFAIL antt check {target}")
    return seconds


def entries(path):
    """(evidence multipliers, segments, refuted arms) in a certificate module."""
    text = path.read_text().split("abbrev pub code :")[0]
    trees = "".join(re.findall(r"abbrev pub tree-\d+ : Tree\n(.*?)\n\n", text, re.S))
    return len(re.findall(r"\(\d+, \d+\)", trees)), len(re.findall(r"abbrev pub cut-\d+ :", text)), \
        trees.count("(a-dead")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    sources()
    with tempfile.TemporaryDirectory() as work:
        cache = args.cache.resolve() if args.cache else Path(work) / "cache"
        if cache.exists() and any(cache.iterdir()):
            sys.exit(f"{cache} is not empty; a replay starts from nothing")
        cache.mkdir(parents=True, exist_ok=True)
        print(f"checker and soundness proof: {checked('src/Replay.antt', cache):.1f} s")
        seconds = {m: checked(f"src/Pilot/{m}.antt", cache) for ms in PILOTS.values() for m in ms}
        build = antt(HERE, cache)
        summary = [l for l in build.stdout.splitlines() if "checked together" in l]
        if build.returncode or "warning:" in build.stdout or not summary or " 0 not," not in summary[-1]:
            sys.exit(build.stdout[-6000:] + "\nFAIL antt check")
        print(summary[-1])
        for pilot, modules in PILOTS.items():
            for module in modules:
                source = HERE / f"src/Pilot/{module}.antt"
                core = cache / f"SegCert.Pilot.{module}.oantt"
                size = f"source {source.stat().st_size} B, checked core {core.stat().st_size} B"
                if module.endswith("Cert"):
                    multipliers, segments, dead = entries(source)
                    size += f", {segments} segment(s), {multipliers} multipliers, {dead} refuted arm(s)"
                print(f"{pilot}: {module}: {seconds[module]:.2f} s; {size}")
        names = claims()
        for kernel in KERNELS:
            start = time.perf_counter()
            report = antt_core(cache, names, kernel=kernel)
            if not audited(report, len(names)):
                sys.exit(report.stdout[-4000:] + f"\nFAIL antt-core {kernel} replay or axiom audit")
            print(f"antt-core --kernel {kernel}: {time.perf_counter() - start:.1f} s")
            for line in report.stdout.splitlines():
                if line.startswith(("checked:", "native extensions")):
                    print(line)
            rests = [line for line in report.stdout.splitlines() if line.startswith("-- it rests on ")]
            for name, line in zip(names, rests):
                print(f"  {name}: {line[3:]}")
    print(f"PASS both kernels replayed the package; {len(names)} named theorems, axioms: none")


if __name__ == "__main__":
    main()
