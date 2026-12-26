#!/usr/bin/env python3
"""Check the package from scratch and replay its theorems in both AnTT kernels."""
import re
import sys
import tempfile
from pathlib import Path

from project import HERE, antt, antt_core, audited

# The named theorems the package stands on, by module.
THEOREMS = {
    "Append": ("append-entered", "append-run", "append-denied-before", "append-denied-fault",
        "append-broke-run", "append-full-run", "append-trap-before", "append-trap-run"),
    "Between": ("between-entered", "between-run", "between-pending", "between-summary"),
    "Charge": ("charge-entered", "charge-run", "charge-pending", "charge-summary",
        "charge-visible", "charge-keeps", "charge-refused-run", "charge-refused-pending",
        "charge-denied-run", "charge-denied-pending"),
    "Coverage": ("linked-routines", "linked-routine-count", "linked-instruction-count",
        "linked-call-sites"),
    "Element": ("element-entered", "element-run", "element-pending", "element-summary",
        "element-outside-run", "element-outside-pending"),
    "Exec": ("after-zero-fixed", "stays-faulted", "after-add", "reaches", "seq", "run-after",
        "live-exhausts", "pending-after", "summary-exhausts", "summary-returns", "summary-faults",
        "call-enters", "call-returns", "call-faults", "call-alive"),
    "Frames": ("written-value", "written-other", "written-arity", "caller-kept"),
    "FromMut": ("from-mut-entered", "from-mut-run", "from-mut-pending", "from-mut-summary"),
    "IndexFaults": ("from-index-past-run", "from-index-past-pending", "from-index-past-summary",
        "from-index-outside-run", "from-index-outside-pending", "from-index-outside-summary",
        "to-index-past-run", "to-index-past-pending", "to-index-past-summary",
        "to-index-outside-run", "to-index-outside-pending", "to-index-outside-summary",
        "between-past-run", "between-past-pending", "between-past-summary", "between-outside-run",
        "between-outside-pending", "between-outside-summary", "between-reversed-run",
        "between-reversed-pending", "between-reversed-summary", "range-index-past-run",
        "range-index-past-pending", "range-index-past-summary", "range-index-outside-run",
        "range-index-outside-pending", "range-index-outside-summary", "range-index-reversed-run",
        "range-index-reversed-pending", "range-index-reversed-summary"),
    "Len": ("len-entered", "len-run", "len-pending", "len-summary"),
    "MutIndexFaults": ("to-mut-past-run", "to-mut-past-pending", "to-mut-past-summary",
        "to-mut-outside-run", "to-mut-outside-pending", "to-mut-outside-summary",
        "from-mut-past-run", "from-mut-past-pending", "from-mut-past-summary",
        "from-mut-outside-run", "from-mut-outside-pending", "from-mut-outside-summary",
        "mut-to-index-past-run", "mut-to-index-past-pending", "mut-to-index-past-summary",
        "mut-to-index-outside-run", "mut-to-index-outside-pending", "mut-to-index-outside-summary",
        "mut-from-index-past-run", "mut-from-index-past-pending", "mut-from-index-past-summary",
        "mut-from-index-outside-run", "mut-from-index-outside-pending",
        "mut-from-index-outside-summary"),
    "MutRangeFromGet": ("mut-from-get-entered", "mut-from-get-none-run",
        "mut-from-get-none-pending", "mut-from-get-none-summary", "mut-from-get-some-run",
        "mut-from-get-some-pending", "mut-from-get-some-summary"),
    "MutRangeFromIndex": ("mut-from-index-entered", "mut-from-index-run", "mut-from-index-pending",
        "mut-from-index-summary"),
    "MutRangeToGet": ("mut-to-get-entered", "mut-to-get-none-run", "mut-to-get-none-pending",
        "mut-to-get-none-summary", "mut-to-get-some-run", "mut-to-get-some-pending",
        "mut-to-get-some-summary"),
    "MutRangeToIndex": ("mut-to-index-entered", "mut-to-index-run", "mut-to-index-pending",
        "mut-to-index-summary"),
    "OverflowingAdd": ("overflowing-add-entered", "overflowing-add-run", "overflowing-add-pending",
        "overflowing-add-summary", "overflowing-add-no-carry", "overflowing-add-carry"),
    "Prelude": ("put-append-new", "extended-open", "span-fits", "span-addressable"),
    "RangeFromGet": ("from-get-entered", "from-get-none-run", "from-get-none-pending",
        "from-get-none-summary", "from-get-some-run", "from-get-some-pending",
        "from-get-some-summary"),
    "RangeFromIndex": ("from-index-entered", "from-index-run", "from-index-pending",
        "from-index-summary"),
    "RangeGet": ("range-get-entered", "range-get-reversed-run", "range-get-reversed-pending",
        "range-get-reversed-summary", "range-get-past-run", "range-get-past-pending",
        "range-get-past-summary", "range-get-some-run", "range-get-some-pending",
        "range-get-some-summary"),
    "RangeIndex": ("range-index-entered", "range-index-run", "range-index-pending",
        "range-index-summary"),
    "RangeToGet": ("to-get-entered", "to-get-none-run", "to-get-none-pending",
        "to-get-none-summary", "to-get-some-run", "to-get-some-pending", "to-get-some-summary"),
    "RangeToIndex": ("to-index-entered", "to-index-run", "to-index-pending", "to-index-summary"),
    "SplitAt": ("split-at-entered", "split-at-run", "split-at-pending", "split-at-summary"),
    "SplitAtMut": ("split-at-mut-entered", "split-at-mut-run", "split-at-mut-pending",
        "split-at-mut-summary"),
    "SplitFaults": ("split-at-outside-run", "split-at-outside-pending", "split-at-past-run",
        "split-at-past-pending", "split-at-mut-outside-run", "split-at-mut-outside-pending",
        "split-at-mut-past-run", "split-at-mut-past-pending"),
    "ToMut": ("to-mut-entered", "to-mut-run", "to-mut-pending", "to-mut-summary"),
    "Views": ("element-is-cell", "split-is-split-at", "split-past-is-refused",
        "between-is-subspan", "halves-separate", "write-second-seen", "write-second-keeps-first",
        "holding-open", "holding-statics"),
}

# Every declaration with one of these endings is a theorem and must be listed.
THEOREM_NAME = re.compile(r"^ *pub ([\w-]+-(?:run|pending|summary|entered|before|fault)) :", re.M)


def claims():
    return [f"CoreCalls.{module}.{name}" for module, names in THEOREMS.items() for name in names]


def main():
    for source in sorted((HERE / "src").rglob("*.antt")):
        text = source.read_text()
        code = "\n".join(l.split("--")[0] for l in text.splitlines())
        if re.search(r"(?<![\w-])(axiom|sorry|postulate)(?![\w-])", code):
            sys.exit(f"{source}: unchecked assumption")
        unlisted = set(THEOREM_NAME.findall(text)) - set(THEOREMS.get(source.stem, ()))
        if unlisted:
            sys.exit(f"{source}: theorems that are not listed: {sorted(unlisted)}")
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
        rests = [line for line in report.stdout.splitlines() if line.startswith("-- it rests on ")]
        for name, line in zip(names, rests):
            print(f"  {name:64} {line[len('-- it '):]}")
        for line in report.stdout[report.stdout.rfind("\nkernel: proved"):].splitlines():
            if line.startswith(("checked:", "native extensions")):
                print(line)
    print(f"PASS both kernels replayed the package; {len(names)} named theorems, axioms: none")


if __name__ == "__main__":
    main()
