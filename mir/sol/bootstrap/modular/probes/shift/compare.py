"""Print paired CPU deltas for the four-round RIV-265 trace."""

import argparse
import itertools
import json
from statistics import median


ROUNDS = range(4)
ARMS = ("inc", "fast", "ii", "direct")
EVENTS = ("cold", "restart", "proof", "offsets", "common")
COMPARISONS = (
    ("direct-fast", "direct", ("fast",)),
    ("direct-stock", "direct", ("inc", "ii")),
    ("fast-stock", "fast", ("inc", "ii")),
)


def render(trace):
    rows = {}
    for line in trace:
        row = json.loads(line)
        key = row["round"], row["mode"], row["event"]
        if key in rows:
            raise ValueError(f"duplicate observation {key}")
        phases = row["phases"]
        prepare, elaborate = phases["prepare"], phases["elaborate"]
        audit, other, total = phases["audit"], phases["other"], row["cpu_ns"]
        rows[key] = (
            prepare, elaborate, prepare + elaborate, audit, other,
            total - prepare - elaborate - audit - other, total,
        )
    if rows.keys() != set(itertools.product(ROUNDS, ARMS, EVENTS)):
        raise ValueError("expected exactly four complete rounds")

    print("| Candidate − baseline | Events | Prepare | Elaborate | Prep + elab |"
          " Audit | Other | Remaining | Total |")
    print("|---|---|" + "---:|" * 7)
    groups = [(event, (event,)) for event in EVENTS]
    groups += [("edits", EVENTS[2:]), ("sequence", EVENTS)]
    for name, candidate, baseline in COMPARISONS:
        for label, events in groups:
            deltas = []
            for round_number in ROUNDS:
                totals = {
                    arm: tuple(map(sum, zip(*(rows[round_number, arm, event]
                                              for event in events))))
                    for arm in (candidate, *baseline)
                }
                deltas.append([
                    value - sum(totals[arm][i] for arm in baseline) / len(baseline)
                    for i, value in enumerate(totals[candidate])
                ])
            cells = " | ".join(f"{median(column) / 1e9:+.3f}" for column in zip(*deltas))
            print(f"| {name} | {label} | {cells} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=argparse.FileType("r"))
    with parser.parse_args().trace as trace:
        render(trace)


if __name__ == "__main__":
    main()
