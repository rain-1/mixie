"""Recheck the core proof cache and observe both specialized normalizers."""

import argparse
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[4]
SCRATCH = ROOT / "out/reach3"
sys.path.insert(0, str(ROOT / "mir"))

import test_direct as direct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, help="directory with the stock and candidate binaries")
    parser.add_argument("--candidate", default="candidate", help="candidate filename under --work")
    parser.add_argument("--cache", type=Path, help="proof cache directory to recheck")
    args = parser.parse_args()
    work = args.work
    if work is None:
        work = Path((ROOT / "out/sw3/linked.txt").read_text().strip())
        if not work.is_absolute():
            work = ROOT / work
    cache = args.cache
    if cache is None:
        cache = (ROOT / "mir" /
                 (direct.WORK / "cachepath").read_text().strip()).resolve()
    direct.STOCK = work.resolve() / "stock"
    direct.RESULT = work.resolve() / args.candidate
    logs = SCRATCH / work.resolve().name
    direct.WORK = logs
    logs.mkdir(parents=True, exist_ok=True)
    direct.require(cache.is_dir(), f"missing proof cache at {cache}")

    cache = cache.resolve()
    os.chdir(ROOT / "mir")
    direct.judgments()
    counts = []
    for label, binary, kernel in (
        ("stock", direct.STOCK, "both"),
        ("candidate", direct.RESULT, "proved"),
    ):
        code, log = direct.run([binary, "--kernel", kernel, *direct.OPTIONS,
                                "-j", "3", cache])
        (logs / f"{label}.log").write_text(log)
        checked = re.search(r"^checked: ([1-9]\d*) items$", log, re.M)
        direct.require(code == 0 and "passed" in log and checked,
                       f"{label} failed, see {logs / (label + '.log')}")
        counts.append(int(checked[1]))
    direct.require(counts[0] == counts[1], f"different proof counts: {counts}")
    print(f"Both stock kernels and the candidate's proved kernel checked {counts[0]} items.")
    direct.observe(cache)


if __name__ == "__main__":
    main()
