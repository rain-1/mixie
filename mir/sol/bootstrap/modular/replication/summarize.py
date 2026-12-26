"""Summarize paired Producer7 runs from the raw JSONL records."""
from collections import defaultdict
import itertools
import json
from pathlib import Path
from statistics import median
import sys


def main():
    pairs = defaultdict(dict)
    orders = defaultdict(list)
    audits = defaultdict(set)
    for line in Path(sys.argv[1]).read_text().splitlines():
        row = json.loads(line)
        stage = row["stage"]
        if stage == "arm":
            pair, arm = row["pair"], row["arm"]
            orders[pair].append(arm)
        if stage in ("setup", "proved"):
            pairs[stage, pair][arm] = row
        if stage == "audit":
            audits[pair, arm].add((row["mode"], row["claims"], row["fingerprint"]))
    expected_orders = list(itertools.permutations(("stock-a", "stock-b", "candidate")))
    if [tuple(orders[i]) for i in range(6)] != expected_orders or len(orders) != 6:
        raise ValueError("unexpected triplet order or missing runs")
    if len(audits) != 18 or len({frozenset(audit) for audit in audits.values()}) != 1:
        raise ValueError("public audit incomplete or inconsistent")
    if {mode for mode, claims, _ in audits[0, "stock-a"] if claims == 10} != {"both", "proved"}:
        raise ValueError("missing public audits")
    metrics = {
        "wall ms": lambda row: 1000 * row["wall_s"],
        "CPU ms": lambda row: 1000 * (row["user_s"] + row["system_s"]),
        "peak RSS KiB": lambda row: row["rss_kib"],
    }
    print("| Stage | Metric | Stock A median | Stock B median | Candidate median | "
          "Median paired candidate minus stock mean | Largest stock A/A gap |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for stage in ("setup", "proved"):
        for metric, get in metrics.items():
            series = [[get(pairs[stage, pair][arm]) for pair in range(6)]
                      for arm in expected_orders[0]]
            paired = [value - (a + b) / 2 for a, b, value in zip(*series)]
            gaps = [abs(a - b) for a, b in zip(*series[:2])]
            values = [*(median(column) for column in series), median(paired), max(gaps)]
            print(f"| {stage} | {metric} | " + " | ".join(f"{value:.1f}" for value in values) + " |")


if __name__ == "__main__":
    main()
