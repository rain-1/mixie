"""Recompute compact results after validating every timed observation."""
import argparse
import json
from pathlib import Path

from . import evidence, report

SAVED = Path(__file__).resolve().parent / "results"


def summarize(path):
    with path.open() as trace:
        rows = list(map(json.loads, trace))
    evidence.validate(rows)
    full = report.summarize(rows)
    # Keep whole-sequence paired costs and compact per-event CPU comparisons.
    # report.py exposes the full timing and phase attribution for each event.
    return dict(rounds=full["rounds"], trace=full["trace"], events={
        event: {name: data["metrics"]["cpu_ns"] for name, data in groups.items()}
        for event, groups in full["events"].items()
    })


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trace", nargs="?", type=Path)
    args = cli.parse_args()
    if args.trace:
        print(json.dumps(summarize(args.trace), indent=2, sort_keys=True, allow_nan=False))
    else:
        for name in ("initial", "confirmation"):
            actual = summarize(SAVED / (name + ".jsonl"))
            if actual != json.loads((SAVED / (name + ".json")).read_text()):
                raise ValueError(f"{name}: results differ from the raw observations")
            ratio = actual["trace"]["direct_vs_stock"]["metrics"]["cpu_ns"]["median_ratio"]
            print(f"{name}: verified {actual['rounds']} rounds, direct/stock CPU {ratio:.4%}")
