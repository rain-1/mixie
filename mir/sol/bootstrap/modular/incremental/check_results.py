"""Recompute the archived reports or validate and summarize a fresh trace."""
import argparse
import json
from pathlib import Path

from verify import HERE, require
from modular.incremental import original
import ablate
import phase_cost
import validate_trace


def rows(path):
    with path.open() as trace:
        return list(map(json.loads, trace))


def primary(path):
    data = rows(path)
    validate_trace.validate(data)
    return phase_cost.summarize(data)


def check(summary, path):
    require(summary == json.loads(path.read_text()), f"saved results differ from raw trace: {path}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trace", type=Path, nargs="?")
    cli.add_argument("--ablation", action="store_true")
    args = cli.parse_args()
    saved = HERE / "results"
    if args.trace:
        summary = ablate.summarize(rows(args.trace)) if args.ablation else primary(args.trace)
        print(json.dumps(summary, sort_keys=True, indent=2))
    else:
        require(not args.ablation, "pass the path to the ablation trace")
        check(original.summarize(rows(original.TRACE)), HERE / "original.json")
        check(primary(saved / "trace.jsonl"), saved / "summary.json")
        check(ablate.summarize(rows(saved / "ablation.jsonl")), saved / "ablation.json")
        print("Reproduced original overhead and both incremental summaries.")
