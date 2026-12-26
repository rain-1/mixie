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
    audited = set()
    previous = None
    report = log.read_text()
    for line in report.splitlines():
        current = None
        if line.startswith('"'):
            label, separator, _ = line.partition(" : ")
            if separator and label in prefixes:
                current = name = prefixes[label]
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
            require(previous is not None and previous not in audited, "unbound axiom report")
            audited.add(previous)
        previous = current
    require(summaries == [str(modules)] * 2 and kernels == ["new", "proved"] and
            len(totals) == 1 and totals[0] > 0 and report.rstrip().endswith("\npassed"), "incomplete scale replay")
    require(audited == set(names) and len(audited) == len(names), f"incomplete stock audit: {log}")
    for name in names:
        require(name in signatures, f"missing or ambiguous statement {name}")
    return ({name: signatures[name] for name in claims},
            {name: signatures[name] for name in laws}, totals[0])
