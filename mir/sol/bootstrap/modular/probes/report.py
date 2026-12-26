"""Report paired generation costs across complete rounds."""

import argparse
from collections import defaultdict
import json
from statistics import median

from modular.incremental.phase_cost import EVENTS, METRICS, _measurements, _trace

ARMS = ("inc", "fast", "ii", "direct")
COMPARISONS = {
    "direct_vs_stock": ("direct", ("inc", "ii")),
    "fast_vs_stock": ("fast", ("inc", "ii")),
    "direct_vs_fast": ("direct", ("fast",)),
    "ii_vs_inc": ("ii", ("inc",)),
}


def _statistics(pairs, scale):
    deltas = [(left - right) / scale for left, right in pairs]
    ratios = [left / right for left, right in pairs if right]
    return {
        "median_candidate": median(left / scale for left, _ in pairs),
        "median_baseline": median(right / scale for _, right in pairs),
        "median_ratio": median(ratios) if ratios else None,
        "ratio_rounds": len(ratios),
        "median_delta": median(deltas),
        "median_absolute_gap": median(map(abs, deltas)),
        "wins": sum(left < right for left, right in pairs),
    }


def _comparison(rounds, candidate, baseline, phase_names):
    def measure(index, name, scale):
        pairs = [
            (arms[candidate][index].get(name, 0),
             sum(arms[mode][index].get(name, 0) for mode in baseline) / len(baseline))
            for arms in rounds
        ]
        return _statistics(pairs, scale)

    return {
        "metrics": {
            name: measure(0, name, 1 if name == "rss_kib" else 10**9)
            for name in METRICS
        },
        "phases": {name: measure(1, name, 10**9) for name in phase_names},
    }


def summarize(rows):
    """Return event and sequence statistics in seconds and KiB."""
    indexed = defaultdict(dict)
    phase_names = set()
    for row in rows:
        mode, event = row["mode"], row["event"]
        key = mode, event
        current = indexed[row["round"]]
        if mode not in ARMS or event not in EVENTS or key in current:
            raise ValueError(f"invalid or duplicate row for {key}")
        metrics, phases = _measurements(row)
        phases["prepare_and_elaborate"] = phases["prepare"] + phases["elaborate"]
        phase_names.update(phases)
        current[key] = metrics, phases

    if not indexed or any(len(current) != len(ARMS) * len(EVENTS)
                          for current in indexed.values()):
        raise ValueError("expected complete benchmark rounds")

    def summarize_event(event):
        rounds = [
            {mode: (current[mode, event] if event else
                    _trace([current[mode, step] for step in EVENTS]))
             for mode in ARMS}
            for current in indexed.values()
        ]
        return {name: _comparison(rounds, *arms, sorted(phase_names))
                for name, arms in COMPARISONS.items()}

    return {
        "rounds": len(indexed),
        "events": {event: summarize_event(event) for event in EVENTS},
        "trace": summarize_event(None),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=argparse.FileType("r"))
    args = parser.parse_args()
    with args.trace as trace:
        result = summarize(json.loads(line) for line in trace if line.strip())
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
