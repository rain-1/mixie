"""Validate the generation benchmark trace against the pinned workload."""
import argparse
import json
from pathlib import Path

from modular.incremental.validate_trace import validate as validate_trace

MODES = ("inc", "fast", "ii", "direct")
CORES = (1, 2, 3, 4)
ROUNDS = 4


def validate(rows) -> None:
    """Raise ValueError unless all 80 observations match the protocol."""
    validate_trace(rows, modes=MODES, cores=CORES, rounds=ROUNDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    try:
        with args.trace.open() as trace:
            validate(json.loads(line) for line in trace)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{args.trace}: {error}\n")
    print(f"Validated {args.trace}")


if __name__ == "__main__":
    main()
