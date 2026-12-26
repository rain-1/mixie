"""Render a deterministic opportunity report from the archived diagnostics."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

BOOTSTRAP = Path(__file__).resolve().parents[2]


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError(f"expected a nonnegative integer, got {value!r}")
    return value


def ranked(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty ranking")
    result = {}
    for name, value in rows:
        if not isinstance(name, str) or not name or name in result:
            raise ValueError(f"invalid or duplicate definition {name!r}")
        result[name] = count(value)
    return result


def read_table(path):
    archive = json.loads(path.read_text())
    return {
        label: (ranked(archive[label]["steps"]), ranked(archive[label]["top_ns"]),
                count(archive[label]["attributed"]))
        for label in ("table-stock", "table-staged")
    }


def read_phases(directory):
    samples = defaultdict(list)
    for filename, workloads in (
        ("phases.jsonl", ("self-application", "rolling-proofs")),
        ("producer7-phases.jsonl", ("producer7",)),
    ):
        for line in (directory / filename).read_text().splitlines():
            record = json.loads(line)
            if record["kind"] == "sample" and record["arm"] == "profiled":
                workload = record["workload"]
                if workload not in workloads:
                    raise ValueError(f"unexpected workload {workload!r} in {filename}")
                operations = {
                    name: (count(data["calls"]), count(data["own_ns"]))
                    for name, data in record["operations"].items()
                }
                if not operations:
                    raise ValueError(f"empty operations for {workload}")
                samples[workload].append(operations)
        for workload in workloads:
            if not samples[workload]:
                raise ValueError(f"no profiled samples for {workload} in {filename}")
    return samples


def comparison(title, stock, staged):
    lines = [f"### {title}", "", "| Definition | Stock | Staged |",
             "| --- | ---: | ---: |"]
    for name in sorted(stock.keys() | staged.keys(),
                       key=lambda name: (-stock.get(name, -1), -staged.get(name, -1), name)):
        a = f"{stock[name]:,}" if name in stock else "—"
        b = f"{staged[name]:,}" if name in staged else "—"
        lines.append(f"| {name} | {a} | {b} |")
    return lines + [""]


def render(table, phases):
    stock, staged = (table[label] for label in ("table-stock", "table-staged"))
    lines = ["# Archived opportunity report", "",
             "— means the definition was outside the archived ranking.", "",
             f"Attributed step totals before the top-25 cut: {stock[2]:,} stock, "
             f"{staged[2]:,} staged.", ""]
    lines += comparison("RIV-157 attributed interpreter steps", stock[0], staged[0])
    lines += comparison("RIV-157 summed item timing (ns)", stock[1], staged[1])
    lines += ["## RIV-145 kernel operations", "",
              "Each row gives separate medians for call counts and exclusive time.",
              "Operations are aggregate kernel probes.", ""]
    for workload, runs in sorted(phases.items()):
        names = runs[0].keys()
        if any(run.keys() != names for run in runs):
            raise ValueError(f"inconsistent operation sets for {workload}")
        rows = [(median(run[name][1] for run in runs), name,
                 median(run[name][0] for run in runs)) for name in names]
        lines += [f"### {workload} ({len(runs)} diagnostic observations)", "",
                  "| Operation | Calls | Exclusive ms |", "| --- | ---: | ---: |"]
        lines += [f"| {name} | {calls:,} | {ns / 1e6:,.3f} |"
                  for ns, name, calls in sorted(rows, key=lambda row: (-row[0], row[1]))]
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=Path, default=BOOTSTRAP / "reuse/results/profile.json")
    parser.add_argument("--profile9", type=Path, default=BOOTSTRAP / "profile9")
    args = parser.parse_args()
    try:
        report = render(read_table(args.table), read_phases(args.profile9))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"invalid archive: {error}\n")
    print(report, end="")


if __name__ == "__main__":
    main()
