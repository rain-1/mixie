"""Recompute the RIV-217 acceptance metrics from recorded observations."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


ARMS = ("inc", "fast", "ii", "direct")
EVENTS = ("cold", "restart", "proof", "offsets", "common")


def records(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def compare(label, values, unit):
    ratios = [candidate / control for candidate, control in values]
    deltas = [candidate - control for candidate, control in values]
    wins = sum(delta < 0 for delta in deltas)
    print(f"{label}: {median(ratios):.2%}, delta {median(deltas) / unit:.3f}, "
          f"{wins}/{len(values)} wins")
    return median(ratios)


def spread(values, unit):
    gaps = [abs(a - b) for a, b in values]
    ratios = [2 * abs(a - b) / (a + b) for a, b in values]
    print(f"stock gap median/max: {median(ratios):.2%}/{max(ratios):.2%}, "
          f"{median(gaps) / unit:.3f}/{max(gaps) / unit:.3f}")


def codec(path):
    rows = records(path)
    expected = [(rnd, arm, event) for rnd in range(4)
                for arm in ARMS for event in EVENTS]
    if [(row["round"], row["mode"], row["event"]) for row in rows] != expected:
        raise ValueError(f"{path}: unexpected round, arm or event order")

    groups = defaultdict(list)
    for row in rows:
        groups[row["round"], row["mode"]].append(row)
        if sum(row["phases"].values()) != row["cpu_ns"]:
            raise ValueError(f"{path}: phase accounting differs from total CPU")

    print(path)
    cpu_ratio = None
    for metric, reduce, unit in (("cpu_ns", sum, 1e9), ("wall_ns", sum, 1e9),
                                  ("rss_kib", max, 1)):
        totals = {key: reduce(row[metric] for row in group)
                  for key, group in groups.items()}
        print(f"{metric} (deltas in seconds or KiB)")
        spread([(totals[rnd, "inc"], totals[rnd, "ii"]) for rnd in range(4)], unit)
        for candidate, baseline in (("fast", ("inc", "ii")),
                                    ("direct", ("inc", "ii")),
                                    ("direct", ("fast",))):
            values = [(totals[rnd, candidate],
                       sum(totals[rnd, arm] for arm in baseline) / len(baseline))
                      for rnd in range(4)]
            ratio = compare(f"{candidate} vs {'/'.join(baseline)}", values, unit)
            if metric == "cpu_ns" and candidate == "direct" and len(baseline) == 2:
                cpu_ratio = ratio

    phases = sorted(rows[0]["phases"])
    for arm in ARMS:
        totals = {phase: sum(row["phases"][phase] for row in rows
                             if row["mode"] == arm) / 1e9 for phase in phases}
        print(f"{arm} phase totals (four rounds, seconds): "
              + ", ".join(f"{phase}={value:.3f}" for phase, value in totals.items()))
    for rnd in range(4):
        combined = [sum(row["phases"][phase] for row in groups[rnd, arm]
                        for phase in ("prepare", "elaborate")) / 1e9 for arm in ARMS]
        print(f"round {rnd + 1} prepare + elaborate seconds (inc/fast/ii/direct): "
              + "/".join(f"{value:.3f}" for value in combined))
    return cpu_ratio


def producer(path):
    timings = defaultdict(dict)
    for row in records(path):
        stage = row["stage"]
        if stage == "arm":
            key = row["pair"], row["arm"]
        elif stage in ("setup", "proved"):
            if stage in timings[key]:
                raise ValueError(f"{path}: duplicate timing for {key} {stage}")
            timings[key][stage] = round(1000 * (row["user_s"] + row["system_s"]))
    expected = {(pair, arm) for pair in range(6)
                for arm in ("stock-a", "stock-b", "candidate")}
    if timings.keys() != expected or any(set(stages) != {"setup", "proved"}
                                          for stages in timings.values()):
        raise ValueError(f"{path}: incomplete Producer7 timings")

    triplets = [tuple(sum(timings[pair, arm].values())
                     for arm in ("stock-a", "stock-b", "candidate"))
                for pair in range(6)]
    print(f"{path} (CPU deltas in ms)")
    compare("candidate vs stock-a/stock-b",
            [(candidate, (a + b) / 2) for a, b, candidate in triplets], 1)
    spread([(a, b) for a, b, _ in triplets], 1)


def main():
    directory = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("initial", nargs="?", type=Path,
                        default=directory / "results/initial.jsonl")
    parser.add_argument("confirmation", nargs="?", type=Path,
                        default=directory / "results/confirmation.jsonl")
    parser.add_argument("noncodec", nargs="?", type=Path,
                        default=directory / "noncodec/samples.jsonl")
    args = parser.parse_args()
    codec(args.initial)
    cpu_ratio = codec(args.confirmation)
    producer(args.noncodec)
    print(f"Confirmation CPU gate (<=90%): {'pass' if cpu_ratio <= 0.9 else 'fail'}")
    print("Independent specialization savings: unestablished by these workloads")
    print("Release decision: keep ordinary definitions as default")


if __name__ == "__main__":
    main()
