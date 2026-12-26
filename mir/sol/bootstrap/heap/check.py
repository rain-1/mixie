#!/usr/bin/env python3
"""Check the package from scratch and replay its theorems in both AnTT kernels."""
from pathlib import Path
import re
import sys
import tempfile

from project import HERE, antt, antt_core, audited

# The named declarations the package stands on, by module.
THEOREMS = {
    "Separation": ("item-set-same", "item-set-other", "count-set", "follow-rewrite", "follow-other"),
    "Laws": ("read-after-write", "write-frame", "write-inv", "write-keeps-statics",
             "allocate-frame", "allocate-fresh", "allocate-uninitialized", "release-frame",
             "release-ends", "stale-read", "stale-write", "write-keeps-ended",
             "allocate-keeps-ended", "release-keeps-ended", "write-keeps-frozen",
             "allocate-keeps-frozen", "release-keeps-frozen", "readonly-never-written",
             "freeze-reads-same", "write-needs-permission", "frozen-pointer-never-writes"),
    "Views": ("get-inside", "get-outside", "set-outside", "set-inv", "cells-apart",
              "separate-sym", "adjacent-separate", "empty-separate", "allocations-separate",
              "disjoint-sound", "overlap-witness", "set-get", "set-frame-place", "set-frame",
              "set-other-index", "alias-sees-write", "shared-never-writes",
              "released-view-is-stale", "set-keeps-allocations", "split-inv", "split-past",
              "split-lengths", "split-left-index", "split-right-index", "split-separate",
              "split-writes-independent", "subspan-index", "element-projection",
              "projection-past-end", "both-mutable-exclusive", "both-mutable-refuses-overlap"),
    "Copy": ("copy-frame", "copy-keeps-view", "copy-correct"),
    "Steps": ("store-step", "alloc-step", "step-change", "step-store-visible", "step-frame",
              "step-finished-memory", "change-keeps-flags", "change-keeps-frozen",
              "change-keeps-statics", "change-keeps-ended", "change-keeps-sound",
              "step-keeps-frozen", "step-keeps-flags", "step-keeps-ended", "step-keeps-sound",
              "reachable-keeps-frozen", "reachable-keeps-sound", "run-keeps-frozen",
              "static-is-read-only", "sound-checked"),
    "Examples": ("split-succeeds", "left-write-seen-by-whole", "left-write-unseen-by-right",
                 "overlapping-views-alias", "self-alias", "adjacent-views-are-disjoint",
                 "empty-view-is-disjoint", "overlapping-views-are-rejected",
                 "a-view-overlaps-itself", "split-past-end-refused", "view-one-past-refused",
                 "view-of-half-is-bounded", "one-past-address-allowed", "one-past-load-refused",
                 "one-past-store-refused", "further-out-refused", "static-store-refused",
                 "static-release-refused", "shared-view-store-refused",
                 "shared-pointer-store-refused", "uninitialized-load-refused",
                 "inactive-variant-refused", "stale-load-refused", "stale-store-refused",
                 "double-release-refused", "release-then-allocate-stays-stale",
                 "allocation-is-new", "copy-succeeds", "sample-statics-check",
                 "sample-is-sound", "overlapping-mutable-views-refused",
                 "same-view-twice-mutably-refused", "adjacent-mutable-views-granted",
                 "shared-view-not-granted-mutably"),
}


def claims():
    return [f"Heap.{module}.{name}" for module, names in THEOREMS.items() for name in names]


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
