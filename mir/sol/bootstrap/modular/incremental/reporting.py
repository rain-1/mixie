"""Read signatures and verification evidence from a dual-kernel audit log."""

import re
from pathlib import Path

from definitions import require

_SUMMARY = re.compile(
    r'^"[^\n]*": (\d+) modules checked; (?:left for last: \d+ large proofs?; )?'
    r'not checked: 0 files with statements alone, 0 second files with the same items;'
)
_ITEMS = re.compile(r"checked: (\d+) items")
_KERNEL = re.compile(r"kernel: (.+)")


def read(
    log: Path, claims: list[str], laws: list[str], modules: int
) -> tuple[dict[str, str], dict[str, str], int]:
    names = claims + laws
    prefixes = {f'"{name}"': name for name in names}
    signatures: dict[str, str] = {}
    summaries, kernels, totals = [], [], []
    axiom_rows = 0
    report = log.read_text()
    for line in report.splitlines():
        if line.startswith('"'):
            label, separator, _ = line.partition(" : ")
            if separator and label in prefixes:
                name = prefixes[label]
                require(signatures.setdefault(name, line) == line,
                        f"missing or ambiguous statement {name}")
            elif match := _SUMMARY.match(line):
                summaries.append(match[1])
        elif line.startswith("kernel: "):
            if match := _KERNEL.fullmatch(line):
                kernels.append(match[1])
        elif line.startswith("checked: "):
            if match := _ITEMS.fullmatch(line):
                totals.append(int(match[1]))
        elif line.startswith("-- it rests on "):
            require(line.endswith("; axioms: none"), f"incomplete stock audit: {log}")
            axiom_rows += 1
    require(summaries == [str(modules)] * 2 and kernels == ["new", "proved"] and
            len(totals) == 1 and report.rstrip().endswith("passed"), "incomplete scale replay")
    require(axiom_rows == len(names), f"incomplete stock audit: {log}")
    for name in names:
        require(name in signatures, f"missing or ambiguous statement {name}")
    return ({name: signatures[name] for name in claims},
            {name: signatures[name] for name in laws}, totals[0])
