"""Audit rotated development batches against the emitted equation endpoints."""
import csv
from collections import defaultdict
from pathlib import Path
import re
from statistics import median
import sys

MODES = ("interp", "mix", "optimized", "formula")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def review(root, batches):
    equations = (root / "corpus.antt").read_text()
    answers = re.findall(r"^check-([\w-]+)-64 = λ i\. (\d+)$", equations, re.M)
    expected = dict(answers)
    require(len(answers) == len(expected) == 12, "expected 12 public cases at 64")
    samples = defaultdict(dict)
    with (root / batches).open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            name, mode = row["name"], row["mode"]
            index, count = int(row["round"]), int(row["count"])
            cpu, wall = int(row["cpu_ns"]), int(row["wall_ns"])
            require(row["n"] == "64" and expected[name] == row["value"], f"wrong endpoint for {name}")
            group = samples[name, mode]
            require(mode in MODES and index not in group and min(count, cpu, wall) > 0,
                    f"invalid batch for {name} {mode}")
            group[index] = cpu / count
    print(f"Public n=64, {batches}. Median CPU ns/call and interpreter/raw ratio.")
    print(f"{'case':26}" + "".join(f"{mode:>12}" for mode in MODES) + "     ratio")
    ratios = []
    for name in expected:
        groups = [samples[name, mode] for mode in MODES]
        require(all(set(group) == set(range(12)) for group in groups), f"incomplete {name}")
        costs = [median(group.values()) for group in groups]
        ratios.append(costs[0] / costs[1])
        print(f"{name:26}" + "".join(f"{cost:12.2f}" for cost in costs) + f"{ratios[-1]:9.2f}x")
    print(f"Median of per-program ratios {median(ratios):.2f}x, "
          f"range {min(ratios):.2f}x to {max(ratios):.2f}x")


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    review(directory, "corpus.tsv")
    if (directory / "corpus-repeat.tsv").is_file():
        review(directory, "corpus-repeat.tsv")
