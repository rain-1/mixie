"""Validate the unseen evaluation tables and summarize paired case medians."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

INPUTS = (0, 1, 2, 5, 13, 32, 64)
FAMILIES = ("lists", "nested", "composition", "evaluator")
MODES = ("oracle", "interp", "mix", "lower", "demand")
BUILD = (
    "core_nodes", "raw_nodes", "lower_nodes", "demand_nodes",
    "dispatch", "helpers", "unknown", "mix_ns", "run_ns", "interp_ns",
    "lower_ns", "lower_eval_ns", "demand_ns", "demand_eval_ns",
)
BATCH = ("name", "n", "mode", "round", "count", "cpu_ns", "wall_ns", "value")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table(directory, suffix, fields):
    with (directory / f"unseen{suffix}.tsv").open(newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        require(tuple(next(reader, ())) == fields, f"invalid header in unseen{suffix}.tsv")
        for line, row in enumerate(reader, 2):
            require(len(row) == len(fields), f"invalid column count in unseen{suffix}.tsv:{line}")
            yield row


def review(directory):
    errors = list(table(directory, "-failures", ("name", "n", "mode", "expected", "actual")))
    require(not errors, f"{len(errors)} failures recorded in unseen-failures.tsv")
    builds = {}
    for name, family, *metrics in table(directory, "-build", ("name", "family", *BUILD)):
        require(name and name not in builds, f"invalid or duplicate build ID {name!r}")
        metrics = list(map(int, metrics))
        require(min(metrics[:4]) > 0 and min(metrics[4:]) >= 0, f"invalid metrics for {name}")
        builds[name] = family, dict(zip(BUILD, metrics))
    require(Counter(family for family, _ in builds.values()) == dict.fromkeys(FAMILIES, 4),
            "expected four distinct build rows per family")

    answers = {}
    with (directory / "unseen-answers.tsv").open(newline="") as stream:
        for name, n, value in csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE):
            key = name, int(n)
            value = int(value)
            require(name in builds and int(n) in INPUTS and key not in answers and value >= 0,
                    f"invalid or duplicate answer for {key}")
            answers[key] = value
    require(len(answers) == len(builds) * len(INPUTS), "incomplete answers")

    samples = defaultdict(dict)
    counts = defaultdict(set)
    orders = defaultdict(list)
    for name, n, mode, index, count, cpu, wall, value in table(directory, "", BATCH):
        n, index, count, cpu, wall, value = map(int, (n, index, count, cpu, wall, value))
        key = name, mode
        require(n == 64 and answers.get((name, n)) == value, f"incorrect endpoint for {name}")
        require(mode in MODES and index in range(12) and index not in samples[key],
                f"invalid or duplicate sample for {key} round {index}")
        require(0 < count <= 2097152 and count & (count - 1) == 0 and min(cpu, wall) > 0,
                f"invalid batch count or duration for {key} round {index}")
        samples[key][index] = cpu / count
        counts[key].add(count)
        orders[name, index].append(mode)

    summaries = {}
    print("CPU ns/call at n=64. Each mode shows median, MAD and range across 12 batches.")
    for name, (family, build) in builds.items():
        stats = {}
        for mode in MODES:
            key = name, mode
            require(set(samples[key]) == set(range(12)) and len(counts[key]) == 1,
                    f"missing samples or inconsistent batch sizes for {key}")
            data = list(samples[key].values())
            center = median(data)
            stats[mode] = center, median(abs(x - center) for x in data), min(data), max(data)
        for index in range(12):
            offset = index % len(MODES)
            require(tuple(orders[name, index]) == MODES[offset:] + MODES[:offset],
                    f"incorrect rotation for {name} round {index}")
        raw_ratio = stats["interp"][0] / stats["mix"][0]
        oracle_ratio = stats["demand"][0] / stats["oracle"][0]
        removed = build["dispatch"] == 0 and build["unknown"] == 0
        summaries[name] = family, raw_ratio, oracle_ratio, removed
        print(f"\n{name} ({family})")
        for mode, (center, mad, low, high) in stats.items():
            print(f"  {mode:7} {center:12.2f}  MAD {mad:10.2f}  [{low:.2f}, {high:.2f}]")
        print(f"  Interpreter/raw {raw_ratio:.2f}x, demand/oracle {oracle_ratio:.2f}x")
        print("  Syntax sizes (cons cells plus atoms) " +
              ", ".join(f"{key}={build[key]}" for key in BUILD[:4]))
        print("  Raw operator audit " + ", ".join(f"{key}={build[key]}" for key in BUILD[4:7]))
        print("  First construction CPU ns " + ", ".join(f"{key}={build[key]}" for key in BUILD[7:]))

    print("\nGroup medians of case ratios and raw syntactic dispatch removal")
    for group in (*FAMILIES, "overall"):
        rows = [row for row in summaries.values() if group == "overall" or row[0] == group]
        speedup = median(row[1] for row in rows)
        cost = median(row[2] for row in rows)
        removed = sum(row[3] for row in rows)
        print(f"  {group:11} interpreter/raw {speedup:.2f}x, demand/oracle {cost:.2f}x, "
              f"dispatch removed {removed}/{len(rows)}")
        if group == "overall":
            print(f"  Hypotheses met? 5x raw {speedup >= 5}, 2x demand/oracle {cost <= 2}, "
                  f"80% dispatch removal {removed / len(rows) >= 0.8}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        review(args.directory)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Invalid unseen results: {error}\n")
