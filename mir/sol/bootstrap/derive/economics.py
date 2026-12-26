"""Summarize paired proof-replay measurements and CPU amortization."""
import argparse
import json
from fractions import Fraction
from pathlib import Path
from statistics import median


GROUPS = ("table", "theorem")
KERNELS = ("new", "proved")
MODES = ("hand", "generated")
FIELDS = ("cpu_ns", "wall_ns", "rss_kib")


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError(f"expected a positive integer measurement, got {value!r}")
    return value


def cost(value):
    if type(value) is not int or value < 0:
        raise ValueError(f"expected a nonnegative integer cost, got {value!r}")
    return value


def paired(rows, mode, field):
    values = []
    for row in rows:
        a, aa, candidate = [positive(row[label][field]) for label in ("a", "aa", mode)]
        stock = Fraction(a + aa, 2)
        values.append((stock, Fraction(candidate), abs(a - aa)))
    return values


def metrics(values):
    return dict(
        stock_median=median(s for s, _, _ in values),
        candidate_median=median(c for _, c, _ in values),
        paired_saving_median=median(s - c for s, c, _ in values),
        paired_fractional_saving_median=median((s - c) / s for s, c, _ in values),
        stock_noise_median=median(gap / s for s, _, gap in values),
        candidate_wins=sum(c < s for s, c, _ in values),
    )


def workload(values, setup, stock_setup, replays, rebuilds=0):
    setups = 1 + rebuilds
    net = [replays * (s - c) - setups * setup for s, c, _ in values]
    return dict(
        replays=replays,
        rebuilds=rebuilds,
        net_cpu_ns_median=median(net),
        net_fractional_cpu_saving_median=median(
            gain / (replays * s + setups * stock_setup)
            for gain, (s, _, _) in zip(net, values)
        ),
    )


def summarize(rows, manifest, group):
    output = {}
    clients = manifest["clients"]
    preparation = manifest["preparation"]
    stock_client = cost(clients[f"{group}-stock"]["client_cpu_ns"])
    stock_preparation = cost(preparation["stock"])
    stock_setup = stock_preparation + stock_client
    for mode in MODES:
        readings = {field: paired(rows, mode, field) for field in FIELDS}
        measurements = {field: metrics(values) for field, values in readings.items()}
        client = cost(clients[f"{group}-{mode}"]["client_cpu_ns"])
        full_preparation = cost(preparation[mode])
        setup = full_preparation + client - stock_setup
        gain = measurements["cpu_ns"]["paired_saving_median"]
        if gain > 0:
            break_even = max(1, -(-setup // gain))
        else:
            break_even = 1 if gain >= setup else "never"
        values = readings["cpu_ns"]
        output[mode] = dict(
            metrics=measurements,
            preparation_cpu_ns=full_preparation,
            stock_preparation_cpu_ns=stock_preparation,
            incremental_preparation_cpu_ns=full_preparation - stock_preparation,
            stock_client_cpu_ns=stock_client,
            candidate_client_cpu_ns=client,
            incremental_client_cpu_ns=client - stock_client,
            setup_cpu_ns=setup,
            workloads=[workload(values, setup, stock_setup, n) for n in (1, 10, 100)]
            + [workload(values, setup, stock_setup, 100, rebuilds=1)],
            break_even_replays=break_even,
        )
    reference, generated = (output[mode]["metrics"]["cpu_ns"] for mode in MODES)
    hand_saving = reference["paired_fractional_saving_median"]
    generated_saving = generated["paired_fractional_saving_median"]
    noise = reference["stock_noise_median"]
    recovery = generated_saving / hand_saving if hand_saving > noise else None
    return dict(
        rounds=len(rows),
        variants=output,
        generated_recovery_ratio=recovery,
        generated_above_noise=generated_saving > noise,
        generated_meets_recovery_screen=(
            recovery >= Fraction(4, 5) and generated_saving > noise
            if recovery is not None else None
        ),
    )


def read_rows(directory, kernel, rounds):
    grouped = {group: {} for group in GROUPS}
    path = directory / f"{kernel}.jsonl"
    with path.open() as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                group, index = row["group"], row["index"]
                if row["kernel"] != kernel or group not in grouped:
                    raise ValueError("unexpected kernel or graph")
                if type(index) is not int or not 0 <= index < rounds or index in grouped[group]:
                    raise ValueError(f"invalid or duplicate round {index!r} for {group}")
                for label in ("a", "aa", *MODES):
                    for field in FIELDS:
                        positive(row[label][field])
                grouped[group][index] = row
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{path}:{line_number}: {error}") from error
    for group, rows in grouped.items():
        missing = sorted(set(range(rounds)) - rows.keys())
        if missing:
            raise ValueError(f"{path}: missing {group} rounds {missing}")
    return {group: [rows[i] for i in range(rounds)] for group, rows in grouped.items()}


def report(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    run = json.loads((directory / "run.json").read_text())
    rounds = positive(run["rounds"])
    return {
        f"{group}-{kernel}": summarize(rows, manifest, group)
        for kernel in KERNELS
        for group, rows in read_rows(directory, kernel, rounds).items()
    }


def json_number(value):
    if isinstance(value, Fraction):
        return int(value) if value.denominator == 1 else float(value)
    raise TypeError(f"cannot serialize {type(value).__name__}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results_directory", type=Path)
    try:
        result = report(parser.parse_args().results_directory)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"economics: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True, default=json_number))
