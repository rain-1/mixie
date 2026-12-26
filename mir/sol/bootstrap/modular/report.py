"""Summarize a complete four-round development trace as JSON."""
import argparse
import json
from pathlib import Path
from statistics import median

# Keep the reporter independent of the checker and its generated artifacts.
ROUNDS = range(4)
MODES = ("a", "aa", "shared", "isolated")
EVENTS = ("cold", "restart", "proof", "offsets", "common")
METRICS = {"cpu_ns": sum, "wall_ns": sum, "rss_kib": max}


def positive_int(value):
    if type(value) is not int or value <= 0:
        raise ValueError(f"expected positive integer, got {value!r}")
    return value


def replay_cpu(row):
    projects = {"table", "codec"} if row["mode"] == "isolated" else {"table"}
    if set(row["checks"]) != projects:
        raise ValueError("unexpected project set")
    return sum(positive_int(row["checks"][project]["kernels"][kernel]["cpu_ns"])
               for project in projects for kernel in ("new", "proved"))


def read_trace(lines):
    expected = {(i, mode, event) for i in ROUNDS for mode in MODES for event in EVENTS}
    rows = {}
    for lineno, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            index = row["round"]
            key = (index, row["mode"], row["event"])
            if type(index) is not int or key not in expected or key in rows:
                raise ValueError(f"unexpected or duplicate row {key}")
            rows[key] = {metric: positive_int(row[metric]) for metric in METRICS}
            rows[key]["replay_cpu_ns"] = replay_cpu(row)
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"line {lineno}: {error}") from error
    if missing := expected - rows.keys():
        raise ValueError(f"missing {len(missing)} rows, first missing {min(missing)}")
    return rows


def compare(round_values):
    rounds = []
    for i, arms in enumerate(round_values):
        stock = (arms["a"] + arms["aa"]) / 2
        rounds.append({
            "round": i,
            "arms": arms,
            "stock_mean": stock,
            "stock_noise_fraction": abs(arms["a"] - arms["aa"]) / stock,
            "shared_vs_stock_fraction": arms["shared"] / stock - 1,
            "isolated_vs_stock_fraction": arms["isolated"] / stock - 1,
            "shared_vs_isolated_fraction": arms["shared"] / arms["isolated"] - 1,
        })
    return {
        "rounds": rounds,
        "medians": {key: median(row[key] for row in rounds)
                    for key in rounds[0] if key.endswith("_fraction")},
    }


def break_even(cold_gap, replay_saving):
    """First replay count yielding strictly lower modeled CPU."""
    if cold_gap < 0:
        return 1
    if replay_saving <= 0:
        return None
    return 2 + cold_gap // replay_saving


def summarize(rows):
    observed = {
        label: {
            metric: compare([
                {mode: aggregate(rows[i, mode, event][metric] for event in events)
                 for mode in MODES}
                for i in ROUNDS
            ])
            for metric, aggregate in METRICS.items()
        }
        for label, events in [(event, (event,)) for event in EVENTS] + [("trace", EVENTS)]
    }
    cold = [{mode: rows[i, mode, "cold"] for mode in MODES} for i in ROUNDS]
    horizons = {}
    for label, count, full_checks in (("1", 1, 1), ("10", 10, 1), ("100", 100, 1),
                                       ("100_midpoint_invalidation", 100, 2)):
        horizons[label] = compare([
            {mode: full_checks * row["cpu_ns"] + (count - full_checks) * row["replay_cpu_ns"]
             for mode, row in arms.items()}
            for arms in cold
        ])
    crossing = []
    for i, arms in enumerate(cold):
        stock_cold = arms["a"]["cpu_ns"] + arms["aa"]["cpu_ns"]
        stock_replay = arms["a"]["replay_cpu_ns"] + arms["aa"]["replay_cpu_ns"]
        crossing.append({
            "round": i,
            **{mode: break_even(2 * arms[mode]["cpu_ns"] - stock_cold,
                                stock_replay - 2 * arms[mode]["replay_cpu_ns"])
               for mode in ("shared", "isolated")},
        })
    return {
        "observed": observed,
        "modeled_replay_cpu_ns": {
            "description": "Full cold CPU, then cold-row kernel CPU for each replay. Kernel "
                           "CPU sums both kernels across table and codec, includes --show, "
                           "and excludes Python postprocessing.",
            "horizons": horizons,
            "first_strictly_cheaper_than_stock_without_invalidation": crossing,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    try:
        with args.trace.open() as log:
            report = summarize(read_trace(log))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
