"""Execute an exported Paths residual in Mixie's independent MIR interpreter."""

import argparse
from array import array
from collections import Counter
import json
from math import comb
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

from backend import decode
from tree_machine import MASK, interpreter


def compare(path):
    match = re.fullmatch(r"\[\s*make [0-9]+ (\(.+\))\s*\]", path.read_text(encoding="utf-8").strip(), re.S)
    if not match:
        raise ValueError("expected one arena Function in the exported MIR")
    body = match[1]
    if re.search(r"\bcall\b", body):
        raise ValueError("exported MIR contains a call")
    stats = Counter()
    paths = interpreter(decode(f"{body} ∷ []"), counts=stats)
    arena = array("Q", ((i * 0x9E3779B97F4A7C15) & MASK for i in range(1, 65537)))
    initial = arena.tobytes()
    pairs = axes = 0
    for x in range(41):
        for y in range(41 - x):
            actual = paths(arena, x, y)
            expected = comb(x + y, x)
            if actual != expected:
                raise ValueError(f"Paths({x}, {y}) returned {actual}, expected {expected}")
            if arena.tobytes() != initial:
                raise ValueError(f"Paths({x}, {y}) changed arena memory")
            pairs += 1
            axes += x == 0 or y == 0
    return {"pairs": pairs, "axes": axes, "unchanged_memory": pairs, "calls": stats["call"],
            "statements": sum(stats.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mir", type=Path)
    print(json.dumps(compare(parser.parse_args().mir), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"Paths residual check failed: {error}")
