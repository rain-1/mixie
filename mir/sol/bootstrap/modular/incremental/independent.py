"""Recompute the primary comparisons from raw incremental and archived traces."""

import argparse
import json
from pathlib import Path
from statistics import mean, median

EVENTS = ("cold", "restart", "proof", "offsets", "common")
ARMS = ("a", "staged", "aa", "inc", "fast", "ii")
PAIRS = (
    (("inc", "ii"), ("a", "aa")),
    (("staged",), ("a", "aa")),
    (("fast",), ("inc", "ii")),
    (("fast",), ("staged",)),
    (("fast",), ("a", "aa")),
)
METRICS = ("cpu_ns", "wall_ns", "rss_kib")


def load(path, rounds, arms, primary=False):
    data = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        arm = row["mode"]
        if arm not in arms and not primary:
            continue
        key = row["round"], arm, row["event"]
        if key in data:
            raise ValueError(f"duplicate row: {key}")
        if primary:
            if row["cpu"] != (arms.index(arm) + row["round"]) % len(arms):
                raise ValueError(f"unexpected CPU: {key}")
            if row["cpu_ns"] != sum(row["phases"].values()):
                raise ValueError(f"phase accounting mismatch: {key}")
        data[key] = row
    if data.keys() != {
        (round_id, arm, event)
        for round_id in rounds
        for arm in arms
        for event in EVENTS
    }:
        raise ValueError(f"unexpected trace coverage in {path}")
    return data


def aggregate(data, round_id, arms, events, metric, getter):
    combine = max if metric == "rss_kib" else sum
    return mean(
        combine(getter(data[round_id, arm, event], metric) for event in events)
        for arm in arms
    )


def main():
    directory = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, nargs="?",
                        default=directory / "results/trace.jsonl")
    parser.add_argument("--archive", type=Path,
                        default=directory.parent / "scale/results/trace.jsonl")
    args = parser.parse_args()
    rounds = range(3)
    archived_rounds = range(4)
    data = load(args.trace, rounds, ARMS, primary=True)
    old = load(args.archive, archived_rounds, ARMS[:3])
    phases = sorted(data[0, "a", "cold"]["phases"])
    for row in data.values():
        if sorted(row["phases"]) != phases:
            raise ValueError("inconsistent phase schema")

    for events in [(event,) for event in EVENTS] + [EVENTS]:
        print(events[0] if len(events) == 1 else "sequence")

        def archived(arm, round_id):
            return aggregate(old, round_id, arm, events, "cpu_ns",
                             lambda row, _: row["cpu_ns"] - row["audit_ns"])

        overhead = [archived(("staged",), r) - archived(("a", "aa"), r)
                    for r in archived_rounds]
        gap = [abs(archived(("a",), r) - archived(("aa",), r))
               for r in archived_rounds]
        print(f"  archived non-audit delta {median(overhead) / 1e9:+.3f}s "
              f"(stock gap {median(gap) / 1e9:.3f}s)")
        metrics = (*METRICS, *phases, "non_audit")

        def value(arm, round_id, metric):
            def get(row, field):
                if field == "non_audit":
                    return row["cpu_ns"] - row["phases"]["audit"]
                return row[field] if field in METRICS else row["phases"][field]

            return aggregate(data, round_id, arm, events, metric, get)

        for candidate, stock in PAIRS:
            ratios = [median(value(candidate, r, m) / value(stock, r, m)
                             for r in rounds) for m in METRICS]
            deltas = [median(value(candidate, r, m) - value(stock, r, m)
                             for r in rounds) / 1e9 for m in metrics[3:]]
            print(f"  {'+'.join(candidate)}/{' + '.join(stock)} "
                  f"CPU/wall/RSS {' '.join(f'{v:.4f}' for v in ratios)}")
            print("    " + " ".join(f"{m}={v:+.3f}s"
                                    for m, v in zip(metrics[3:], deltas)))
        for left, right in (("a", "aa"), ("inc", "ii")):
            gaps = [median(abs(value((left,), r, m) - value((right,), r, m))
                           for r in rounds) for m in METRICS]
            print(f"  {left}/{right} control gaps CPU {gaps[0] / 1e9:.3f}s "
                  f"wall {gaps[1] / 1e9:.3f}s RSS {gaps[2]:.0f} KiB")


if __name__ == "__main__":
    main()
