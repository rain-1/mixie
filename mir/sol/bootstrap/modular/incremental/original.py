"""Reconstruct paired non-audit CPU costs from the archived scale run."""

import json
from pathlib import Path
from statistics import median

from ..scale.costs import EVENTS, ROUNDS, summarize as summarize_scale

TRACE = Path(__file__).resolve().parents[1] / "scale/results/trace.jsonl"


def summarize(rows):
    """Report staged minus the mean stock control in each round."""
    rows = list(rows)
    summarize_scale(rows)
    non_audit = {}
    for row in rows:
        key = (row["round"], row["mode"], row["event"])
        value = row["cpu_ns"] - row["audit_ns"]
        if value < 0:
            raise ValueError(f"audit CPU exceeds total CPU: {key}")
        non_audit[key] = value

    result = {}
    for label, events in [(event, (event,)) for event in EVENTS] + [("trace", EVENTS)]:
        per_round = []
        for round_number in ROUNDS:
            a, aa, staged = (
                sum(non_audit[round_number, mode, event] for event in events)
                for mode in ("a", "aa", "staged")
            )
            delta = staged - (a + aa) / 2
            per_round.append(dict(round=round_number, a_ns=a, aa_ns=aa, staged_ns=staged,
                                  delta_ns=delta, control_gap_ns=abs(a - aa),
                                  win=delta < 0))
        result[label] = dict(
            median_delta_ns=median(row["delta_ns"] for row in per_round),
            median_control_gap_ns=median(row["control_gap_ns"] for row in per_round),
            wins=sum(row["win"] for row in per_round),
            per_round=per_round,
        )
    return result


if __name__ == "__main__":
    with TRACE.open() as trace:
        print(json.dumps(summarize(map(json.loads, trace)), indent=2))
